"""Flujo completo de la API con Riot simulado: CU-01 → CU-06 → CU-02/03/04/05 → CU-10/12 (RF-01 a RF-14)."""

import statistics

import pytest
from pydantic import SecretStr

from tests.fakes import RIOT_KEY

pytestmark = pytest.mark.integration

PLAYER = {"game": "LOL", "nickname": "Jugador#LAN1"}


@pytest.fixture
def linked(client):
    r = client.post("/api/v1/players", json=PLAYER)
    assert r.status_code == 201
    return r.json()


@pytest.fixture
def synced(client, linked):
    r = client.post(f"/api/v1/players/{linked['player_id']}/sync")
    assert r.status_code == 200, r.text
    return linked


def test_vincular_cuenta(client, riot):
    r = client.post("/api/v1/players", json=PLAYER)
    assert r.status_code == 201
    body = r.json()
    assert body == {"player_id": 1, "game": "LOL", "nickname": "Jugador#LAN1", "region": "americas"}
    assert "puuid" not in r.text  # el identificador interno de Riot no sale de la API
    again = client.post("/api/v1/players", json=PLAYER)
    assert again.status_code == 200 and again.json()["player_id"] == 1  # idempotente


def test_cuenta_inexistente_en_riot(client):
    r = client.post("/api/v1/players", json={"game": "LOL", "nickname": "NoExiste#ZZZ"})
    assert r.status_code == 404 and "Riot ID" in r.json()["detail"]


def test_cs2_aun_no_esta_disponible(client):
    r = client.post("/api/v1/players", json={"game": "CS2", "nickname": "jugador_cs2"})
    assert r.status_code == 501 and "FACEIT" in r.json()["detail"]


def test_analisis_sin_partidas(client, linked):
    r = client.get(f"/api/v1/players/{linked['player_id']}/analysis?game=LOL")
    assert r.status_code == 404 and "Sincroniza" in r.json()["detail"]


def test_sincronizar_guarda_partidas_y_tiene_enfriamiento(client, linked, riot):
    pid = linked["player_id"]
    r = client.post(f"/api/v1/players/{pid}/sync")
    assert r.status_code == 200
    assert r.json() == {"fetched": 100, "discarded": 0, "new_matches": 100, "drift_detected": []}
    assert len(riot.requests) == 1 + 1 + 100  # cuenta + ids + detalle de cada partida
    second = client.post(f"/api/v1/players/{pid}/sync")
    assert second.status_code == 429 and int(second.headers["retry-after"]) > 0
    assert len(riot.requests) == 102  # el enfriamiento evita nuevas llamadas a Riot


def test_sincronizar_jugador_inexistente(client):
    assert client.post("/api/v1/players/999/sync").status_code == 404


def test_analisis_evolucion_y_parches(client, synced):
    pid = synced["player_id"]
    patches = client.get("/api/v1/patches?game=LOL").json()
    assert [p["version_tag"] for p in patches] == ["14.19", "14.20"]

    analysis = client.get(f"/api/v1/players/{pid}/analysis?game=LOL").json()
    assert analysis["patch_version"] == "14.20" and analysis["matches_analyzed"] == 40
    assert 0 <= analysis["winrate"] <= 1 and 0 <= analysis["performance_score"] <= 1
    assert analysis["win_probability"] is None  # todavía no hay modelo entrenado

    ids = [p["patch_id"] for p in patches]
    evolution = client.get(f"/api/v1/players/{pid}/evolution?from_patch={ids[0]}&to_patch={ids[1]}").json()
    assert [e["patch_version"] for e in evolution] == ["14.19", "14.20"]
    assert [e["matches"] for e in evolution] == [60, 40]
    reverse = client.get(f"/api/v1/players/{pid}/evolution?from_patch={ids[1]}&to_patch={ids[0]}").json()
    assert reverse == evolution  # el orden de los parámetros no importa
    only_last = client.get(f"/api/v1/players/{pid}/evolution?from_patch={ids[1]}&to_patch={ids[1]}").json()
    assert [e["patch_version"] for e in only_last] == ["14.20"]
    assert client.get(f"/api/v1/players/{pid}/evolution?from_patch=1&to_patch=999").status_code == 404


def test_analisis_exige_el_juego_correcto(client, synced):
    assert client.get(f"/api/v1/players/{synced['player_id']}/analysis?game=CS2").status_code == 404


def test_recomendaciones(client, synced):
    r = client.get(f"/api/v1/players/{synced['player_id']}/recommendations")
    assert r.status_code == 200 and r.json()
    assert {"rec_type", "description", "patch_version"} == set(r.json()[0])
    assert all(x["patch_version"] == "14.20" for x in r.json())


def test_estado_del_modelo_sin_entrenar(client):
    r = client.get("/api/v1/models/status?game=LOL")
    assert r.status_code == 404 and "modelo" in r.json()["detail"]


def test_ciclo_completo_de_entrenamiento(client, synced, admin_headers):
    pid = synced["player_id"]
    body = {"game": "LOL", "patch_version": "14.20"}
    assert client.post("/api/v1/admin/retrain", json=body).status_code == 401
    r = client.post("/api/v1/admin/retrain", json=body, headers=admin_headers)
    assert r.status_code == 200, r.text
    trained = r.json()
    assert trained["patch_version"] == "14.20" and trained["train_rows"] + trained["test_rows"] == 95
    assert isinstance(trained["meets_quality_thresholds"], bool)

    status = client.get("/api/v1/models/status?game=LOL").json()
    assert status["model_id"] == trained["model_id"] and status["drift_status"] == "monitoring"
    assert status["accuracy"] == trained["accuracy"] and status["patch_version"] == "14.20"

    analysis = client.get(f"/api/v1/players/{pid}/analysis?game=LOL").json()
    assert 0 <= analysis["win_probability"] <= 1  # ahora sí hay predicción (RF-11)
    # Las consultas GET no escriben predicciones; solo lo hace la sincronización.
    recs = client.get(f"/api/v1/players/{pid}/recommendations")
    assert recs.status_code == 200


def test_recolectar_como_administrador(client, synced, admin_headers):
    body = {"game": "LOL", "player_id": synced["player_id"], "count": 30}
    assert client.post("/api/v1/admin/collect", json=body).status_code == 401
    r = client.post("/api/v1/admin/collect", json=body, headers=admin_headers)
    assert r.status_code == 200 and r.json()["fetched"] == 30 and r.json()["new_matches"] == 0  # ya estaban
    missing = client.post("/api/v1/admin/collect", json={**body, "player_id": 77}, headers=admin_headers)
    assert missing.status_code == 404


def test_reentrenar_sin_datos_suficientes(client, linked, admin_headers):
    r = client.post("/api/v1/admin/retrain", json={"game": "LOL", "patch_version": "14.20"}, headers=admin_headers)
    assert r.status_code == 404  # aún no hay parche registrado


def test_tiempos_de_respuesta_cumplen_rq06(client, synced, admin_headers):
    """RQ-06: consultas de análisis en ≤ 2 s (con datos de una cuenta y modelo activo)."""
    pid = synced["player_id"]
    client.post("/api/v1/admin/retrain", json={"game": "LOL", "patch_version": "14.20"}, headers=admin_headers)
    urls = [
        f"/api/v1/players/{pid}/analysis?game=LOL",
        f"/api/v1/players/{pid}/evolution?from_patch=1&to_patch=2",
        f"/api/v1/players/{pid}/recommendations",
        "/api/v1/models/status?game=LOL",
        "/api/v1/patches?game=LOL",
    ]
    times = []
    for _ in range(5):
        for url in urls:
            r = client.get(url)
            assert r.status_code == 200
            times.append(float(r.headers["x-process-time-ms"]))
    assert max(times) < 2000, f"máximo {max(times):.0f} ms"
    assert statistics.median(times) < 500


# --- Fallos de Riot: mensajes seguros y códigos adecuados --------------------------------------


def test_clave_de_riot_vencida_no_se_filtra(settings, session_factory, riot):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.pipeline.collectors.provider import RiotCollectorProvider

    bad = settings.model_copy(update={"riot_api_key": SecretStr("RGAPI-vencida-secreta")})
    app = create_app(bad, session_factory=session_factory, collectors=RiotCollectorProvider(bad, client=riot.client()))
    r = TestClient(app).post("/api/v1/players", json=PLAYER)
    assert r.status_code == 502
    assert "RGAPI" not in r.text and RIOT_KEY not in r.text


def test_sin_clave_de_riot_configurada(settings, session_factory, riot):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.pipeline.collectors.provider import RiotCollectorProvider

    s = settings.model_copy(update={"riot_api_key": None})
    app = create_app(s, session_factory=session_factory, collectors=RiotCollectorProvider(s, client=riot.client()))
    r = TestClient(app).post("/api/v1/players", json=PLAYER)
    assert r.status_code == 503 and "no está configurada" in r.json()["detail"]
    assert riot.requests == []


def test_riot_limita_las_peticiones(client, riot):
    riot.fail_with = [429] * 20
    r = client.post("/api/v1/players", json=PLAYER)
    assert r.status_code == 503 and r.headers["retry-after"] == "60"


def test_riot_caido(client, riot):
    riot.fail_with = [503] * 20
    assert client.post("/api/v1/players", json=PLAYER).status_code == 502


def test_sin_base_de_datos_configurada(settings, riot):
    from fastapi.testclient import TestClient

    from app.main import create_app

    assert TestClient(create_app(settings)).get("/api/v1/patches?game=LOL").status_code == 503


def test_actualizaciones_simultaneas_devuelven_409(client, linked, monkeypatch):
    from sqlalchemy.exc import IntegrityError

    from app.services.collection_service import CollectionService

    def boom(self, player, limit=20):
        raise IntegrityError("INSERT", {}, Exception("duplicado"))

    monkeypatch.setattr(CollectionService, "sync_player", boom)
    r = client.post(f"/api/v1/players/{linked['player_id']}/sync")
    assert r.status_code == 409 and "otra actualización" in r.json()["detail"]
    assert client.get("/api/v1/patches?game=LOL").status_code == 200  # la sesión sigue sana
