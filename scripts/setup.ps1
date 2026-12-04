# Prepara SAAPRE en una máquina nueva: requisitos, .env, PostgreSQL, backend y frontend.
# Uso (desde la raíz del repositorio):  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
. $PSScriptRoot\_common.ps1

Write-Step "Comprobando requisitos"
$py = $null
foreach ($candidate in @(@("py", "-3.12"), @("py", "-3.11"), @("py", "-3"), @("python"))) {
    if (-not (Test-Command $candidate[0])) { continue }
    $args0 = @($candidate | Select-Object -Skip 1)
    $version = Invoke-Quiet { & $candidate[0] @args0 -c "import sys; print('%d.%d' % sys.version_info[:2])" }
    if ($version -and [version]"$version" -ge [version]"3.11") { $py = $candidate; break }
}
if (-not $py) { Stop-WithError 'Se necesita Python 3.11 o superior. Instálalo desde https://www.python.org/downloads/ (marca «Add python.exe to PATH»).' }
Write-Ok "Python $version"

if (-not (Test-Command "node")) { Stop-WithError "Falta Node.js 22 o superior: https://nodejs.org/" }
$node = (& node --version).TrimStart("v")
if ([version]$node -lt [version]"22.0") { Stop-WithError "Node $node es antiguo; se necesita 22 o superior (https://nodejs.org/)." }
Write-Ok "Node $node"

if (-not (Test-Command "git")) { Stop-WithError "Falta Git: https://git-scm.com/download/win" }
Write-Ok ((& git --version) -replace "git version ", "Git ")

if (-not (Test-Command "docker")) { Stop-WithError "Falta Docker Desktop: https://www.docker.com/products/docker-desktop/" }
if (-not (Start-DockerDesktop)) { Stop-WithError "Docker Desktop no responde. Ábrelo, espera a que diga «Engine running» y vuelve a ejecutar este script." }
Write-Ok "Docker en marcha"

Write-Step "Configuración (.env)"
if (Test-Path (Join-Path $Root ".env")) {
    Write-Ok ".env ya existe; se conserva"
} else {
    & (Join-Path $PSScriptRoot "setup-env.ps1")
    if (-not (Test-Path (Join-Path $Root ".env"))) { Stop-WithError "No se creó .env." }
}
$envFile = Join-Path $Root ".env"
$envText = [IO.File]::ReadAllText($envFile)
# En Windows, «localhost» intenta primero IPv6 (::1), que Docker no publica: cada conexión tarda ~20 s.
$fixed = $envText -replace "@localhost:543[23]/", "@127.0.0.1:5433/"
if ($fixed -ne $envText) {
    Write-Utf8NoBom $envFile $fixed
    Write-Ok "URLs de la base corregidas en .env a 127.0.0.1:5433 (solo se cambió el host y el puerto)"
}

Write-Step "Base de datos (PostgreSQL 16 en Docker)"
if (Test-Port 5433) {
    $own = Invoke-Quiet { docker compose ps -q db }
    if (-not $own) { Stop-WithError "El puerto 5433 está ocupado por otro programa. Ciérralo o cambia el puerto en docker-compose.yml y .env." }
}
Start-Database

Write-Step "Backend (entorno virtual e instalación)"
$venv = Join-Path $Root "backend\.venv"
if (-not (Test-Path $BackendPython)) {
    $pyArgs = @($py | Select-Object -Skip 1) + @("-m", "venv", $venv)
    Invoke-Native "Crear el entorno virtual" { & $py[0] @pyArgs }
}
Push-Location (Join-Path $Root "backend")
try {
    Invoke-Native "Actualizar pip" { & $BackendPython -m pip install --quiet --upgrade pip }
    Invoke-Native "pip install" { & $BackendPython -m pip install --quiet -e ".[dev]" }
    Write-Ok "Dependencias del backend instaladas"
    Invoke-Native "alembic upgrade head" { & $BackendPython -m alembic upgrade head }
    Write-Ok "Tablas creadas o actualizadas (rol saapre_migrator)"
} finally { Pop-Location }

Write-Step "Frontend (npm ci)"
Push-Location (Join-Path $Root "frontend")
try { Invoke-Native "npm ci" { npm ci --no-audit --no-fund --loglevel=error } } finally { Pop-Location }
Write-Ok "Dependencias del frontend instaladas"

Write-Host ""
Write-Host "Listo. Siguientes pasos:" -ForegroundColor Green
Write-Host "  1. (Opcional) Renovar la clave de Riot:  scripts\set-riot-key.ps1"
Write-Host "  2. Cargar datos:  backend\.venv\Scripts\python scripts\collect_demo.py   (reales, requiere riot_ids.txt)"
Write-Host "                    backend\.venv\Scripts\python scripts\seed_demo.py --synthetic   (ensayo sin clave)"
Write-Host "  3. Arrancar:      powershell -ExecutionPolicy Bypass -File scripts\run.ps1"
