import itertools

import numpy as np
import pytest

from draftfuzzy import modelo
from draftfuzzy.modelo import ModeloDraft


@pytest.fixture(scope="module")
def m():
    return ModeloDraft()


def test_bases_de_regras_completas_e_sem_repeticao(m):
    esperado = {"qualidade": 27, "valor": 15, "desempenho": 15}
    for sif in m.sistemas:
        combinacoes = [tuple(t for _, t in r.antecedentes) for r in sif.regras]
        assert len(combinacoes) == esperado[sif.nome] == len(set(combinacoes))
        termos = [[t.nome for t in v.termos] for v in sif.entradas]
        assert set(combinacoes) == set(itertools.product(*termos))


def test_particoes_somam_um():
    for nome, v in modelo.variaveis().items():
        x = np.linspace(v.minimo, v.maximo, 101)
        np.testing.assert_allclose(sum(v.fuzzificar(x).values()), 1.0, err_msg=nome)


@pytest.mark.parametrize("base", [20.0, 60.0, 90.0])
@pytest.mark.parametrize("variavel", ["ofensiva", "defensiva", "impacto"])
def test_estatisticas_melhores_nao_pioram_o_desempenho(m, variavel, base):
    # Base de regras monótona + operadores produto/soma => saída monótona.
    x = np.linspace(0, 100, 101)
    entradas = {"ofensiva": np.full(101, base), "defensiva": np.full(101, base), "impacto": np.full(101, base),
                "idade": np.full(101, 20.5), variavel: x}
    _, valor = m.valor_draft(entradas["ofensiva"], entradas["defensiva"], entradas["impacto"], entradas["idade"])
    saida = m.desempenho(valor, 50.0)
    assert np.all(np.diff(saida) >= -1e-9)
    assert saida[-1] > saida[0]


def test_operadores_classicos_nao_sao_monotonos():
    # Registro do motivo da escolha dos operadores (ver modelo.OPERADORES).
    classico = ModeloDraft(operadores={"conectivo_e": "min", "implicacao": "min", "agregacao": "max"})
    x = np.linspace(0, 100, 101)
    _, valor = classico.valor_draft(x, np.full(101, 20.0), np.full(101, 20.0), np.full(101, 20.5))
    saida = classico.desempenho(valor, 50.0)
    assert np.max(np.maximum.accumulate(saida) - saida) > 1.0


def test_mais_jovem_nunca_piora_o_desempenho(m):
    idades = np.linspace(18, 26, 41)
    _, valor = m.valor_draft(np.full(41, 70.0), np.full(41, 70.0), np.full(41, 70.0), idades)
    assert np.all(np.diff(valor) <= 1e-9)


def test_maior_necessidade_do_time_nunca_piora_o_desempenho(m):
    adequacao = np.linspace(0, 100, 51)
    assert np.all(np.diff(m.desempenho(np.full(51, 60.0), adequacao)) >= -1e-9)


def test_sem_idade_ignora_a_idade():
    m = ModeloDraft(usar_idade=False)
    _, v1 = m.valor_draft(70.0, 70.0, 70.0, 19.0)
    _, v2 = m.valor_draft(70.0, 70.0, 70.0, 24.0)
    assert v1[0] == pytest.approx(v2[0])


def test_superficie_aproxima_a_inferencia_exata(m):
    rng = np.random.default_rng(1)
    valor, adequacao = rng.uniform(0, 100, 200), rng.uniform(0, 100, 200)
    np.testing.assert_allclose(m.desempenho_rapido(valor, adequacao), m.desempenho(valor, adequacao), atol=0.5)


def test_explicacao(m):
    exp = m.explicar(90, 60, 95, 19.5, adequacao=80)
    assert [e["sistema"] for e in exp["etapas"]] == ["qualidade", "valor", "desempenho"]
    assert set(exp["influencias"]) == {"ofensiva", "defensiva", "impacto", "idade", "adequacao"}
    assert exp["influencias"]["impacto"] > 0 and exp["influencias"]["idade"] > 0
    assert exp["desempenho"] == pytest.approx(exp["etapas"][2]["saida"]["valor"])
