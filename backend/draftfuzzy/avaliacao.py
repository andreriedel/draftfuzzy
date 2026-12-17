# Avaliação do sistema fuzzy e dos modelos de comparação (teste em 2026 e validação cruzada por ano).

import itertools
import json

import numpy as np
import pandas as pd
import skfuzzy as fuzz
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from . import config, simulacao
from .base import LISTAS
from .modelo import M3, OPERADORES, ModeloDraft

ATRIBUTOS = ["ofensiva", "defensiva", "impacto", "idade"]


def carregar(lista="inscritos"):
    p = pd.read_csv(config.DIR_PROCESSADOS / LISTAS[lista])
    v = pd.read_csv(config.DIR_PROCESSADOS / "vagas.csv")
    t = pd.read_csv(config.DIR_PROCESSADOS / "times.csv")
    p["valor_real"] = np.where(p["escolha_real"].notna(), 61 - p["escolha_real"], 0.0)
    return p, v, t


# --- Modelos ---

class SugenoFCM:
    # SIF Takagi-Sugeno orientado a dados (Fuzzy C-Means + regressão por regra).

    def __init__(self, n_regras=4, m=2.0, semente=0):
        self.n_regras, self.m, self.semente = n_regras, m, semente

    def _escalar(self, X):
        return (X - self.minimo) / (self.maximo - self.minimo)

    def fit(self, X, y):
        self.minimo, self.maximo = X.min(axis=0), X.max(axis=0)
        Xe = self._escalar(X)
        self.centros, u, *_ = fuzz.cluster.cmeans(Xe.T, self.n_regras, self.m, error=1e-5,
                                                  maxiter=1000, seed=self.semente)
        self.consequentes = [LinearRegression().fit(Xe, y, sample_weight=u[i] + 1e-6)
                             for i in range(self.n_regras)]
        return self

    def predict(self, X):
        Xe = self._escalar(X)
        u, *_ = fuzz.cluster.cmeans_predict(Xe.T, self.centros, self.m, error=1e-5, maxiter=1000)
        saidas = np.column_stack([c.predict(Xe) for c in self.consequentes])
        return (u.T * saidas).sum(axis=1)

    def regras(self, nomes):
        # Regras legíveis: cada centro descrito em termos baixo/médio/alto.
        textos = []
        for centro, cons in zip(self.centros, self.consequentes):
            termos = [f"{n} é {M3[min(int(c * 3), 2)]}" for n, c in zip(nomes, centro)]
            coef = " + ".join(f"{b:.1f}·{n}" for b, n in zip(cons.coef_, nomes))
            textos.append(f"SE {' E '.join(termos)} ENTÃO valor = {cons.intercept_:.1f} + {coef}")
        return textos


def _sklearn(estimador):
    def treinar(treino):
        modelo = estimador().fit(treino[ATRIBUTOS].values, treino["valor_real"].values)
        return lambda df: modelo.predict(df[ATRIBUTOS].values)
    return treinar


def _fixo(funcao):
    return lambda treino: funcao


def _mamdani(**opcoes):
    # Previsão do Mamdani: (nota, qualidade estatística para desempate).
    def prever(df):
        saida = ModeloDraft(**opcoes).avaliar(df)
        return saida["desempenho"], saida["qualidade"]
    return prever


def _separar(saida):
    # Separa a nota do critério de desempate (None quando o modelo não tem um).
    if isinstance(saida, tuple):
        return np.asarray(saida[0], dtype=float), np.asarray(saida[1], dtype=float)
    return np.asarray(saida, dtype=float), None


MODELOS = {
    "Mamdani (especialista)": _fixo(_mamdani()),
    "Mamdani sem idade": _fixo(_mamdani(usar_idade=False)),
    "Takagi-Sugeno (FCM)": _sklearn(lambda: SugenoFCM()),
    "Regressão linear": _sklearn(LinearRegression),
    "Random Forest": _sklearn(lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=0)),
    "Somente BPM": _fixo(lambda df: df["bpm"].values),
    "Somente idade": _fixo(lambda df: -df["idade"].values),
}


# --- Faixas e posições previstas ---

def calibrar_limiares(nota_treino, faixa_treino):
    # Limiares de nota que reproduzem, no treino, a proporção real de cada faixa.
    proporcoes = pd.Series(faixa_treino).value_counts(normalize=True).reindex(config.FAIXAS, fill_value=0)
    acumulado = np.cumsum(proporcoes.values[:-1])
    return np.quantile(nota_treino, 1.0 - acumulado)


def faixa_por_limiar(nota, limiares):
    indice = (np.asarray(nota)[:, None] < limiares[None, :]).sum(axis=1)
    return np.array(config.FAIXAS)[indice]


def escolhas_previstas(df_ano, nota, vagas_ano, desempate=None):
    # Distribui os prospectos pelas vagas em ordem de nota (empates pelo `desempate`).
    escolhas = vagas_ano[vagas_ano["universitario"]].sort_values("escolha")["escolha"].to_numpy(float)
    nota = np.asarray(nota, dtype=float)
    chave = np.round(nota, 6)
    if desempate is None:
        ordem = np.argsort(-chave, kind="stable")
    else:
        ordem = np.lexsort((-np.round(np.asarray(desempate, dtype=float), 6), -chave))
    ordem = ordem[np.isfinite(nota[ordem])]
    prevista = np.full(len(df_ano), np.nan)
    prevista[ordem[:len(escolhas)]] = escolhas[:len(ordem)]
    return prevista


def acuracia_balanceada(prevista, real):
    # Média da taxa de acerto de cada faixa (não favorece a faixa mais comum).
    prevista, real = np.asarray(prevista), np.asarray(real)
    return float(np.mean([np.mean(prevista[real == f] == f) for f in config.FAIXAS if np.any(real == f)]))


def metricas(df, escolha_prevista, faixa_prevista):
    escolhidos = df["escolha_real"].notna().values
    prev = np.nan_to_num(escolha_prevista, nan=simulacao.NAO_SELECIONADO)
    real = df["escolha_real"].values
    return {
        "acuracia_faixa": float(np.mean(faixa_prevista == df["faixa_real"].values)),
        "acuracia_balanceada": acuracia_balanceada(faixa_prevista, df["faixa_real"].values),
        "acuracia_faixa_pela_posicao": float(np.mean(
            np.array([config.faixa_da_escolha(e) for e in escolha_prevista]) == df["faixa_real"].values)),
        "mae_escolha": float(np.mean(np.abs(prev[escolhidos] - real[escolhidos]))),
        "spearman_escolha": _spearman(prev[escolhidos], real[escolhidos]),
    }


def _spearman(a, b):
    # Spearman; NaN quando uma das séries é constante.
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(spearmanr(a, b)[0])


def nota_com_lista(prever, df):
    # Nota e desempate de cada prospecto (-inf fora da lista).
    na_lista = df["na_lista"].to_numpy(bool)
    nota_lista, desempate_lista = _separar(prever(df[na_lista]))
    nota = np.full(len(df), -np.inf)
    nota[na_lista] = nota_lista
    desempate = None
    if desempate_lista is not None:
        desempate = np.full(len(df), -np.inf)
        desempate[na_lista] = desempate_lista
    return nota, desempate


def _avaliar_divisao(nome, treinar, p, v, anos_treino, anos_teste):
    treino = p[p["ano"].isin(anos_treino) & p["na_lista"]]
    prever = treinar(treino)
    limiares = calibrar_limiares(_separar(prever(treino))[0], treino["faixa_real"])
    resultados = []
    for ano in anos_teste:
        df = p[p["ano"] == ano]
        nota, desempate = nota_com_lista(prever, df)
        m = metricas(df, escolhas_previstas(df, nota, v[v["ano"] == ano], desempate),
                     faixa_por_limiar(nota, limiares))
        resultados.append({"modelo": nome, "ano_teste": ano, **m})
    return resultados


def _classe_majoritaria(p, anos_teste):
    # Referência trivial: todos os prospectos como "não selecionado".
    linhas = []
    for ano in anos_teste:
        df = p[p["ano"] == ano]
        faixa = np.full(len(df), "não selecionado")
        linhas.append({"modelo": "Classe majoritária", "ano_teste": ano,
                       **metricas(df, np.full(len(df), np.nan), faixa)})
    return linhas


def avaliar_modelos(p, v, modelos=None):
    # Devolve (teste em 2026, média da validação cruzada, validação por ano).
    linhas_holdout = _classe_majoritaria(p, config.ANOS_TESTE)
    linhas_cv = _classe_majoritaria(p, config.ANOS_DRAFT)
    for nome, treinar in (modelos or MODELOS).items():
        linhas_holdout += _avaliar_divisao(nome, treinar, p, v, config.ANOS_TREINO, config.ANOS_TESTE)
        for ano in config.ANOS_DRAFT:
            outros = [a for a in config.ANOS_DRAFT if a != ano]
            linhas_cv += _avaliar_divisao(nome, treinar, p, v, outros, [ano])
    holdout = pd.DataFrame(linhas_holdout).drop(columns="ano_teste").set_index("modelo")
    cv_ano = pd.DataFrame(linhas_cv)
    cv = cv_ano.drop(columns="ano_teste").groupby("modelo", sort=False).mean()
    return holdout, cv, cv_ano


def desvio_validacao_cruzada(cv_ano):
    # Desvio-padrão (amostral) de cada métrica entre os cinco anos de teste.
    return cv_ano.drop(columns="ano_teste").groupby("modelo", sort=False).std()


# --- Incerteza do teste de 2026 (bootstrap) ---

MODELOS_PRINCIPAIS = ["Mamdani (especialista)", "Takagi-Sugeno (FCM)", "Regressão linear", "Random Forest"]


def bootstrap_teste(p, v, modelos=MODELOS_PRINCIPAIS, referencia="Mamdani (especialista)", n=2000, semente=0):
    # IC de 95% do MAE e do Spearman em 2026 e diferença de MAE para a `referencia`.
    treino = p[p["ano"].isin(config.ANOS_TREINO) & p["na_lista"]]
    ano_teste = config.ANOS_TESTE[0]
    teste = p[p["ano"] == ano_teste]
    escolhidos = teste["escolha_real"].notna().to_numpy()
    real = teste["escolha_real"].to_numpy()[escolhidos]
    previstas = {}
    for nome in modelos:
        nota, desempate = nota_com_lista(MODELOS[nome](treino), teste)
        prev = escolhas_previstas(teste, nota, v[v["ano"] == ano_teste], desempate)
        previstas[nome] = np.nan_to_num(prev, nan=simulacao.NAO_SELECIONADO)[escolhidos]

    rng = np.random.default_rng(semente)
    amostras = rng.integers(0, len(real), size=(n, len(real)))
    erros = {nome: np.abs(prev[amostras] - real[amostras]).mean(axis=1) for nome, prev in previstas.items()}

    linhas = []
    for nome, prev in previstas.items():
        sp = np.array([_spearman(prev[i], real[i]) for i in amostras])
        linhas.append({
            "modelo": nome, "n_escolhidos": len(real),
            "mae_escolha": float(np.mean(np.abs(prev - real))),
            "mae_ic95_inf": float(np.percentile(erros[nome], 2.5)),
            "mae_ic95_sup": float(np.percentile(erros[nome], 97.5)),
            "spearman_escolha": float(spearmanr(prev, real)[0]),
            "spearman_ic95_inf": float(np.nanpercentile(sp, 2.5)),
            "spearman_ic95_sup": float(np.nanpercentile(sp, 97.5)),
        })
    diferencas = []
    for nome in modelos:
        if nome == referencia:
            continue
        dif = erros[nome] - erros[referencia]
        diferencas.append({
            "modelo": nome, "referencia": referencia,
            "diferenca_mae": float(np.mean(np.abs(previstas[nome] - real)) - np.mean(np.abs(previstas[referencia] - real))),
            "ic95_inf": float(np.percentile(dif, 2.5)),
            "ic95_sup": float(np.percentile(dif, 97.5)),
            "prob_diferenca_nao_positiva": float(np.mean(dif <= 0)),
        })
    return pd.DataFrame(linhas).set_index("modelo"), pd.DataFrame(diferencas).set_index("modelo")


# --- Escolha dos operadores ---

def maior_queda(modelo, pontos=201):
    # Maior queda da nota quando uma estatística melhora e as demais ficam fixas.
    x = np.linspace(0.0, 100.0, pontos)
    pior = 0.0
    for variavel in ("ofensiva", "defensiva", "impacto"):
        for nivel in (10.0, 20.0, 35.0, 50.0, 60.0, 75.0, 90.0):
            e = {k: np.full(pontos, nivel) for k in ("ofensiva", "defensiva", "impacto")}
            e[variavel] = x
            for idade in (19.0, 21.0, 23.0):
                _, valor = modelo.valor_draft(e["ofensiva"], e["defensiva"], e["impacto"], np.full(pontos, idade))
                for adequacao in (20.0, 50.0, 80.0):
                    s = modelo.desempenho(valor, adequacao)
                    pior = max(pior, float(np.max(np.maximum.accumulate(s) - s)))
    return pior


def comparar_operadores(p, v, anos=config.ANOS_TREINO):
    # As 8 combinações de operadores: maior queda e métricas em `anos`.
    linhas = []
    for e, implicacao, agregacao in itertools.product(("min", "produto"), ("min", "produto"), ("max", "soma")):
        modelo = ModeloDraft(operadores={"conectivo_e": e, "implicacao": implicacao, "agregacao": agregacao})
        treinar = _fixo(_mamdani(operadores=modelo.operadores))
        resultados = []
        for ano in anos:
            resultados += _avaliar_divisao("", treinar, p, v, [a for a in anos if a != ano], [ano])
        media = pd.DataFrame(resultados).drop(columns=["modelo", "ano_teste"]).mean()
        linhas.append({"conectivo_e": e, "implicacao": implicacao, "agregacao": agregacao,
                       "adotado": modelo.operadores == OPERADORES,
                       "maior_queda": maior_queda(modelo), **media.to_dict()})
    return pd.DataFrame(linhas)


def avaliar_desempenho_nba(p):
    # Spearman entre a nota e o VORP/temporada dos escolhidos (drafts 2022-2025).
    com_nba = p[p["vorp_temporada"].notna() & p["na_lista"]]
    linhas = {"Ordem real do draft": spearmanr(-com_nba["escolha_real"], com_nba["vorp_temporada"])[0]}
    for nome in ["Mamdani (especialista)", "Mamdani sem idade", "Somente BPM", "Somente idade"]:
        nota = _separar(MODELOS[nome](None)(com_nba))[0]
        linhas[nome] = spearmanr(nota, com_nba["vorp_temporada"])[0]
    return pd.Series(linhas, name="spearman_vorp").to_frame().assign(n=len(com_nba))


def metricas_simulacao(df, res):
    # Métricas da simulação de um ano (escolhidos fora da lista contam como erro).
    na_lista = df["na_lista"].to_numpy(bool)
    faixa = np.full(len(df), "não selecionado", dtype=object)
    faixa[na_lista] = res["faixa_modal"]
    esperada = np.full(len(df), float(simulacao.NAO_SELECIONADO))
    esperada[na_lista] = res["escolha_esperada"]
    escolhidos = df["escolha_real"].notna().to_numpy()
    real = df["escolha_real"].to_numpy()
    return {
        "acuracia_faixa_modal": float(np.mean(faixa == df["faixa_real"].values)),
        "acuracia_balanceada": acuracia_balanceada(faixa, df["faixa_real"].values),
        "mae_escolha_esperada": float(np.mean(np.abs(esperada[escolhidos] - real[escolhidos]))),
        "spearman_escolha": float(spearmanr(esperada[escolhidos], real[escolhidos])[0]),
    }


def avaliar_simulacao(p, v, t, n=300, semente=0):
    # Métricas da simulação (faixa modal e posição esperada), com e sem adequação.
    modelo = ModeloDraft()
    linhas = []
    for usar_adequacao in (True, False):
        for ano in config.ANOS_DRAFT:
            df = p[p["ano"] == ano]
            cont = simulacao.simular(df[df["na_lista"]], v[v["ano"] == ano], t[t["ano"] == ano], modelo, n=n,
                                     usar_adequacao=usar_adequacao, semente=semente)
            linhas.append({"adequacao_ao_time": "com" if usar_adequacao else "sem (neutra)", "ano": ano,
                           **metricas_simulacao(df, simulacao.resumir(cont))})
    return pd.DataFrame(linhas)


MODELOS_ISOLADOS = {
    "Somente idade": MODELOS["Somente idade"],
    "Somente impacto geral": _fixo(lambda df: df["impacto"].values),
    "Somente eficiência ofensiva": _fixo(lambda df: df["ofensiva"].values),
    "Somente capacidade defensiva": _fixo(lambda df: df["defensiva"].values),
    "Somente BPM": MODELOS["Somente BPM"],
}


def avaliar_variaveis_isoladas(p, v):
    # Cada variável de entrada sozinha ordenando os prospectos.
    holdout, cv, cv_ano = avaliar_modelos(p, v, MODELOS_ISOLADOS)
    sem_majoritaria = lambda t: t.drop(index="Classe majoritária")
    return sem_majoritaria(holdout), sem_majoritaria(cv), sem_majoritaria(desvio_validacao_cruzada(cv_ano))


def comparar_desempates(p, v, sorteios=200, semente=0):
    # Efeito do critério de desempate (média de `sorteios` repetições).
    criterios = {
        "Qualidade estatística (adotado)": lambda df, q: q,
        "Impacto geral": lambda df, q: df["impacto"].to_numpy(float),
        "Eficiência ofensiva": lambda df, q: df["ofensiva"].to_numpy(float),
        "Capacidade defensiva": lambda df, q: df["defensiva"].to_numpy(float),
        "Menor idade": lambda df, q: -df["idade"].to_numpy(float),
        "Sorteio": None,
    }
    prever = _mamdani()
    rng = np.random.default_rng(semente)
    linhas = []
    for nome, criterio in criterios.items():
        por_ano = {}
        for ano in config.ANOS_DRAFT:
            df = p[(p["ano"] == ano) & p["na_lista"]]
            nota, qualidade = _separar(prever(df))
            vagas = v[v["ano"] == ano]
            if criterio is None:
                desempates = [rng.random(len(df)) for _ in range(sorteios)]
            else:
                desempates = [criterio(df, qualidade)]
            todos = p[p["ano"] == ano]
            na_lista = todos["na_lista"].to_numpy(bool)
            resultados = []
            for d in desempates:
                nota_t = np.full(len(todos), -np.inf)
                nota_t[na_lista] = nota
                des_t = np.full(len(todos), -np.inf)
                des_t[na_lista] = d
                prevista = escolhas_previstas(todos, nota_t, vagas, des_t)
                m = metricas(todos, prevista, np.full(len(todos), "não selecionado"))
                resultados.append((m["mae_escolha"], m["spearman_escolha"]))
            por_ano[ano] = np.mean(resultados, axis=0)
            # empatados que disputam vagas: nota repetida e no mínimo igual à da última vaga
            n_vagas = int(vagas["universitario"].sum())
            arred = np.round(nota, 6)
            corte = np.sort(arred)[::-1][min(n_vagas, len(arred)) - 1]
            empates = int((pd.Series(arred).duplicated(keep=False).to_numpy() & (arred >= corte)).sum())
            por_ano[ano] = (*por_ano[ano], empates)
        cv = np.mean([por_ano[a][:2] for a in config.ANOS_DRAFT], axis=0)
        teste = por_ano[config.ANOS_TESTE[0]]
        linhas.append({"criterio": nome, "mae_cv": cv[0], "spearman_cv": cv[1],
                       "mae_2026": teste[0], "spearman_2026": teste[1],
                       "prospectos_empatados_2026": teste[2]})
    return pd.DataFrame(linhas).set_index("criterio")


def comparar_listas(v):
    # Efeito do vazamento: mesmos modelos e protocolos com a lista nova e a antiga.
    modelos = {nome: MODELOS[nome] for nome in ("Mamdani (especialista)", "Regressão linear", "Random Forest")}
    linhas = []
    for lista, rotulo in (("inscritos", "inscritos (sem vazamento)"), ("antiga", "antiga (com vazamento)")):
        p, _, _ = carregar(lista)
        holdout, cv, _ = avaliar_modelos(p, v, modelos)
        for protocolo, tabela in (("teste 2026", holdout), ("validação cruzada", cv)):
            for modelo, m in tabela.iterrows():
                linhas.append({"lista": rotulo, "protocolo": protocolo, "modelo": modelo,
                               "prospectos": int(p["na_lista"].sum()), **m.to_dict()})
    return pd.DataFrame(linhas)


def executar(salvar=True):
    # Roda todas as avaliações.
    p, v, t = carregar()
    holdout, cv, cv_ano = avaliar_modelos(p, v)
    cv_desvio = desvio_validacao_cruzada(cv_ano)
    mae_por_ano = cv_ano.pivot(index="ano_teste", columns="modelo", values="mae_escolha")
    boot, boot_dif = bootstrap_teste(p, v)
    operadores = comparar_operadores(p, v)
    nba = avaliar_desempenho_nba(p)
    sim = avaliar_simulacao(p, v, t)
    sim_resumo = sim.drop(columns="ano").groupby("adequacao_ao_time").mean()
    sim_desvio = sim.drop(columns="ano").groupby("adequacao_ao_time").std()
    iso_holdout, iso_cv, iso_desvio = avaliar_variaveis_isoladas(p, v)
    desempates = comparar_desempates(p, v)
    listas = comparar_listas(v)
    treino = p[p["ano"].isin(config.ANOS_TREINO) & p["na_lista"]]
    fcm = SugenoFCM().fit(treino[ATRIBUTOS].values, treino["valor_real"].values)
    escolhidos = p["escolha_real"].notna()
    relatorio = {
        "holdout_2026": holdout.round(6).reset_index().to_dict(orient="records"),
        "validacao_cruzada_por_ano": cv.round(6).reset_index().to_dict(orient="records"),
        "validacao_cruzada_desvio": cv_desvio.round(6).reset_index().to_dict(orient="records"),
        "validacao_cruzada_cada_ano": cv_ano.round(6).to_dict(orient="records"),
        "bootstrap_2026": boot.round(6).reset_index().to_dict(orient="records"),
        "bootstrap_2026_diferencas": boot_dif.round(6).reset_index().to_dict(orient="records"),
        "operadores": operadores.round(6).to_dict(orient="records"),
        "desempenho_nba": nba.round(6).reset_index(names="modelo").to_dict(orient="records"),
        "simulacao": sim.round(6).to_dict(orient="records"),
        "simulacao_resumo": sim_resumo.round(6).reset_index().to_dict(orient="records"),
        "simulacao_desvio": sim_desvio.round(6).reset_index().to_dict(orient="records"),
        "variaveis_isoladas_2026": iso_holdout.round(6).reset_index().to_dict(orient="records"),
        "variaveis_isoladas_cv": iso_cv.round(6).reset_index().to_dict(orient="records"),
        "variaveis_isoladas_cv_desvio": iso_desvio.round(6).reset_index().to_dict(orient="records"),
        "desempates": desempates.round(6).reset_index().to_dict(orient="records"),
        "efeito_da_lista": listas.round(6).to_dict(orient="records"),
        "regras_takagi_sugeno": fcm.regras(ATRIBUTOS),
        "n_prospectos": int(p["na_lista"].sum()),
        "n_escolhidos_universitarios": int(escolhidos.sum()),
        "n_escolhidos_fora_da_lista": int((escolhidos & ~p["na_lista"]).sum()),
    }
    if salvar:
        # NaN não é JSON válido
        texto = json.dumps(relatorio, ensure_ascii=False, indent=2).replace("NaN", "null")
        (config.DIR_PROCESSADOS / "avaliacao.json").write_text(texto, encoding="utf-8")
    tabelas = {"holdout": holdout, "cv": cv, "cv_desvio": cv_desvio, "mae_por_ano": mae_por_ano,
               "bootstrap": boot, "bootstrap_diferencas": boot_dif, "operadores": operadores,
               "nba": nba, "simulacao": sim_resumo, "simulacao_desvio": sim_desvio,
               "variaveis_isoladas_2026": iso_holdout, "variaveis_isoladas_cv": iso_cv,
               "desempates": desempates, "listas": listas}
    return tabelas, relatorio
