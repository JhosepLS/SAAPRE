"""RetrainingManager: reentrenamiento adaptativo con datos del parche vigente (RF-06)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from app.domain.models import ModelVersion
from app.ml.artifacts import save_model
from app.ml.bundle import ModelBundle
from app.ml.evaluation import meets_quality_thresholds
from app.ml.models.base import MLModel
from app.ml.models.logistic_regression import LogisticRegressionModel
from app.ml.models.random_forest import RandomForestModel
from app.ml.models.xgboost_model import XGBoostModel
from app.persistence.repository import DataRepository, patch_sort_key
from app.pipeline.preprocessing.preprocessor import FEATURE_COLUMNS, Preprocessor

MIN_PATCH_ROWS = 60  # con menos partidas del parche, se amplía la ventana con parches anteriores
MIN_TRAIN_ROWS = 40  # mínimo de partidas con variables completas para entrenar y evaluar
TEST_FRACTION = 0.2


class RetrainingError(Exception):
    pass


class PatchNotFoundError(RetrainingError):
    pass


class InsufficientDataError(RetrainingError):
    pass


@dataclass
class RetrainResult:
    model_id: int
    algorithm: str
    patch_version: str
    metrics: dict[str, float]
    meets_quality_thresholds: bool
    train_rows: int
    test_rows: int
    window: str  # «patch» (solo el parche) o «history» (parche + anteriores)
    candidates: dict[str, dict[str, float]] = field(default_factory=dict)
    resolved_drift_events: int = 0


class RetrainingManager:
    def __init__(
        self,
        repo: DataRepository,
        models_dir: Path,
        random_seed: int = 42,
        preprocessor: Preprocessor | None = None,
        algorithms: Sequence[type[MLModel]] = (RandomForestModel, XGBoostModel, LogisticRegressionModel),
        clock: Callable[[], datetime] = lambda: datetime.now(UTC).replace(tzinfo=None),
    ):
        self.repo = repo
        self.models_dir = Path(models_dir)
        self.seed = random_seed
        self.preprocessor = preprocessor or Preprocessor()
        self.algorithms = tuple(algorithms)
        self.clock = clock

    def _training_window(self, game: str, patch_tag: str, patch_ids_by_tag: dict[str, int]) -> tuple[pd.DataFrame, str]:
        frame = self.preprocessor.frame_from_rows(self.repo.metric_rows(game))
        features = self.preprocessor.build_features(frame)
        if features.empty:
            raise InsufficientDataError(
                "No hay partidas suficientes para construir variables (se requieren 5 por jugador)."
            )
        tag_by_id = {pid: tag for tag, pid in patch_ids_by_tag.items()}
        features["patch_tag"] = features["patch_id"].map(tag_by_id)
        target_key = patch_sort_key(patch_tag)
        upto = features[features["patch_tag"].map(lambda t: patch_sort_key(t) <= target_key)]
        in_patch = upto[upto["patch_tag"] == patch_tag]
        if len(in_patch) >= MIN_PATCH_ROWS:
            return in_patch.sort_values("played_at").reset_index(drop=True), "patch"
        return upto.sort_values("played_at").reset_index(drop=True), "history"

    def retrain(self, game: str, patch_version: str) -> RetrainResult:
        """Entrena una nueva versión (CU-10), la versiona (CU-11) y la activa."""
        patch = self.repo.get_patch_by_tag(game, patch_version)
        if patch is None:
            raise PatchNotFoundError(f"No hay datos del parche {patch_version} para {game}.")
        ids_by_tag = {p.version_tag: p.patch_id for p in self.repo.list_patches(game)}
        window, window_kind = self._training_window(game, patch_version, ids_by_tag)
        if len(window) < MIN_TRAIN_ROWS:
            raise InsufficientDataError(
                f"Se necesitan al menos {MIN_TRAIN_ROWS} partidas con variables completas; hay {len(window)}."
            )
        split = int(len(window) * (1 - TEST_FRACTION))
        train, test = window.iloc[:split], window.iloc[split:]
        if train["target"].nunique() < 2 or test["target"].nunique() < 2:
            raise InsufficientDataError(
                "Las partidas de entrenamiento o de prueba tienen un solo resultado (solo victorias o derrotas)."
            )

        X_train, y_train = train[FEATURE_COLUMNS], train["target"]
        X_test, y_test = test[FEATURE_COLUMNS], test["target"]
        candidates: dict[str, tuple[MLModel, dict[str, float]]] = {}
        for algorithm_cls in self.algorithms:
            model = algorithm_cls(random_seed=self.seed)
            model.train(X_train, y_train)
            candidates[model.algorithm] = (model, model.evaluate(X_test, y_test))
        best_name = max(candidates, key=lambda n: (candidates[n][1]["auc_roc"], candidates[n][1]["f1"]))
        best_model, best_metrics = candidates[best_name]

        bundle = ModelBundle(
            model=best_model,
            feature_names=list(FEATURE_COLUMNS),
            holdout_start=test["played_at"].iloc[0].to_pydatetime(),
            patch_tag=patch_version,
            train_rows=len(train),
        )
        now = self.clock()
        name = f"{game.lower()}/{patch_version}_{type(best_model).__name__.lower()}_{now:%Y%m%d%H%M%S}.joblib"
        _, _digest = save_model(bundle, self.models_dir, name)

        previous = self.repo.get_active_model(game)
        version = self.repo.save_model_version(
            ModelVersion(
                patch_id=patch.patch_id,
                algorithm=best_name,
                accuracy=round(best_metrics["accuracy"], 4),
                f1_score=round(best_metrics["f1"], 4),
                auc_roc=round(best_metrics["auc_roc"], 4),
                trained_at=now,
                is_active=False,
                artifact_path=name,
            )
        )
        self.repo.activate_model(version)

        resolved = 0
        if previous is not None:
            for event in self.repo.pending_drift_events(previous.model_id):
                event.retrained_model_id = version.model_id
                event.accuracy_after = round(best_metrics["accuracy"], 4)
                resolved += 1
            self.repo.session.flush()

        return RetrainResult(
            model_id=version.model_id,
            algorithm=best_name,
            patch_version=patch_version,
            metrics={k: round(v, 4) for k, v in best_metrics.items()},
            meets_quality_thresholds=meets_quality_thresholds(best_metrics),
            train_rows=len(train),
            test_rows=len(test),
            window=window_kind,
            candidates={n: {k: round(v, 4) for k, v in m.items()} for n, (_, m) in candidates.items()},
            resolved_drift_events=resolved,
        )
