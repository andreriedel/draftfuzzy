import pytest
from fastapi.testclient import TestClient

from draftfuzzy import config
from draftfuzzy.api import app

pytestmark = pytest.mark.skipif(not (config.DIR_PROCESSADOS / "prospectos.csv").exists(),
                                reason="base não montada (python -m draftfuzzy tudo)")

cliente = TestClient(app)


def test_anos():
    r = cliente.get("/api/anos")
    assert r.status_code == 200
    assert [a["ano"] for a in r.json()] == config.ANOS_DRAFT
    assert all(isinstance(a["escolhidos_fora_da_lista"], list) for a in r.json())


def test_prospectos_ordenados_por_desempenho():
    r = cliente.get("/api/prospectos", params={"ano": 2026})
    assert r.status_code == 200
    notas = [p["desempenho"] for p in r.json()]
    assert notas == sorted(notas, reverse=True)


def test_ano_inexistente():
    assert cliente.get("/api/prospectos", params={"ano": 1990}).status_code == 404


def test_detalhe_com_time():
    pid = cliente.get("/api/prospectos", params={"ano": 2026}).json()[0]["pid"]
    r = cliente.get(f"/api/prospectos/2026/{pid}", params={"time": "WAS"})
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["explicacao"]["etapas"]) == 3
    assert 0 <= corpo["adequacao"] <= 100


def test_simulacao():
    r = cliente.post("/api/simulacao", json={"ano": 2025, "n": 20})
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["jogadores"][0]["distribuicao"]) == 61
    assert 0 <= corpo["metricas"]["acuracia_faixa_modal"] <= 1


def test_simulacao_valida_parametros():
    assert cliente.post("/api/simulacao", json={"ano": 2025, "n": 999999}).status_code == 422


def test_avaliacao_e_json_valido():
    r = cliente.get("/api/avaliacao")
    if r.status_code == 404:
        pytest.skip("avaliação ainda não executada")
    assert r.status_code == 200
    modelos = [l["modelo"] for l in r.json()["holdout_2026"]]
    assert "Mamdani (especialista)" in modelos and "Classe majoritária" in modelos


def test_modelo():
    corpo = cliente.get("/api/modelo").json()
    assert {"qualidade", "valor", "desempenho"} == set(corpo["regras"])
    assert len(corpo["limiares_faixa"]) == 3
