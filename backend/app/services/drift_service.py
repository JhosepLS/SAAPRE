"""DriftService: vigila el modelo activo con ADWIN y DDM sobre partidas que no vio al entrenar (RF-05, RF-09).

El flujo de vigilancia son los errores del modelo, en orden cronológico, desde la primera partida
reservada para prueba (holdout) en adelante: primero partidas de su propio parche (línea base) y
luego las de parches más nuevos. Si un detector dispara, se registra un `DriftEvent`.
"""

from dataclasses import dataclass, field

import numpy as np

from app.domain.models import DriftEvent, ModelVersion
from app.ml.drift.adwin_detector import ADWINDetector
from app.ml.drift.ddm_detector import DDMDetector
from app.persistence.repository import DataRepository
from app.pipeline.preprocessing.preprocessor import Preprocessor
from app.services.drift_monitor import DriftMonitor
from app.services.prediction_service import PredictionService

MIN_STREAM = 40  # con menos partidas de vigilancia no se evalúa (DDM necesita 30 de calentamiento)


@dataclass
class DriftReport:
    model_id: int | None
    evaluated: int = 0
    detected: list[str] = field(default_factory=list)
    new_events: list[str] = field(default_factory=list)


class DriftService:
    def __init__(self, repo: DataRepository, predictions: PredictionService, preprocessor: Preprocessor | None = None):
        self.repo = repo
        self.predictions = predictions
        self.preprocessor = preprocessor or Preprocessor()

    @staticmethod
    def default_monitor() -> DriftMonitor:
        return DriftMonitor([ADWINDetector(), DDMDetector()])

    def status(self, model: ModelVersion) -> tuple[str, list[str]]:
        """«drift_detected» mientras haya eventos sin reentrenar; si no, «monitoring»."""
        pending = [e.detector for e in self.repo.pending_drift_events(model.model_id)]
        return ("drift_detected" if pending else "monitoring"), pending

    def evaluate(self, game: str, monitor: DriftMonitor | None = None) -> DriftReport:
        model = self.repo.get_active_model(game)
        if model is None:
            return DriftReport(model_id=None)
        bundle = self.predictions.load_bundle(model)
        frame = self.preprocessor.frame_from_rows(self.repo.metric_rows(game))
        features = self.preprocessor.build_features(frame)
        stream = features[features["played_at"] >= bundle.holdout_start].reset_index(drop=True)
        report = DriftReport(model_id=model.model_id, evaluated=len(stream))
        if len(stream) < MIN_STREAM:
            return report

        predicted = bundle.model.predict(stream[bundle.feature_names])
        errors = (np.asarray(predicted) != stream["target"].to_numpy()).astype(int)
        detections = (monitor or self.default_monitor()).replay(errors.tolist())
        for detector, index in detections.items():
            if index is None:
                continue
            report.detected.append(detector)
            if self.repo.get_drift_event(model.model_id, detector) is not None:
                continue
            before = float(1 - errors[:index].mean()) if index > 0 else None
            self.repo.save_drift_event(
                DriftEvent(
                    patch_id=int(stream.loc[index, "patch_id"]),
                    model_id=model.model_id,
                    detector=detector,
                    accuracy_before=None if before is None else round(before, 4),
                )
            )
            report.new_events.append(detector)
        return report
