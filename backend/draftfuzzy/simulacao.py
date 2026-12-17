# Simulação do draft por Monte Carlo.

import numpy as np

from . import config
from .base import GRUPOS

NAO_SELECIONADO = 61   # posição usada para "não selecionado" nas métricas
MIN_PCT_REFERENCIA = 60.0


def _necessidades(times_ano, usar_adequacao):
    tabela = times_ano.set_index("time")[[f"necessidade_{g}" for g in GRUPOS]]
    if not usar_adequacao:
        tabela = tabela * 0 + 50.0
    return {time: linha.values.astype(float) for time, linha in tabela.iterrows()}


def _escolher(idx, nota, qualidade, rng):
    # Prospecto de maior nota; empate pela maior qualidade e, se persistir, por sorteio.
    candidatos = nota == nota.max()
    if candidatos.sum() > 1:
        q = np.where(candidatos, qualidade, -np.inf)
        candidatos = q == q.max()
    opcoes = idx[candidatos]
    return opcoes[0] if opcoes.size == 1 else rng.choice(opcoes)


def simular(prospectos, vagas, times_ano, modelo, n=500, ruido=8.0, usar_adequacao=True, semente=0):
    # Simula o draft de um ano: matriz de contagens (prospecto x posição).
    rng = np.random.default_rng(semente)
    vagas_univ = vagas[vagas["universitario"]].sort_values("escolha")
    escolhas = vagas_univ["escolha"].to_numpy(int)
    times = vagas_univ["time"].to_numpy()
    necessidade = _necessidades(times_ano, usar_adequacao)

    grupo = prospectos["grupo"].map({g: i for i, g in enumerate(GRUPOS)}).to_numpy(int)
    base = prospectos[["ofensiva", "defensiva", "impacto"]].to_numpy(float)
    idade = prospectos["idade"].to_numpy(float)
    sigma = ruido * np.sqrt(MIN_PCT_REFERENCIA / np.clip(prospectos["min_pct"].to_numpy(float), 15, 100))

    n_prosp = len(prospectos)
    contagens = np.zeros((n_prosp, NAO_SELECIONADO + 1), dtype=int)
    for _ in range(n):
        x = np.clip(base + rng.normal(0.0, 1.0, base.shape) * sigma[:, None], 0.0, 100.0)
        qualidade, valor = modelo.valor_draft(x[:, 0], x[:, 1], x[:, 2], idade)
        qualidade = np.round(qualidade, 6)
        posicao = np.full(n_prosp, NAO_SELECIONADO)
        disponivel = np.ones(n_prosp, dtype=bool)
        for escolha, time in zip(escolhas, times):
            idx = np.flatnonzero(disponivel)
            if idx.size == 0:
                break
            adequacao = necessidade[time][grupo[idx]]
            nota = np.round(modelo.desempenho_rapido(valor[idx], adequacao), 6)
            melhor = _escolher(idx, nota, qualidade[idx], rng)
            posicao[melhor] = escolha
            disponivel[melhor] = False
        contagens[np.arange(n_prosp), posicao] += 1
    return contagens


def resumir(contagens):
    # Estatísticas por prospecto a partir da matriz de contagens.
    n = contagens.sum(axis=1, keepdims=True)
    prob = contagens / n
    posicoes = np.arange(contagens.shape[1])
    faixa_da_pos = np.array([config.faixa_da_escolha(p if 1 <= p < NAO_SELECIONADO else None)
                             for p in posicoes])
    prob_faixa = {f: prob[:, faixa_da_pos == f].sum(axis=1) for f in config.FAIXAS}
    matriz_faixas = np.column_stack([prob_faixa[f] for f in config.FAIXAS])
    return {
        "escolha_esperada": (prob * posicoes).sum(axis=1),
        "prob_selecionado": 1.0 - prob[:, NAO_SELECIONADO],
        "prob_faixa": prob_faixa,
        "faixa_modal": np.array(config.FAIXAS)[matriz_faixas.argmax(axis=1)],
    }
