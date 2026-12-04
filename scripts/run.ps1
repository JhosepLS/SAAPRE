# Arranca SAAPRE: PostgreSQL, API (uvicorn :8000) y dashboard (Vite :5173), y abre el navegador.
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\run.ps1 [-Preview] [-NoBrowser]
#   -Preview   compila el frontend y lo sirve con «vite preview» (más estable para proyectar la demo)
param([switch]$Preview, [switch]$NoBrowser)
. $PSScriptRoot\_common.ps1

if (-not (Test-Path (Join-Path $Root ".env"))) { Stop-WithError "No existe .env. Ejecuta primero scripts\setup.ps1." }
if (-not (Test-Path $BackendPython)) { Stop-WithError "No existe backend\.venv. Ejecuta primero scripts\setup.ps1." }
if (-not (Test-Path (Join-Path $Root "frontend\node_modules"))) { Stop-WithError "Faltan dependencias del frontend. Ejecuta scripts\setup.ps1." }
if (-not (Start-DockerDesktop)) { Stop-WithError "Docker Desktop no responde. Ábrelo y vuelve a intentarlo." }

Write-Step "Base de datos"
Start-Database

foreach ($port in 8000, 5173) {
    if (Test-Port $port) { Stop-WithError "El puerto $port ya está en uso (¿SAAPRE ya está corriendo en otra ventana?). Ciérrala primero." }
}

Write-Step "API en http://localhost:8000 (se abre en otra ventana)"
$backendDir = Join-Path $Root "backend"
Start-Process powershell -WorkingDirectory $backendDir -ArgumentList @(
    "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'SAAPRE API'; & '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) | Out-Null

$healthy = $false
for ($i = 0; $i -lt 45; $i++) {
    Start-Sleep -Seconds 1
    try {
        $r = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/health" -TimeoutSec 2
        if ($r.status -eq "ok") { $healthy = $true; break }
    } catch { }
}
if (-not $healthy) { Stop-WithError "La API no respondió en /api/v1/health. Mira la ventana «SAAPRE API» para ver el error." }
Write-Ok "API saludable (/api/v1/health)"

$frontendDir = Join-Path $Root "frontend"
$frontCommand = if ($Preview) { "npm run build; if (`$LASTEXITCODE -eq 0) { npm run preview }" } else { "npm run dev" }
Write-Step "Dashboard en http://localhost:5173 (se abre en otra ventana)"
Start-Process powershell -WorkingDirectory $frontendDir -ArgumentList @(
    "-NoExit", "-Command", "`$Host.UI.RawUI.WindowTitle = 'SAAPRE dashboard'; $frontCommand"
) | Out-Null

$ready = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 1
    try { $null = Invoke-WebRequest -Uri "http://localhost:5173" -UseBasicParsing -TimeoutSec 2; $ready = $true; break } catch { }
}
if (-not $ready) { Write-Warn "El dashboard tarda en arrancar; revisa la ventana «SAAPRE dashboard»." }
elseif (-not $NoBrowser) { Start-Process "http://localhost:5173" }

Write-Host ""
Write-Host "SAAPRE en marcha:  dashboard http://localhost:5173  ·  API http://localhost:8000/docs" -ForegroundColor Green
Write-Host "Para detenerlo, cierra las ventanas «SAAPRE API» y «SAAPRE dashboard» (la base sigue en Docker: docker compose stop)."
