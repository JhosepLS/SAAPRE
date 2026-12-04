# Seguridad en SAAPRE

Decisiones de seguridad para el desarrollo, evaluadas contra lo que el sistema realmente hace:
SAAPRE analiza **estadísticas públicas de partidas** (Riot Games y FACEIT), no tiene cuentas de
usuario con contraseña ni sesiones, y la base de datos solo la consulta el backend.

Estados: **Aplicado** (ya está en el código), **Parcial** (base lista, falta completar con las
funciones), **No aplica** (no corresponde a esta arquitectura) y **Diferido** (se decide después).

| # | Medida | Decisión | Dónde / por qué |
|---|--------|----------|-----------------|
| 1 | Ocultar API keys | **Aplicado** | `backend/app/core/config.py` lee las claves de variables de entorno (`SecretStr`, no salen en logs ni en `repr`). `.env` está en `.gitignore`; solo se versiona `.env.example`. El frontend nunca recibe claves de Riot ni FACEIT. |
| 2 | Eliminar secretos de git | **Aplicado** | `gitleaks` en `.pre-commit-config.yaml` (antes de cada commit) y en `.github/workflows/ci.yml` (revisa todo el historial). `scripts/init-repo.ps1` aborta si hay `.env`, `.pem` o `.key` sin ignorar. Si alguna vez se sube un secreto: **rotarlo**, no solo borrarlo. |
| 3 | Key pública para la BD | **No aplica** | Es un patrón de plataformas donde el navegador habla directo con la base de datos. Aquí el dashboard solo llama a la API REST; PostgreSQL no se expone (`docker-compose.yml` lo enlaza a `127.0.0.1`). |
| 4 | Row-level security | **No aplica (por ahora)** | Se usa para aislar datos entre usuarios autenticados. SAAPRE no tiene cuentas de usuario y los datos son estadísticas públicas. Se sustituye por **mínimo privilegio**: `infra/db/01-roles.sh` crea `saapre_app` (solo lee/escribe filas) y `saapre_migrator` (cambia el esquema). Si más adelante hay login, se reevalúa RLS. |
| 5 | Cifrar datos sensibles | **Parcial** | No se guardan datos sensibles (RNF-07): solo `external_id`, `nickname`, `region` y estadísticas. Se cifra el tránsito: en producción la conexión a la BD exige `sslmode=require` (validado en `Settings`) y la API debe publicarse tras HTTPS (HSTS activo en producción). |
| 6 | Forzar autenticación | **Parcial** | Los endpoints **administrativos** (`/api/v1/admin/*`: recolección y reentrenamiento) exigen la cabecera `X-API-Key` con comparación de tiempo constante (`require_admin`). Los endpoints de análisis son públicos porque trabajan con datos públicos; la actualización a demanda (`POST /players/{id}/sync`) está limitada por enfriamiento. Los errores de Riot se traducen a mensajes genéricos: nunca se devuelve ni se registra la clave. Si se agregan cuentas, se cambia a JWT/OAuth. |
| 7 | Restringir acceso a registros | **Parcial** | Los endpoints reciben el `player_id` y solo devuelven datos de ese jugador; el modelo de datos no contiene información privada. Pendiente: confirmar la titularidad de la cuenta vinculada si se agregan usuarios. |
| 8 | Bloquear manipulación de campos | **Aplicado** | Los esquemas de entrada (`StrictInput`) usan `extra="forbid"`: un campo no previsto, como `is_admin`, devuelve 422. Los IDs y el estado nunca se toman del cliente. |
| 9 | Proteger session cookies | **No aplica** | La API no usa sesiones ni cookies (`allow_credentials=False`). |
| 10 | Hashear contraseñas | **No aplica** | No hay contraseñas. Si se agrega login, usar `argon2id` (nunca guardar texto plano ni SHA simple). |
| 11 | Rate limiting | **Aplicado** | `RateLimitMiddleware` limita por IP (60/min general y 10/min en `/admin`, configurable) y responde 429 con `Retry-After`. Hacia afuera, `MultiWindowRateLimiter` respeta el límite de Riot por región (20/s y 100 cada 2 min, con margen del 90 %) y hay un enfriamiento de 2 min por cuenta en la actualización a demanda (RNF-02). El limitador es en memoria: con varias réplicas se cambia por Redis. |
| 12 | Protección contra bots | **Diferido** | El rate limiting cubre el abuso básico. Un CAPTCHA o un WAF (por ejemplo, Cloudflare) se evalúa al publicar en internet. |
| 13 | Parametrizar queries | **Aplicado** | Todo acceso usa SQLAlchemy ORM con parámetros enlazados (`DataRepository`). Hay una prueba con un intento de inyección. Está prohibido armar SQL concatenando texto. |
| 14 | Validar inputs | **Aplicado** | Pydantic valida tipo, longitud y patrón: `game` solo `LOL`/`CS2`, `nickname` 3–40 caracteres sin control ni `<>` (en LoL, Riot ID `Nombre#TAG`), `region` solo `americas|europe|asia|sea`, IDs ≥ 1; los identificadores enviados a Riot (puuid, id de partida) se validan antes de armar la URL. |
| 15 | Sanitizar contenido | **Aplicado** | La API solo devuelve JSON y React escapa el contenido por defecto; no se usa `dangerouslySetInnerHTML`. |
| 16 | Restringir archivos | **Aplicado** | No existe carga de archivos. Los modelos serializados (`joblib`, basado en pickle y por tanto ejecutable) solo se cargan desde `models/`, sin salir del directorio, y únicamente si su hash SHA-256 coincide (`ml/artifacts.py`). |
| 17 | Devolver solo datos necesarios | **Aplicado** | Cada endpoint declara un `response_model` con los campos que usa el dashboard; no se serializan las entidades completas. |
| 18 | Security headers | **Aplicado** | `SecurityHeadersMiddleware`: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, `Cache-Control: no-store` y HSTS en producción. CORS con orígenes explícitos (no admite `*`). El frontend define su CSP en `index.html`. Swagger se desactiva en producción. |
| 19 | Escanear dependencias | **Aplicado** | CI ejecuta `pip-audit`, `npm audit`, `bandit` y `gitleaks`; Dependabot abre PRs semanales. |

## Lista de verificación antes de publicar

- [ ] `.env` no está en el repositorio (`git ls-files | findstr .env`).
- [ ] `SAAPRE_ENV=production`, claves nuevas generadas y base de datos con `sslmode=require`.
- [ ] La aplicación usa el rol `saapre_app`, no el administrador de PostgreSQL.
- [ ] CI en verde (incluye gitleaks y auditorías).
- [ ] Rama `main` protegida (revisión obligatoria y CI requerido).

## Requisitos relacionados

RNF-06 (claves fuera del repositorio), RNF-07 (solo datos públicos), RNF-09 (API segura) y
RNF-10 (escaneo automático). Su trazabilidad hacia el código está en `docs/trazabilidad/`.
