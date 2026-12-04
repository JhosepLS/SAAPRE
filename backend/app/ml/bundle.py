"""ModelBundle: lo que se guarda en disco junto con el modelo entrenado (RNF-03)."""

from dataclasses import dataclass
from datetime import datetime

from app.ml.models.base import MLModel


@dataclass
class ModelBundle:
    model: MLModel
    feature_names: list[str]
    holdout_start: datetime  # primera partida NO usada para entrenar: desde aquí se vigila el drift
    patch_tag: str
    train_rows: int
