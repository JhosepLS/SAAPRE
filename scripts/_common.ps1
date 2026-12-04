# Funciones compartidas por los scripts de SAAPRE (se cargan con «. $PSScriptRoot\_common.ps1»).
$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Step($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Write-Ok($text) { Write-Host "    OK  $text" -ForegroundColor Green }
function Write-Warn($text) { Write-Host "    !   $text" -ForegroundColor Yellow }
function Stop-WithError($text) {
    Write-Host ""
    Write-Host "ERROR: $text" -ForegroundColor Red
    exit 1
}

# Ejecuta un programa externo y se detiene si termina con error (PowerShell 5.1 no lo hace solo).
# Dentro, la preferencia es «Continue»: en PowerShell 5.1 la salida de stderr de un ejecutable
# (docker y pip escriben progreso ahí) no debe tratarse como error; manda el código de salida.
function Invoke-Native {
    param([string]$What, [scriptblock]$Command)
    $ErrorActionPreference = "Continue"
    & $Command
    if ($LASTEXITCODE -ne 0) { Stop-WithError "$What falló (código $LASTEXITCODE)." }
}

# Ejecuta un programa externo descartando stderr y devuelve su salida estándar (o $null si falla).
function Invoke-Quiet {
    param([scriptblock]$Command)
    $ErrorActionPreference = "Continue"
    $out = & $Command 2>$null
    if ($LASTEXITCODE -ne 0) { return $null }
    return $out
}

function Test-Command($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Test-DockerRunning {
    if (-not (Test-Command "docker")) { return $false }
    $ErrorActionPreference = "Continue"
    $null = & docker info 2>$null
    return ($LASTEXITCODE -eq 0)
}

# Arranca Docker Desktop si está instalado y espera a que responda (hasta ~2 minutos).
function Start-DockerDesktop {
    if (Test-DockerRunning) { return $true }
    $exe = Join-Path $Env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $exe)) { return $false }
    Write-Warn "Docker Desktop está apagado; intentando abrirlo…"
    Start-Process $exe | Out-Null
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 2
        if (Test-DockerRunning) { return $true }
    }
    return $false
}

# Levanta PostgreSQL (servicio «db») y espera a que el healthcheck diga «healthy».
function Start-Database {
    Invoke-Native "docker compose up -d db" { docker compose up -d db }
    $id = "$(Invoke-Quiet { docker compose ps -q db })".Trim()
    for ($i = 0; $i -lt 60; $i++) {
        $state = Invoke-Quiet { docker inspect -f "{{.State.Health.Status}}" $id }
        if ($state -eq "healthy") { Write-Ok "PostgreSQL listo en localhost:5433"; return }
        Start-Sleep -Seconds 2
    }
    Stop-WithError "PostgreSQL no quedó listo. Revisa: docker compose logs db"
}

# Lee .env sin BOM y lo escribe igual (pydantic y docker compose leen UTF-8 sin BOM).
function Write-Utf8NoBom($path, $text) {
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false))
}

function Read-Secret($prompt) {
    $secure = Read-Host -AsSecureString $prompt
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Test-Port($port) {
    try { return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop) } catch { return $false }
}

$BackendPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
