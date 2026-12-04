# Respaldo de la base (pg_dump dentro del contenedor «db») y de los modelos entrenados (.joblib).
# Los archivos quedan en backups\saapre_AAAAMMDD_HHMMSS\ (carpeta ignorada por git).
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\backup-db.ps1
. $PSScriptRoot\_common.ps1
if (-not (Test-DockerRunning)) { Stop-WithError "Docker no está en marcha." }
$id = Invoke-Quiet { docker compose ps -q db }
if (-not $id) { Stop-WithError "El contenedor «db» no está levantado: docker compose up -d db" }

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$relative = "backups\saapre_$stamp"
$target = Join-Path $Root $relative
New-Item -ItemType Directory -Force $target | Out-Null

Write-Step "Volcando la base de datos"
Invoke-Native "pg_dump" { docker compose exec -T db pg_dump -U postgres -d saapre --clean --if-exists -f /tmp/saapre_backup.sql }
Invoke-Native "Copiar el volcado" { docker compose cp db:/tmp/saapre_backup.sql "$relative\saapre.sql" }
$null = Invoke-Quiet { docker compose exec -T db rm -f /tmp/saapre_backup.sql }

# model_versions.artifact_path apunta a estos archivos: sin ellos los modelos restaurados no cargan.
$models = Join-Path $Root "backend\models"
if (Test-Path $models) {
    Copy-Item $models (Join-Path $target "models") -Recurse
    $count = (Get-ChildItem (Join-Path $target "models") -Recurse -Filter *.joblib).Count
    Write-Ok "Copiados $count modelo(s) .joblib con su suma SHA-256"
} else {
    Write-Warn "No hay backend\models todavía (aún no se entrenó ningún modelo)."
}
$size = "{0:N1} MB" -f ((Get-ChildItem $target -Recurse | Measure-Object Length -Sum).Sum / 1MB)
Write-Ok "Respaldo listo: $target ($size)"
