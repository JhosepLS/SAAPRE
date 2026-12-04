"""Recolección masiva de partidas REALES para la demo de LoL y reentrenamiento del modelo.

Uso (desde la raíz del repositorio, con el entorno del backend):
    backend\\.venv\\Scripts\\python scripts\\collect_demo.py                 # lee riot_ids.txt
    backend\\.venv\\Scripts\\python scripts\\collect_demo.py --count 50 --no-retrain

Usa los servicios del backend directamente (no HTTP), así que no compite con el límite de /admin.
Respeta el limitador de Riot del backend (20/s y 100 cada 2 min, con margen del 90 %): con 100
partidas por cuenta, cada cuenta tarda ~2 minutos. Es idempotente: volver a correrlo no duplica
partidas y ni siquiera vuelve a pedir el detalle de las que ya están guardadas.

La clave de Riot se lee de .env (SAAPRE_RIOT_API_KEY); nunca se imprime.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):  # tildes y símbolos en la consola de Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_default_settings  # noqa: E402
from app.ml.evaluation import QUALITY_THRESHOLDS  # noqa: E402
from app.ml.retraining.manager import InsufficientDataError, PatchNotFoundError, RetrainingManager  # noqa: E402
from app.persistence.database import build_engine, build_session_factory  # noqa: E402
from app.persistence.repository import DataRepository, patch_sort_key  # noqa: E402
from app.pipeline.collectors.base import (  # noqa: E402
    ExternalAPIError,
    InvalidCredentialsError,
    MissingCredentialsError,
    PlayerNotFoundError,
    RateLimitedError,
)
from app.pipeline.collectors.provider import RiotCollectorProvider  # noqa: E402
from app.schemas.player import RIOT_ID  # noqa: E402
from app.services.collection_service import CollectionService  # noqa: E402
from app.services.drift_service import DriftService  # noqa: E402
from app.services.prediction_service import PredictionService  # noqa: E402

ROUTINGS = ("americas", "europe", "asia", "sea")
TAG_ROUTING = {
    "EUW": "europe",
    "EUW1": "europe",
    "EUNE": "europe",
    "EUN1": "europe",
    "TR1": "europe",
    "RU": "europe",
    "NA1": "americas",
    "BR1": "americas",
    "LA1": "americas",
    "LA2": "americas",
    "LAN": "americas",
    "LAS": "americas",
    "KR": "asia",
    "KR1": "asia",
    "JP1": "asia",
    "OC1": "sea",
    "OCE": "sea",
}


@dataclass
class Account:
    riot_id: str
    routing: str
    line: int


@dataclass
class Outcome:
    riot_id: str
    routing: str
    status: str = "ok"
    fetched: int = 0
    new_matches: int = 0
    discarded: int = 0
    patches: Counter = field(default_factory=Counter)


def infer_routing(tag: str) -> str:
    """Región de enrutamiento a partir del TAG; si no se reconoce, «americas»."""
    return TAG_ROUTING.get(tag.upper(), "americas")


def parse_accounts(path: Path) -> list[Account]:
    accounts, seen = [], set()
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        riot_id, _, region = (part.strip() for part in line.partition(";"))
        if not RIOT_ID.match(riot_id):
            print(f"  [línea {number}] «{riot_id}» no tiene el formato Nombre#TAG; se omite.")
            continue
        region = region.lower()
        if region and region not in ROUTINGS:
            print(f"  [línea {number}] región «{region}» desconocida; se infiere del TAG.")
            region = ""
        routing = region or infer_routing(riot_id.rpartition("#")[2])
        if riot_id.lower() in seen:
            continue
        seen.add(riot_id.lower())
        accounts.append(Account(riot_id=riot_id, routing=routing, line=number))
    return accounts


def collect(args: argparse.Namespace) -> int:
    settings = get_default_settings()
    if settings.database_url is None:
        print("Falta SAAPRE_DATABASE_URL en .env. Ejecuta scripts\\setup.ps1 primero.")
        return 2
    if settings.riot_api_key is None:
        print("Falta SAAPRE_RIOT_API_KEY en .env. Usa scripts\\set-riot-key.ps1 para pegarla.")
        return 2
    path = Path(args.file)
    if not path.is_file():
        print(f"No existe {path}. Copia riot_ids.example.txt como riot_ids.txt y escribe un Riot ID por línea.")
        return 2
    accounts = parse_accounts(path)
    if not accounts:
        print("riot_ids.txt no tiene cuentas válidas.")
        return 2

    factory = build_session_factory(build_engine(settings))
    providers = RiotCollectorProvider(settings)
    queue = args.queue or None

    with factory() as session:
        repo = DataRepository(session)
        if repo.count_players("LOL", synthetic=True) > 0:
            print(
                "La base contiene datos SINTÉTICOS de ensayo. No se mezclan con datos reales:\n"
                "  ejecuta antes  backend\\.venv\\Scripts\\python scripts\\seed_demo.py --purge"
            )
            return 2

    print(f"Recolectando hasta {args.count} partidas por cuenta (cola {queue or 'todas'}) de {len(accounts)} cuentas.")
    print("Límite de Riot: ~2 minutos por cada 100 partidas. Ctrl+C para detener (lo guardado se conserva).\n")
    outcomes: list[Outcome] = []
    started = time.monotonic()
    for index, account in enumerate(accounts, start=1):
        outcome = Outcome(account.riot_id, account.routing)
        outcomes.append(outcome)
        print(f"[{index}/{len(accounts)}] {account.riot_id} ({account.routing}) …", flush=True)
        with factory() as session:
            repo = DataRepository(session)
            try:
                service = CollectionService(repo, providers.for_routing(account.routing))
                player, created = service.link_account("LOL", account.riot_id)
                session.commit()
                result = service.sync_player(player, limit=args.count, queue=queue, skip_known=True)
                session.commit()
            except InvalidCredentialsError:
                session.rollback()
                print("  Riot rechazó la clave (401/403): probablemente venció. Renueva con scripts\\set-riot-key.ps1.")
                outcome.status = "clave rechazada"
                break
            except MissingCredentialsError:
                print("  Falta la clave de Riot en .env.")
                return 2
            except PlayerNotFoundError:
                session.rollback()
                print("  Riot no encuentra esa cuenta (404); se omite.")
                outcome.status = "no encontrada"
                continue
            except RateLimitedError:
                session.rollback()
                print("  Riot sigue limitando las peticiones (429); se omite esta cuenta por ahora.")
                outcome.status = "limitada (429)"
                continue
            except ExternalAPIError as exc:
                session.rollback()
                print(f"  Error de Riot ({exc.status_code}); se omite.")
                outcome.status = f"error {exc.status_code}"
                continue
            rows = repo.metric_rows("LOL", player.player_id)
            outcome.patches = Counter(r["patch_tag"] for r in rows)
            outcome.fetched, outcome.new_matches, outcome.discarded = (
                result.fetched,
                result.new_matches,
                result.discarded,
            )
            status = "nueva" if created else "ya vinculada"
            print(
                f"  cuenta {status}: {result.fetched} descargadas, {result.new_matches} nuevas, "
                f"{result.discarded} descartadas · total guardado {len(rows)}"
            )

    elapsed = time.monotonic() - started
    print(f"\nResumen ({elapsed / 60:.1f} min)")
    print(f"  {'Cuenta':<24}{'Región':<10}{'Estado':<18}{'Nuevas':>7}{'Total':>7}  Parches")
    all_patches: Counter = Counter()
    for o in outcomes:
        all_patches.update(o.patches)
        patches = ", ".join(f"{p}:{n}" for p, n in sorted(o.patches.items(), key=lambda kv: patch_sort_key(kv[0])))
        total = sum(o.patches.values())
        print(f"  {o.riot_id:<24}{o.routing:<10}{o.status:<18}{o.new_matches:>7}{total:>7}  {patches}")
    if all_patches:
        ordered = sorted(all_patches.items(), key=lambda kv: patch_sort_key(kv[0]))
        print("  Parches vistos: " + ", ".join(f"{p} ({n})" for p, n in ordered))

    if args.no_retrain:
        return 0
    if not any(o.new_matches for o in outcomes):
        print()
        print("No entraron partidas nuevas: no se reentrena (evita versiones duplicadas).")
        print("Usa --retrain-only para forzarlo.")
        return 0
    return retrain(factory, settings, args.patch)


def retrain(factory, settings, patch: str | None) -> int:
    with factory() as session:
        repo = DataRepository(session)
        patches = repo.list_patches("LOL")
        if not patches:
            print("\nNo hay partidas guardadas: no se puede entrenar.")
            return 1
        target = patch or patches[-1].version_tag
        print(f"\nReentrenando con el parche {target} …")
        try:
            result = RetrainingManager(repo, settings.models_dir, settings.random_seed).retrain("LOL", target)
        except (InsufficientDataError, PatchNotFoundError) as exc:
            session.rollback()
            print(f"  No se pudo entrenar: {exc}")
            print("  Agrega más cuentas a riot_ids.txt o sube --count (cada jugador pierde sus primeras 5 partidas).")
            return 1
        session.commit()
        print(f"  Modelo {result.algorithm} (model_id={result.model_id}) · ventana «{result.window}»")
        print(f"  Entrenamiento {result.train_rows} filas · prueba {result.test_rows} filas")
        for name, metrics in result.candidates.items():
            print(f"    {name:<22} acc {metrics['accuracy']:.3f}  F1 {metrics['f1']:.3f}  AUC {metrics['auc_roc']:.3f}")
        m = result.metrics
        print(
            f"  Elegido: acc {m['accuracy']:.3f} (≥ {QUALITY_THRESHOLDS['accuracy']}), "
            f"F1 {m['f1']:.3f} (≥ {QUALITY_THRESHOLDS['f1']}), "
            f"AUC {m['auc_roc']:.3f} (≥ {QUALITY_THRESHOLDS['auc_roc']})"
        )
        verdict = "CUMPLE" if result.meets_quality_thresholds else "NO CUMPLE"
        print(f"  Umbrales de calidad: {verdict}")
        if result.resolved_drift_events:
            print(f"  Eventos de drift resueltos por este reentrenamiento: {result.resolved_drift_events}")

        report = DriftService(repo, PredictionService(repo, settings.models_dir)).evaluate("LOL")
        session.commit()
        print(f"  Vigilancia de drift: {report.evaluated} partidas posteriores al holdout", end="")
        if report.evaluated < 40:
            print(" (se necesitan ≥ 40 para evaluar).")
        else:
            print(f"; detectores con alerta: {', '.join(report.detected) or 'ninguno'}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Recolección masiva de partidas reales de LoL para la demo.")
    parser.add_argument("--file", default=str(ROOT / "riot_ids.txt"), help="lista de Riot IDs (riot_ids.txt)")
    parser.add_argument("--count", type=int, default=100, help="partidas por cuenta (1-100, por defecto 100)")
    parser.add_argument("--queue", type=int, default=420, help="cola de Riot (420 = solo/dúo; 0 = todas)")
    parser.add_argument("--patch", help="parche para reentrenar (por defecto el más reciente)")
    parser.add_argument("--no-retrain", action="store_true", help="solo recolectar, sin reentrenar")
    parser.add_argument("--retrain-only", action="store_true", help="no recolectar; solo reentrenar")
    args = parser.parse_args()
    if not 1 <= args.count <= 100:
        parser.error("--count debe estar entre 1 y 100")
    if args.retrain_only:
        settings = get_default_settings()
        if settings.database_url is None:
            print("Falta SAAPRE_DATABASE_URL en .env.")
            return 2
        return retrain(build_session_factory(build_engine(settings)), settings, args.patch)
    try:
        return collect(args)
    except KeyboardInterrupt:
        print("\nInterrumpido. Las cuentas ya procesadas quedaron guardadas.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
