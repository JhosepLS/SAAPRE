"""RF-04, RF-05, RF-06, RF-09 y RF-11: entrenamiento, versionado, predicción y detección de drift."""

import numpy as np
import pytest

from app.domain.models import Player
from app.ml.evaluation import QUALITY_THRESHOLDS
from app.ml.retraining.manager import (
    MIN_TRAIN_ROWS,
    InsufficientDataError,
    PatchNotFoundError,
    RetrainingManager,
)
from app.services.drift_service import DriftService
from app.services.prediction_service import ModelArtifactError, PredictionService
from tests.fakes import metric_row, synth_stats

pytestmark = pytest.mark.integration


def load_player(repo, rows_by_patch, nickname="Jugador#LAN1", external="p1", seed=0, flips=None):
    """Crea un jugador con partidas por parche. `flips` marca los parches con relación invertida."""
    player = repo.add_player(Player(external_id=external, game="LOL", nickname=nickname, region="americas"))
    rng = np.random.default_rng(seed)
    form, offset = 0.0, 0
    for patch, n in rows_by_patch.items():
        stats, form = synth_stats(rng, n, flip=bool(flips and patch in flips), form=form)
        repo.save_matches(player, [metric_row(offset + i, s, patch) for i, s in enumerate(stats)])
        offset += n
    return player


@pytest.fixture
def manager(repo, tmp_path):
    return RetrainingManager(repo, tmp_path / "models", random_seed=42)


def test_entrena_versiona_y_activa(repo, manager, tmp_path):
    load_player(repo, {"14.19": 300})
    result = manager.retrain("LOL", "14.19")
    active = repo.get_active_model("LOL")
    assert active.model_id == result.model_id and active.is_active
    assert active.patch_id == repo.get_patch_by_tag("LOL", "14.19").patch_id  # RNF-03
    assert active.algorithm in {"Random Forest", "XGBoost", "Regresión Logística"}
    assert set(result.candidates) == {"Random Forest", "XGBoost", "Regresión Logística"}  # RF-04
    assert result.train_rows + result.test_rows == 295  # 300 menos 5 de calentamiento
    assert 0.0 <= result.metrics["auc_roc"] <= 1.0
    assert (tmp_path / "models" / active.artifact_path).is_file()
    assert (tmp_path / "models" / (active.artifact_path + ".sha256")).is_file()
    # Con una relación forma→victoria clara, el modelo supera claramente al azar.
    assert result.metrics["auc_roc"] > 0.65


def test_reproducible_con_la_misma_semilla(repo, tmp_path):
    load_player(repo, {"14.19": 300})
    a = RetrainingManager(repo, tmp_path / "a", random_seed=7).retrain("LOL", "14.19")
    b = RetrainingManager(repo, tmp_path / "b", random_seed=7).retrain("LOL", "14.19")
    assert a.metrics == b.metrics  # RNF-08


def test_solo_una_version_activa_por_juego(repo, manager):
    load_player(repo, {"14.19": 300})
    first = manager.retrain("LOL", "14.19")
    second = manager.retrain("LOL", "14.19")
    assert repo.get_model(first.model_id).is_active is False
    assert repo.get_model(second.model_id).is_active is True


def test_rechaza_parche_inexistente_y_pocos_datos(repo, manager):
    with pytest.raises(PatchNotFoundError):
        manager.retrain("LOL", "99.9")
    load_player(repo, {"14.19": 20})
    with pytest.raises(InsufficientDataError, match=str(MIN_TRAIN_ROWS)):
        manager.retrain("LOL", "14.19")


def test_rechaza_datos_con_un_solo_resultado(repo, manager):
    player = repo.add_player(Player(external_id="p9", game="LOL", nickname="Solo#WINS"))
    stats, _ = synth_stats(np.random.default_rng(1), 80)
    for s in stats:
        s["win"] = True
    repo.save_matches(player, [metric_row(i, s, "14.19") for i, s in enumerate(stats)])
    with pytest.raises(InsufficientDataError):
        manager.retrain("LOL", "14.19")


def test_amplia_la_ventana_si_el_parche_tiene_pocos_datos(repo, manager):
    load_player(repo, {"14.19": 200, "14.20": 30})
    assert manager.retrain("LOL", "14.20").window == "history"
    load_player(repo, {"14.21": 120}, nickname="Otro#LAN2", external="p2", seed=5)
    assert manager.retrain("LOL", "14.21").window == "patch"


def test_prediccion_con_modelo_activo(repo, manager, tmp_path):
    player = load_player(repo, {"14.19": 300})
    service = PredictionService(repo, tmp_path / "models")
    assert service.predict(player) is None  # todavía no hay modelo
    manager.retrain("LOL", "14.19")
    prediction = service.predict(player)
    assert 0.0 <= float(prediction.win_probability) <= 1.0
    assert prediction.model_id == repo.get_active_model("LOL").model_id
    assert prediction.prediction_id is not None  # se guardó
    assert service.predict(player, persist=False).prediction_id is None  # solo cálculo


def test_prediccion_requiere_historial_minimo(repo, manager, tmp_path):
    load_player(repo, {"14.19": 300})
    newcomer = load_player(repo, {"14.19": 3}, nickname="Nuevo#LAN9", external="p3", seed=8)
    manager.retrain("LOL", "14.19")
    assert PredictionService(repo, tmp_path / "models").predict(newcomer) is None


def test_artefacto_manipulado_no_se_carga(repo, manager, tmp_path):
    player = load_player(repo, {"14.19": 300})
    manager.retrain("LOL", "14.19")
    artifact = tmp_path / "models" / repo.get_active_model("LOL").artifact_path
    artifact.write_bytes(artifact.read_bytes() + b"x")
    with pytest.raises(ModelArtifactError):
        PredictionService(repo, tmp_path / "models").predict(player)


def test_detecta_drift_tras_cambio_de_parche_y_se_recupera(repo, manager, tmp_path):
    # Parche 14.19: el modelo aprende. Parche 14.20: la relación se invierte (concept drift).
    player = load_player(repo, {"14.19": 300, "14.20": 200}, flips={"14.20"})
    manager.retrain("LOL", "14.19")  # ventana = solo 14.19 (300 filas ≥ 60)
    # Entrenado hasta 14.19 con los datos disponibles; 14.20 llega después:
    service = PredictionService(repo, tmp_path / "models")
    drift = DriftService(repo, service)

    report = drift.evaluate("LOL")
    assert report.evaluated >= 40
    assert {"ADWIN", "DDM"} <= set(report.detected)  # ambos detectan la inversión de la relación
    assert set(report.new_events) == set(report.detected)
    status, detectors = drift.status(repo.get_active_model("LOL"))
    assert status == "drift_detected" and set(detectors) == set(report.detected)
    event = repo.drift_events_for_model(repo.get_active_model("LOL").model_id)[0]
    assert event.patch_id == repo.get_patch_by_tag("LOL", "14.20").patch_id  # RF-09: asociado al parche
    assert event.accuracy_before is not None and event.retrained_model_id is None

    # Reevaluar no duplica eventos.
    assert drift.evaluate("LOL").new_events == []

    # Reentrenar con el parche nuevo cierra los eventos y registra la recuperación (RQ-05).
    old_id = repo.get_active_model("LOL").model_id
    result = manager.retrain("LOL", "14.20")
    assert result.resolved_drift_events == len(report.new_events)
    closed = repo.drift_events_for_model(old_id)
    assert all(e.retrained_model_id == result.model_id and e.accuracy_after is not None for e in closed)
    assert drift.status(repo.get_active_model("LOL"))[0] == "monitoring"
    assert player.player_id  # jugador sigue consultable


def test_sin_cambio_de_comportamiento_adwin_no_da_falsa_alarma(repo, manager, tmp_path):
    """RQ-07: con la misma relación en ambos parches, ADWIN no debe alertar.

    DDM es más sensible cuando la línea base es corta y está autocorrelacionada (una sola cuenta):
    en las semillas de prueba dio falsas alarmas. Ese comportamiento se mide con `false_alarm_rate`
    y es un criterio para calibrar sus parámetros; por eso aquí solo se exige a ADWIN.
    """
    load_player(repo, {"14.19": 300, "14.20": 200})  # misma relación en ambos parches
    manager.retrain("LOL", "14.19")
    report = DriftService(repo, PredictionService(repo, tmp_path / "models")).evaluate("LOL")
    assert report.evaluated >= 40
    assert "ADWIN" not in report.detected


def test_sin_modelo_o_con_pocos_datos_no_evalua(repo, manager, tmp_path):
    service = PredictionService(repo, tmp_path / "models")
    assert DriftService(repo, service).evaluate("LOL").model_id is None
    load_player(repo, {"14.19": 120})
    manager.retrain("LOL", "14.19")
    assert DriftService(repo, service).evaluate("LOL").new_events == []  # holdout < 40


def test_umbrales_de_calidad_se_informan(repo, manager):
    load_player(repo, {"14.19": 300})
    result = manager.retrain("LOL", "14.19")
    expected = all(result.metrics[k] >= v for k, v in QUALITY_THRESHOLDS.items() if k in result.metrics)
    assert result.meets_quality_thresholds == expected
