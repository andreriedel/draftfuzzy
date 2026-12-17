# Testes sobre os dados reais (ignorados se a base ainda não foi montada).

import pandas as pd
import pytest

from draftfuzzy import config, parsers

pytestmark = pytest.mark.skipif(not (config.DIR_PROCESSADOS / "prospectos.csv").exists(),
                                reason="base não montada (python -m draftfuzzy tudo)")

# Os arquivos baixados (data/raw) não vão para o repositório
precisa_brutos = pytest.mark.skipif(not (config.DIR_BRUTOS / "bbref_draft_2023.html").exists(),
                                    reason="arquivos brutos ausentes (python -m draftfuzzy coletar)")


def test_normalizar_nome():
    assert parsers.normalizar_nome("GG Jackson II") == "gg jackson"
    assert parsers.normalizar_nome("Nikola Đurišić") == "nikola durisic"
    assert parsers.normalizar_nome("Kel'el Ware") == "kelel ware"


@precisa_brutos
def test_draft_2023_lido_corretamente():
    d = parsers.ler_draft(config.DIR_BRUTOS / "bbref_draft_2023.html", 2023)
    segunda = d[d["escolha"] == 2].iloc[0]
    assert (segunda["jogador"], segunda["universidade"], segunda["bbref_id"]) == ("Brandon Miller", "Alabama", "millebr02")
    assert d["escolha"].is_unique


@precisa_brutos
def test_advanced_marca_uma_linha_total_por_jogador():
    adv = parsers.ler_advanced(config.DIR_BRUTOS / "bbref_advanced_2025.html", 2025)
    assert adv[adv["total"]]["bbref_id"].is_unique
    assert not adv.loc[adv["time"].str.fullmatch(r"\d+TM"), "por_time"].any()


@pytest.fixture(scope="module")
def base():
    return (pd.read_csv(config.DIR_PROCESSADOS / "prospectos.csv"),
            pd.read_csv(config.DIR_PROCESSADOS / "vagas.csv"),
            pd.read_csv(config.DIR_PROCESSADOS / "times.csv"))


@precisa_brutos
@pytest.mark.parametrize("ano, esperado", [(2022, 135), (2023, 84), (2026, 26)])
def test_lista_oficial_de_inscritos_bate_com_a_contagem_da_nba(ano, esperado):
    # 2022 e 2023: os comunicados informam 135 e 84 universitários que permaneceram;
    # 2026: 60 universitários inscritos menos 34 que desistiram.
    from draftfuzzy.coleta import arquivos_inscritos
    insc = parsers.ler_inscritos(*arquivos_inscritos(ano))
    assert len(insc) == esperado
    assert insc["jogador"].is_unique


@precisa_brutos
def test_lista_oficial_inclui_quem_ficou_e_exclui_quem_desistiu():
    from draftfuzzy.coleta import arquivos_inscritos
    nomes_2022 = set(parsers.ler_inscritos(*arquivos_inscritos(2022))["jogador"])
    assert "Paolo Banchero" in nomes_2022          # permaneceu (1ª escolha de 2022)
    assert "Max Abmas" not in nomes_2022           # desistiu (voltou para Oral Roberts)


def test_universidades_equivalentes():
    assert parsers.mesma_universidade("UConn", "Connecticut")
    assert parsers.mesma_universidade("Ohio State", "Ohio St.")
    assert parsers.mesma_universidade("Miami", "Miami FL")
    assert not parsers.mesma_universidade("Kansas", "Kansas St.")


def test_todos_os_universitarios_escolhidos_estao_na_base(base):
    # Escolhidos ficam na base mesmo fora da lista (contam como erro na avaliação).
    p, v, _ = base
    escolhidos = p[p["escolha_real"].notna()].groupby("ano").size()
    vagas_univ = v[v["universitario"]].groupby("ano").size()
    pd.testing.assert_series_equal(escolhidos, vagas_univ, check_names=False)


def test_lista_sem_vazamento_cobre_quase_todos_os_escolhidos(base):
    p, _, _ = base
    escolhidos = p[p["escolha_real"].notna()]
    assert escolhidos["na_lista"].mean() >= 0.95


def test_lista_antiga_inclui_todos_os_escolhidos():
    antiga = pd.read_csv(config.DIR_PROCESSADOS / "prospectos_lista_antiga.csv")
    assert antiga.loc[antiga["escolha_real"].notna(), "na_lista"].all()


def test_prospectos_unicos_e_percentis_validos(base):
    p, _, _ = base
    assert not p.duplicated(["ano", "pid"]).any()
    lista = p[p["na_lista"]]
    for col in ["ofensiva", "defensiva", "impacto"]:
        assert lista[col].between(0, 100).all()
        assert p.loc[~p["na_lista"], col].isna().all()   # quem está fora não é avaliado
    assert p["idade"].between(17, 30).all()


def test_times_completos(base):
    _, _, t = base
    assert (t.groupby("ano").size() == 30).all()
    assert t.filter(like="necessidade_").stack().between(0, 100).all()
