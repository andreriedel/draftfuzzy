import numpy as np
import pandas as pd
import pytest

from draftfuzzy import avaliacao, config


def test_faixa_da_escolha():
    assert [config.faixa_da_escolha(e) for e in (1, 14, 15, 30, 31, 60, None, np.nan)] == [
        "loteria", "loteria", "primeira rodada", "primeira rodada",
        "segunda rodada", "segunda rodada", "não selecionado", "não selecionado"]


def test_limiares_reproduzem_proporcoes_do_treino():
    nota = np.arange(100.0)
    faixa = (["não selecionado"] * 60 + ["segunda rodada"] * 20 + ["primeira rodada"] * 10 + ["loteria"] * 10)
    limiares = avaliacao.calibrar_limiares(nota, faixa)
    prevista = avaliacao.faixa_por_limiar(nota, limiares)
    assert pd.Series(prevista).value_counts().to_dict() == pd.Series(faixa).value_counts().to_dict()
    assert list(prevista[:3]) == ["não selecionado"] * 3 and prevista[-1] == "loteria"


def test_escolhas_previstas_seguem_as_vagas_universitarias():
    df = pd.DataFrame({"x": range(4)})
    vagas = pd.DataFrame({"escolha": [1, 2, 3], "universitario": [True, False, True]})
    prevista = avaliacao.escolhas_previstas(df, np.array([10.0, 40.0, 30.0, 20.0]), vagas)
    np.testing.assert_array_equal(prevista, [np.nan, 1.0, 3.0, np.nan])


def test_empate_na_nota_e_resolvido_pela_qualidade():
    # No topo saturado, a ordem entre notas iguais vem do desempate, não da ordem das linhas.
    df = pd.DataFrame({"x": range(3)})
    vagas = pd.DataFrame({"escolha": [1, 2], "universitario": [True, True]})
    nota = np.array([83.34, 83.34, 50.0])
    qualidade = np.array([75.3, 91.7, 99.0])
    np.testing.assert_array_equal(avaliacao.escolhas_previstas(df, nota, vagas, qualidade), [2.0, 1.0, np.nan])
    # Mesmo resultado com as linhas invertidas
    np.testing.assert_array_equal(
        avaliacao.escolhas_previstas(df, nota[::-1], vagas, qualidade[::-1]), [np.nan, 1.0, 2.0])


def test_mamdani_devolve_a_qualidade_como_desempate():
    df = pd.DataFrame({"na_lista": [True, True], "ofensiva": [99.0, 90.0], "defensiva": [99.0, 90.0],
                       "impacto": [99.0, 90.0], "idade": [19.0, 19.0]})
    nota, desempate = avaliacao.nota_com_lista(avaliacao.MODELOS["Mamdani (especialista)"](None), df)
    assert nota[0] == pytest.approx(nota[1])          # os dois saturam na nota máxima
    assert desempate[0] > desempate[1]                 # mas o primeiro tem mais qualidade


def test_comparar_desempates_premia_o_criterio_certo():
    # Dois prospectos saturados por ano; o de maior qualidade foi o 1º escolhido.
    linhas, vagas = [], []
    for ano in config.ANOS_DRAFT:
        linhas += [
            {"ano": ano, "na_lista": True, "ofensiva": 90.0, "defensiva": 90.0, "impacto": 90.0, "idade": 19.0, "escolha_real": 2.0},
            {"ano": ano, "na_lista": True, "ofensiva": 99.0, "defensiva": 99.0, "impacto": 99.0, "idade": 19.0, "escolha_real": 1.0},
            {"ano": ano, "na_lista": True, "ofensiva": 10.0, "defensiva": 10.0, "impacto": 10.0, "idade": 23.0, "escolha_real": np.nan},
        ]
        vagas += [{"ano": ano, "escolha": 1, "universitario": True}, {"ano": ano, "escolha": 2, "universitario": True}]
    p = pd.DataFrame(linhas)
    p["faixa_real"] = p["escolha_real"].map(config.faixa_da_escolha)
    tabela = avaliacao.comparar_desempates(p, pd.DataFrame(vagas), sorteios=400)
    assert tabela.loc["Qualidade estatística (adotado)", "mae_cv"] == 0.0
    assert tabela.loc["Sorteio", "mae_cv"] == pytest.approx(0.5, abs=0.1)   # acerta metade das vezes
    assert tabela.loc["Qualidade estatística (adotado)", "prospectos_empatados_2026"] == 2


def test_metricas_de_predicao_perfeita():
    df = pd.DataFrame({"escolha_real": [1.0, 20.0, 40.0, np.nan]})
    df["faixa_real"] = df["escolha_real"].map(config.faixa_da_escolha)
    m = avaliacao.metricas(df, df["escolha_real"].values, df["faixa_real"].values)
    assert m["acuracia_faixa"] == 1.0 and m["acuracia_balanceada"] == 1.0
    assert m["mae_escolha"] == 0.0 and m["spearman_escolha"] == pytest.approx(1.0)


def test_fora_da_lista_conta_como_nao_selecionado():
    df = pd.DataFrame({"na_lista": [True, True, False], "x": [5.0, 9.0, 100.0],
                       "escolha_real": [2.0, 1.0, 3.0]})
    df["faixa_real"] = df["escolha_real"].map(config.faixa_da_escolha)
    nota, desempate = avaliacao.nota_com_lista(lambda d: d["x"].values, df)
    assert nota[2] == -np.inf and desempate is None
    vagas = pd.DataFrame({"escolha": [1, 2, 3], "universitario": [True, True, True]})
    prevista = avaliacao.escolhas_previstas(df, nota, vagas)
    np.testing.assert_array_equal(prevista, [2.0, 1.0, np.nan])  # a vaga que sobra não vai para ele
    assert avaliacao.faixa_por_limiar(nota, np.array([50.0, 20.0, 10.0]))[2] == "não selecionado"


def test_metricas_da_simulacao_contam_quem_ficou_fora():
    df = pd.DataFrame({"na_lista": [True, False], "escolha_real": [1.0, 5.0]})
    df["faixa_real"] = df["escolha_real"].map(config.faixa_da_escolha)
    res = {"faixa_modal": np.array(["loteria"]), "escolha_esperada": np.array([1.0])}
    m = avaliacao.metricas_simulacao(df, res)
    assert m["acuracia_faixa_modal"] == 0.5
    assert m["mae_escolha_esperada"] == pytest.approx((0 + 56) / 2)


def test_acuracia_balanceada_nao_premia_a_classe_majoritaria():
    real = ["não selecionado"] * 9 + ["loteria"]
    assert avaliacao.acuracia_balanceada(["não selecionado"] * 10, real) == pytest.approx(0.5)


def test_sugeno_fcm_aprende_relacao_linear():
    rng = np.random.default_rng(0)
    X = rng.uniform(0, 1, (300, 2))
    y = 3 * X[:, 0] - 2 * X[:, 1] + 1
    modelo = avaliacao.SugenoFCM(n_regras=3).fit(X, y)
    np.testing.assert_allclose(modelo.predict(X), y, atol=1e-3)
    assert len(modelo.regras(["a", "b"])) == 3


def test_maior_queda_distingue_operadores():
    # Operadores: os clássicos caem 4,67 pontos; os adotados, zero.
    from draftfuzzy.modelo import ModeloDraft
    classico = ModeloDraft(operadores={"conectivo_e": "min", "implicacao": "min", "agregacao": "max"})
    assert avaliacao.maior_queda(ModeloDraft()) == pytest.approx(0.0, abs=1e-6)
    assert avaliacao.maior_queda(classico) == pytest.approx(4.67, abs=0.01)


def test_spearman_constante_e_nan():
    assert np.isnan(avaliacao._spearman([61, 61, 61], [1, 2, 3]))
    assert avaliacao._spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)


def test_desvio_validacao_cruzada():
    cv_ano = pd.DataFrame({"modelo": ["A", "A", "B", "B"], "ano_teste": [1, 2, 1, 2],
                           "mae_escolha": [10.0, 14.0, 5.0, 5.0]})
    desvio = avaliacao.desvio_validacao_cruzada(cv_ano)
    assert desvio.loc["A", "mae_escolha"] == pytest.approx(np.std([10, 14], ddof=1))
    assert desvio.loc["B", "mae_escolha"] == 0.0
