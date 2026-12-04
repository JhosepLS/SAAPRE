"""Genera docs/pruebas/CATALOGO_DE_PRUEBAS.md a partir de las pruebas reales (backend y frontend).

Uso (desde la raíz del repositorio):  python scripts/gen_catalogo_pruebas.py
Así el catálogo nunca se desactualiza respecto del código.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_TESTS = ROOT / "backend" / "tests"
FRONTEND_TESTS = ROOT / "frontend" / "src" / "__tests__"
OUT = ROOT / "docs" / "pruebas" / "CATALOGO_DE_PRUEBAS.md"

# Requisitos que verifica cada archivo de pruebas (trazabilidad prueba → requisito).
REQS = {
    "test_rate_limiter.py": "RNF-02",
    "test_riot_collector.py": "RF-01, RF-10, RNF-02, RNF-06",
    "test_pipeline.py": "RNF-02",
    "test_preprocessor.py": "RF-03",
    "test_repository.py": "RF-01, RNF-09",
    "test_recommendation.py": "RF-12",
    "test_retraining_drift.py": "RF-04, RF-05, RF-06, RF-09, RF-11, RNF-03, RNF-08, RQ-04, RQ-05, RQ-07",
    "test_ml.py": "RF-04, RF-05, RQ-01..03, RQ-04, RQ-05, RQ-07, RNF-03, RNF-08",
    "test_api_flow.py": "RF-01, RF-07, RF-10..14, RQ-06",
    "test_api_security.py": "RNF-09",
    "test_config.py": "RNF-06, RNF-09",
    "test_models_db.py": "RNF-03, RNF-07, RNF-09",
    "test_migrations.py": "RNF-03 (esquema de la Fig. 14)",
    "apiClient.test.ts": "RF-07, RNF-09",
    "AccountLinkForm.test.tsx": "RF-10",
    "PerformanceCharts.test.tsx": "RF-08",
    "AnalysisPage.test.tsx": "RF-08, RF-10, RF-12, RF-13",
    "ModelStatusPage.test.tsx": "RF-14",
}
LEVEL = {
    "test_rate_limiter.py": "Unitaria", "test_riot_collector.py": "Unitaria", "test_pipeline.py": "Unitaria",
    "test_preprocessor.py": "Unitaria", "test_repository.py": "Unitaria", "test_recommendation.py": "Unitaria",
    "test_ml.py": "Unitaria", "test_config.py": "Unitaria", "test_models_db.py": "Unitaria",
    "test_retraining_drift.py": "Integración", "test_api_flow.py": "Integración / sistema",
    "test_api_security.py": "Seguridad", "test_migrations.py": "Integración",
}


def humanize(name: str) -> str:
    return name.removeprefix("test_").replace("_", " ")


def backend_rows():
    for path in sorted(BACKEND_TESTS.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                doc = (ast.get_docstring(node) or "").splitlines()
                yield path.name, node.name, doc[0] if doc else humanize(node.name)


def frontend_rows():
    for path in sorted(FRONTEND_TESTS.glob("*.test.ts*")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'\bit(?:\.each\([^)]*\))?\(\s*"([^"]+)"', text):
            yield path.name, match.group(1)


def main() -> None:
    back = list(backend_rows())
    front = list(frontend_rows())
    lines = [
        "# Catálogo de pruebas",
        "",
        "Generado automáticamente por `scripts/gen_catalogo_pruebas.py`; no se edita a mano.",
        "",
        f"- Backend (pytest): **{len(back)}** funciones de prueba (algunas parametrizadas generan más casos).",
        f"- Frontend (Vitest): **{len(front)}** casos descritos.",
        "",
        "## Backend",
        "",
        "| Archivo | Nivel | Prueba | Qué verifica | Requisitos |",
        "|---------|-------|--------|--------------|------------|",
    ]
    for file, name, what in back:
        lines.append(f"| `{file}` | {LEVEL.get(file, '')} | `{name}` | {what} | {REQS.get(file, '')} |")
    lines += ["", "## Frontend", "", "| Archivo | Caso | Requisitos |", "|---------|------|------------|"]
    for file, title in front:
        lines.append(f"| `{file}` | {title} | {REQS.get(file, '')} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(back)} backend, {len(front)} frontend")


if __name__ == "__main__":
    main()
