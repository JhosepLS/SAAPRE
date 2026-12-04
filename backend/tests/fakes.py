"""Utilidades de prueba: servidor falso de Riot y generador de partidas sintéticas.

Las pruebas NUNCA llaman a la API real de Riot: usan `httpx.MockTransport`, por lo que son
rápidas, deterministas y no consumen el límite de la clave de desarrollo.
"""

import json
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import httpx
import numpy as np

from app.pipeline.preprocessing.preprocessor import performance_score

RIOT_KEY = "RGAPI-00000000-0000-0000-0000-000000000000"  # clave ficticia solo para pruebas
PUUID = "puuid-" + "a" * 40
START = datetime(2026, 9, 1, 12, 0, tzinfo=UTC)


class NoWait:
    """Limitador que no espera: las pruebas no deben dormir."""

    def __init__(self):
        self.calls = 0

    def acquire(self):
        self.calls += 1


def synth_stats(rng: np.random.Generator, n: int, flip: bool = False, form: float = 0.0):
    """Genera n partidas con una «forma» (AR(1)) que influye en las cifras y en el resultado.

    Con flip=True la relación forma→victoria se invierte (simula un cambio de parche).
    """
    out = []
    for _ in range(n):
        form = 0.9 * form + rng.normal(0, 0.5)
        kills = max(0, int(round(6 + 3 * form + rng.normal(0, 1))))
        deaths = max(0, int(round(5 - 2 * form + rng.normal(0, 1))))
        assists = max(0, int(round(7 + 2 * form + rng.normal(0, 1.5))))
        damage = max(1000.0, 18000 + 5000 * form + rng.normal(0, 2000))
        signal = form + rng.normal(0, 0.4)
        win = bool(signal < 0) if flip else bool(signal > 0)
        out.append({"kills": kills, "deaths": deaths, "assists": assists, "damage": damage, "win": win})
    return out, form


def make_match_json(match_id: str, puuid: str, stats: dict, when: datetime, version="14.19.612.3721", queue=420):
    participants = []
    for i in range(10):
        mine = i == 0
        participants.append(
            {
                "puuid": puuid if mine else f"otro-{i}-" + "x" * 30,
                "teamId": 100 if i < 5 else 200,
                "kills": stats["kills"] if mine else 3,
                "deaths": stats["deaths"] if mine else 4,
                "assists": stats["assists"] if mine else 5,
                "totalDamageDealtToChampions": stats["damage"] if mine else 12000,
                "win": stats["win"] if i < 5 else not stats["win"],
            }
        )
    start_ms = int(when.timestamp() * 1000)
    return {
        "metadata": {"matchId": match_id, "participants": [p["puuid"] for p in participants]},
        "info": {
            "gameCreation": start_ms - 60_000,
            "gameStartTimestamp": start_ms,
            "gameEndTimestamp": start_ms + 1_800_000,
            "gameDuration": 1800,  # segundos (formato actual)
            "gameVersion": version,
            "queueId": queue,
            "participants": participants,
        },
    }


class FakeRiot:
    """Simula Account-V1 y Match-V5 para una cuenta con `n_matches` partidas."""

    def __init__(self, n_matches=100, game_name="Jugador", tag="LAN1", seed=3, key=RIOT_KEY):
        self.key = key
        self.account = {"puuid": PUUID, "gameName": game_name, "tagLine": tag}
        rng = np.random.default_rng(seed)
        stats, _ = synth_stats(rng, n_matches)
        self.matches: dict[str, dict] = {}
        self.order: list[str] = []  # del más reciente al más antiguo, como devuelve Riot
        for i, st in enumerate(stats):  # i = 0 es la partida más antigua
            version = "14.19.612.3721" if i < int(n_matches * 0.6) else "14.20.620.1111"
            mid = f"LA1_{1000 + i}"
            when = START + timedelta(hours=6 * i)
            self.matches[mid] = make_match_json(mid, PUUID, st, when, version)
            self.order.insert(0, mid)
        self.requests: list[httpx.Request] = []
        self.fail_with: list[int] = []  # códigos que devolver antes de responder bien

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("X-Riot-Token") != self.key:
            return httpx.Response(403, json={"status": {"message": "Forbidden", "status_code": 403}})
        if self.fail_with:
            return httpx.Response(self.fail_with.pop(0), headers={"Retry-After": "0"}, json={})
        path = request.url.path
        raw_path = request.url.raw_path.split(b"?")[0].decode()  # conserva «%2F» sin decodificar
        found = re.fullmatch(r"/riot/account/v1/accounts/by-riot-id/([^/]+)/([^/]+)", raw_path)
        if found:
            name, tag = unquote(found.group(1)), unquote(found.group(2))
            ok = name == self.account["gameName"] and tag == self.account["tagLine"]
            return httpx.Response(200, json=self.account) if ok else httpx.Response(404, json={})
        if re.fullmatch(r"/lol/match/v5/matches/by-puuid/[^/]+/ids", path):
            count = int(request.url.params.get("count", 20))
            start = int(request.url.params.get("start", 0))
            return httpx.Response(200, json=self.order[start : start + count])
        found = re.fullmatch(r"/lol/match/v5/matches/([A-Z0-9_]+)", path)
        if found and found.group(1) in self.matches:
            return httpx.Response(200, content=json.dumps(self.matches[found.group(1)]))
        return httpx.Response(404, json={})

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))


def metric_row(i: int, stats: dict, patch: str, start: datetime = START) -> dict:
    """Fila lista para `DataRepository.save_matches`."""
    kda = (stats["kills"] + stats["assists"]) / max(stats["deaths"], 1)
    dpm = stats["damage"] / 30
    kp = min((stats["kills"] + stats["assists"]) / 30, 1.0)
    return {
        "external_match_id": f"LA1_{patch}_{i}",
        "played_at": (start + timedelta(hours=6 * i)).replace(tzinfo=None),
        "duration_sec": 1800,
        "patch": patch,
        "kills": stats["kills"],
        "deaths": stats["deaths"],
        "assists": stats["assists"],
        "damage_dealt": stats["damage"],
        "win": stats["win"],
        "performance_score": performance_score(kda, dpm, kp),
    }
