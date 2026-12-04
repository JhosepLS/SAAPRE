# SAAPRE

**Sistema Adaptativo de Análisis Predictivo del Rendimiento.** Tesis de Ingeniería de Software
(Universidad La Salle, Arequipa): aprendizaje automático adaptativo con detección de *concept drift*
(ADWIN y DDM) para predecir el rendimiento de jugadores de League of Legends a partir de la API de
Riot Games. El soporte de Counter-Strike 2 (FACEIT) está en el código pero deshabilitado
(«próximamente»).

**Metodología:** CRISP-ML(Q) + Kanban. **Stack:** Python · FastAPI · SQLAlchemy · Alembic ·
PostgreSQL 16 · scikit-learn · XGBoost · River · React · TypeScript · Vite.

Estructura del código: [`docs/arquitectura.md`](docs/arquitectura.md). Seguridad: [`docs/SECURITY.md`](docs/SECURITY.md).

## Puesta en marcha

### Requisitos

| Herramienta | Versión | Para qué |
|---|---|---|
| Windows 10/11 con PowerShell 5.1+ | — | Los scripts `scripts\*.ps1` |
| [Python](https://www.python.org/downloads/) | 3.11 o superior (marca «Add python.exe to PATH») | Backend |
| [Node.js](https://nodejs.org/) | 22 o superior | Frontend |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | Reciente | PostgreSQL 16 |
| [Git](https://git-scm.com/download/win) | Reciente | Clonar el repositorio |

### Laptop nueva, paso a paso

```powershell
git clone https://github.com/JhosepLS/SAAPRE.git
cd SAAPRE
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

`setup.ps1` verifica los requisitos (y abre Docker Desktop si está cerrado), crea `.env` con contraseñas
aleatorias y te pide la clave de Riot **sin mostrarla** (Enter vacío = sin clave, para el modo sintético),
levanta PostgreSQL en `127.0.0.1:5433` y espera a que esté listo, crea `backend\.venv`, instala el backend,
aplica las migraciones (`alembic upgrade head` con el rol `saapre_migrator`) e instala el frontend (`npm ci`).
Se puede volver a ejecutar sin riesgo: conserva el `.env` y los datos.

Luego carga datos (ver más abajo) y arranca:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
```

`run.ps1` abre dos ventanas («SAAPRE API» en <http://localhost:8000/docs> y «SAAPRE dashboard» en
<http://localhost:5173>), comprueba `/api/v1/health` y abre el navegador. Para proyectar la demo con el
frontend compilado (más estable que el modo de desarrollo) usa `scripts\run.ps1 -Preview`.
Para detener todo, cierra esas dos ventanas; la base sigue en Docker (`docker compose stop` la apaga).

<details>
<summary>Equivalente manual (macOS / Linux o sin los scripts)</summary>

```bash
cp .env.example .env          # completa contraseñas y claves; el puerto de PostgreSQL es 5433
docker compose up -d db       # espera a que «docker compose ps» muestre (healthy)
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && alembic upgrade head
uvicorn app.main:app --port 8000          # en otra terminal:
cd frontend && npm ci && npm run dev      # http://localhost:5173
```
</details>

### Clave de Riot (vence cada 24 h)

1. Entra a <https://developer.riotgames.com> con tu cuenta de Riot.
2. En el panel, pulsa **Regenerate API Key** y copia la clave (`RGAPI-…`).
3. Ejecútalo y pégala cuando te la pida (no se muestra en pantalla):

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\set-riot-key.ps1
   ```

4. Reinicia el backend (cierra la ventana «SAAPRE API» y vuelve a ejecutar `scripts\run.ps1`).

La clave vive **solo** en `.env` (variable `SAAPRE_RIOT_API_KEY`), que está en `.gitignore`. Nunca la
escribas en código, scripts versionados ni mensajes de commit. Límites de la clave de desarrollo:
20 peticiones/s y 100 cada 2 minutos por región; el backend los respeta con un margen del 90 %.

### Cargar datos reales: `riot_ids.txt` y `collect_demo.py`

El modelo necesita al menos **40 partidas con variables completas** (cada cuenta pierde sus primeras 5,
que sirven para calcular la forma previa), y la vigilancia de drift necesita ≥ 40 partidas posteriores al
conjunto de prueba. Por eso conviene recolectar varias cuentas de ~100 partidas.

1. Copia la plantilla y escribe un Riot ID por línea (`Nombre#TAG`, `#` para comentarios). Opcionalmente
   agrega `;región` (`americas`, `europe`, `asia` o `sea`); si no, se infiere del TAG
   (EUW/EUNE → europe; NA1/BR1/LA1/LA2/LAN/LAS → americas; KR/JP1 → asia; OC1/OCE → sea; otro → americas).

   ```powershell
   copy riot_ids.example.txt riot_ids.txt
   notepad riot_ids.txt
   ```

   `riot_ids.txt` está en `.gitignore`: la lista de cuentas no se sube a GitHub.

2. Recolecta (hasta 100 partidas **clasificatorias solo/dúo**, cola 420, por cuenta) y reentrena:

   ```powershell
   backend\.venv\Scripts\python scripts\collect_demo.py
   ```

   Cada cuenta tarda unos 2 minutos por el límite de Riot. El script imprime el progreso, un resumen
   (partidas nuevas por cuenta y parches vistos), entrena con el parche más reciente si hay datos
   suficientes y muestra las métricas frente a los umbrales y la vigilancia de drift. Tolera cuentas
   inexistentes (404) y se detiene con un mensaje claro si la clave venció. Es **idempotente**: al volver a
   correrlo no duplica partidas ni vuelve a pedir el detalle de las ya guardadas.
   Opciones: `--count 50`, `--queue 0` (todas las colas de la Grieta), `--no-retrain`, `--retrain-only`,
   `--patch 16.1`.

   Mientras corre, evita usar «Actualizar partidas» en el dashboard: ambos comparten la misma clave y
   el limitador de cada proceso no conoce al otro.

### Modo sintético (ensayar la UI sin clave)

```powershell
backend\.venv\Scripts\python scripts\seed_demo.py --synthetic   # genera, entrena, detecta drift y reentrena
backend\.venv\Scripts\python scripts\seed_demo.py --purge       # borra todo lo sintético
```

Crea 3 cuentas **`DEMO-SINTETICO#0001…0003`** con partidas **inventadas** en cuatro parches de ensayo
(14.18 a 14.21) y simula un cambio de meta en el último para ejercitar el ciclo real del sistema
(entrenar → ADWIN/DDM → evento de drift → reentrenar). Los datos sintéticos se anuncian en la consola, en
el nickname y en el dashboard (insignia roja «Datos sintéticos de ensayo» y aviso en la página), y
**nunca se mezclan con datos reales**: `seed_demo.py` se niega si hay cuentas reales y `collect_demo.py`
se niega si hay datos sintéticos (bórralos antes con `--purge`). Las métricas que obtenga el modelo son
las que salgan; no se fija ningún resultado.

### Respaldos

```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup-db.ps1                       # → backups\saapre_AAAAMMDD_HHMMSS\
powershell -ExecutionPolicy Bypass -File scripts\restore-db.ps1                      # restaura el más reciente
powershell -ExecutionPolicy Bypass -File scripts\restore-db.ps1 -Path backups\saapre_20261204_101500
```

El respaldo incluye el volcado de PostgreSQL (`pg_dump` dentro del contenedor `db`) y una copia de
`backend\models\` (los `.joblib` y su suma SHA-256), porque `model_versions.artifact_path` apunta a esos
archivos. `backups\` está en `.gitignore`. Recomendado: haz un respaldo cuando la demo esté lista y
llévalo en una memoria USB.

### Guion de demo (5 minutos)

1. **Contexto (30 s).** Encabezado: parche vigente y modelo activo. Explica que el meta cambia con cada
   parche y que eso degrada los modelos estáticos (*concept drift*).
2. **Vincular (45 s).** En «Análisis de rendimiento», escribe un Riot ID, elige la región (se sugiere
   sola según el TAG) y pulsa **Analizar**. Muestra el selector de cuentas vinculadas.
3. **Actualizar (45 s).** Pulsa **Actualizar partidas**: descarga las últimas 20 partidas, las limpia
   (solo Grieta del Invocador, sin remakes) y vigila el drift. Si lo pulsas otra vez, el botón muestra la
   cuenta regresiva del enfriamiento (protege el límite de Riot).
4. **KPIs y gráficos (1 min).** KDA, winrate y performance score del parche vigente con su variación
   frente al anterior; probabilidad de victoria del modelo activo. Gráfico de líneas con la marca del
   parche vigente y barras de winrate por parche. Pestaña «Evolución por parche» para elegir un rango.
5. **Recomendaciones y partidas (45 s).** Tarjetas de recomendación del meta vigente y tabla de últimas
   partidas (solo cifras del jugador consultado, RNF-07).
6. **Estado del modelo (1 min 15 s).** Métricas del modelo activo frente a los umbrales (si no los
   cumple, la pantalla lo dice), accuracy por versión con la marca del drift, eventos registrados,
   accuracy antes → después, recuperación (meta ≥ 80 %) y detectores ADWIN · DDM.

### Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| «El puerto 5433 está ocupado» | Otro PostgreSQL usa ese puerto. Ciérralo, o cambia `5433` en `docker-compose.yml` **y** en las dos URL de `.env`. |
| La API o los scripts tardan ~20 s en cada consulta | `.env` usa `localhost` en las URL de la base: en Windows se intenta antes IPv6 (`::1`), que Docker no publica. Usa `127.0.0.1:5433` (`setup.ps1` lo corrige solo). |
| «Docker Desktop no responde» | Abre Docker Desktop, espera a «Engine running» y repite el script. |
| Error al conectar con la base tras regenerar `.env` | El volumen se creó con otras contraseñas: `docker compose down -v` (borra los datos; haz respaldo antes) y `scripts\setup.ps1`. |
| «Riot rechazó la solicitud… Avisa al administrador» (502; Riot respondió 401/403) | La clave venció (24 h). Renuévala con `scripts\set-riot-key.ps1` y reinicia el backend. |
| «La clave de la API de Riot no está configurada» (503) | `SAAPRE_RIOT_API_KEY` vacía en `.env`. Usa `scripts\set-riot-key.ps1`. |
| «Actualizar partidas (N s)» / 429 | Enfriamiento de 120 s por cuenta. Espera la cuenta regresiva. |
| «Riot está limitando las solicitudes» (503) | Se agotó la cuota de 100 peticiones/2 min. Espera un par de minutos. |
| «Aún no hay un modelo entrenado» | Faltan datos: corre `scripts\collect_demo.py` (o `--retrain-only` si ya recolectaste). |
| «La API no responde» en el dashboard | El backend no está corriendo o falló al arrancar: mira la ventana «SAAPRE API». |
| Los puertos 8000 o 5173 están en uso | Ya hay otra copia corriendo; cierra sus ventanas. |

### Pendientes conocidos (TODO)

- **«Modelo estático vs. adaptativo» por parche** (Figura 19): requiere evaluar la versión v1 congelada
  sobre cada parche posterior y guardar ese resultado; hoy no se calcula, así que la UI muestra la
  accuracy de **cada versión** en su propio conjunto de prueba, con la marca de los eventos de drift.
- **Columna «Predicción» por partida** (Figura 18): el sistema guarda la predicción de la *próxima*
  partida (`predictions.match_id` vacío), no una predicción previa a cada partida jugada; la tabla de
  últimas partidas omite esa columna en vez de inventarla.
- Counter-Strike 2 (FACEIT): colector deshabilitado en la UI («próximamente»).

## Calidad y seguridad

- Backend (desde `backend\`): `ruff check . ; ruff format --check .` · `pytest -q` · `bandit -r app -c pyproject.toml`
- Frontend (desde `frontend\`): `npm run build` · `npm test`
- Dependencias: `pip-audit` · `npm audit`. Antes de cada commit: `pre-commit install` (incluye gitleaks).
- Las pruebas nunca llaman a la API real de Riot (usan un servidor simulado).
- Ética y privacidad (RNF-07): solo se guardan las cifras del jugador consultado en cada partida
  (kills, muertes, asistencias, daño, resultado); nunca nombres ni identificadores de los demás
  participantes, y el `puuid` interno no sale de la API.

## Flujo de trabajo

- Ramas: `main` (estable) y `feature/<tema>` por cada tarjeta del Kanban.
- Commits: [Conventional Commits](https://www.conventionalcommits.org/es/) (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- No se versionan documentos de Office, PDF, comprimidos, exportaciones PNG de los diagramas, respaldos,
  modelos entrenados ni `riot_ids.txt` (ver `.gitignore`). La matriz de trazabilidad y la tesis se
  mantienen fuera del repositorio.

## Documentación de la tesis

- Diagramas editables en [`docs/diagramas/`](docs/diagramas) (`.drawio`, ábrelos en draw.io); las
  exportaciones PNG se generan localmente y no se suben.
- Plan y catálogo de pruebas en [`docs/pruebas/`](docs/pruebas).
