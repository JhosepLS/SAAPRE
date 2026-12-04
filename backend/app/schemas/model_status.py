from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Game


class ModelStatusOut(BaseModel):
    game: Game
    model_id: int
    algorithm: str
    patch_version: str
    accuracy: float
    f1_score: float
    auc_roc: float
    meets_quality_thresholds: bool
    trained_at: datetime
    drift_status: str  # monitoring | drift_detected
    drift_detectors: list[str]  # detectores con drift sin reentrenar


class ModelVersionOut(BaseModel):
    model_id: int
    version: int  # número de versión dentro del juego (1, 2, …), en orden de entrenamiento
    algorithm: str
    patch_version: str
    accuracy: float
    f1_score: float
    auc_roc: float
    meets_quality_thresholds: bool
    trained_at: datetime
    is_active: bool


class DriftEventOut(BaseModel):
    event_id: int
    detected_at: datetime
    detector: str
    patch_version: str
    accuracy_before: float | None
    accuracy_after: float | None
    model_id: int
    retrained_model_id: int | None
    status: Literal["reentrenado", "pendiente"]


class QualityThresholdsOut(BaseModel):
    accuracy: float
    f1: float
    auc_roc: float
    min_recovery_ratio: float


class ModelHistoryOut(BaseModel):
    game: Game
    thresholds: QualityThresholdsOut
    versions: list[ModelVersionOut]  # de la más antigua a la más reciente
    drift_events: list[DriftEventOut]  # del más reciente al más antiguo


class ActiveModelOut(BaseModel):
    model_id: int
    version: int
    algorithm: str
    patch_version: str
    meets_quality_thresholds: bool


class MetaOut(BaseModel):
    """Datos del encabezado del dashboard. Los campos son None si aún no hay datos o modelo."""

    game: Game
    current_patch: str | None
    current_patch_matches: int
    total_matches: int
    active_model: ActiveModelOut | None
    synthetic_data: bool = False  # True si la base contiene cuentas SINTÉTICAS de ensayo
