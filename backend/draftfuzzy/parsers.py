# Leitura dos arquivos brutos (Barttorvik, Basketball Reference e nba.com).

import json
import re
import unicodedata

import pandas as pd
from bs4 import BeautifulSoup

# O CSV do Barttorvik não tem cabeçalho
COLUNAS_TORVIK = [
    "jogador", "time", "conf", "jogos", "min_pct", "ortg", "usg", "efg", "ts",
    "orb_pct", "drb_pct", "ast_pct", "tov_pct", "ftm", "fta", "ft_pct",
    "fg2m", "fg2a", "fg2_pct", "fg3m", "fg3a", "fg3_pct", "blk_pct", "stl_pct",
    "ftr", "classe", "altura", "numero", "porpag", "adjoe", "pfr", "ano", "pid",
    "cidade", "rec_rank", "ast_tov", "rim_m", "rim_a", "mid_m", "mid_a",
    "rim_pct", "mid_pct", "dunk_m", "dunk_a", "dunk_pct", "escolha", "drtg",
    "adrtg", "dporpag", "stops", "bpm", "obpm", "dbpm", "gbpm", "min_por_jogo",
    "ogbpm", "dgbpm", "oreb", "dreb", "reb", "ast", "stl", "blk", "pts",
    "funcao", "fg3a_100", "nascimento",
]


# Siglas de times que variam entre páginas do Basketball Reference
ALIAS_TIMES = {"CHA": "CHO"}


# Letras que a decomposição Unicode não converte em ASCII
_LETRAS_ESPECIAIS = str.maketrans({"Đ": "D", "đ": "d", "Ø": "O", "ø": "o", "Ł": "L", "ł": "l", "ß": "ss"})


def normalizar_nome(nome):
    # Nome em minúsculas, sem acentos, pontuação e sufixos (Jr., III...).
    nome = unicodedata.normalize("NFKD", str(nome).translate(_LETRAS_ESPECIAIS))
    nome = nome.encode("ascii", "ignore").decode()
    nome = re.sub(r"[^a-z ]", "", nome.lower().replace("-", " "))
    partes = [p for p in nome.split() if p not in {"jr", "sr", "ii", "iii", "iv"}]
    return " ".join(partes)


# Universidades com nomes diferentes entre a NBA e o Barttorvik (já normalizados)
ALIAS_UNIVERSIDADES = {"uconn": "connecticut"}


def normalizar_time(nome):
    # Nome de universidade comparável entre fontes ("Ohio State" ~ "Ohio St.").
    nome = re.sub(r"\bstate\b", "st", normalizar_nome(nome))
    return ALIAS_UNIVERSIDADES.get(nome, nome)


def mesma_universidade(a, b):
    # Iguais ou uma é prefixo da outra ("Miami" ~ "Miami FL"), exceto "Kansas" x "Kansas St."
    a, b = normalizar_time(a), normalizar_time(b)
    if a == b:
        return True
    curto, longo = sorted((a, b), key=len)
    if not longo.startswith(curto + " "):
        return False
    resto = longo[len(curto) + 1:]
    return resto.split()[0] != "st"


# Classes universitárias nos comunicados (os demais são internacionais ou da G League)
CLASSES_NBA = {"freshman", "sophomore", "junior", "senior", "graduate"}


def _artigo_nba(caminho):
    # Texto e HTML do artigo de um comunicado do nba.com (JSON embutido na página).
    html = caminho.read_text(encoding="utf-8")
    dados = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    artigo = json.loads(dados.group(1))["props"]["pageProps"]["article"]
    return artigo["contentText"], artigo.get("contentFiltered", "")


def _secao(texto, atual):
    # Seção indicada por um parágrafo: tabela de desistências ou de quem permaneceu.
    baixo = texto.lower()
    if "following" in baixo or "below" in baixo:
        if "remain early entry" in baixo:
            return "permanece"
        if "withdrawn" in baixo:
            return "desiste"
    return atual


def ler_comunicado_nba(caminho, secao_inicial):
    # Jogadores de um comunicado: (jogador, universidade, classe, secao).
    texto, html = _artigo_nba(caminho)
    registros, secao = [], secao_inicial
    for el in BeautifulSoup(html, "lxml").find_all(["p", "h2", "h3", "table"]):
        if el.name == "table":
            for tr in el.find_all("tr"):
                cel = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
                if len(cel) >= 2 and cel[0] and cel[0].lower() != "player":
                    registros.append((cel[0], cel[1], cel[3] if len(cel) > 3 else "", secao))
            continue
        linha = el.get_text(" ", strip=True)
        secao = _secao(linha, secao)
        if "|" in linha and not linha.lower().startswith("player"):
            jogador, escola = [x.strip() for x in linha.split("|", 1)]
            registros.append((jogador, escola, "", secao))
    secao = secao_inicial
    for linha in texto.replace("\r", "").split("\n"):
        secao = _secao(linha, secao)
        campos = [c.strip() for c in re.split(r"\xa0{2,}", linha) if c.strip()]
        if len(campos) >= 4 and re.fullmatch(r"\d-\d{1,2}", campos[2]):
            registros.append((campos[0], campos[1], campos[3], secao))
    df = pd.DataFrame(registros, columns=["jogador", "universidade", "classe", "secao"])
    return df.drop_duplicates(["jogador", "secao"])


def ler_inscritos(caminho_inscritos, caminhos_desistencias):
    # Universitários que mantiveram a inscrição no draft.
    iniciais = ler_comunicado_nba(caminho_inscritos, "inscrito")
    iniciais = iniciais[(iniciais["secao"] == "inscrito")
                        & iniciais["classe"].str.lower().isin(CLASSES_NBA)]
    nomes_iniciais = set(iniciais["jogador"].map(normalizar_nome))
    posteriores = pd.concat([ler_comunicado_nba(c, "desiste") for c in caminhos_desistencias])
    permanecem = posteriores[posteriores["secao"] == "permanece"]
    if len(permanecem):
        final = permanecem[permanecem["classe"].str.lower().isin(CLASSES_NBA)
                           | permanecem["jogador"].map(normalizar_nome).isin(nomes_iniciais)]
    else:
        desistentes = set(posteriores.loc[posteriores["secao"] == "desiste", "jogador"].map(normalizar_nome))
        final = iniciais[~iniciais["jogador"].map(normalizar_nome).isin(desistentes)]
    return final[["jogador", "universidade"]].drop_duplicates("jogador").reset_index(drop=True)


def ler_torvik(caminho):
    df = pd.read_csv(caminho, header=None)
    if df.shape[1] != len(COLUNAS_TORVIK):
        raise ValueError(f"{caminho.name}: esperadas {len(COLUNAS_TORVIK)} colunas, "
                         f"encontradas {df.shape[1]}")
    df.columns = COLUNAS_TORVIK
    return df


def _numero(texto):
    try:
        return float(texto)
    except (TypeError, ValueError):
        return None


def _linhas_tabela(caminho, id_tabela):
    sopa = BeautifulSoup(caminho.read_text(encoding="utf-8"), "lxml")
    tabela = sopa.find("table", id=id_tabela)
    for linha in tabela.find("tbody").find_all("tr"):
        if "thead" in (linha.get("class") or []):
            continue
        celulas = {c.get("data-stat"): c for c in linha.find_all(["th", "td"])}
        yield celulas


def _id_jogador(celula):
    # Extrai o identificador do Basketball Reference (ex.: 'millebr02').
    if celula is None:
        return None
    if celula.get("data-append-csv"):
        return celula["data-append-csv"]
    link = celula.find("a")
    if link and "/players/" in link.get("href", ""):
        return link["href"].rsplit("/", 1)[-1].replace(".html", "")
    return None


def ler_draft(caminho, ano):
    # Escolhas do draft: número, time, jogador, universidade e carreira na NBA.
    registros = []
    for c in _linhas_tabela(caminho, "stats"):
        escolha = _numero(c.get("pick_overall") and c["pick_overall"].get_text(strip=True))
        if escolha is None:
            continue  # linhas de cabeçalho repetido ou de escolha perdida
        registros.append({
            "ano": ano,
            "escolha": int(escolha),
            "time": ALIAS_TIMES.get(c["team_id"].get_text(strip=True), c["team_id"].get_text(strip=True)),
            "jogador": c["player"].get_text(strip=True),
            "bbref_id": _id_jogador(c["player"]),
            "universidade": c["college_name"].get_text(strip=True) or None,
        })
    return pd.DataFrame(registros)


def ler_advanced(caminho, temporada):
    # Estatísticas avançadas da NBA; `total` marca a linha da temporada inteira.
    registros = []
    for c in _linhas_tabela(caminho, "advanced"):
        bbref_id = _id_jogador(c.get("name_display"))
        if bbref_id is None:
            continue  # linha da média da liga
        time = c["team_name_abbr"].get_text(strip=True)
        time = ALIAS_TIMES.get(time, time)
        registros.append({
            "temporada": temporada,
            "bbref_id": bbref_id,
            "jogador": c["name_display"].get_text(strip=True),
            "time": time,
            "pos": c["pos"].get_text(strip=True),
            "mp": _numero(c["mp"].get_text(strip=True)) or 0.0,
            "bpm": _numero(c["bpm"].get_text(strip=True)),
            "vorp": _numero(c["vorp"].get_text(strip=True)) or 0.0,
            "ws": _numero(c["ws"].get_text(strip=True)) or 0.0,
        })
    df = pd.DataFrame(registros)
    multi = df["time"].str.fullmatch(r"\d+TM")
    jogadores_multi = set(df.loc[multi, "bbref_id"])
    df["total"] = multi | ~df["bbref_id"].isin(jogadores_multi)
    df["por_time"] = ~multi
    return df
