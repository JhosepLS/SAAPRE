# Restaura un respaldo hecho con backup-db.ps1: base de datos y carpeta de modelos.
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\restore-db.ps1 [-Path backups\saapre_...] [-Force]
# Sin -Path se usa el respaldo más reciente. REEMPLAZA los datos actuales.
param([string]$Path, [switch]$Force)
. $PSScriptRoot\_common.ps1
if (-not (Test-DockerRunning)) { Stop-WithError "Docker no está en marcha." }

if (-not $Path) {
    $latest = Get-ChildItem (Join-Path $Root "backups") -Directory -Filter "saapre_*" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
    if (-not $latest) { Stop-WithError "No hay respaldos en backups\." }
    $Path = $latest.FullName
}
$Path = (Resolve-Path $Path).Path
$sql = Join-Path $Path "saapre.sql"
if (-not (Test-Path $sql)) { Stop-WithError "No existe $sql." }

if (-not $Force) {
    $answer = Read-Host "Se reemplazarán la base de datos y backend\models con $Path. ¿Continuar? (s/N)"
    if ($answer -notmatch '^(s|si|sí|y|yes)$') { Write-Host "Cancelado."; exit 0 }
}

Start-Database
Write-Step "Restaurando la base de datos"
Push-Location $Path  # ruta relativa: evita que docker confunda «D:» con un contenedor
try { Invoke-Native "Copiar el volcado" { docker compose -f (Join-Path $Root "docker-compose.yml") cp saapre.sql db:/tmp/saapre_restore.sql } }
finally { Pop-Location }
Invoke-Native "psql" { docker compose exec -T db psql -q -U postgres -d saapre -v ON_ERROR_STOP=1 -f /tmp/saapre_restore.sql }
$null = Invoke-Quiet { docker compose exec -T db rm -f /tmp/saapre_restore.sql }
Write-Ok "Base restaurada"

$models = Join-Path $Path "models"
if (Test-Path $models) {
    $dest = Join-Path $Root "backend\models"
    if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
    Copy-Item $models $dest -Recurse
    Write-Ok "Modelos restaurados en backend\models"
}
Write-Host "Reinicia el backend (scripts\run.ps1) para que cargue los modelos restaurados."
