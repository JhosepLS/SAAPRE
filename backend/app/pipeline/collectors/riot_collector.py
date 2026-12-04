"""RiotCollector: partidas de League of Legends mediante la Riot Games API (RF-01).

Endpoints usados (todos regionales: americas, europe, asia o sea):
  - Account-V1:  /riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}   → puuid
  - Match-V5:    /lol/match/v5/matches/by-puuid/{puuid}/ids                   → ids de partidas
  - Match-V5:    /lol/match/v5/matches/{matchId}                              → detalle

Solo se conservan cifras de la partida del jugador consultado (RNF-07): no se guardan
nombres ni identificadores de los demás participantes.
"""

import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from app.pipeline.collectors.base import DataCollector, PlayerNotFoundError

logger = logging.getLogger("saapre.collectors.riot")

ROUTING_VALUES = ("americas", "europe", "asia", "sea")
PATCH_PATTERN = re.compile(r"^(\d+)\.(\d+)")
PUUID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
MATCH_ID_PATTERN = re.compile(r"^[A-Z0-9]{2,6}_\d{1,15}$")
MAX_MATCHES_PER_CALL = 100  # máximo de Match-V5 por consulta de ids
# Account-V1 solo se sirve en americas, europe y asia: las cuentas de «sea» (OCE, SEA) se buscan por asia.
ACCOUNT_ROUTING = {"sea": "asia"}


def patch_from_game_version(game_version: str) -> str | None:
    """«14.19.612.3721» → «14.19». Devuelve None si el formato es inesperado."""
    found = PATCH_PATTERN.match(game_version or "")
    return f"{found.group(1)}.{found.group(2)}" if found else None


def normalize_match(match: dict[str, Any], puuid: str) -> dict[str, Any] | None:
    """Reduce el JSON de Match-V5 a las cifras de `puuid`; None si no se puede usar."""
    info = match.get("info") or {}
    metadata = match.get("metadata") or {}
    participants = info.get("participants") or []
    me = next((p for p in participants if p.get("puuid") == puuid), None)
    patch = patch_from_game_version(info.get("gameVersion", ""))
    match_id = metadata.get("matchId")
    if me is None or patch is None or not match_id:
        return None
    # Desde el parche 11.20 gameDuration está en segundos; antes venía en milisegundos.
    duration = info.get("gameDuration")
    if duration is not None and "gameEndTimestamp" not in info:
        duration = duration / 1000
    started_ms = info.get("gameStartTimestamp") or info.get("gameCreation")
    if duration is None or started_ms is None:
        return None
    team_kills = sum(p.get("kills", 0) for p in participants if p.get("teamId") == me.get("teamId"))
    return {
        "external_match_id": match_id,
        "played_at": datetime.fromtimestamp(started_ms / 1000, tz=UTC).replace(tzinfo=None),
        "duration_sec": int(duration),
        "patch": patch,
        "queue_id": info.get("queueId"),
        "kills": int(me.get("kills", 0)),
        "deaths": int(me.get("deaths", 0)),
        "assists": int(me.get("assists", 0)),
        "damage_dealt": float(me.get("totalDamageDealtToChampions", 0)),
        "team_kills": int(team_kills),
        "win": bool(me.get("win", False)),
    }


class RiotCollector(DataCollector):
    auth_header = "X-Riot-Token"

    def __init__(self, api_key: str | None, routing: str = "americas", **kwargs):
        if routing not in ROUTING_VALUES:
            raise ValueError(f"Enrutamiento inválido: {routing!r}. Usa uno de {ROUTING_VALUES}.")
        super().__init__(api_key, **kwargs)
        self.routing = routing

    @property
    def base_url(self) -> str:
        return f"https://{self.routing}.api.riotgames.com"

    def get_account_by_riot_id(self, game_name: str, tag_line: str) -> dict[str, str]:
        path = f"/riot/account/v1/accounts/by-riot-id/{quote(game_name, safe='')}/{quote(tag_line, safe='')}"
        account_routing = ACCOUNT_ROUTING.get(self.routing, self.routing)
        data = self._get_json(path, base_url=f"https://{account_routing}.api.riotgames.com")
        puuid = data.get("puuid", "")
        if not PUUID_PATTERN.match(puuid):
            raise PlayerNotFoundError("Riot devolvió una cuenta sin identificador válido.")
        return {"puuid": puuid, "game_name": data.get("gameName", game_name), "tag_line": data.get("tagLine", tag_line)}

    def list_match_ids(self, puuid: str, count: int = 20, start: int = 0, queue: int | None = None) -> list[str]:
        """Ids de las últimas partidas. `queue` (p. ej. 420 = clasificatoria solo/dúo) filtra en Riot."""
        if not PUUID_PATTERN.match(puuid):
            raise ValueError("puuid con formato inválido.")
        count = max(1, min(count, MAX_MATCHES_PER_CALL))
        params: dict[str, int] = {"start": start, "count": count}
        if queue is not None:
            if not 0 < int(queue) < 10000:
                raise ValueError("Cola de partidas inválida.")
            params["queue"] = int(queue)
        ids = self._get_json(f"/lol/match/v5/matches/by-puuid/{puuid}/ids", params)
        return [i for i in ids if isinstance(i, str) and MATCH_ID_PATTERN.match(i)]

    def get_match(self, match_id: str) -> dict[str, Any]:
        if not MATCH_ID_PATTERN.match(match_id):
            raise ValueError("Identificador de partida inválido.")
        return self._get_json(f"/lol/match/v5/matches/{match_id}")

    def fetch_matches(
        self,
        external_player_id: str,
        limit: int = 20,
        queue: int | None = None,
        skip: Callable[[str], bool] | None = None,
    ) -> list[dict[str, Any]]:
        """Descarga las últimas `limit` partidas del jugador (por puuid) ya normalizadas.

        `queue` filtra por cola en Riot; `skip(match_id)` permite omitir partidas ya guardadas
        sin gastar una petición de detalle (recolección idempotente y barata).

        Una partida que Riot ya no conserva (404) se omite; los errores de credenciales
        o de límite de tasa sí se propagan.
        """
        normalized = []
        for match_id in self.list_match_ids(external_player_id, count=limit, queue=queue):
            if skip is not None and skip(match_id):
                continue
            try:
                raw = self.get_match(match_id)
            except PlayerNotFoundError:
                logger.info("Partida %s no disponible; se omite.", match_id)
                continue
            row = normalize_match(raw, external_player_id)
            if row is None:
                logger.info("Partida %s sin datos utilizables; se omite.", match_id)
                continue
            normalized.append(row)
        return normalized
