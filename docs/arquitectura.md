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
│   │   ├── services/         PredictionService, DriftMonitor, Recommendation
│   │   ├── ml/               models/ (MLModel y 3 algoritmos), drift/ (ADWIN, DDM), retraining/,
│   │   │                     evaluation.py (RQ), artifacts.py (carga segura de modelos)
│   │   ├── pipeline/         collectors/ (Riot, FACEIT), preprocessing/, rate_limiter.py
│   │   ├── persistence/      database.py y DataRepository
│   │   ├── domain/           Entidades = tablas del ER (Figura 14)
│   │   └── core/             config.py (secretos) y security.py (cabeceras, límites, autenticación)
│   └── tests/
├── frontend/                 Dashboard React + TypeScript (Vite)
│   └── src/{components, pages, services}
├── infra/db/                 Roles de PostgreSQL con mínimo privilegio
├── docs/                     Seguridad, arquitectura, diagramas y trazabilidad
├── scripts/                  init-repo.ps1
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

## Pendiente para las siguientes semanas

Migraciones con Alembic, implementación de los colectores y del preprocesamiento, entrenamiento
inicial (CU-12), orquestación del reentrenamiento (CU-10/11) y visualizaciones del dashboard.
