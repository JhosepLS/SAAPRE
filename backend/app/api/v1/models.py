"""CU-05 Consultar estado del modelo y parche vigente (RF-09, RF-14)."""

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_prediction_service, get_repo
from app.api.v1.common import HANDLED_ERRORS, http_error
from app.domain.models import ModelVersion
from app.ml.evaluation import MIN_RECOVERY_RATIO, QUALITY_THRESHOLDS, meets_quality_thresholds
from app.persistence.repository import DataRepository
from app.schemas.analysis import PatchOut
from app.schemas.common import Game
from app.schemas.model_status import (
    ActiveModelOut,
    DriftEventOut,
    MetaOut,
    ModelHistoryOut,
    ModelStatusOut,
    ModelVersionOut,
    QualityThresholdsOut,
)
from app.services.drift_service import DriftService
from app.services.prediction_service import PredictionService

router = APIRouter(tags=["modelos"])


@router.get("/models/status", response_model=ModelStatusOut)
def get_model_status(
    game: Game = Query(),
    repo: DataRepository = Depends(get_repo),
    predictions: PredictionService = Depends(get_prediction_service),
) -> ModelStatusOut:
    model = repo.get_active_model(game)
    if model is None:
        raise HTTPException(404, f"Aún no hay un modelo entrenado para {game}.")
    try:
        status, detectors = DriftService(repo, predictions).status(model)
    except HANDLED_ERRORS as exc:
        raise http_error(exc) from exc
    metrics = {"accuracy": float(model.accuracy), "f1": float(model.f1_score), "auc_roc": float(model.auc_roc)}
    return ModelStatusOut(
        game=game,
        model_id=model.model_id,
        algorithm=model.algorithm,
        patch_version=repo.get_patch(model.patch_id).version_tag,
        accuracy=metrics["accuracy"],
        f1_score=metrics["f1"],
        auc_roc=metrics["auc_roc"],
        meets_quality_thresholds=meets_quality_thresholds(metrics),
        trained_at=model.trained_at,
        drift_status=status,
        drift_detectors=detectors,
    )


@router.get("/patches", response_model=list[PatchOut])
def list_patches(game: Game = Query(), repo: DataRepository = Depends(get_repo)) -> list[PatchOut]:
    """Parches con datos registrados, del más antiguo al más reciente (RF-13)."""
    return [PatchOut(patch_id=p.patch_id, version_tag=p.version_tag) for p in repo.list_patches(game)]


def _metrics(model: ModelVersion) -> dict[str, float]:
    return {
        "accuracy": float(model.accuracy or 0),
        "f1": float(model.f1_score or 0),
        "auc_roc": float(model.auc_roc or 0),
    }


@router.get("/models/history", response_model=ModelHistoryOut)
def get_model_history(game: Game = Query(), repo: DataRepository = Depends(get_repo)) -> ModelHistoryOut:
    """Versiones del modelo y eventos de drift registrados (tablas model_versions y drift_events)."""
    tags = {p.patch_id: p.version_tag for p in repo.list_patches(game)}
    versions = []
    for number, model in enumerate(repo.list_models(game), start=1):
        metrics = _metrics(model)
        versions.append(
            ModelVersionOut(
                model_id=model.model_id,
                version=number,
                algorithm=model.algorithm,
                patch_version=tags.get(model.patch_id, "?"),
                accuracy=metrics["accuracy"],
                f1_score=metrics["f1"],
                auc_roc=metrics["auc_roc"],
                meets_quality_thresholds=meets_quality_thresholds(metrics),
                trained_at=model.trained_at,
                is_active=bool(model.is_active),
            )
        )
    events = [
        DriftEventOut(
            event_id=e.event_id,
            detected_at=e.detected_at,
            detector=e.detector,
            patch_version=tags.get(e.patch_id, "?"),
            accuracy_before=None if e.accuracy_before is None else float(e.accuracy_before),
            accuracy_after=None if e.accuracy_after is None else float(e.accuracy_after),
            model_id=e.model_id,
            retrained_model_id=e.retrained_model_id,
            status="reentrenado" if e.retrained_model_id is not None else "pendiente",
        )
        for e in repo.list_drift_events(game)
    ]
    thresholds = QualityThresholdsOut(**QUALITY_THRESHOLDS, min_recovery_ratio=MIN_RECOVERY_RATIO)
    return ModelHistoryOut(game=game, thresholds=thresholds, versions=versions, drift_events=events)


@router.get("/meta", response_model=MetaOut)
def get_meta(game: Game = Query(), repo: DataRepository = Depends(get_repo)) -> MetaOut:
    """Parche vigente (el más reciente con partidas) y modelo activo, para el encabezado del dashboard.

    Nunca responde 404: si aún no hay datos o modelo, los campos vienen en null.
    """
    patch = repo.latest_patch_with_matches(game)
    active = repo.get_active_model(game)
    active_out = None
    if active is not None:
        ids = [m.model_id for m in repo.list_models(game)]
        active_out = ActiveModelOut(
            model_id=active.model_id,
            version=ids.index(active.model_id) + 1,
            algorithm=active.algorithm,
            patch_version=repo.get_patch(active.patch_id).version_tag,
            meets_quality_thresholds=meets_quality_thresholds(_metrics(active)),
        )
    return MetaOut(
        game=game,
        current_patch=None if patch is None else patch.version_tag,
        current_patch_matches=0 if patch is None else repo.count_matches(game, patch.patch_id),
        total_matches=repo.count_matches(game),
        active_model=active_out,
        synthetic_data=repo.count_players(game, synthetic=True) > 0,
    )
