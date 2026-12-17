import numpy as np
import pytest
import skfuzzy as fuzz
from skfuzzy import control as ctrl

from draftfuzzy.fuzzy import Regra, SistemaMamdani, Termo, Variavel, gaussiana, trapezoidal, triangular


def test_triangular():
    x = np.array([0, 2.5, 5, 7.5, 10, 12])
    np.testing.assert_allclose(triangular(x, 0, 5, 10), [0, 0.5, 1, 0.5, 0, 0])


def test_trapezoidal_com_ombro():
    x = np.array([0, 10, 20, 25, 30, 40])
    np.testing.assert_allclose(trapezoidal(x, 0, 0, 20, 30), [1, 1, 1, 0.5, 0, 0])


def test_gaussiana_no_centro_vale_um():
    assert gaussiana(5.0, 5.0, 2.0) == pytest.approx(1.0)
    assert gaussiana(7.0, 5.0, 2.0) == pytest.approx(np.exp(-0.5))


def _variavel(nome):
    return Variavel(nome, 0, 10, [Termo("baixo", "trap", (0, 0, 0, 5)),
                                  Termo("medio", "tri", (0, 5, 10)),
                                  Termo("alto", "trap", (5, 10, 10, 10))])


def test_fuzzificacao_de_particao_uniforme_soma_um():
    graus = _variavel("x").fuzzificar(np.linspace(0, 10, 41))
    np.testing.assert_allclose(sum(graus.values()), 1.0)


def test_centroide_de_triangulo_simetrico_e_o_centro():
    s = SistemaMamdani("t", [_variavel("x")], _variavel("y"), [Regra([("x", "medio")], "medio")])
    assert s.inferir({"x": [5.0]})[0] == pytest.approx(5.0, abs=1e-6)


def test_sem_regra_ativada_devolve_ponto_medio():
    s = SistemaMamdani("t", [_variavel("x")], _variavel("y"), [Regra([("x", "alto")], "alto")])
    assert s.inferir({"x": [0.0]})[0] == pytest.approx(5.0)


def test_produto_e_soma_equivalem_a_media_ponderada_dos_centroides():
    # Com implicação por produto e agregação por soma, a saída é a média dos
    # centroides dos consequentes ponderada por ativação x área do termo.
    s = SistemaMamdani("t", [_variavel("x")], _variavel("y"),
                       [Regra([("x", "medio")], "medio"), Regra([("x", "alto")], "alto")],
                       resolucao=20001, conectivo_e="produto", implicacao="produto", agregacao="soma")
    graus = _variavel("x").fuzzificar(6.5)         # medio 0,7 e alto 0,3
    a_medio, a_alto = float(graus["medio"]), float(graus["alto"])
    area_medio, centro_medio = 5.0, 5.0            # triângulo (0, 5, 10)
    area_alto, centro_alto = 2.5, 10 - 5 / 3       # meio triângulo (5, 10)
    esperado = ((a_medio * area_medio * centro_medio + a_alto * area_alto * centro_alto)
                / (a_medio * area_medio + a_alto * area_alto))
    assert s.inferir({"x": [6.5]})[0] == pytest.approx(esperado, abs=1e-3)


def test_operador_invalido_e_rejeitado():
    with pytest.raises(ValueError):
        SistemaMamdani("t", [_variavel("x")], _variavel("y"), [Regra([("x", "alto")], "alto")], agregacao="media")


def test_regra_com_termo_inexistente_e_rejeitada():
    with pytest.raises(KeyError):
        SistemaMamdani("t", [_variavel("x")], _variavel("y"), [Regra([("x", "enorme")], "alto")])


def test_explicacao_lista_regras_ativadas():
    s = SistemaMamdani("t", [_variavel("x")], _variavel("y"),
                       [Regra([("x", "baixo")], "baixo"), Regra([("x", "alto")], "alto")])
    exp = s.explicar({"x": 2.0})
    assert [r["consequente"] for r in exp["regras_ativadas"]] == ["baixo"]
    assert exp["regras_ativadas"][0]["ativacao"] == pytest.approx(0.6)


def test_resultado_igual_ao_scikit_fuzzy():
    # Problema da gorjeta (exemplo clássico): mesmo SIF no nosso motor e no scikit-fuzzy.
    universo = np.linspace(0, 10, 1001)
    qualidade_sk = ctrl.Antecedent(universo, "qualidade")
    servico_sk = ctrl.Antecedent(universo, "servico")
    gorjeta_sk = ctrl.Consequent(np.linspace(0, 10, 1001), "gorjeta", defuzzify_method="centroid")
    for var in (qualidade_sk, servico_sk, gorjeta_sk):
        var["baixo"] = fuzz.trapmf(var.universe, [0, 0, 0, 5])
        var["medio"] = fuzz.trimf(var.universe, [0, 5, 10])
        var["alto"] = fuzz.trapmf(var.universe, [5, 10, 10, 10])
    regras_sk = [
        ctrl.Rule(qualidade_sk["baixo"] & servico_sk["baixo"], gorjeta_sk["baixo"]),
        ctrl.Rule(servico_sk["medio"], gorjeta_sk["medio"]),
        ctrl.Rule(qualidade_sk["alto"] & servico_sk["alto"], gorjeta_sk["alto"]),
        ctrl.Rule(qualidade_sk["medio"] & servico_sk["alto"], gorjeta_sk["alto"]),
    ]
    sim = ctrl.ControlSystemSimulation(ctrl.ControlSystem(regras_sk))

    nosso = SistemaMamdani(
        "gorjeta", [_variavel("qualidade"), _variavel("servico")], _variavel("gorjeta"),
        [Regra([("qualidade", "baixo"), ("servico", "baixo")], "baixo"),
         Regra([("servico", "medio")], "medio"),
         Regra([("qualidade", "alto"), ("servico", "alto")], "alto"),
         Regra([("qualidade", "medio"), ("servico", "alto")], "alto")],
        resolucao=1001)

    rng = np.random.default_rng(0)
    for q, s in rng.uniform(0.5, 9.5, size=(20, 2)):
        sim.input["qualidade"], sim.input["servico"] = q, s
        sim.compute()
        assert nosso.inferir({"qualidade": [q], "servico": [s]})[0] == pytest.approx(sim.output["gorjeta"], abs=1e-3)
