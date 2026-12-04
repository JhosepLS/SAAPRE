"""Endpoints administrativos: exigen autenticación (RNF-09). Cubren CU-06, CU-10 y CU-12."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_collectors, get_prediction_service, get_repo
from app.api.v1.common import HANDLED_ERRORS, http_error
from app.core.config import Settings
from app.core.security import get_settings, require_admin
from app.ml.retraining.manager import RetrainingManager
from app.persistence.repository import DataRepository
from app.pipeline.collectors.provider import RiotCollectorProvider
from app.schemas.analysis import AdminCollectRequest, AdminRetrainRequest, CollectOut, RetrainOut
from app.services.collection_service import CollectionService, UnsupportedGameError
from app.services.drift_service import DriftService
from app.services.prediction_service import PredictionService

router = APIRouter(prefix="/admin", tags=["administración"], dependencies=[Depends(require_admin)])


@router.post("/collect", response_model=CollectOut)
def collect(
    payload: AdminCollectRequest,
    repo: DataRepository = Depends(get_repo),
    providers: RiotCollectorProvider = Depends(get_collectors),
    predictions: PredictionService = Depends(get_prediction_service),
) -> CollectOut:
    """CU-06: recolecta partidas de un jugador (hasta 100, por defecto clasificatorias) y vigila el drift."""
    player = repo.get_player_by_id(payload.player_id)
    if player is None or player.game != payload.game:
        raise HTTPException(404, "Jugador no encontrado para ese juego.")
    try:
        if payload.game != "LOL":
            raise UnsupportedGameError("El soporte de CS2 (FACEIT) aún no está disponible.")
        collector = providers.for_routing(player.region or "americas")
        result = CollectionService(repo, collector).sync_player(player, limit=payload.count, queue=payload.queue)
        repo.session.flush()
        drift = DriftService(repo, predictions).evaluate(payload.game).detected
    except HANDLED_ERRORS as exc:
        repo.session.rollback()
        raise http_error(exc) from exc
    repo.session.commit()
    return CollectOut(
        fetched=result.fetched, discarded=result.discarded, new_matches=result.new_matches, drift_detected=drift
    )


@router.post("/retrain", response_model=RetrainOut)
def retrain(
    payload: AdminRetrainRequest,
    repo: DataRepository = Depends(get_repo),
    settings: Settings = Depends(get_settings),
) -> RetrainOut:
    """CU-10 / CU-12: entrena, versiona y activa un modelo con los datos del parche indicado."""
    try:
        result = RetrainingManager(repo, settings.models_dir, settings.random_seed).retrain(
            payload.game, payload.patch_version
        )
    except HANDLED_ERRORS as exc:
        repo.session.rollback()
        raise http_error(exc) from exc
    repo.session.commit()
    return RetrainOut(
        model_id=result.model_id,
        algorithm=result.algorithm,
        patch_version=result.patch_version,
        accuracy=result.metrics["accuracy"],
        f1_score=result.metrics["f1"],
        auc_roc=result.metrics["auc_roc"],
        meets_quality_thresholds=result.meets_quality_thresholds,
        train_rows=result.train_rows,
        test_rows=result.test_rows,
        window=result.window,
        resolved_drift_events=result.resolved_drift_events,
    )
