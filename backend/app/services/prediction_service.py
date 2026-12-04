"""PredictionService: genera predicciones con el modelo activo (RF-11)."""

import threading
from pathlib import Path

from app.domain.models import ModelVersion, Player, Prediction
from app.ml.artifacts import load_model
from app.ml.bundle import ModelBundle
from app.persistence.repository import DataRepository
from app.pipeline.preprocessing.preprocessor import ROLLING_WINDOW, Preprocessor


class ModelArtifactError(Exception):
    """El artefacto del modelo falta o no pasa la verificación de integridad."""


_CACHE: dict[tuple[str, int], ModelBundle] = {}
_CACHE_LOCK = threading.Lock()


class PredictionService:
    def __init__(self, repo: DataRepository, models_dir: Path, preprocessor: Preprocessor | None = None):
        self.repo = repo
        self.models_dir = Path(models_dir)
        self.preprocessor = preprocessor or Preprocessor()

    def load_bundle(self, model: ModelVersion) -> ModelBundle:
        """Carga el artefacto verificando su suma SHA-256; se mantiene en memoria por versión."""
        key = (str(self.models_dir.resolve()), model.model_id)
        with _CACHE_LOCK:
            if key not in _CACHE:
                if not model.artifact_path:
                    raise ModelArtifactError("La versión del modelo no tiene artefacto asociado.")
                try:
                    _CACHE[key] = load_model(self.models_dir, model.artifact_path)
                except (FileNotFoundError, ValueError) as exc:
                    raise ModelArtifactError(str(exc)) from exc
            return _CACHE[key]

    def predict(self, player: Player, persist: bool = True) -> Prediction | None:
        """Probabilidad de victoria en la próxima partida; None si falta modelo o historial.

        Con `persist=False` solo calcula (las consultas GET no deben escribir en la base de datos).
        """
        model = self.repo.get_active_model(player.game)
        if model is None:
            return None
        frame = self.preprocessor.frame_from_rows(self.repo.metric_rows(player.game, player.player_id))
        features = self.preprocessor.latest_features(frame)
        if features is None:
            return None
        bundle = self.load_bundle(model)
        probability = float(bundle.model.predict_proba(features[bundle.feature_names])[0])
        recent = frame.sort_values("played_at").tail(ROLLING_WINDOW)
        prediction = Prediction(
            player_id=player.player_id,
            model_id=model.model_id,
            win_probability=round(probability, 4),
            estimated_performance=round(float(recent["performance_score"].mean()), 4),
        )
        return self.repo.save_prediction(prediction) if persist else prediction
