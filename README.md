# SAAPRE

**Sistema Adaptativo de Análisis Predictivo del Rendimiento.** Tesis de Ingeniería de Software
(Universidad La Salle, Arequipa): aprendizaje automático adaptativo con detección de *concept drift*
(ADWIN y DDM) para predecir el rendimiento de jugadores de League of Legends y Counter-Strike 2 a
partir de las APIs de Riot Games y FACEIT.

**Metodología:** CRISP-ML(Q) + Kanban. **Stack:** Python · FastAPI · PostgreSQL · scikit-learn · River ·
React · TypeScript.

## Estructura

Ver [`docs/arquitectura.md`](docs/arquitectura.md). Resumen: `backend/` (API y ML), `frontend/` (dashboard),
`infra/` (base de datos), `docs/` (diagramas, seguridad y trazabilidad).

## Puesta en marcha

Requisitos: Python 3.11+, Node 22+, Docker (para PostgreSQL).

```powershell
# 1. Configuración (los secretos van en .env, que no se versiona)
powershell -ExecutionPolicy Bypass -File scripts\setup-env.ps1   # crea .env con contraseñas aleatorias y te pide la clave de Riot
# (alternativa manual: copy .env.example .env y completa los valores)

# 2. Base de datos (PostgreSQL con roles de mínimo privilegio)
docker compose up -d db

# 3. Backend
cd backend
python -m venv .venv ; .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head          # crea las tablas (usa el rol saapre_migrator)
pytest                        # pruebas (no usan la API real de Riot)
uvicorn app.main:app --reload # http://localhost:8000/docs

# 4. Frontend (en otra terminal)
cd frontend
npm ci
npm run dev                   # http://localhost:5173
```

> La clave de desarrollo de Riot **vence cada 24 h**: regenérala en <https://developer.riotgames.com>
> y actualiza `SAAPRE_RIOT_API_KEY`. Límites de Riot: 20 peticiones/s y 100 cada 2 minutos por región;
> el backend los respeta (con un margen del 90 %).

### Primer recorrido (League of Legends)

1. En el dashboard escribe tu Riot ID (`Nombre#TAG`) y pulsa **Vincular**, luego **Actualizar partidas**
   (descarga las últimas 20; hay un enfriamiento de 2 minutos por cuenta).
2. Para entrenar el primer modelo hacen falta ~45 partidas. Descarga más como administrador:

```powershell
$h = @{ "X-API-Key" = "<SAAPRE_ADMIN_API_KEY de tu .env>" }
$u = "http://localhost:8000/api/v1"
# 80 partidas ≈ 82 peticiones a Riot: caben en una ventana de 2 minutos
Invoke-RestMethod -Method Post "$u/admin/collect" -Headers $h -ContentType "application/json" -Body '{"game":"LOL","player_id":1,"count":80}'
Invoke-RestMethod "$u/patches?game=LOL"          # ver los parches disponibles
Invoke-RestMethod -Method Post "$u/admin/retrain" -Headers $h -ContentType "application/json" -Body '{"game":"LOL","patch_version":"<parche más reciente>"}'
```

3. Recarga el dashboard: aparecen la probabilidad de victoria y el estado del modelo. Counter-Strike 2 (FACEIT) está pendiente.

## Calidad y seguridad

- Estilo y análisis: `ruff check . && ruff format --check .` · `bandit -r app -c pyproject.toml`
- Pruebas: `pytest --cov` (backend) · `npm test` (frontend). Plan y catálogo en [`docs/pruebas/`](docs/pruebas)
- Dependencias: `pip-audit` · `npm audit`
- Antes de cada commit: `pip install pre-commit && pre-commit install` (incluye gitleaks)
- Decisiones de seguridad: [`docs/SECURITY.md`](docs/SECURITY.md)

## Flujo de trabajo

- Ramas: `main` (estable) y `feature/<tema>` por cada tarjeta del Kanban; se integran con Pull Request.
- Commits: [Conventional Commits](https://www.conventionalcommits.org/es/) (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Cada Pull Request enlaza el requisito que implementa (por ejemplo, `RF-05`) y actualiza
  `docs/trazabilidad/Trazabilidad_SAAPRE.xlsx`.

## Documentación de la tesis

- Diagramas editables en [`docs/diagramas/`](docs/diagramas) (`.drawio`, ábrelos en draw.io) y su exportación en PNG.
- Matriz de trazabilidad requisito → componente → caso de uso → código en [`docs/trazabilidad/`](docs/trazabilidad).
