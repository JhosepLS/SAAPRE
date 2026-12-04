"""Preprocessor: limpieza, normalización y variables predictoras (RF-03).

Flujo: `clean` (descarta partidas no comparables) → `normalize` (métricas por minuto y
puntaje de desempeño) → `build_features` (promedios de las partidas anteriores del jugador).

Las variables predictoras de una partida usan SOLO partidas anteriores del mismo jugador
(desplazamiento de una posición), de modo que el modelo nunca ve información de la partida
que intenta predecir.
"""

from collections.abc import Sequence
from typing import Any

import pandas as pd

SUMMONERS_RIFT_QUEUES = {400, 420, 430, 440, 490}  # normal/clasificatoria en la Grieta del Invocador
MIN_DURATION_SEC = 300  # por debajo de 5 minutos se considera remake
ROLLING_WINDOW = 5  # partidas previas que resumen la «forma» reciente del jugador
KDA_CAP = 15.0  # evita que una partida con 0 muertes distorsione los promedios

FEATURE_COLUMNS = ["kda_avg", "dpm_avg", "deaths_pm_avg", "score_avg", "winrate_avg"]
REQUIRED_RAW = ["external_match_id", "played_at", "duration_sec", "kills", "deaths", "assists", "damage_dealt", "win"]

# Pesos del puntaje de desempeño (heurística de línea base, documentada en docs/pruebas).
SCORE_WEIGHTS = {"kda": 0.4, "damage_per_min": 0.3, "kill_participation": 0.3}
SCORE_REFERENCE = {"kda": 6.0, "damage_per_min": 1000.0}


def compute_kda(kills: int, deaths: int, assists: int) -> float:
    """KDA = (kills + assists) / deaths; con 0 muertes se divide entre 1."""
    return round((kills + assists) / max(deaths, 1), 2)


def performance_score(kda: float, damage_per_min: float, kill_participation: float) -> float:
    """Puntaje en [0, 1]: combinación acotada de KDA, daño por minuto y participación en muertes."""
    value = (
        SCORE_WEIGHTS["kda"] * min(kda / SCORE_REFERENCE["kda"], 1.0)
        + SCORE_WEIGHTS["damage_per_min"] * min(damage_per_min / SCORE_REFERENCE["damage_per_min"], 1.0)
        + SCORE_WEIGHTS["kill_participation"] * min(kill_participation, 1.0)
    )
    return round(max(0.0, value), 4)


class Preprocessor:
    def clean(self, raw_matches: Sequence[dict[str, Any]]) -> pd.DataFrame:
        """Elimina duplicados, remakes, colas distintas a la Grieta y registros incompletos."""
        frame = pd.DataFrame(list(raw_matches))
        if frame.empty:
            return pd.DataFrame(columns=REQUIRED_RAW)
        missing = [c for c in REQUIRED_RAW if c not in frame.columns]
        if missing:
            raise ValueError(f"Faltan columnas en los datos crudos: {missing}")
        frame = frame.drop_duplicates("external_match_id")
        if "queue_id" in frame.columns:
            known = frame["queue_id"].notna()
            frame = frame[~known | frame["queue_id"].isin(SUMMONERS_RIFT_QUEUES)]
        frame = frame.dropna(subset=REQUIRED_RAW)
        frame = frame[frame["duration_sec"] >= MIN_DURATION_SEC]
        numeric = ["kills", "deaths", "assists", "damage_dealt"]
        frame = frame[(frame[numeric] >= 0).all(axis=1)]
        return frame.sort_values("played_at").reset_index(drop=True)

    def normalize(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Agrega KDA, daño y muertes por minuto y el puntaje de desempeño."""
        out = frame.copy()
        if out.empty:
            return out
        minutes = out["duration_sec"] / 60.0
        out["kda"] = ((out["kills"] + out["assists"]) / out["deaths"].clip(lower=1)).round(2)
        out["damage_per_min"] = out["damage_dealt"].astype(float) / minutes
        out["deaths_per_min"] = out["deaths"] / minutes
        if "team_kills" in out.columns:
            participation = (out["kills"] + out["assists"]) / out["team_kills"].where(out["team_kills"] > 0)
            out["kill_participation"] = participation.fillna(0.0).clip(upper=1.0)
            out["performance_score"] = [
                performance_score(k, d, p)
                for k, d, p in zip(out["kda"], out["damage_per_min"], out["kill_participation"], strict=True)
            ]
        # Si no hay team_kills (filas ya guardadas) se conserva el puntaje persistido.
        return out

    def frame_from_rows(self, rows: Sequence[dict[str, Any]]) -> pd.DataFrame:
        """Convierte filas leídas de la base de datos en el DataFrame normalizado."""
        return self.normalize(pd.DataFrame(list(rows)))

    @staticmethod
    def _rolling_inputs(frame: pd.DataFrame) -> pd.DataFrame:
        base = pd.DataFrame(
            {
                "kda_avg": frame["kda"].astype(float).clip(upper=KDA_CAP),
                "dpm_avg": frame["damage_per_min"].astype(float),
                "deaths_pm_avg": frame["deaths_per_min"].astype(float),
                "score_avg": frame["performance_score"].astype(float),
                "winrate_avg": frame["win"].astype(float),
            },
            index=frame.index,
        )
        return base

    def build_features(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Una fila por partida con la forma previa del jugador y la etiqueta `target` (victoria)."""
        if frame.empty:
            return pd.DataFrame(columns=[*FEATURE_COLUMNS, "target", "played_at"])
        ordered = frame.sort_values(["player_id", "played_at"]).reset_index(drop=True)
        inputs = self._rolling_inputs(ordered)
        inputs["player_id"] = ordered["player_id"]
        rolled = inputs.groupby("player_id")[FEATURE_COLUMNS].transform(
            lambda s: s.shift(1).rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).mean()
        )
        result = rolled.copy()
        result["target"] = ordered["win"].astype(int)
        result["played_at"] = ordered["played_at"]
        for column in ("player_id", "match_id", "patch_id"):
            if column in ordered.columns:
                result[column] = ordered[column]
        result = result.dropna(subset=FEATURE_COLUMNS)
        return result.sort_values("played_at").reset_index(drop=True)

    def latest_features(self, frame: pd.DataFrame) -> pd.DataFrame | None:
        """Variables para predecir la PRÓXIMA partida de un jugador; None si tiene pocas partidas."""
        if len(frame) < ROLLING_WINDOW:
            return None
        recent = frame.sort_values("played_at").tail(ROLLING_WINDOW)
        row = self._rolling_inputs(recent).mean().to_frame().T
        return row[FEATURE_COLUMNS]
