# Configurações gerais do protótipo (anos, caminhos e fontes de dados).

from pathlib import Path

# Diretórios de dados
RAIZ = Path(__file__).resolve().parent.parent
DIR_DADOS = RAIZ / "data"
DIR_BRUTOS = DIR_DADOS / "raw"
DIR_PROCESSADOS = DIR_DADOS / "processed"

# Janela temporal: últimos 5 drafts
ANOS_DRAFT = [2022, 2023, 2024, 2025, 2026]

# Temporadas da NBA (a 2025-26 é 2026 no Basketball Reference)
TEMPORADAS_NBA = [2023, 2024, 2025, 2026]

# Drafts usados para calibração (treino) e para teste
ANOS_TREINO = [2022, 2023, 2024, 2025]
ANOS_TESTE = [2026]

# Fontes
URL_TORVIK = "https://barttorvik.com/getadvstats.php?year={ano}&csv=1"
URL_BBREF_DRAFT = "https://www.basketball-reference.com/draft/NBA_{ano}.html"
URL_BBREF_ADVANCED = "https://www.basketball-reference.com/leagues/NBA_{ano}_advanced.html"

# Comunicados oficiais da NBA com os inscritos e as desistências de cada ano
COMUNICADOS_NBA = {
    2022: {"inscritos": "https://www.nba.com/news/nba-announces-early-entry-candidates-for-nba-draft-2022",
           "desistencias": ["https://www.nba.com/news/112-early-entry-candidates-withdraw-from-nba-draft-2022",
                            "https://www.nba.com/news/24-early-entry-candidates-withdraw-from-nba-draft-2022"]},
    2023: {"inscritos": "https://www.nba.com/news/nba-draft-2023-early-entry-candidates",
           "desistencias": ["https://www.nba.com/news/108-early-entry-candidates-withdraw-from-nba-draft-2023",
                            "https://www.nba.com/news/44-early-entry-candidates-withdraw-from-nba-draft-2023"]},
    2024: {"inscritos": "https://www.nba.com/news/nba-draft-2024-early-entry-candidates",
           "desistencias": ["https://www.nba.com/news/93-candidates-withdraw-2024-nba-draft",
                            "https://www.nba.com/news/31-early-entry-candidates-withdraw-2024-nba-draft"]},
    2025: {"inscritos": "https://www.nba.com/news/2025-nba-draft-early-entry-candidates",
           "desistencias": ["https://www.nba.com/news/50-early-entry-candidates-withdraw-from-nba-draft-2025",
                            "https://www.nba.com/news/13-additional-early-entry-candidates-withdraw-2025-draft"]},
    2026: {"inscritos": "https://www.nba.com/news/2026-nba-draft-early-entry-candidates",
           "desistencias": ["https://www.nba.com/news/38-early-entry-candidates-withdraw-nba-draft-2026"]},
}
USER_AGENT = "draftfuzzy-tcc/0.1 (projeto academico, UTFPR Toledo)"

# A Sports Reference bloqueia quem passa de 20 requisições/minuto
INTERVALO_SPORTS_REFERENCE = 4.0  # segundos entre requisições
INTERVALO_NBA = 3.0

# Faixas de seleção (posição real no draft)
FAIXAS = ["loteria", "primeira rodada", "segunda rodada", "não selecionado"]


def faixa_da_escolha(escolha):
    # Converte o número da escolha (ou None) na faixa de seleção.
    if escolha is None or escolha != escolha:  # None ou NaN
        return "não selecionado"
    if escolha <= 14:
        return "loteria"
    if escolha <= 30:
        return "primeira rodada"
    return "segunda rodada"
