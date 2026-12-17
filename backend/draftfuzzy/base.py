# Montagem da base (prospectos, vagas e times) a partir dos arquivos brutos.

from difflib import SequenceMatcher

import numpy as np
import pandas as pd

from . import config, parsers
from .coleta import arquivos_inscritos

# Função em quadra (Barttorvik) -> grupo de posição
GRUPO_TORVIK = {
    "Pure PG": "armador", "Scoring PG": "armador", "Combo G": "armador",
    "Wing G": "ala", "Wing F": "ala",
    "Stretch 4": "pivô", "PF/C": "pivô", "C": "pivô",
}
# Posição na NBA -> grupo de posição (SG fica com os alas)
GRUPO_NBA = {"PG": "armador", "SG": "ala", "SF": "ala", "PF": "pivô", "C": "pivô"}
GRUPOS = ["armador", "ala", "pivô"]

# Idade aproximada por classe, quando falta a data de nascimento
IDADE_POR_CLASSE = {"Fr": 19.5, "So": 20.5, "Jr": 21.5, "Sr": 22.5}

# Estatísticas de cada variável de entrada (por_grupo: percentil dentro do grupo)
COMPONENTES = {
    "ofensiva": {"por_grupo": True, "estatisticas": ["ts", "usg", "pts", "ast_pct"]},
    "defensiva": {"por_grupo": True, "estatisticas": ["reb_pct", "stl_pct", "blk_pct"]},
    "impacto": {"por_grupo": False, "estatisticas": ["bpm", "porpag"]},
}

LISTAS = {"inscritos": "prospectos.csv", "antiga": "prospectos_lista_antiga.csv"}
N_VETERANOS = 100        # melhores veteranos por PORPAG e por BPM (união)
N_NAO_ESCOLHIDOS = 100   # lista antiga: melhores não escolhidos por PORPAG
MIN_PCT_MINIMO = 40.0    # % mínima de minutos do time
JOGOS_MINIMO = 20
SIMILARIDADE_MINIMA = 0.9  # nomes quase iguais na mesma universidade (erros de digitação)


def _percentil(serie):
    return serie.rank(pct=True, method="average") * 100.0


def _idade(linha, ano):
    data_draft = pd.Timestamp(year=ano, month=6, day=25)
    nascimento = pd.to_datetime(linha["nascimento"], errors="coerce")
    if pd.notna(nascimento):
        return round((data_draft - nascimento).days / 365.25, 2)
    return IDADE_POR_CLASSE.get(linha["classe"], 21.0)


def _com_nomes(torvik):
    nome_norm = torvik["jogador"].map(parsers.normalizar_nome)
    return torvik.assign(nome_norm=nome_norm, sobrenome=nome_norm.str.split().str[-1],
                         time_norm=torvik["time"].map(parsers.normalizar_time))


def _casar_escolhas(draft, torvik):
    # Escolha do draft -> linha do Barttorvik (por escolha e nome, escolha e sobrenome ou nome).
    torvik = _com_nomes(torvik)
    pids = []
    for _, escolha in draft.iterrows():
        nome = parsers.normalizar_nome(escolha["jogador"])
        mesma_escolha = torvik["escolha"] == escolha["escolha"]
        candidatos = torvik[mesma_escolha & (torvik["nome_norm"] == nome)]
        if candidatos.empty:
            candidatos = torvik[mesma_escolha & (torvik["sobrenome"] == (nome.split() or [""])[-1])]
        if candidatos.empty:
            candidatos = torvik[torvik["nome_norm"] == nome]
            if len(candidatos) > 1 and escolha["universidade"]:
                # homônimos: desempata pela universidade informada no Basketball Reference
                mesmo_time = candidatos[candidatos["time"].str.lower() == escolha["universidade"].lower()]
                candidatos = mesmo_time if not mesmo_time.empty else candidatos
        if candidatos.empty or (escolha["universidade"] is None and candidatos.iloc[0]["escolha"] != escolha["escolha"]):
            pids.append(None)
        else:
            pids.append(int(candidatos.sort_values("min_pct").iloc[-1]["pid"]))
    return draft.assign(pid=pids)


def _casar_inscritos(inscritos, torvik):
    # pid do Barttorvik de cada inscrito (None se não encontrado ou ambíguo).
    torvik = _com_nomes(torvik)
    pids = []
    for _, inscrito in inscritos.iterrows():
        nome = parsers.normalizar_nome(inscrito["jogador"])
        mesmo_nome = torvik["nome_norm"] == nome
        if inscrito["universidade"]:
            alvo = parsers.normalizar_time(inscrito["universidade"])
            mesmo_time = torvik["time_norm"].map(lambda t: parsers.mesma_universidade(t, alvo))
        else:
            mesmo_time = pd.Series(True, index=torvik.index)
        candidatos = torvik[mesmo_nome & mesmo_time]
        if candidatos.empty and mesmo_nome.sum() == 1:
            candidatos = torvik[mesmo_nome]
        if candidatos.empty and inscrito["universidade"]:
            candidatos = torvik[(torvik["sobrenome"] == (nome.split() or [""])[-1]) & mesmo_time]
        if candidatos.empty and inscrito["universidade"]:
            parecido = torvik.loc[mesmo_time, "nome_norm"].map(
                lambda n: SequenceMatcher(None, n, nome).ratio() >= SIMILARIDADE_MINIMA)
            candidatos = torvik.loc[mesmo_time][parecido]
        pids.append(int(candidatos["pid"].iloc[0]) if len(candidatos) == 1 else None)
    return pids


def _lista_de_prospectos(ano, torvik, pids_escolhidos, lista):
    # Conjunto de pids considerados pelo sistema no draft do ano.
    regulares = torvik[(torvik["min_pct"] >= MIN_PCT_MINIMO) & (torvik["jogos"] >= JOGOS_MINIMO)]
    if lista == "antiga":
        nao_escolhidos = regulares[~regulares["pid"].isin(pids_escolhidos)]
        return set(pids_escolhidos) | set(nao_escolhidos.nlargest(N_NAO_ESCOLHIDOS, "porpag")["pid"]), 0
    inscritos = parsers.ler_inscritos(*arquivos_inscritos(ano))
    pids_inscritos = _casar_inscritos(inscritos, torvik)
    veteranos = regulares[regulares["classe"] == "Sr"]
    pids_veteranos = (set(veteranos.nlargest(N_VETERANOS, "porpag")["pid"])
                      | set(veteranos.nlargest(N_VETERANOS, "bpm")["pid"]))
    sem_par = sum(p is None for p in pids_inscritos)
    return {p for p in pids_inscritos if p is not None} | pids_veteranos, sem_par


def _variaveis_de_entrada(df):
    # Percentis das estatísticas e das variáveis compostas, dentro do ano.
    for variavel, spec in COMPONENTES.items():
        colunas = []
        for est in spec["estatisticas"]:
            col = f"p_{est}"
            if spec["por_grupo"]:
                df[col] = df.groupby("grupo")[est].transform(_percentil)
            else:
                df[col] = _percentil(df[est])
            colunas.append(col)
        df[variavel] = _percentil(df[colunas].mean(axis=1)).round(2)
    return df


def _prospectos_do_ano(ano, lista):
    torvik = parsers.ler_torvik(config.DIR_BRUTOS / f"torvik_{ano}.csv")
    torvik = torvik.sort_values("min_pct").drop_duplicates("pid", keep="last")
    draft = _casar_escolhas(parsers.ler_draft(config.DIR_BRUTOS / f"bbref_draft_{ano}.html", ano), torvik)
    escolhas = (draft.dropna(subset=["pid"])[["pid", "escolha", "time", "bbref_id"]]
                .rename(columns={"escolha": "escolha_real", "time": "time_draft"}))

    pids_lista, sem_par = _lista_de_prospectos(ano, torvik, set(escolhas["pid"]), lista)
    df = torvik[torvik["pid"].isin(pids_lista | set(escolhas["pid"]))].merge(escolhas, on="pid", how="left")
    df["ano"] = ano
    df["na_lista"] = df["pid"].isin(pids_lista)
    df["grupo"] = df["funcao"].map(GRUPO_TORVIK).fillna("ala")
    df["idade"] = [_idade(linha, ano) for _, linha in df.iterrows()]
    df["reb_pct"] = df["orb_pct"] + df["drb_pct"]
    df["faixa_real"] = df["escolha_real"].map(config.faixa_da_escolha)

    # Percentis só entre os prospectos da lista; quem está fora não é avaliado
    na_lista = _variaveis_de_entrada(df[df["na_lista"]].copy())
    df = pd.concat([na_lista, df[~df["na_lista"]]], ignore_index=True)

    vagas = draft.assign(universitario=draft["pid"].notna())
    return df, vagas, sem_par


def _necessidades_times(ano):
    # Necessidade (0-100) de cada time por grupo, pelo VORP positivo do elenco.
    adv = parsers.ler_advanced(config.DIR_BRUTOS / f"bbref_advanced_{ano}.html", ano)
    adv = adv[adv["por_time"]].copy()
    adv["grupo"] = adv["pos"].map(GRUPO_NBA)
    forca = (adv.assign(vorp_pos=adv["vorp"].clip(lower=0))
                .pivot_table(index="time", columns="grupo", values="vorp_pos", aggfunc="sum")
                .reindex(columns=GRUPOS).fillna(0.0))
    necessidade = (100.0 - forca.rank(pct=True) * 100.0 + 100.0 / len(forca)).clip(0, 100)
    necessidade.columns = [f"necessidade_{g}" for g in necessidade.columns]
    return necessidade.round(2).reset_index().assign(ano=ano)


def _desempenho_nba(prospectos):
    # VORP e minutos médios por temporada completa disputada após o draft.
    temporadas = {t: parsers.ler_advanced(config.DIR_BRUTOS / f"bbref_advanced_{t}.html", t)
                  for t in config.TEMPORADAS_NBA}
    totais = pd.concat(temporadas.values())
    totais = totais[totais["total"]]
    vorp, mp = [], []
    for _, p in prospectos.iterrows():
        posteriores = [t for t in config.TEMPORADAS_NBA if t > p["ano"]]
        if pd.isna(p.get("bbref_id")) or not posteriores:
            vorp.append(np.nan)
            mp.append(np.nan)
            continue
        jog = totais[(totais["bbref_id"] == p["bbref_id"]) & totais["temporada"].isin(posteriores)]
        vorp.append(jog["vorp"].sum() / len(posteriores))
        mp.append(jog["mp"].sum() / len(posteriores))
    return prospectos.assign(vorp_temporada=np.round(vorp, 3), mp_temporada=np.round(mp, 1))


COLUNAS_SAIDA = [
    "ano", "pid", "jogador", "time", "conf", "funcao", "grupo", "classe", "idade",
    "altura", "jogos", "min_pct", "pts", "reb", "ast", "ts", "usg", "ast_pct",
    "reb_pct", "stl_pct", "blk_pct", "bpm", "porpag",
    "p_ts", "p_usg", "p_pts", "p_ast_pct", "p_reb_pct", "p_stl_pct", "p_blk_pct", "p_bpm", "p_porpag",
    "ofensiva", "defensiva", "impacto", "na_lista",
    "escolha_real", "time_draft", "faixa_real", "bbref_id", "vorp_temporada", "mp_temporada",
]


def construir():
    # Gera data/processed/*.csv e devolve um resumo por ano.
    vagas, times, resumo = None, [], {}
    for lista, arquivo in LISTAS.items():
        prospectos, vagas_lista, sem_par = [], [], {}
        for ano in config.ANOS_DRAFT:
            df, v, sem_par[ano] = _prospectos_do_ano(ano, lista)
            prospectos.append(df)
            vagas_lista.append(v)
        prospectos = _desempenho_nba(pd.concat(prospectos, ignore_index=True))[COLUNAS_SAIDA]
        config.DIR_PROCESSADOS.mkdir(parents=True, exist_ok=True)
        prospectos.to_csv(config.DIR_PROCESSADOS / arquivo, index=False)
        vagas = pd.concat(vagas_lista, ignore_index=True)
        por_ano = prospectos.groupby("ano")
        resumo[f"{lista}: prospectos"] = por_ano["na_lista"].sum()
        resumo[f"{lista}: escolhidos fora"] = por_ano.apply(
            lambda g: int((g["escolha_real"].notna() & ~g["na_lista"]).sum()), include_groups=False)
        if lista == "inscritos":
            resumo["inscritos sem par"] = pd.Series(sem_par)

    times = pd.concat([_necessidades_times(ano) for ano in config.ANOS_DRAFT], ignore_index=True)
    times_sem_dados = (set(zip(vagas["ano"], vagas["time"]))
                       - set(zip(times["ano"], times["time"])))
    if times_sem_dados:
        raise ValueError(f"Times do draft sem dados de elenco: {sorted(times_sem_dados)}")
    vagas.to_csv(config.DIR_PROCESSADOS / "vagas.csv", index=False)
    times.to_csv(config.DIR_PROCESSADOS / "times.csv", index=False)

    universitarios = vagas.groupby("ano")["universitario"].agg(escolhas="size", universitarios="sum")
    return universitarios.join(pd.DataFrame(resumo))
