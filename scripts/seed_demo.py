"""Datos SINTÉTICOS para ensayar la UI sin clave de Riot. NO son partidas reales.

Uso (desde la raíz del repositorio):
    backend\\.venv\\Scripts\\python scripts\\seed_demo.py --synthetic     # genera y entrena
    backend\\.venv\\Scripts\\python scripts\\seed_demo.py --purge         # borra todo lo sintético

Crea 3 cuentas «DEMO-SINTETICO#000N» con partidas en 4 parches de ensayo. En el último parche se
invierte la relación entre la forma del jugador y la victoria para simular un cambio de meta: así
se ejercita el ciclo real del sistema (entrenar → vigilar con ADWIN/DDM → registrar drift →
reentrenar). Las métricas que se obtengan son las que salgan; no se fija ningún resultado.

Nunca se mezcla con datos reales: si la base tiene cuentas reales, el script se niega a sembrar,
y scripts/collect_demo.py se niega a recolectar mientras existan datos sintéticos.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):  # tildes y símbolos en la consola de Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import delete, select  # noqa: E402

from app.core.config import get_default_settings  # noqa: E402
from app.domain.models import (  # noqa: E402
    DriftEvent,
    Match,
    ModelVersion,
    PatchVersion,
    PerformanceMetric,
    Player,
    Prediction,
)
from app.ml.retraining.manager import RetrainingManager  # noqa: E402
from app.persistence.database import build_engine, build_session_factory  # noqa: E402
from app.persistence.repository import DataRepository  # noqa: E402
from app.pipeline.preprocessing.preprocessor import Preprocessor  # noqa: E402
from app.services.demo_data import (  # noqa: E402
    SYNTHETIC_EXTERNAL_PREFIX,
    SYNTHETIC_MATCH_PREFIX,
    SYNTHETIC_PREFIX,
)
from app.services.drift_service import DriftService  # noqa: E402
from app.services.prediction_service import PredictionService  # noqa: E402

BANNER = "*** DATOS SINTÉTICOS DE ENSAYO: no son partidas reales de League of Legends ***"
PATCHES = ("14.18", "14.19", "14.20", "14.21")  # etiquetas de ensayo
DRIFT_PATCH = "14.21"  # parche simulado con cambio de meta
PLAYERS = 3
MATCHES_PER_PATCH = 50
START = datetime(2024, 8, 1, 18, 0)


def synth_matches(rng: np.random.Generator, player_no: int, patch: str, start: datetime, form: float, flip: bool):
    """Partidas de un jugador en un parche, en el formato normalizado del colector de Riot."""
    rows = []
    for i in range(MATCHES_PER_PATCH):
        form = 0.9 * form + rng.normal(0, 0.5)
        kills = max(0, int(round(6 + 3 * form + rng.normal(0, 1))))
        deaths = max(0, int(round(5 - 2 * form + rng.normal(0, 1))))
        assists = max(0, int(round(7 + 2 * form + rng.normal(0, 1.5))))
        signal = form + rng.normal(0, 0.4)
        rows.append(
            {
                "external_match_id": f"{SYNTHETIC_MATCH_PREFIX}{patch.replace('.', '_')}_{player_no}_{i}",
                "played_at": start + timedelta(hours=6 * i + player_no),
                "duration_sec": int(rng.integers(1500, 2200)),
                "patch": patch,
                "queue_id": 420,
                "kills": kills,
                "deaths": deaths,
                "assists": assists,
                "damage_dealt": float(max(1000.0, 18000 + 5000 * form + rng.normal(0, 2000))),
                "team_kills": max(kills, int(rng.integers(18, 35))),
                "win": bool(signal < 0) if flip else bool(signal > 0),
            }
        )
    return rows, form


def purge(session, settings) -> None:
    repo = DataRepository(session)
    real = repo.count_players("LOL", synthetic=False)
    synthetic_ids = list(
        session.scalars(select(Player.player_id).where(Player.external_id.startswith(SYNTHETIC_EXTERNAL_PREFIX)))
    )
    if not synthetic_ids:
        print("No hay datos sintéticos que borrar.")
        return
    session.execute(delete(Prediction).where(Prediction.player_id.in_(synthetic_ids)))
    session.execute(delete(PerformanceMetric).where(PerformanceMetric.player_id.in_(synthetic_ids)))
    session.execute(delete(Match).where(Match.external_match_id.startswith(SYNTHETIC_MATCH_PREFIX)))
    if real == 0:
        # Sin cuentas reales, todos los modelos se entrenaron con datos sintéticos: se eliminan también.
        models = list(session.scalars(select(ModelVersion)))
        session.execute(delete(Prediction))
        session.execute(delete(DriftEvent))
        for model in models:
            for suffix in ("", ".sha256"):
                artifact = settings.models_dir / f"{model.artifact_path}{suffix}"
                if model.artifact_path and artifact.is_file():
                    artifact.unlink()
        session.execute(delete(ModelVersion))
    else:
        print("Aviso: hay cuentas reales; se conservan los modelos existentes. Reentrena con collect_demo.py.")
    session.execute(delete(Player).where(Player.player_id.in_(synthetic_ids)))
    used = select(Match.patch_id).union(select(ModelVersion.patch_id), select(DriftEvent.patch_id))
    session.execute(delete(PatchVersion).where(PatchVersion.patch_id.not_in(used)))
    session.commit()
    print(f"Datos sintéticos borrados ({len(synthetic_ids)} cuentas).")


def seed(session, settings, seed_value: int) -> int:
    repo = DataRepository(session)
    if repo.count_players("LOL", synthetic=False) > 0:
        print("La base ya tiene cuentas REALES. Para no mezclar datos, no se generan datos sintéticos.")
        return 2
    if repo.count_players("LOL", synthetic=True) > 0:
        print("Ya existen datos sintéticos. Usa --purge (o --reset) si quieres regenerarlos.")
        return 0

    rng = np.random.default_rng(seed_value)
    pre = Preprocessor()
    players = [
        repo.add_player(
            Player(
                external_id=f"{SYNTHETIC_EXTERNAL_PREFIX}{n:04d}",
                game="LOL",
                nickname=f"{SYNTHETIC_PREFIX}{n:04d}",
                region="americas",
            )
        )
        for n in range(1, PLAYERS + 1)
    ]
    forms = {p.player_id: 0.0 for p in players}

    def load_patch(index: int, patch: str) -> None:
        start = START + timedelta(days=14 * index)
        for no, player in enumerate(players, start=1):
            raw, forms[player.player_id] = synth_matches(
                rng, no, patch, start, forms[player.player_id], flip=patch == DRIFT_PATCH
            )
            frame = pre.normalize(pre.clean(raw))
            repo.save_matches(player, frame.to_dict("records"))
        session.commit()
        print(f"  parche {patch}: {PLAYERS * MATCHES_PER_PATCH} partidas sintéticas")

    print("Generando partidas …")
    for index, patch in enumerate(PATCHES[:-1]):
        load_patch(index, patch)

    manager = RetrainingManager(repo, settings.models_dir, settings.random_seed)
    first = manager.retrain("LOL", PATCHES[-2])
    session.commit()
    print(f"Modelo v1 ({first.algorithm}, parche {PATCHES[-2]}): {fmt(first.metrics)}")

    load_patch(len(PATCHES) - 1, DRIFT_PATCH)
    report = DriftService(repo, PredictionService(repo, settings.models_dir)).evaluate("LOL")
    session.commit()
    print(f"Vigilancia ADWIN/DDM sobre {report.evaluated} partidas: alertas {', '.join(report.detected) or 'ninguna'}")

    second = manager.retrain("LOL", DRIFT_PATCH)
    session.commit()
    print(f"Modelo v2 ({second.algorithm}, parche {DRIFT_PATCH}): {fmt(second.metrics)}")
    print(f"Eventos de drift resueltos por el reentrenamiento: {second.resolved_drift_events}")
    verdict = "cumple" if second.meets_quality_thresholds else "NO cumple"
    print(f"Umbrales de calidad (acc/F1 ≥ 0.75, AUC ≥ 0.80): el modelo activo {verdict}.")
    return 0


def fmt(m: dict[str, float]) -> str:
    return f"acc {m['accuracy']:.3f} · F1 {m['f1']:.3f} · AUC {m['auc_roc']:.3f}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Datos SINTÉTICOS para ensayar el dashboard sin clave de Riot.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--synthetic", action="store_true", help="genera datos sintéticos y entrena")
    group.add_argument("--purge", action="store_true", help="borra los datos sintéticos")
    group.add_argument("--reset", action="store_true", help="borra y vuelve a generar los datos sintéticos")
    parser.add_argument("--seed", type=int, default=2024, help="semilla del generador")
    args = parser.parse_args()

    settings = get_default_settings()
    if settings.database_url is None:
        print("Falta SAAPRE_DATABASE_URL en .env. Ejecuta scripts\\setup.ps1 primero.")
        return 2
    print(BANNER)
    factory = build_session_factory(build_engine(settings))
    with factory() as session:
        if args.purge or args.reset:
            purge(session, settings)
        if args.synthetic or args.reset:
            code = seed(session, settings, args.seed)
            print(BANNER)
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
