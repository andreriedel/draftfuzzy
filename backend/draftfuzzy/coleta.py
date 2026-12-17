# Download das fontes, com cache em data/raw/ (curl_cffi por causa do Cloudflare).

import time

from curl_cffi import requests

from . import config

_ultima_requisicao_sr = 0.0


def _baixar(url, destino, respeitar_limite):
    global _ultima_requisicao_sr
    if destino.exists() and destino.stat().st_size > 0:
        return destino
    if respeitar_limite:
        espera = config.INTERVALO_SPORTS_REFERENCE - (time.time() - _ultima_requisicao_sr)
        if espera > 0:
            time.sleep(espera)
    resposta = requests.get(url, impersonate="chrome", timeout=60)
    if respeitar_limite:
        _ultima_requisicao_sr = time.time()
    resposta.raise_for_status()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resposta.content)
    print(f"  baixado: {destino.name} ({len(resposta.content) / 1024:.0f} KB)")
    return destino


def baixar_torvik(ano):
    # Estatísticas de todos os jogadores da Divisão I da NCAA na temporada.
    return _baixar(config.URL_TORVIK.format(ano=ano),
                   config.DIR_BRUTOS / f"torvik_{ano}.csv", respeitar_limite=False)


def baixar_draft(ano):
    # Página do draft no Basketball Reference (escolhas, times e carreira na NBA).
    return _baixar(config.URL_BBREF_DRAFT.format(ano=ano),
                   config.DIR_BRUTOS / f"bbref_draft_{ano}.html", respeitar_limite=True)


def baixar_advanced(ano):
    # Estatísticas avançadas de todos os jogadores da NBA na temporada.
    return _baixar(config.URL_BBREF_ADVANCED.format(ano=ano),
                   config.DIR_BRUTOS / f"bbref_advanced_{ano}.html", respeitar_limite=True)


def _baixar_nba(url, destino):
    # Comunicado do nba.com (acesso comum, sem imitar navegador).
    if destino.exists() and destino.stat().st_size > 0:
        return destino
    for tentativa in range(3):
        time.sleep(config.INTERVALO_NBA * (tentativa + 1))
        try:
            resposta = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=60)
            break
        except requests.exceptions.Timeout:
            if tentativa == 2:
                raise
    resposta.raise_for_status()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resposta.content)
    print(f"  baixado: {destino.name} ({len(resposta.content) / 1024:.0f} KB)")
    return destino


def arquivos_inscritos(ano):
    # Caminhos locais dos comunicados da NBA de um ano: (inscritos, [desistências]).
    inscritos = config.DIR_BRUTOS / f"nba_inscritos_{ano}.html"
    desistencias = [config.DIR_BRUTOS / f"nba_desistencias_{ano}_{k}.html"
                    for k in range(1, len(config.COMUNICADOS_NBA[ano]["desistencias"]) + 1)]
    return inscritos, desistencias


def baixar_inscritos(ano):
    # Comunicados oficiais da NBA com os inscritos e as desistências do draft.
    urls = config.COMUNICADOS_NBA[ano]
    inscritos, desistencias = arquivos_inscritos(ano)
    _baixar_nba(urls["inscritos"], inscritos)
    for url, destino in zip(urls["desistencias"], desistencias):
        _baixar_nba(url, destino)
    return inscritos, desistencias


def baixar_tudo():
    print("NCAA (Barttorvik):")
    for ano in config.ANOS_DRAFT:
        baixar_torvik(ano)
    print("Inscritos no draft (comunicados da NBA):")
    for ano in config.ANOS_DRAFT:
        baixar_inscritos(ano)
    print("Drafts (Basketball Reference):")
    for ano in config.ANOS_DRAFT:
        baixar_draft(ano)
    print("Temporadas da NBA (Basketball Reference):")
    # A temporada do próprio ano do draft mede a força dos elencos (adequação ao time)
    for ano in sorted(set(config.TEMPORADAS_NBA) | {config.ANOS_DRAFT[0]}):
        baixar_advanced(ano)
