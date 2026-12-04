"""RF-03: limpieza, normalización y variables predictoras."""

from datetime import datetime, timedelta

import pandas as pd
import pytest

from app.pipeline.preprocessing.preprocessor import (
    FEATURE_COLUMNS,
    ROLLING_WINDOW,
    Preprocessor,
    compute_kda,
    performance_score,
)

pytestmark = pytest.mark.unit
T0 = datetime(2026, 9, 1)


def raw(i, **over):
    row = {
        "external_match_id": f"LA1_{i}",
        "played_at": T0 + timedelta(hours=i),
        "duration_sec": 1800,
        "queue_id": 420,
        "kills": 5,
        "deaths": 2,
        "assists": 7,
        "damage_dealt": 18000.0,
        "team_kills": 20,
        "win": i % 2 == 0,
    }
    row.update(over)
    return row


def test_kda():
    assert compute_kda(9, 3, 11) == 6.67
    assert compute_kda(5, 0, 2) == 7.0


def test_puntaje_acotado_entre_0_y_1():
    assert performance_score(0, 0, 0) == 0.0
    assert performance_score(100, 99999, 5) == 1.0
    assert 0 < performance_score(3, 500, 0.5) < 1


def test_limpieza_descarta_registros_no_comparables():
    pre = Preprocessor()
    frame = pre.clean(
        [
            raw(1),
            raw(1),  # duplicado
            raw(2, queue_id=450),  # ARAM: otra cola
            raw(3, duration_sec=200),  # remake
            raw(4, kills=-1),  # dato inválido
            raw(5, damage_dealt=None),  # incompleto
            raw(6),
        ]
    )
    assert list(frame["external_match_id"]) == ["LA1_1", "LA1_6"]


def test_limpieza_ordena_cronologicamente_y_acepta_vacio():
    pre = Preprocessor()
    frame = pre.clean([raw(9), raw(1), raw(5)])
    assert list(frame["external_match_id"]) == ["LA1_1", "LA1_5", "LA1_9"]
    assert pre.clean([]).empty


def test_limpieza_exige_columnas():
    with pytest.raises(ValueError):
        Preprocessor().clean([{"external_match_id": "x"}])


def test_normalizacion_calcula_metricas_por_minuto():
    pre = Preprocessor()
    out = pre.normalize(pre.clean([raw(1)]))
    row = out.iloc[0]
    assert row["kda"] == 6.0
    assert row["damage_per_min"] == pytest.approx(600.0)
    assert row["deaths_per_min"] == pytest.approx(2 / 30)
    assert row["kill_participation"] == pytest.approx(12 / 20)
    assert 0 < row["performance_score"] < 1


def test_participacion_con_cero_muertes_del_equipo():
    pre = Preprocessor()
    out = pre.normalize(pre.clean([raw(1, team_kills=0)]))
    assert out.iloc[0]["kill_participation"] == 0.0


def _player_frame(n, player_id=1):
    pre = Preprocessor()
    frame = pre.normalize(pre.clean([raw(i, kills=i % 7, win=bool(i % 3)) for i in range(n)]))
    frame["player_id"] = player_id
    return pre, frame


def test_variables_usan_solo_partidas_anteriores():
    pre, frame = _player_frame(12)
    feats = pre.build_features(frame)
    assert len(feats) == 12 - ROLLING_WINDOW  # las primeras 5 no tienen historial completo
    # La primera fila con variables corresponde a la partida #5 y promedia las partidas 0-4.
    first = feats.iloc[0]
    expected_kda = frame.sort_values("played_at").iloc[:5]["kda"].clip(upper=15).mean()
    assert first["kda_avg"] == pytest.approx(expected_kda)
    assert first["target"] == int(frame.sort_values("played_at").iloc[5]["win"])


def test_no_hay_fuga_de_la_partida_objetivo():
    pre, frame = _player_frame(12)
    changed = frame.copy()
    last = changed["played_at"].idxmax()
    changed.loc[last, ["kills", "kda", "performance_score"]] = [99, 99.0, 1.0]
    a, b = pre.build_features(frame), pre.build_features(changed)
    # Cambiar la última partida solo puede afectar a filas posteriores: ninguna.
    pd.testing.assert_frame_equal(a[FEATURE_COLUMNS], b[FEATURE_COLUMNS])


def test_historial_separado_por_jugador():
    pre = Preprocessor()
    a, b = _player_frame(8, 1)[1], _player_frame(8, 2)[1]
    feats = pre.build_features(pd.concat([a, b], ignore_index=True))
    assert len(feats) == 2 * (8 - ROLLING_WINDOW)
    assert set(feats["player_id"]) == {1, 2}


def test_variables_para_la_proxima_partida():
    pre, frame = _player_frame(9)
    row = pre.latest_features(frame)
    assert list(row.columns) == FEATURE_COLUMNS and len(row) == 1
    assert pre.latest_features(frame.head(ROLLING_WINDOW - 1)) is None
    assert pre.build_features(pd.DataFrame()).empty
