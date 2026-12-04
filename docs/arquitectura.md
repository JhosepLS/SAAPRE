# Arquitectura del código

## Decisión: monolito modular, no microservicios

El código se organiza **en capas y módulos**, como los microservicios de eBIZ (controlador → servicio →
repositorio → dominio, con configuración y seguridad comunes), pero se despliega como **un solo backend**.

Razones para esta tesis:

- Es un solo desarrollador y un solo caso de estudio: separar en varios servicios agrega despliegue,
  red y observabilidad que no aportan al objetivo (detectar drift y reentrenar).
- La latencia de consulta debe ser ≤ 2 s (RQ-06); una llamada interna entre módulos es más rápida y
  simple que una llamada HTTP entre servicios.
- El diagrama de despliegue (Figura 9) ya ubica la API, el motor de ML y el pipeline en un único nodo
  de aplicación.
- Los paquetes tienen **dependencias en un solo sentido** (Figura 7), así que separarlos después es
  directo: `app/pipeline` (recolección) y `app/ml` (entrenamiento) son los primeros candidatos.

De eBIZ sí se toma la separación de **consultas y comandos** (`-qry` / `-cmd`): las lecturas del
dashboard están en `api/v1/analysis.py` y `models.py`, y las operaciones que cambian el sistema
(recolectar, reentrenar) están aparte, en `api/v1/admin.py`, con autenticación.

## Mapa del repositorio

```
SAAPRE/
├── backend/                  API en Python / FastAPI
│   ├── app/
│   │   ├── api/v1/           Controladores (ApiController): analysis, models, players, admin, health
│   │   ├── schemas/          Esquemas Pydantic de entrada y salida (validación)
│   │   ├── services/         Analysis, Collection, Drift, Prediction, Recommendation, demo_data
│   │   ├── ml/               models/ (MLModel y 3 algoritmos), drift/ (ADWIN, DDM), retraining/,
│   │   │                     evaluation.py (RQ), artifacts.py (carga segura de modelos)
│   │   ├── pipeline/         collectors/ (Riot, FACEIT), preprocessing/, rate_limiter.py
│   │   ├── persistence/      database.py y DataRepository
│   │   ├── domain/           Entidades = tablas del ER (Figura 14)
│   │   └── core/             config.py (secretos) y security.py (cabeceras, límites, autenticación)
│   ├── migrations/           Alembic (rol saapre_migrator)
│   └── tests/
├── frontend/                 Dashboard React + TypeScript (Vite)
│   └── src/{components, pages, hooks, lib, services}
├── infra/db/                 Roles de PostgreSQL con mínimo privilegio
├── docs/                     Seguridad, arquitectura, diagramas y trazabilidad
├── scripts/                  setup/run/set-riot-key/backup-db/restore-db (.ps1),
│                             collect_demo.py (datos reales) y seed_demo.py (sintéticos)
└── .github/                  CI y Dependabot
```

## Correspondencia con los diagramas

| Diagrama | Dónde se refleja en el código |
|----------|-------------------------------|
| Figura 4 (capas) | `pipeline/` → `ml/` → `services/` + `api/` → `frontend/` |
| Figura 7 (paquetes) | Carpetas de `backend/app/` y `frontend/src/` con los mismos nombres |
| Figura 8 (componentes) | Un módulo por componente: Data Collector, Preprocessor, Drift Detector, etc. |
| Figuras 10–12 (clases) | Clases con el mismo nombre en `ml/`, `pipeline/`, `services/` y `domain/` |
| Figura 14 (ER) | `domain/models.py` (7 tablas; la prueba `test_models_db.py` lo verifica) |

## Endpoints (prefijo `/api/v1`)

| Método y ruta | Uso | Caso de uso |
|---|---|---|
| `GET /health` | Salud de la API | — |
| `GET /meta?game=LOL` | Parche vigente (el más reciente con partidas), modelo activo y aviso de datos sintéticos; nunca 404 | Encabezado |
| `GET /players?game=LOL` | Cuentas vinculadas con su número de partidas | CU-01 |
| `POST /players` | Vincular un Riot ID (`region`: americas · europe · asia · sea) | CU-01 |
| `POST /players/{id}/sync` | Descargar las últimas 20 partidas (enfriamiento de 120 s → 429 con `Retry-After`) | CU-06 |
| `GET /players/{id}/analysis?game=LOL` | KPIs del último parche del jugador y probabilidad de victoria | CU-02 |
| `GET /players/{id}/evolution?from_patch=&to_patch=` | Métricas por parche | CU-03 |
| `GET /players/{id}/recommendations` | Recomendaciones del meta vigente | CU-04 |
| `GET /players/{id}/matches?limit=10` | Últimas partidas (solo cifras del jugador) | CU-02 |
| `GET /patches?game=LOL` | Parches con datos | CU-03 |
| `GET /models/status?game=LOL` | Modelo activo y estado de drift (404 si aún no hay modelo) | CU-05 |
| `GET /models/history?game=LOL` | Versiones del modelo, eventos de drift y umbrales de calidad | CU-05 |
| `POST /admin/collect` | Recolectar hasta 100 partidas (cola 420 por defecto); exige `X-API-Key` | CU-06 |
| `POST /admin/retrain` | Entrenar, versionar y activar un modelo; exige `X-API-Key` | CU-10 / CU-12 |

Las recolecciones masivas de la demo se hacen con `scripts/collect_demo.py`, que usa los mismos
servicios directamente (sin HTTP) y por eso no compite con el límite de peticiones de `/admin`.
