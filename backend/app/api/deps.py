"""Dependencias compartidas de los endpoints: sesión de base de datos, servicios y colectores."""

from collections.abc import Iterator

from fastapi import Depends, HTTPException, Path, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import get_settings
from app.domain.models import Player
from app.persistence.repository import DataRepository
from app.pipeline.collectors.provider import RiotCollectorProvider
from app.services.collection_service import CooldownGuard
from app.services.prediction_service import PredictionService


def get_session(request: Request) -> Iterator[Session]:
    factory = request.app.state.session_factory
    if factory is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Base de datos no configurada.")
    session = factory()
    try:
        yield session
    finally:
        session.close()  # lo no confirmado explícitamente se descarta


def get_repo(session: Session = Depends(get_session)) -> DataRepository:
    return DataRepository(session)


def get_collectors(request: Request) -> RiotCollectorProvider:
    return request.app.state.collectors


def get_sync_guard(request: Request) -> CooldownGuard:
    return request.app.state.sync_guard


def get_prediction_service(
    repo: DataRepository = Depends(get_repo), settings: Settings = Depends(get_settings)
) -> PredictionService:
    return PredictionService(repo, settings.models_dir)


def get_player_or_404(player_id: int = Path(ge=1), repo: DataRepository = Depends(get_repo)) -> Player:
    player = repo.get_player_by_id(player_id)
    if player is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Jugador no encontrado.")
    return player
