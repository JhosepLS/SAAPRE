from pydantic import BaseModel, Field

from app.schemas.common import Game, StrictInput


class AnalysisOut(BaseModel):
    player_id: int
    patch_version: str
    matches_analyzed: int
    kda: float
    winrate: float = Field(ge=0, le=1)
    performance_score: float = Field(ge=0, le=1)
    damage_per_min: float
    deaths_per_min: float
    win_probability: float | None = Field(default=None, ge=0, le=1)  # None: aún no hay modelo o historial


class PatchMetricOut(BaseModel):
    patch_version: str
    matches: int
    kda: float
    winrate: float
    performance_score: float
    damage_per_min: float


class RecommendationOut(BaseModel):
    rec_type: str
    description: str
    patch_version: str


class PatchOut(BaseModel):
    patch_id: int
    version_tag: str


class AdminCollectRequest(StrictInput):
    game: Game
    player_id: int = Field(ge=1)
    count: int = Field(default=50, ge=1, le=100)
    # Cola de Riot a recolectar (420 = clasificatoria solo/dúo). None: todas las colas.
    queue: int | None = Field(default=420, ge=1, le=9999)


class AdminRetrainRequest(StrictInput):
    game: Game
    patch_version: str = Field(min_length=1, max_length=20, pattern=r"^[0-9]+(\.[0-9]+)*$")


class CollectOut(BaseModel):
    fetched: int
    discarded: int
    new_matches: int
    drift_detected: list[str]


class RetrainOut(BaseModel):
    model_id: int
    algorithm: str
    patch_version: str
    accuracy: float
    f1_score: float
    auc_roc: float
    meets_quality_thresholds: bool
    train_rows: int
    test_rows: int
    window: str
    resolved_drift_events: int
