# Reemplaza SOLO la línea SAAPRE_RIOT_API_KEY de .env. La clave de desarrollo de Riot vence cada 24 h.
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\set-riot-key.ps1
. $PSScriptRoot\_common.ps1
$envPath = Join-Path $Root ".env"
if (-not (Test-Path $envPath)) { Stop-WithError "No existe .env. Ejecuta primero scripts\setup.ps1." }

Write-Host "Genera o renueva la clave en https://developer.riotgames.com (botón «Regenerate API Key»)."
$key = (Read-Secret "Pega la nueva clave de Riot (no se mostrará)").Trim()
if ($key -notmatch '^RGAPI-[A-Za-z0-9-]+$') { Stop-WithError "La clave debe empezar por RGAPI-. No se cambió nada." }

$lines = [IO.File]::ReadAllLines($envPath)
$found = $false
$updated = foreach ($line in $lines) {
    if ($line -match '^\s*SAAPRE_RIOT_API_KEY\s*=') { $found = $true; "SAAPRE_RIOT_API_KEY=$key" } else { $line }
}
if (-not $found) { $updated = @($updated) + "SAAPRE_RIOT_API_KEY=$key" }
Write-Utf8NoBom $envPath ((@($updated) -join "`n") + "`n")
$key = $null
Write-Ok "Clave actualizada en .env (no se mostró ni se guardó en otro lugar)."
Write-Host "Reinicia el backend para que la use: cierra la ventana de uvicorn y vuelve a ejecutar scripts\run.ps1."
