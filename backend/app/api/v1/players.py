"""CU-01 Vincular cuenta de jugador (RF-10) y recolección a demanda (RF-01)."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import get_collectors, get_player_or_404, get_prediction_service, get_repo, get_sync_guard
from app.api.v1.common import HANDLED_ERRORS, http_error
from app.core.config import Settings
from app.core.security import get_settings
from app.domain.models import Player
from app.persistence.repository import DataRepository
from app.pipeline.collectors.provider import RiotCollectorProvider
from app.schemas.common import Game
from app.schemas.player import AccountLinkRequest, MatchOut, PlayerOut, PlayerSummaryOut, SyncOut
from app.services.collection_service import CollectionService, CooldownGuard, UnsupportedGameError
from app.services.drift_service import DriftService
from app.services.prediction_service import PredictionService

router = APIRouter(prefix="/players", tags=["jugadores"])


@router.get("", response_model=list[PlayerSummaryOut])
def list_players(game: Game = Query(), repo: DataRepository = Depends(get_repo)) -> list[PlayerSummaryOut]:
    """Cuentas ya vinculadas del juego, con cuántas partidas tiene guardadas cada una."""
    return [
        PlayerSummaryOut(
            player_id=p.player_id,
            game=p.game,
            nickname=p.nickname,
            region=p.region,
            matches=count,
            last_match_at=last,
        )
        for p, count, last in repo.list_players(game)
    ]


@router.get("/{player_id}/matches", response_model=list[MatchOut])
def list_matches(
    limit: int = Query(default=10, ge=1, le=50),
    player: Player = Depends(get_player_or_404),
    repo: DataRepository = Depends(get_repo),
) -> list[MatchOut]:
    """Últimas partidas analizadas del jugador (solo sus propias cifras; RNF-07)."""
    return [
        MatchOut(
            played_at=match.played_at,
            patch_version=patch.version_tag,
            win=bool(metric.win),
            kills=metric.kills or 0,
            deaths=metric.deaths or 0,
            assists=metric.assists or 0,
            kda=float(metric.kda or 0),
            performance_score=float(metric.performance_score or 0),
            duration_sec=match.duration_sec,
        )
        for metric, match, patch in repo.recent_matches(player.player_id, limit)
    ]


@router.post("", response_model=PlayerOut, status_code=201)
def link_account(
    payload: AccountLinkRequest,
    response: Response,
    repo: DataRepository = Depends(get_repo),
    providers: RiotCollectorProvider = Depends(get_collectors),
) -> PlayerOut:
    try:
        if payload.game != "LOL":  # evita pedir colector cuando el juego aún no es compatible
            raise UnsupportedGameError("El soporte de CS2 (FACEIT) aún no está disponible.")
        service = CollectionService(repo, providers.for_routing(payload.region))
        player, created = service.link_account(payload.game, payload.nickname)
    except HANDLED_ERRORS as exc:
        repo.session.rollback()
        raise http_error(exc) from exc
    repo.session.commit()
    if not created:
        response.status_code = status.HTTP_200_OK
    return PlayerOut(player_id=player.player_id, game=player.game, nickname=player.nickname, region=player.region)


@router.post("/{player_id}/sync", response_model=SyncOut)
def sync_player(
    player: Player = Depends(get_player_or_404),
    repo: DataRepository = Depends(get_repo),
    providers: RiotCollectorProvider = Depends(get_collectors),
    guard: CooldownGuard = Depends(get_sync_guard),
    predictions: PredictionService = Depends(get_prediction_service),
    settings: Settings = Depends(get_settings),
) -> SyncOut:
    """Descarga las últimas partidas del jugador. Tiene enfriamiento por cuenta para cuidar el límite de Riot."""
    wait = guard.remaining(player.player_id)
    if wait > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Ya se actualizó esta cuenta hace poco. Espera {int(wait) + 1} s.",
            headers={"Retry-After": str(int(wait) + 1)},
        )
    try:
        collector = providers.for_routing(player.region or "americas")
        result = CollectionService(repo, collector).sync_player(player, limit=settings.sync_max_matches)
        drift: list[str] = []
        if result.new_matches:
            repo.session.flush()
            predictions.predict(player, persist=True)
            drift = DriftService(repo, predictions).evaluate(player.game).detected
    except HANDLED_ERRORS as exc:
        repo.session.rollback()
        raise http_error(exc) from exc
    repo.session.commit()
    guard.mark(player.player_id)
    return SyncOut(
        fetched=result.fetched, discarded=result.discarded, new_matches=result.new_matches, drift_detected=drift
    )
