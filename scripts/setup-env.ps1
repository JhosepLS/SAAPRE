# Crea el archivo .env local con contraseñas aleatorias y te pide tu clave de Riot.
# Ejecutar desde la raíz del proyecto:  powershell -ExecutionPolicy Bypass -File scripts\setup-env.ps1
# El .env está en .gitignore: nunca se sube a GitHub.
$ErrorActionPreference = "Stop"
if (Test-Path .env) { Write-Error ".env ya existe. Bórralo o edítalo a mano si quieres regenerarlo."; exit 1 }

function New-Hex($bytes) { -join ((1..$bytes) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) }) }
$riot = Read-Host "Pega tu clave de Riot (empieza por RGAPI-; vence cada 24 h)"
if ($riot -notmatch '^RGAPI-') { Write-Error "La clave de Riot debe empezar por RGAPI-."; exit 1 }

$pg = New-Hex 16; $app = New-Hex 16; $mig = New-Hex 16; $admin = New-Hex 32

@"
SAAPRE_ENV=development
SAAPRE_DATABASE_URL=postgresql+psycopg://saapre_app:$app@localhost:5433/saapre
SAAPRE_MIGRATION_DATABASE_URL=postgresql+psycopg://saapre_migrator:$mig@localhost:5433/saapre
SAAPRE_RIOT_API_KEY=$riot
SAAPRE_FACEIT_API_KEY=
SAAPRE_ADMIN_API_KEY=$admin
SAAPRE_CORS_ORIGINS=http://localhost:5173
SAAPRE_RATE_LIMIT_PER_MINUTE=60
SAAPRE_ADMIN_RATE_LIMIT_PER_MINUTE=10
SAAPRE_RIOT_MAX_PER_SECOND=20
SAAPRE_RIOT_MAX_PER_2MIN=100
SAAPRE_RIOT_RATE_MARGIN=0.9
SAAPRE_SYNC_COOLDOWN_SECONDS=120
SAAPRE_SYNC_MAX_MATCHES=20
SAAPRE_RANDOM_SEED=42
POSTGRES_PASSWORD=$pg
SAAPRE_APP_PASSWORD=$app
SAAPRE_MIGRATOR_PASSWORD=$mig
"@ | Set-Content -Encoding utf8 .env

Write-Host ".env creado. Tu clave de administrador (para /admin/collect y /admin/retrain) es:"
Write-Host "  $admin"
Write-Host "Si la base de datos ya se había creado con otras contraseñas: docker compose down -v"
