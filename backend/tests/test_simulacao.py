import numpy as np
import pandas as pd

from draftfuzzy import simulacao
from draftfuzzy.modelo import ModeloDraft


def _cenario():
    prospectos = pd.DataFrame({
        "grupo": ["armador", "ala", "pivô", "ala", "armador"],
        "ofensiva": [99.0, 60.0, 55.0, 30.0, 10.0],
        "defensiva": [99.0, 60.0, 55.0, 30.0, 10.0],
        "impacto": [99.0, 60.0, 55.0, 30.0, 10.0],
        "idade": [19.0, 20.0, 20.5, 22.0, 23.0],
        "min_pct": [80.0, 70.0, 60.0, 50.0, 40.0],
    })
    vagas = pd.DataFrame({"escolha": [1, 2, 3], "time": ["AAA", "BBB", "AAA"], "universitario": [True, True, True]})
    times = pd.DataFrame({"time": ["AAA", "BBB"], "necessidade_armador": [50.0, 50.0],
                          "necessidade_ala": [50.0, 50.0], "necessidade_pivô": [50.0, 50.0]})
    return prospectos, vagas, times


def test_cada_simulacao_preenche_todas_as_vagas():
    p, v, t = _cenario()
    cont = simulacao.simular(p, v, t, ModeloDraft(), n=50)
    assert cont.sum() == 50 * len(p)
    assert cont[:, 1:4].sum() == 50 * 3                        # 3 escolhas por simulação
    assert cont[:, simulacao.NAO_SELECIONADO].sum() == 50 * 2  # 2 sobram


def test_prospecto_dominante_e_a_primeira_escolha():
    p, v, t = _cenario()
    res = simulacao.resumir(simulacao.simular(p, v, t, ModeloDraft(), n=100))
    assert res["escolha_esperada"][0] == 1.0
    assert res["faixa_modal"][0] == "loteria"
    assert res["prob_selecionado"][-1] < 0.05


def test_mesma_semente_mesmo_resultado():
    p, v, t = _cenario()
    a = simulacao.simular(p, v, t, ModeloDraft(), n=30, semente=7)
    b = simulacao.simular(p, v, t, ModeloDraft(), n=30, semente=7)
    np.testing.assert_array_equal(a, b)


def test_necessidade_do_time_favorece_a_posicao_carente():
    p, v, t = _cenario()
    p.loc[1, ["ofensiva", "defensiva", "impacto"]] = 58.0   # ala e pivô quase empatados
    t["necessidade_pivô"] = [100.0, 100.0]
    t["necessidade_ala"] = [0.0, 0.0]
    res = simulacao.resumir(simulacao.simular(p, v, t, ModeloDraft(), n=200, ruido=0.0))
    assert res["escolha_esperada"][2] < res["escolha_esperada"][1]


def _empatados(percentis):
    # Prospectos jovens que saturam na nota máxima (qualidade diferente se os percentis diferirem).
    p = pd.DataFrame({"grupo": ["ala"] * len(percentis), "ofensiva": percentis, "defensiva": percentis,
                      "impacto": percentis, "idade": [19.0] * len(percentis), "min_pct": [70.0] * len(percentis)})
    v = pd.DataFrame({"escolha": [1], "time": ["AAA"], "universitario": [True]})
    t = pd.DataFrame({"time": ["AAA"], "necessidade_armador": [50.0], "necessidade_ala": [50.0],
                      "necessidade_pivô": [50.0]})
    return p, v, t


def test_empate_na_nota_vai_para_a_maior_qualidade():
    # Sem ruído, os dois saturam em 83,3; a vaga vai sempre para o de maior qualidade.
    for percentis in ([90.0, 99.0], [99.0, 90.0]):        # a ordem das linhas não importa
        p, v, t = _empatados(percentis)
        cont = simulacao.simular(p, v, t, ModeloDraft(), n=50, ruido=0.0)
        melhor = percentis.index(99.0)
        assert cont[melhor, 1] == 50


def test_empate_exato_e_sorteado():
    # Prospectos idênticos dividem a vaga por sorteio, sem favorecer a primeira linha.
    p, v, t = _empatados([95.0, 95.0])
    cont = simulacao.simular(p, v, t, ModeloDraft(), n=400, ruido=0.0)
    assert 0.35 < cont[0, 1] / 400 < 0.65
