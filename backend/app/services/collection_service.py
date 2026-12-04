"""Vinculación de cuentas y recolección de partidas de LoL (CU-01 y CU-06; RF-01, RF-03, RF-10)."""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.domain.models import Player
from app.persistence.repository import DataRepository
from app.pipeline.collectors.riot_collector import RiotCollector
from app.pipeline.preprocessing.preprocessor import Preprocessor


class UnsupportedGameError(Exception):
    """El juego aún no tiene colector implementado (CS2 / FACEIT)."""


@dataclass
class SyncResult:
    fetched: int
    discarded: int
    new_matches: int


class CooldownGuard:
    """Evita que una misma cuenta dispare recolecciones seguidas (cuida el límite de la API de Riot)."""

    def __init__(self, seconds: float, clock: Callable[[], float] = time.monotonic):
        self.seconds = seconds
        self._clock = clock
        self._last: dict[int, float] = {}
        self._lock = threading.Lock()

    def remaining(self, key: int) -> float:
        with self._lock:
            last = self._last.get(key)
            if last is None:
                return 0.0
            return max(0.0, self.seconds - (self._clock() - last))

    def mark(self, key: int) -> None:
        with self._lock:
            self._last[key] = self._clock()


class CollectionService:
    def __init__(self, repo: DataRepository, collector: RiotCollector, preprocessor: Preprocessor | None = None):
        self.repo = repo
        self.collector = collector
        self.preprocessor = preprocessor or Preprocessor()

    def link_account(self, game: str, nickname: str) -> tuple[Player, bool]:
        """Resuelve el Riot ID («Nombre#TAG») y registra al jugador. Devuelve (jugador, creado)."""
        if game != "LOL":
            raise UnsupportedGameError("El soporte de CS2 (FACEIT) aún no está disponible.")
        game_name, _, tag_line = nickname.rpartition("#")
        account = self.collector.get_account_by_riot_id(game_name, tag_line)
        display = f"{account['game_name']}#{account['tag_line']}"
        existing = self.repo.get_player(account["puuid"], game)
        if existing is not None:
            existing.nickname = display
            self.repo.session.flush()
            return existing, False
        player = self.repo.add_player(
            Player(external_id=account["puuid"], game=game, nickname=display, region=self.collector.routing)
        )
        return player, True

    def sync_player(
        self, player: Player, limit: int = 20, queue: int | None = None, skip_known: bool = False
    ) -> SyncResult:
        """Descarga, limpia, normaliza y guarda las últimas partidas del jugador.

        `queue` filtra la cola en Riot (420 = clasificatoria solo/dúo). Con `skip_known` no se pide
        el detalle de partidas que este jugador ya tiene guardadas (ahorra cupo de la API).
        """
        if player.game != "LOL":
            raise UnsupportedGameError("El soporte de CS2 (FACEIT) aún no está disponible.")
        skip = (lambda mid: self.repo.player_has_match(player.player_id, mid)) if skip_known else None
        raw = self.collector.fetch_matches(player.external_id, limit=limit, queue=queue, skip=skip)
        frame = self.preprocessor.normalize(self.preprocessor.clean(raw))
        new = self.repo.save_matches(player, frame.to_dict("records")) if not frame.empty else 0
        return SyncResult(fetched=len(raw), discarded=len(raw) - len(frame), new_matches=new)
