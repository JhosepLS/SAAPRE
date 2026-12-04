"""CU-02, CU-03 y CU-04: análisis, evolución por parche y recomendaciones (RF-07, RF-08, RF-12, RF-13)."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.api.deps import get_player_or_404, get_prediction_service, get_repo
from app.api.v1.common import HANDLED_ERRORS, http_error
from app.domain.models import Player
from app.persistence.repository import DataRepository
from app.schemas.analysis import AnalysisOut, PatchMetricOut, RecommendationOut
from app.schemas.common import Game
from app.services.analysis_service import AnalysisService
from app.services.prediction_service import PredictionService

router = APIRouter(prefix="/players/{player_id}", tags=["análisis"])

PlayerId = Path(ge=1)


def _service(repo: DataRepository, predictions: PredictionService) -> AnalysisService:
    return AnalysisService(repo, predictions)


@router.get("/analysis", response_model=AnalysisOut)
def get_analysis(
    player_id: int = PlayerId,
    game: Game = Query(),
    player: Player = Depends(get_player_or_404),
    repo: DataRepository = Depends(get_repo),
    predictions: PredictionService = Depends(get_prediction_service),
) -> AnalysisOut:
    if player.game != game:
        raise HTTPException(404, "Jugador no encontrado para ese juego.")
    try:
        stats, probability = _service(repo, predictions).analysis(player)
    except HANDLED_ERRORS as exc:
        raise http_error(exc) from exc
    return AnalysisOut(
        player_id=player.player_id,
        patch_version=stats.patch_tag,
        matches_analyzed=stats.matches,
        kda=stats.kda,
        winrate=stats.winrate,
        performance_score=stats.performance_score,
        damage_per_min=stats.damage_per_min,
        deaths_per_min=stats.deaths_per_min,
        win_probability=probability,
    )


@router.get("/evolution", response_model=list[PatchMetricOut])
def get_evolution(
    player_id: int = PlayerId,
    from_patch: int = Query(ge=1),
    to_patch: int = Query(ge=1),
    player: Player = Depends(get_player_or_404),
    repo: DataRepository = Depends(get_repo),
    predictions: PredictionService = Depends(get_prediction_service),
) -> list[PatchMetricOut]:
    try:
        stats = _service(repo, predictions).evolution(player, from_patch, to_patch)
    except HANDLED_ERRORS as exc:
        raise http_error(exc) from exc
    return [
        PatchMetricOut(
            patch_version=s.patch_tag,
            matches=s.matches,
            kda=s.kda,
            winrate=s.winrate,
            performance_score=s.performance_score,
            damage_per_min=s.damage_per_min,
        )
        for s in stats
    ]


@router.get("/recommendations", response_model=list[RecommendationOut])
def get_recommendations(
    player_id: int = PlayerId,
    player: Player = Depends(get_player_or_404),
    repo: DataRepository = Depends(get_repo),
    predictions: PredictionService = Depends(get_prediction_service),
) -> list[RecommendationOut]:
    try:
        recs = _service(repo, predictions).recommendations(player)
    except HANDLED_ERRORS as exc:
        raise http_error(exc) from exc
    tags = {p.patch_id: p.version_tag for p in repo.list_patches(player.game)}
    return [
        RecommendationOut(rec_type=r.rec_type, description=r.description, patch_version=tags[r.patch_id]) for r in recs
    ]
