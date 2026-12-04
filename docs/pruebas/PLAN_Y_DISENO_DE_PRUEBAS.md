# Plan y diseño de pruebas — SAAPRE (avance)

Alcance de este avance: **League of Legends con la API de Riot**. Counter-Strike 2 (FACEIT) queda fuera
hasta contar con la clave; el sistema lo rechaza con un 501 explícito y hay una prueba que lo verifica.

## 1. Objetivos

1. Comprobar que cada requisito (RF, RQ, RNF) implementado hace lo que dice, con evidencia automática.
2. Detectar regresiones en cada cambio (las pruebas corren en la integración continua).
3. Verificar los controles de seguridad de la API (RNF-09) y el respeto de los límites de Riot (RNF-02).
4. Medir las métricas de calidad que define la tesis (RQ-01 a RQ-07) con un método repetible.

## 2. Estrategia por niveles

| Nivel | Qué prueba | Herramienta | Datos | Cantidad |
|-------|-----------|-------------|-------|----------|
| Unitario | Funciones y clases aisladas: limitador de tasa, colector, preprocesamiento, reglas de recomendación, modelos, detectores | pytest | Valores construidos a mano | 77 |
| Integración | Varias capas juntas: repositorio + base de datos, entrenamiento + detección de drift, migraciones | pytest + SQLite en memoria | Partidas sintéticas | 36 |
| Sistema (API) | Flujo completo vía HTTP: vincular → sincronizar → analizar → entrenar → estado | pytest + `TestClient` + servidor Riot simulado | Servidor Riot simulado | (dentro de integración) |
| Seguridad | Autenticación, validación, límites, cabeceras, fugas de secretos | pytest | Entradas manipuladas | 14 |
| Frontend | Componentes y páginas contra una API simulada | Vitest + Testing Library | Respuestas simuladas | 31 |

Total actual: **127 pruebas de backend** (cobertura de líneas **97 %**) y **31 de frontend**.
Se pueden ejecutar por nivel: `pytest -m unit`, `pytest -m integration`, `pytest -m security`.

**Decisión clave: Riot siempre simulado.** Las pruebas automáticas nunca llaman a la API real
(`httpx.MockTransport`, ver `backend/tests/fakes.py`). Así son rápidas y deterministas, no gastan el límite de la
clave de desarrollo (que vence cada 24 h) y no exponen la clave. La verificación contra Riot real es una prueba
**manual** (sección 7).

## 3. Técnicas de diseño de casos

- **Partición de equivalencia:** entradas válidas e inválidas de Riot ID (`Nombre#TAG`), región, juego y parche.
- **Valores límite:** 20.ª y 21.ª petición en un segundo, 100.ª y 101.ª en dos minutos, `count` de 100 (tope de
  Match-V5) y 101, `player_id` 0 y 1, mínimo de 40 partidas para entrenar.
- **Tabla de decisión de errores de Riot:** 404 → cuenta no encontrada; 401/403 → clave rechazada (502 sin mostrar
  la clave); 429 → reintento con `Retry-After`, luego 503; 5xx y errores de red → reintento y luego 502.
- **Propiedades:** en ninguna ventana deslizante se supera el límite; las variables de una partida nunca usan
  información de esa partida (sin fuga); reevaluar el drift no duplica eventos.
- **Casos negativos de seguridad:** campos extra, inyección SQL en el Riot ID, parche con SQL, artefacto de modelo
  manipulado, ruta fuera de `models/`, clave ausente o incorrecta.
- **Regresión:** cada defecto hallado quedó con su prueba (sección 6).

## 4. Matriz de requisitos y pruebas

La trazabilidad completa (requisito → código → pruebas) está en `docs/trazabilidad/Trazabilidad_SAAPRE.xlsx`
y el listado de cada caso en [`CATALOGO_DE_PRUEBAS.md`](CATALOGO_DE_PRUEBAS.md) (se genera con
`python scripts/gen_catalogo_pruebas.py`). Resumen:

| Requisito | Qué se verifica | Archivo de pruebas |
|-----------|-----------------|--------------------|
| RF-01 | Descarga y normalización de partidas de Riot con parche; idempotencia al guardar | `test_riot_collector`, `test_repository`, `test_api_flow` |
| RF-03 | Limpieza (duplicados, remakes, otras colas), métricas por minuto y variables sin fuga | `test_preprocessor` |
| RF-04 | Entrenamiento y comparación de Random Forest, XGBoost y Regresión Logística | `test_ml`, `test_retraining_drift` |
| RF-05 / RF-09 | ADWIN y DDM detectan el cambio de parche; se registra un evento por modelo y detector | `test_ml`, `test_retraining_drift` |
| RF-06 | Entrenar, versionar, activar un solo modelo y cerrar los eventos de drift | `test_retraining_drift`, `test_api_flow` |
| RF-07 | Todos los endpoints responden con el esquema declarado | `test_api_flow` |
| RF-10 | Vinculación validada contra Riot; idempotente; CS2 devuelve 501 | `test_api_flow`, `AccountLinkForm.test` |
| RF-11 | Predicción con el modelo activo; requiere historial; se guarda | `test_retraining_drift` |
| RF-12 | Reglas de recomendación (muertes, KDA, caída tras el parche, forma) | `test_recommendation` |
| RF-13 / RF-14 / RF-08 | Evolución por parche, estado del modelo y dashboard | `test_api_flow`, pruebas de Vitest |
| RNF-02 | Límites 20/s y 100/2 min por región, reintentos, `Retry-After`, enfriamiento por cuenta | `test_rate_limiter`, `test_riot_collector`, `test_api_flow` |
| RNF-03 | Cada modelo guarda su parche; el artefacto verifica su SHA-256 | `test_retraining_drift`, `test_ml` |
| RNF-06 | La clave de Riot no aparece en logs, errores, URL ni `repr` | `test_riot_collector`, `test_api_security`, `test_config` |
| RNF-08 | Mismo resultado con la misma semilla | `test_retraining_drift`, `test_ml` |
| RNF-09 | Autenticación de admin, validación estricta, límite de peticiones, cabeceras, CORS | `test_api_security` |
| RQ-06 | Consultas del dashboard < 2 s (máximo medido) | `test_api_flow` |

## 5. Datos de prueba

- **Servidor Riot simulado** (`FakeRiot`): implementa Account-V1 y Match-V5 con el formato real
  (`metadata`, `info.participants`, `gameVersion`, `gameDuration` en segundos), valida la cabecera `X-Riot-Token`
  y permite forzar errores (429, 500, 503). Genera 100 partidas en dos parches (14.19 y 14.20).
- **Partidas sintéticas con "forma"** (`synth_stats`): una variable latente AR(1) influye en las cifras y en el
  resultado. Con `flip=True` se invierte la relación para simular un cambio de parche (concept drift) sin depender
  de datos reales.

## 6. Resultados actuales y hallazgos

| Control | Resultado |
|---------|-----------|
| pytest (backend) | 127 aprobadas, 0 fallidas |
| Cobertura de líneas (backend) | 97 % |
| Vitest (frontend) | 31 aprobadas |
| ruff (estilo) y bandit (seguridad estática) | Sin hallazgos |
| pip-audit / npm audit | Sin vulnerabilidades conocidas |

Hallazgos que las pruebas detectaron (todos corregidos y con prueba de regresión):

1. `player_id = 0` no se rechazaba (la dependencia compartida omitía la restricción `ge=1`) → 422.
2. El `.env` con `SAAPRE_CORS_ORIGINS=a,b` (como en `.env.example`) no se podía leer porque pydantic lo trataba como JSON.
3. Dos actualizaciones simultáneas de la misma partida podían provocar un error 500 por clave duplicada → ahora 409.

Hallazgo para la tesis (RQ-07): en simulaciones estables con una sola cuenta, **ADWIN no dio falsas alarmas y DDM sí**
(línea base corta y autocorrelacionada). Ante un cambio real de relación, **ambos lo detectaron en las 6 semillas**.
Esto justifica calibrar los parámetros de DDM con datos reales y reportar la tasa de falsas alarmas por detector.

## 7. Pruebas manuales pendientes (requieren la clave real de Riot)

| # | Prueba | Cómo | Resultado esperado |
|---|--------|------|--------------------|
| M-1 | Vincular una cuenta real | Dashboard → `Nombre#TAG` | Se muestra el jugador; Riot ID inexistente → mensaje claro |
| M-2 | Descarga real y límites | `POST /admin/collect` con `count: 80` | Sin errores 429; tarda según la ventana de 100 por 2 min |
| M-3 | Clave vencida | Usar una clave caducada | Respuesta 502 sin mostrar la clave |
| M-4 | Entrenamiento con datos reales | `POST /admin/retrain` con el parche más reciente | Métricas contra los umbrales RQ-01 a RQ-03 |
| M-5 | Navegadores | Chrome, Firefox y Edge | Dashboard usable (RNF-05) |

## 8. Criterios de entrada y salida

- **Entrada:** código integrado en la rama de la tarjeta; dependencias instaladas; `.env` de pruebas no necesario
  (las pruebas no leen secretos reales).
- **Salida de un cambio:** todas las pruebas en verde, `ruff` y `bandit` sin hallazgos, cobertura ≥ 90 %, auditorías
  sin vulnerabilidades y trazabilidad actualizada.

## 9. Riesgos y limitaciones

- **Métricas con datos reales:** los umbrales de la tesis (accuracy y F1 ≥ 0,75; AUC ≥ 0,80) pueden ser exigentes
  para predecir victorias con una sola cuenta. Las pruebas verifican el mecanismo, no que el umbral se cumpla;
  eso se evalúa con datos reales (M-4) y con más jugadores.
- **Sin pruebas E2E en navegador ni de carga todavía.**
- **Base de datos:** las pruebas usan SQLite en memoria; PostgreSQL se valida con la migración y `docker compose`
  en el entorno local (M-2). Conviene correr las mismas pruebas contra PostgreSQL en la integración continua.
- **FACEIT/CS2** sin cobertura hasta tener la clave.

## 10. Próximos pasos

1. Ejecutar M-1 a M-4 con la clave real y registrar la evidencia (capturas y métricas).
2. Agregar la ejecución de las pruebas contra PostgreSQL en el CI.
3. Pruebas E2E con Playwright (vincular → actualizar → ver gráficos).
4. Prueba de carga de las consultas (RQ-06) con más jugadores.
5. Calibrar DDM y medir `false_alarm_rate` por detector con parches reales documentados (RQ-04 y RQ-07).

## 11. Cómo ejecutar

```powershell
cd backend
pytest                                   # todas
pytest -m unit                           # por nivel: unit | integration | security
pytest --cov                             # cobertura
ruff check . ; ruff format --check . ; bandit -q -r app -c pyproject.toml

cd ..\frontend
npm test                                 # Vitest
python scripts\gen_catalogo_pruebas.py   # regenera el catálogo
```
