import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, model_validator

from app.schemas.common import Game, Nickname, StrictInput

RIOT_ID = re.compile(r"^[^#\x00-\x1f\x7f<>]{3,16}#[A-Za-z0-9]{3,5}$")
Routing = Literal["americas", "europe", "asia", "sea"]


class AccountLinkRequest(StrictInput):
    """Entrada de CU-01: vincular la cuenta de un jugador (RF-10).

    En LoL el nombre es el Riot ID completo: «Nombre#TAG».
    """

    game: Game
    nickname: Nickname
    region: Routing = "americas"  # Perú (LAN/LAS) pertenece a «americas»

    @model_validator(mode="after")
    def _riot_id_for_lol(self):
        if self.game == "LOL" and not RIOT_ID.match(self.nickname):
            raise ValueError("En LoL usa el Riot ID completo con el formato Nombre#TAG.")
        return self


class PlayerOut(BaseModel):
    """Solo se devuelven los campos que el dashboard necesita."""

    player_id: int
    game: Game
    nickname: str
    region: str | None = None


class SyncOut(BaseModel):
    fetched: int
    discarded: int
    new_matches: int
    drift_detected: list[str]


class PlayerSummaryOut(PlayerOut):
    """Cuenta vinculada con su volumen de datos (para el selector de cuentas del dashboard)."""

    matches: int
    last_match_at: datetime | None = None


class MatchOut(BaseModel):
    """Una partida del jugador consultado: solo sus cifras, nunca datos de otros participantes (RNF-07)."""

    played_at: datetime
    patch_version: str
    win: bool
    kills: int
    deaths: int
    assists: int
    kda: float
    performance_score: float
    duration_sec: int | None = None
