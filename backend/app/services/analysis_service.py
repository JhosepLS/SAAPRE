"""Consultas de análisis: desempeño actual, evolución por parche y recomendaciones (CU-02, CU-03, CU-04)."""

from collections import defaultdict
from typing import Any

from app.domain.models import Player
from app.persistence.repository import DataRepository, patch_sort_key
from app.services.prediction_service import PredictionService
from app.services.recommendation import PatchStats, Recommendation, build_recommendations


class NoDataError(Exception):
    pass


class PatchRangeError(Exception):
    pass


def aggregate(patch_id: int, patch_tag: str, rows: list[dict[str, Any]]) -> PatchStats:
    n = len(rows)
    kills = sum(r["kills"] for r in rows)
    assists = sum(r["assists"] for r in rows)
    deaths = sum(r["deaths"] for r in rows)
    minutes = sum(r["duration_sec"] for r in rows) / 60.0
    return PatchStats(
        patch_id=patch_id,
        patch_tag=patch_tag,
        matches=n,
        kda=round((kills + assists) / max(deaths, 1), 2),
        winrate=round(sum(r["win"] for r in rows) / n, 4),
        performance_score=round(sum(r["performance_score"] for r in rows) / n, 4),
        damage_per_min=round(sum(r["damage_dealt"] for r in rows) / minutes, 1) if minutes else 0.0,
        deaths_per_min=round(deaths / minutes, 4) if minutes else 0.0,
    )


class AnalysisService:
    def __init__(self, repo: DataRepository, predictions: PredictionService):
        self.repo = repo
        self.predictions = predictions

    def _stats_by_patch(self, player: Player) -> list[PatchStats]:
        rows = self.repo.metric_rows(player.game, player.player_id)
        if not rows:
            raise NoDataError("Este jugador aún no tiene partidas. Sincroniza primero.")
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        tags: dict[int, str] = {}
        for row in rows:
            grouped[row["patch_id"]].append(row)
            tags[row["patch_id"]] = row["patch_tag"]
        stats = [aggregate(pid, tags[pid], items) for pid, items in grouped.items()]
        return sorted(stats, key=lambda s: patch_sort_key(s.patch_tag))

    def analysis(self, player: Player) -> tuple[PatchStats, float | None]:
        stats = self._stats_by_patch(player)
        prediction = self.predictions.predict(player, persist=False)
        return stats[-1], (None if prediction is None else float(prediction.win_probability))

    def evolution(self, player: Player, from_patch: int, to_patch: int) -> list[PatchStats]:
        first, last = self.repo.get_patch(from_patch), self.repo.get_patch(to_patch)
        if first is None or last is None or first.game != player.game or last.game != player.game:
            raise PatchRangeError("Los parches indicados no existen para este juego.")
        low, high = sorted((patch_sort_key(first.version_tag), patch_sort_key(last.version_tag)))
        return [s for s in self._stats_by_patch(player) if low <= patch_sort_key(s.patch_tag) <= high]

    def recommendations(self, player: Player) -> list[Recommendation]:
        stats = self._stats_by_patch(player)
        current, previous = stats[-1], (stats[-2] if len(stats) > 1 else None)
        prediction = self.predictions.predict(player, persist=False)
        probability = None if prediction is None else float(prediction.win_probability)
        return build_recommendations(current, previous, probability)
