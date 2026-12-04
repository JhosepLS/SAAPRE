# Crea el archivo .env local con contraseñas aleatorias y te pide tu clave de Riot (sin mostrarla).
# Ejecutar desde la raíz del proyecto:  powershell -ExecutionPolicy Bypass -File scripts\setup-env.ps1
# El .env está en .gitignore: nunca se sube a GitHub.
. $PSScriptRoot\_common.ps1
if (Test-Path .env) { Stop-WithError ".env ya existe. Bórralo o edítalo a mano si quieres regenerarlo." }

function New-Hex($bytes) {
    $buffer = New-Object byte[] $bytes
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    return -join ($buffer | ForEach-Object { '{0:x2}' -f $_ })
}

Write-Host "Clave de desarrollo de Riot (https://developer.riotgames.com, vence cada 24 h)."
Write-Host "Pégala y pulsa Enter (no se mostrará). Enter vacío = sin clave, para usar datos sintéticos."
$riot = (Read-Secret "Clave de Riot").Trim()
if ($riot -and $riot -notmatch '^RGAPI-[A-Za-z0-9-]+$') { Stop-WithError "La clave de Riot debe empezar por RGAPI-." }

$pg = New-Hex 16; $app = New-Hex 16; $mig = New-Hex 16; $admin = New-Hex 32

$content = @"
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
"@
Write-Utf8NoBom (Join-Path $Root ".env") ($content + "`n")
Write-Ok ".env creado (la clave de administrador para /admin está en SAAPRE_ADMIN_API_KEY)."
if (-not $riot) { Write-Warn "Sin clave de Riot: usa scripts\set-riot-key.ps1 cuando la tengas." }
Write-Host "Si la base de datos ya se había creado con otras contraseñas: docker compose down -v"
