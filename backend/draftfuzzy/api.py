# API REST (FastAPI) consumida pelo frontend.

import json
import math
from functools import lru_cache

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import avaliacao, config, simulacao
from .base import GRUPOS
from .modelo import ModeloDraft

app = FastAPI(title="Draft NBA Fuzzy", version="0.1.0",
              description="Predição de desempenho no draft da NBA por lógica fuzzy (protótipo).")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _limpo(valor):
    # Converte tipos do NumPy/pandas e NaN em tipos aceitos pelo JSON.
    if isinstance(valor, dict):
        return {k: _limpo(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_limpo(v) for v in valor]
    if isinstance(valor, np.generic):
        valor = valor.item()
    if isinstance(valor, float) and math.isnan(valor):
        return None
    return valor


@lru_cache(maxsize=1)
def _estado():
    # Carrega a base, calcula as predições e calibra os limiares (uma única vez).
    todos, v, t = avaliacao.carregar()
    # Só os prospectos da lista recebem nota
    p = todos[todos["na_lista"]].copy()
    modelo = ModeloDraft()
    saidas = modelo.avaliar(p)
    for nome, valores in saidas.items():
        p[nome] = np.round(valores, 2)
    treino = p[p["ano"].isin(config.ANOS_TREINO)]
    limiares = avaliacao.calibrar_limiares(treino["desempenho"], treino["faixa_real"])
    p["faixa_prevista"] = avaliacao.faixa_por_limiar(p["desempenho"], limiares)
    p["escolha_prevista"] = np.nan
    for ano in config.ANOS_DRAFT:
        # Ordena pela nota; empates pela qualidade estatística
        mascara = (p["ano"] == ano).to_numpy()
        p.loc[mascara, "escolha_prevista"] = avaliacao.escolhas_previstas(
            p[mascara], saidas["desempenho"][mascara], v[v["ano"] == ano], desempate=saidas["qualidade"][mascara])
    return {"prospectos": p, "todos": todos, "vagas": v, "times": t, "modelo": modelo, "limiares": limiares}


def _ano_valido(ano):
    if ano not in config.ANOS_DRAFT:
        raise HTTPException(404, f"Ano {ano} fora da base ({config.ANOS_DRAFT}).")


CAMPOS_LISTA = ["pid", "jogador", "time", "conf", "grupo", "funcao", "classe", "idade",
                "ofensiva", "defensiva", "impacto", "qualidade", "valor", "desempenho",
                "faixa_prevista", "escolha_prevista", "escolha_real", "faixa_real",
                "time_draft", "vorp_temporada"]


@app.get("/api/saude")
def saude():
    return {"status": "ok"}


@app.get("/api/anos")
def anos():
    todos = _estado()["todos"]
    resposta = []
    for a in config.ANOS_DRAFT:
        do_ano = todos[todos["ano"] == a]
        escolhidos = do_ano["escolha_real"].notna()
        resposta.append({"ano": a, "prospectos": int(do_ano["na_lista"].sum()),
                         "escolhidos": int((escolhidos & do_ano["na_lista"]).sum()),
                         "escolhidos_fora_da_lista": do_ano.loc[escolhidos & ~do_ano["na_lista"], "jogador"].tolist(),
                         "teste": a in config.ANOS_TESTE})
    return resposta


@app.get("/api/prospectos")
def prospectos(ano: int):
    _ano_valido(ano)
    p = _estado()["prospectos"]
    df = p[p["ano"] == ano].sort_values("desempenho", ascending=False)
    return _limpo(df[CAMPOS_LISTA].to_dict(orient="records"))


@app.get("/api/prospectos/{ano}/{pid}")
def prospecto(ano: int, pid: int, time: str | None = None):
    _ano_valido(ano)
    estado = _estado()
    p = estado["prospectos"]
    linha = p[(p["ano"] == ano) & (p["pid"] == pid)]
    if linha.empty:
        raise HTTPException(404, "Prospecto não encontrado.")
    linha = linha.iloc[0]
    adequacao = 50.0
    if time:
        times = estado["times"]
        t = times[(times["ano"] == ano) & (times["time"] == time)]
        if t.empty:
            raise HTTPException(404, f"Time {time} não encontrado em {ano}.")
        adequacao = float(t.iloc[0][f"necessidade_{linha['grupo']}"])
    explicacao = estado["modelo"].explicar(linha["ofensiva"], linha["defensiva"], linha["impacto"],
                                           linha["idade"], adequacao)
    return _limpo({
        "prospecto": linha.to_dict(),
        "time": time,
        "adequacao": adequacao,
        "explicacao": explicacao,
    })


@app.get("/api/times")
def times(ano: int):
    _ano_valido(ano)
    t = _estado()["times"]
    return _limpo(t[t["ano"] == ano].to_dict(orient="records"))


class PedidoSimulacao(BaseModel):
    ano: int
    n: int = Field(500, ge=10, le=3000, description="Número de simulações")
    ruido: float = Field(8.0, ge=0, le=30, description="Desvio do ruído nas entradas (pontos de percentil)")
    usar_adequacao: bool = True
    semente: int = 0


@app.post("/api/simulacao")
def simular(pedido: PedidoSimulacao):
    _ano_valido(pedido.ano)
    estado = _estado()
    p, v, t = estado["prospectos"], estado["vagas"], estado["times"]
    df = p[p["ano"] == pedido.ano]
    contagens = simulacao.simular(df, v[v["ano"] == pedido.ano], t[t["ano"] == pedido.ano], estado["modelo"],
                                  n=pedido.n, ruido=pedido.ruido,
                                  usar_adequacao=pedido.usar_adequacao, semente=pedido.semente)
    res = simulacao.resumir(contagens)
    # `res` segue a ordem das linhas de `df`
    metricas = avaliacao.metricas_simulacao(estado["todos"][estado["todos"]["ano"] == pedido.ano], res)
    jogadores = []
    for i, (_, linha) in enumerate(df.iterrows()):
        jogadores.append({
            "pid": linha["pid"], "jogador": linha["jogador"], "time": linha["time"], "grupo": linha["grupo"],
            "desempenho": linha["desempenho"],
            "escolha_esperada": round(float(res["escolha_esperada"][i]), 2),
            "prob_selecionado": round(float(res["prob_selecionado"][i]), 4),
            "prob_faixa": {f: round(float(res["prob_faixa"][f][i]), 4) for f in config.FAIXAS},
            "faixa_modal": res["faixa_modal"][i],
            "distribuicao": (contagens[i, 1:] / pedido.n).round(4).tolist(),  # posições 1..61
            "escolha_real": linha["escolha_real"], "faixa_real": linha["faixa_real"],
        })
    jogadores.sort(key=lambda j: j["escolha_esperada"])
    return _limpo({"parametros": pedido.model_dump(), "metricas": metricas, "jogadores": jogadores})


@app.get("/api/modelo")
def modelo():
    estado = _estado()
    m = estado["modelo"]
    return _limpo({
        "variaveis": m.descrever_variaveis(),
        "regras": m.regras_texto(),
        "limiares_faixa": dict(zip(config.FAIXAS[:-1], np.round(estado["limiares"], 2).tolist())),
        "grupos": GRUPOS,
    })


@app.get("/api/avaliacao")
def relatorio_avaliacao():
    caminho = config.DIR_PROCESSADOS / "avaliacao.json"
    if not caminho.exists():
        raise HTTPException(404, "Avaliação ainda não executada (python -m draftfuzzy avaliar).")
    return _limpo(json.loads(caminho.read_text(encoding="utf-8")))
