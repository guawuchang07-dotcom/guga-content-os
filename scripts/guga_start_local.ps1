param(
    [int]$BackendPort = 8201,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendUrl = "http://127.0.0.1:$BackendPort"
$FrontendUrl = "http://127.0.0.1:$FrontendPort"

function Test-PortListening {
    param([int]$Port)
    $connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    return $null -ne $connection
}

Write-Host "Guga local launcher" -ForegroundColor Cyan
Write-Host "Root: $Root"

if (Test-PortListening -Port $BackendPort) {
    Write-Host "Backend port $BackendPort is already listening. Keeping the existing process." -ForegroundColor Yellow
} else {
    $python = Join-Path $Root ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) {
        throw "Python venv not found: $python"
    }
    Start-Process -FilePath $python `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort") `
        -WorkingDirectory $Root `
        -WindowStyle Hidden
    Write-Host "Started backend: $BackendUrl" -ForegroundColor Green
}

$frontendRoot = Join-Path $Root "frontend"
if (Test-PortListening -Port $FrontendPort) {
    Write-Host "Frontend port $FrontendPort is already listening. Keeping the existing process." -ForegroundColor Yellow
} else {
    Start-Process -FilePath "npm.cmd" `
        -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "$FrontendPort") `
        -WorkingDirectory $frontendRoot `
        -WindowStyle Hidden
    Write-Host "Started frontend: $FrontendUrl" -ForegroundColor Green
}

Write-Host ""
Write-Host "Waiting for services..." -ForegroundColor Cyan
Start-Sleep -Seconds 3

& (Join-Path $PSScriptRoot "guga_local_check.ps1") -BackendUrl $BackendUrl -FrontendUrl $FrontendUrl
