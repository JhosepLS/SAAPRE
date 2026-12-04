"""RF-01: cliente de Riot (Account-V1 y Match-V5), normalización, reintentos y manejo de errores."""

import logging
from datetime import datetime

import httpx
import pytest

from app.pipeline.collectors.base import (
    ExternalAPIError,
    InvalidCredentialsError,
    MissingCredentialsError,
    PlayerNotFoundError,
    RateLimitedError,
)
from app.pipeline.collectors.riot_collector import RiotCollector, normalize_match, patch_from_game_version
from tests.fakes import PUUID, RIOT_KEY, FakeRiot, NoWait, make_match_json

pytestmark = pytest.mark.unit


def collector(riot: FakeRiot, key=RIOT_KEY, **kwargs) -> RiotCollector:
    return RiotCollector(key, limiter=NoWait(), client=riot.client(), sleep=lambda s: None, **kwargs)


def test_parche_desde_game_version():
    assert patch_from_game_version("14.19.612.3721") == "14.19"
    assert patch_from_game_version("15.1.1") == "15.1"
    assert patch_from_game_version("") is None
    assert patch_from_game_version("abc") is None


def test_normaliza_una_partida():
    stats = {"kills": 9, "deaths": 3, "assists": 11, "damage": 25000.0, "win": True}
    from tests.fakes import START

    row = normalize_match(make_match_json("LA1_1", PUUID, stats, START), PUUID)
    assert row["external_match_id"] == "LA1_1" and row["patch"] == "14.19"
    assert (row["kills"], row["deaths"], row["assists"]) == (9, 3, 11)
    assert row["duration_sec"] == 1800 and row["win"] is True
    assert row["team_kills"] == 9 + 4 * 3  # el jugador más 4 compañeros con 3 muertes
    assert isinstance(row["played_at"], datetime) and row["played_at"].tzinfo is None


def test_duracion_en_milisegundos_en_partidas_antiguas():
    from tests.fakes import START

    stats = {"kills": 1, "deaths": 1, "assists": 1, "damage": 100.0, "win": False}
    old = make_match_json("LA1_2", PUUID, stats, START)
    del old["info"]["gameEndTimestamp"]
    old["info"]["gameDuration"] = 1_800_000
    assert normalize_match(old, PUUID)["duration_sec"] == 1800


def test_partida_sin_el_jugador_se_descarta():
    from tests.fakes import START

    stats = {"kills": 1, "deaths": 1, "assists": 1, "damage": 100.0, "win": False}
    assert normalize_match(make_match_json("LA1_3", PUUID, stats, START), "otro-puuid-" + "z" * 30) is None


def test_no_se_guardan_datos_de_otros_jugadores():
    from tests.fakes import START

    stats = {"kills": 1, "deaths": 1, "assists": 1, "damage": 100.0, "win": False}
    row = normalize_match(make_match_json("LA1_4", PUUID, stats, START), PUUID)
    assert "otro" not in str(row)  # RNF-07: solo cifras del jugador consultado


def test_cuenta_por_riot_id_envia_la_clave_en_cabecera(riot):
    account = collector(riot).get_account_by_riot_id("Jugador", "LAN1")
    assert account == {"puuid": PUUID, "game_name": "Jugador", "tag_line": "LAN1"}
    request = riot.requests[0]
    assert request.headers["X-Riot-Token"] == RIOT_KEY
    assert request.url.host == "americas.api.riotgames.com"
    assert RIOT_KEY not in str(request.url)  # la clave va en cabecera, nunca en la URL


def test_riot_id_con_espacios_y_simbolos_se_codifica(riot):
    riot.account["gameName"] = "Mi Nombre/ñ"
    assert collector(riot).get_account_by_riot_id("Mi Nombre/ñ", "LAN1")["puuid"] == PUUID
    assert "/Mi%20Nombre%2F" in str(riot.requests[0].url)


def test_cuenta_inexistente(riot):
    with pytest.raises(PlayerNotFoundError):
        collector(riot).get_account_by_riot_id("NoExiste", "ZZZ")


def test_clave_invalida_o_vencida(riot):
    with pytest.raises(InvalidCredentialsError):
        collector(riot, key="RGAPI-clave-vencida").get_account_by_riot_id("Jugador", "LAN1")


def test_sin_clave_configurada(riot):
    with pytest.raises(MissingCredentialsError):
        collector(riot, key=None).get_account_by_riot_id("Jugador", "LAN1")
    assert riot.requests == []


def test_lista_ids_y_limita_el_conteo(riot):
    ids = collector(riot).list_match_ids(PUUID, count=500)
    assert len(ids) == 100 and ids[0].startswith("LA1_")
    assert riot.requests[0].url.params["count"] == "100"  # tope de Match-V5


def test_valida_identificadores_antes_de_pedir(riot):
    c = collector(riot)
    with pytest.raises(ValueError):
        c.list_match_ids("../../etc/passwd")
    with pytest.raises(ValueError):
        c.get_match("LA1_1/../../x")
    assert riot.requests == []  # entradas manipuladas no llegan a la red


def test_fetch_matches_devuelve_partidas_normalizadas(riot):
    rows = collector(riot).fetch_matches(PUUID, limit=10)
    assert len(rows) == 10
    assert len(riot.requests) == 11  # 1 de ids + 10 de detalle
    assert all(r["patch"] in ("14.19", "14.20") for r in rows)


def test_partida_ausente_se_omite_pero_el_resto_continua(riot):
    riot.order.insert(1, "LA1_999999")  # id que Riot ya no conserva (404)
    rows = collector(riot).fetch_matches(PUUID, limit=5)
    assert len(rows) == 4  # se pidieron 5 ids, 1 da 404


def test_reintenta_ante_429_y_500(riot):
    riot.fail_with = [429, 500]
    assert collector(riot).get_account_by_riot_id("Jugador", "LAN1")["puuid"] == PUUID
    assert len(riot.requests) == 3


def test_respeta_retry_after(riot):
    waits = []
    riot.fail_with = [429]
    c = RiotCollector(RIOT_KEY, limiter=NoWait(), client=riot.client(), sleep=waits.append)
    c.get_account_by_riot_id("Jugador", "LAN1")
    assert waits == [0.0]  # el servidor falso responde Retry-After: 0


def test_agota_reintentos_por_limite_de_tasa(riot):
    riot.fail_with = [429] * 10
    with pytest.raises(RateLimitedError):
        collector(riot, max_retries=2).get_account_by_riot_id("Jugador", "LAN1")
    assert len(riot.requests) == 3  # 1 intento + 2 reintentos


def test_error_5xx_persistente(riot):
    riot.fail_with = [503] * 10
    with pytest.raises(ExternalAPIError):
        collector(riot, max_retries=1).get_account_by_riot_id("Jugador", "LAN1")


def test_error_de_red_se_reintenta():
    calls = {"n": 0}

    def flaky(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("sin red", request=request)
        return httpx.Response(200, json={"puuid": PUUID, "gameName": "J", "tagLine": "T"})

    c = RiotCollector(
        RIOT_KEY, limiter=NoWait(), client=httpx.Client(transport=httpx.MockTransport(flaky)), sleep=lambda s: None
    )
    assert c.get_account_by_riot_id("Jugador", "LAN1")["puuid"] == PUUID
    assert calls["n"] == 2


def test_cada_peticion_pasa_por_el_limitador(riot):
    limiter = NoWait()
    c = RiotCollector(RIOT_KEY, limiter=limiter, client=riot.client(), sleep=lambda s: None)
    c.fetch_matches(PUUID, limit=4)
    assert limiter.calls == len(riot.requests) == 5


def test_la_clave_no_aparece_en_los_logs(riot, caplog):
    caplog.set_level(logging.DEBUG)
    riot.fail_with = [429]
    collector(riot).get_account_by_riot_id("Jugador", "LAN1")
    with pytest.raises(InvalidCredentialsError):
        collector(riot, key="RGAPI-secreta-que-no-debe-salir").get_account_by_riot_id("Jugador", "LAN1")
    assert RIOT_KEY not in caplog.text and "RGAPI-secreta" not in caplog.text


def test_enrutamiento_invalido():
    with pytest.raises(ValueError):
        RiotCollector(RIOT_KEY, routing="la1", limiter=NoWait())
    assert RiotCollector(RIOT_KEY, routing="europe", limiter=NoWait()).base_url == "https://europe.api.riotgames.com"
