"""Endpoints de solo lectura del dashboard: cuentas, últimas partidas, historial de modelos y encabezado."""

import pytest

from app.domain.models import DriftEvent
from app.pipeline.collectors.riot_collector import RiotCollector
from app.services.collection_service import CollectionService
from tests.fakes import PUUID, RIOT_KEY, NoWait

pytestmark = pytest.mark.integration

PLAYER = {"game": "LOL", "nickname": "Jugador#LAN1"}
RETRAIN = {"game": "LOL", "patch_version": "14.20"}


@pytest.fixture
def synced(client):
    pid = client.post("/api/v1/players", json=PLAYER).json()["player_id"]
    assert client.post(f"/api/v1/players/{pid}/sync").status_code == 200
    return pid


# --- GET /players ---------------------------------------------------------------------------------


def test_listar_cuentas_vinculadas(client):
    assert client.get("/api/v1/players?game=LOL").json() == []
    pid = client.post("/api/v1/players", json=PLAYER).json()["player_id"]
    listed = client.get("/api/v1/players?game=LOL").json()
    assert listed == [
        {
            "player_id": pid,
            "game": "LOL",
            "nickname": "Jugador#LAN1",
            "region": "americas",
            "matches": 0,
            "last_match_at": None,
        }
    ]
    client.post(f"/api/v1/players/{pid}/sync")
    after = client.get("/api/v1/players?game=LOL")
    assert after.json()[0]["matches"] == 100 and after.json()[0]["last_match_at"] is not None
    assert PUUID not in after.text  # el identificador interno de Riot no sale de la API
    assert client.get("/api/v1/players?game=CS2").json() == []
    assert client.get("/api/v1/players?game=XX").status_code == 422
    assert client.get("/api/v1/players").status_code == 422


# --- GET /players/{id}/matches ----------------------------------------------------------------------


def test_ultimas_partidas_del_jugador(client, synced):
    r = client.get(f"/api/v1/players/{synced}/matches?limit=5")
    assert r.status_code == 200
    matches = r.json()
    assert len(matches) == 5
    assert set(matches[0]) == {
        "played_at",
        "patch_version",
        "win",
        "kills",
        "deaths",
        "assists",
        "kda",
        "performance_score",
        "duration_sec",
    }
    dates = [m["played_at"] for m in matches]
    assert dates == sorted(dates, reverse=True)  # de la más reciente a la más antigua
    assert matches[0]["patch_version"] == "14.20"
    assert "otro-" not in r.text and PUUID not in r.text  # sin datos de otros participantes (RNF-07)
    assert len(client.get(f"/api/v1/players/{synced}/matches").json()) == 10  # límite por defecto


@pytest.mark.parametrize("limit", [0, 51, -1])
def test_ultimas_partidas_valida_el_limite(client, synced, limit):
    assert client.get(f"/api/v1/players/{synced}/matches?limit={limit}").status_code == 422


def test_ultimas_partidas_jugador_inexistente(client):
    assert client.get("/api/v1/players/999/matches").status_code == 404


# --- GET /meta ----------------------------------------------------------------------------------------


def test_meta_sin_datos_no_da_404(client):
    r = client.get("/api/v1/meta?game=LOL")
    assert r.status_code == 200
    assert r.json() == {
        "game": "LOL",
        "current_patch": None,
        "current_patch_matches": 0,
        "total_matches": 0,
        "active_model": None,
        "synthetic_data": False,
    }


def test_meta_avisa_si_hay_datos_sinteticos(client, repo, db):
    from app.domain.models import Player

    repo.add_player(Player(external_id="synthetic-1", game="LOL", nickname="DEMO-SINTETICO#0001", region="americas"))
    db.commit()
    assert client.get("/api/v1/meta?game=LOL").json()["synthetic_data"] is True


def test_meta_con_datos_y_modelo(client, synced, admin_headers):
    meta = client.get("/api/v1/meta?game=LOL").json()
    assert meta["current_patch"] == "14.20" and meta["current_patch_matches"] == 40
    assert meta["total_matches"] == 100 and meta["active_model"] is None
    trained = client.post("/api/v1/admin/retrain", json=RETRAIN, headers=admin_headers).json()
    active = client.get("/api/v1/meta?game=LOL").json()["active_model"]
    assert active["model_id"] == trained["model_id"] and active["version"] == 1
    assert active["algorithm"] == trained["algorithm"] and active["patch_version"] == "14.20"
    assert active["meets_quality_thresholds"] == trained["meets_quality_thresholds"]


# --- GET /models/history ------------------------------------------------------------------------------


def test_historial_sin_modelos(client):
    body = client.get("/api/v1/models/history?game=LOL").json()
    assert body["versions"] == [] and body["drift_events"] == []
    assert body["thresholds"] == {"accuracy": 0.75, "f1": 0.75, "auc_roc": 0.80, "min_recovery_ratio": 0.80}


def test_historial_de_versiones_y_eventos_de_drift(client, synced, admin_headers, db):
    first = client.post("/api/v1/admin/retrain", json=RETRAIN, headers=admin_headers).json()
    patch_id = next(p["patch_id"] for p in client.get("/api/v1/patches?game=LOL").json() if p["version_tag"] == "14.20")
    db.add(DriftEvent(patch_id=patch_id, model_id=first["model_id"], detector="ADWIN", accuracy_before=0.7))
    db.commit()

    pending = client.get("/api/v1/models/history?game=LOL").json()
    assert [e["status"] for e in pending["drift_events"]] == ["pendiente"]
    assert pending["drift_events"][0]["accuracy_after"] is None

    second = client.post("/api/v1/admin/retrain", json=RETRAIN, headers=admin_headers).json()
    history = client.get("/api/v1/models/history?game=LOL").json()
    assert [v["version"] for v in history["versions"]] == [1, 2]
    assert [v["is_active"] for v in history["versions"]] == [False, True]
    assert history["versions"][1]["model_id"] == second["model_id"]
    event = history["drift_events"][0]
    assert event["status"] == "reentrenado" and event["retrained_model_id"] == second["model_id"]
    assert event["detector"] == "ADWIN" and event["patch_version"] == "14.20"
    assert event["accuracy_before"] == 0.7 and event["accuracy_after"] == second["accuracy"]
    assert client.get("/api/v1/models/history?game=XX").status_code == 422


# --- Colector: filtro de cola y omisión de partidas ya guardadas --------------------------------------


def _collector(riot):
    return RiotCollector(RIOT_KEY, routing="americas", limiter=NoWait(), client=riot.client(), sleep=lambda s: None)


def test_lista_ids_filtra_por_cola(riot):
    c = _collector(riot)
    c.list_match_ids(PUUID, count=10, queue=420)
    c.list_match_ids(PUUID, count=10)
    assert riot.requests[0].url.params["queue"] == "420"
    assert "queue" not in riot.requests[1].url.params
    with pytest.raises(ValueError):
        c.list_match_ids(PUUID, queue=0)


def test_fetch_matches_omite_las_partidas_indicadas(riot):
    rows = _collector(riot).fetch_matches(PUUID, limit=10, skip=lambda mid: mid.endswith(("1", "3")))
    assert len(rows) == 8 and len(riot.requests) == 1 + 8  # no se pide el detalle de las omitidas


def test_sync_idempotente_no_vuelve_a_pedir_partidas(repo, riot):
    service = CollectionService(repo, _collector(riot))
    player, _ = service.link_account("LOL", "Jugador#LAN1")
    first = service.sync_player(player, limit=30, queue=420, skip_known=True)
    assert first.new_matches == 30
    before = len(riot.requests)
    second = service.sync_player(player, limit=30, queue=420, skip_known=True)
    assert second.fetched == 0 and second.new_matches == 0
    assert len(riot.requests) == before + 1  # solo la lista de ids


def test_recoleccion_admin_usa_clasificatorias_por_defecto(client, admin_headers, riot):
    pid = client.post("/api/v1/players", json=PLAYER).json()["player_id"]
    body = {"game": "LOL", "player_id": pid, "count": 5}
    assert client.post("/api/v1/admin/collect", json=body, headers=admin_headers).status_code == 200
    ids_calls = [r for r in riot.requests if r.url.path.endswith("/ids")]
    assert ids_calls[-1].url.params["queue"] == "420"
    r = client.post("/api/v1/admin/collect", json={**body, "queue": None}, headers=admin_headers)
    assert r.status_code == 200
    ids_calls = [r for r in riot.requests if r.url.path.endswith("/ids")]
    assert "queue" not in ids_calls[-1].url.params


def test_cuentas_de_sea_se_buscan_por_asia_y_las_partidas_por_sea(riot):
    c = RiotCollector(RIOT_KEY, routing="sea", limiter=NoWait(), client=riot.client(), sleep=lambda s: None)
    account = c.get_account_by_riot_id("Jugador", "LAN1")
    c.list_match_ids(account["puuid"], count=5)
    assert riot.requests[0].url.host == "asia.api.riotgames.com"  # Account-V1 no existe en «sea»
    assert riot.requests[1].url.host == "sea.api.riotgames.com"
