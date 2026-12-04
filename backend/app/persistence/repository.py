"""DataRepository: único punto de acceso a los datos (interfaz IDataAccess).

Todas las consultas usan el ORM de SQLAlchemy, que envía los valores como parámetros
(nunca concatenados al SQL). Los métodos hacen `flush`; la transacción se confirma en
la capa que orquesta el caso de uso (RNF-09).
"""

from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.domain.models import (
    DriftEvent,
    Match,
    ModelVersion,
    PatchVersion,
    PerformanceMetric,
    Player,
    Prediction,
)
from app.pipeline.preprocessing.preprocessor import compute_kda
from app.services.demo_data import SYNTHETIC_EXTERNAL_PREFIX


def patch_sort_key(tag: str) -> tuple[int, ...]:
    """«14.19» → (14, 19); permite ordenar parches numéricamente («14.9» < «14.19»)."""
    return tuple(int(part) for part in tag.split(".") if part.isdigit())


class DataRepository:
    def __init__(self, session: Session):
        self.session = session

    # --- Jugadores ---------------------------------------------------------------
    def get_player(self, external_id: str, game: str) -> Player | None:
        stmt = select(Player).where(Player.external_id == external_id, Player.game == game)
        return self.session.scalars(stmt).first()

    def get_player_by_id(self, player_id: int) -> Player | None:
        return self.session.get(Player, player_id)

    def list_players(self, game: str) -> list[tuple[Player, int, datetime | None]]:
        """Cuentas vinculadas del juego con su número de partidas y la fecha de la última."""
        stmt = (
            select(Player, func.count(PerformanceMetric.metric_id), func.max(Match.played_at))
            .outerjoin(PerformanceMetric, PerformanceMetric.player_id == Player.player_id)
            .outerjoin(Match, PerformanceMetric.match_id == Match.match_id)
            .where(Player.game == game)
            .group_by(Player.player_id)
            .order_by(Player.player_id)
        )
        return [(player, int(count), last) for player, count, last in self.session.execute(stmt)]

    def count_players(self, game: str, synthetic: bool | None = None) -> int:
        """Cuentas del juego; `synthetic` filtra por las cuentas de ensayo (prefijo «synthetic-»)."""
        stmt = select(func.count(Player.player_id)).where(Player.game == game)
        if synthetic is True:
            stmt = stmt.where(Player.external_id.startswith(SYNTHETIC_EXTERNAL_PREFIX))
        elif synthetic is False:
            stmt = stmt.where(~Player.external_id.startswith(SYNTHETIC_EXTERNAL_PREFIX))
        return int(self.session.scalar(stmt) or 0)

    def player_has_match(self, player_id: int, external_match_id: str) -> bool:
        stmt = (
            select(PerformanceMetric.metric_id)
            .join(Match, PerformanceMetric.match_id == Match.match_id)
            .where(PerformanceMetric.player_id == player_id, Match.external_match_id == external_match_id)
        )
        return self.session.scalars(stmt).first() is not None

    def recent_matches(self, player_id: int, limit: int = 10) -> list[tuple[PerformanceMetric, Match, PatchVersion]]:
        """Últimas partidas del jugador (solo sus propias cifras), de la más reciente a la más antigua."""
        stmt = (
            select(PerformanceMetric, Match, PatchVersion)
            .join(Match, PerformanceMetric.match_id == Match.match_id)
            .join(PatchVersion, Match.patch_id == PatchVersion.patch_id)
            .where(PerformanceMetric.player_id == player_id)
            .order_by(Match.played_at.desc(), PerformanceMetric.metric_id.desc())
            .limit(limit)
        )
        return [tuple(row) for row in self.session.execute(stmt)]

    def add_player(self, player: Player) -> Player:
        self.session.add(player)
        self.session.flush()
        return player

    # --- Parches -----------------------------------------------------------------
    def get_patch(self, patch_id: int) -> PatchVersion | None:
        return self.session.get(PatchVersion, patch_id)

    def get_patch_by_tag(self, game: str, tag: str) -> PatchVersion | None:
        stmt = select(PatchVersion).where(PatchVersion.game == game, PatchVersion.version_tag == tag)
        return self.session.scalars(stmt).first()

    def list_patches(self, game: str) -> list[PatchVersion]:
        patches = self.session.scalars(select(PatchVersion).where(PatchVersion.game == game)).all()
        return sorted(patches, key=lambda p: patch_sort_key(p.version_tag))

    def get_or_create_patch(self, game: str, tag: str, seen_on: date) -> PatchVersion:
        """Crea el parche con la fecha de la primera partida vista; la adelanta si aparece una anterior."""
        patch = self.get_patch_by_tag(game, tag)
        if patch is None:
            patch = PatchVersion(game=game, version_tag=tag, released_at=seen_on)
            self.session.add(patch)
            self.session.flush()
        elif seen_on < patch.released_at:
            patch.released_at = seen_on
        return patch

    # --- Partidas y métricas -----------------------------------------------------
    def save_matches(self, player: Player, rows: Sequence[dict[str, Any]]) -> int:
        """Guarda las partidas normalizadas del jugador; devuelve cuántas métricas nuevas se crearon.

        Es idempotente: una partida ya registrada (o la métrica de este jugador en ella) no se duplica.
        """
        created = 0
        for row in sorted(rows, key=lambda r: r["played_at"]):
            played_at = (
                row["played_at"].to_pydatetime() if hasattr(row["played_at"], "to_pydatetime") else row["played_at"]
            )
            patch = self.get_or_create_patch(player.game, row["patch"], played_at.date())
            match = self.session.scalars(
                select(Match).where(Match.external_match_id == row["external_match_id"])
            ).first()
            if match is None:
                match = Match(
                    external_match_id=row["external_match_id"],
                    game=player.game,
                    played_at=played_at,
                    duration_sec=int(row["duration_sec"]),
                    patch_id=patch.patch_id,
                )
                self.session.add(match)
                self.session.flush()
            already = self.session.scalars(
                select(PerformanceMetric.metric_id).where(
                    PerformanceMetric.match_id == match.match_id, PerformanceMetric.player_id == player.player_id
                )
            ).first()
            if already is not None:
                continue
            kills, deaths, assists = int(row["kills"]), int(row["deaths"]), int(row["assists"])
            self.session.add(
                PerformanceMetric(
                    match_id=match.match_id,
                    player_id=player.player_id,
                    kills=kills,
                    deaths=deaths,
                    assists=assists,
                    damage_dealt=float(row["damage_dealt"]),
                    kda=compute_kda(kills, deaths, assists),
                    performance_score=float(row["performance_score"]),
                    win=bool(row["win"]),
                )
            )
            created += 1
        self.session.flush()
        return created

    def metric_rows(self, game: str, player_id: int | None = None) -> list[dict[str, Any]]:
        """Métricas con los datos de su partida y parche, en orden cronológico."""
        stmt = (
            select(PerformanceMetric, Match, PatchVersion)
            .join(Match, PerformanceMetric.match_id == Match.match_id)
            .join(PatchVersion, Match.patch_id == PatchVersion.patch_id)
            .where(Match.game == game)
            .order_by(Match.played_at, PerformanceMetric.metric_id)
        )
        if player_id is not None:
            stmt = stmt.where(PerformanceMetric.player_id == player_id)
        rows = []
        for metric, match, patch in self.session.execute(stmt):
            rows.append(
                {
                    "metric_id": metric.metric_id,
                    "match_id": match.match_id,
                    "player_id": metric.player_id,
                    "played_at": match.played_at,
                    "duration_sec": match.duration_sec,
                    "patch_id": patch.patch_id,
                    "patch_tag": patch.version_tag,
                    "kills": metric.kills,
                    "deaths": metric.deaths,
                    "assists": metric.assists,
                    "damage_dealt": float(metric.damage_dealt or 0),
                    "kda": float(metric.kda or 0),
                    "performance_score": float(metric.performance_score or 0),
                    "win": bool(metric.win),
                }
            )
        return rows

    # --- Modelos -----------------------------------------------------------------
    def get_active_model(self, game: str) -> ModelVersion | None:
        stmt = (
            select(ModelVersion)
            .join(PatchVersion, ModelVersion.patch_id == PatchVersion.patch_id)
            .where(PatchVersion.game == game, ModelVersion.is_active.is_(True))
            .order_by(ModelVersion.trained_at.desc(), ModelVersion.model_id.desc())
        )
        return self.session.scalars(stmt).first()

    def list_models(self, game: str) -> list[ModelVersion]:
        """Todas las versiones del modelo del juego, de la más antigua a la más reciente."""
        stmt = (
            select(ModelVersion)
            .join(PatchVersion, ModelVersion.patch_id == PatchVersion.patch_id)
            .where(PatchVersion.game == game)
            .order_by(ModelVersion.model_id)
        )
        return list(self.session.scalars(stmt))

    def latest_patch_with_matches(self, game: str) -> PatchVersion | None:
        """Parche vigente: el más reciente que tiene partidas registradas."""
        stmt = (
            select(PatchVersion)
            .join(Match, Match.patch_id == PatchVersion.patch_id)
            .where(PatchVersion.game == game)
            .distinct()
        )
        patches = list(self.session.scalars(stmt))
        return max(patches, key=lambda p: patch_sort_key(p.version_tag), default=None)

    def count_matches(self, game: str, patch_id: int | None = None) -> int:
        stmt = select(func.count(Match.match_id)).where(Match.game == game)
        if patch_id is not None:
            stmt = stmt.where(Match.patch_id == patch_id)
        return int(self.session.scalar(stmt) or 0)

    def save_model_version(self, model: ModelVersion) -> ModelVersion:
        self.session.add(model)
        self.session.flush()
        return model

    def activate_model(self, model: ModelVersion) -> None:
        """Deja activa solo esta versión entre las del mismo juego (CU-11)."""
        patch = self.get_patch(model.patch_id)
        same_game = select(PatchVersion.patch_id).where(PatchVersion.game == patch.game)
        self.session.execute(update(ModelVersion).where(ModelVersion.patch_id.in_(same_game)).values(is_active=False))
        model.is_active = True
        self.session.flush()

    def get_model(self, model_id: int) -> ModelVersion | None:
        return self.session.get(ModelVersion, model_id)

    # --- Predicciones y drift ----------------------------------------------------
    def save_prediction(self, prediction: Prediction) -> Prediction:
        self.session.add(prediction)
        self.session.flush()
        return prediction

    def save_drift_event(self, event: DriftEvent) -> DriftEvent:
        self.session.add(event)
        self.session.flush()
        return event

    def get_drift_event(self, model_id: int, detector: str) -> DriftEvent | None:
        stmt = select(DriftEvent).where(DriftEvent.model_id == model_id, DriftEvent.detector == detector)
        return self.session.scalars(stmt).first()

    def drift_events_for_model(self, model_id: int) -> list[DriftEvent]:
        stmt = select(DriftEvent).where(DriftEvent.model_id == model_id).order_by(DriftEvent.event_id)
        return list(self.session.scalars(stmt))

    def list_drift_events(self, game: str) -> list[DriftEvent]:
        """Eventos de drift del juego, del más reciente al más antiguo."""
        stmt = (
            select(DriftEvent)
            .join(PatchVersion, DriftEvent.patch_id == PatchVersion.patch_id)
            .where(PatchVersion.game == game)
            .order_by(DriftEvent.event_id.desc())
        )
        return list(self.session.scalars(stmt))

    def pending_drift_events(self, model_id: int) -> list[DriftEvent]:
        """Eventos de drift del modelo que aún no tienen modelo de reemplazo."""
        stmt = select(DriftEvent).where(DriftEvent.model_id == model_id, DriftEvent.retrained_model_id.is_(None))
        return list(self.session.scalars(stmt))
