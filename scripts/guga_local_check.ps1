param(
    [string]$BackendUrl = "http://127.0.0.1:8201",
    [string]$FrontendUrl = "http://127.0.0.1:3000"
)

$ErrorActionPreference = "Stop"

function Test-HttpStatus {
    param(
        [string]$Name,
        [string]$Url
    )

    try {
        $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 8
        [PSCustomObject]@{
            Name = $Name
            Url = $Url
            Status = [int]$response.StatusCode
            Ok = ([int]$response.StatusCode -ge 200 -and [int]$response.StatusCode -lt 400)
            Message = "OK"
        }
    } catch {
        [PSCustomObject]@{
            Name = $Name
            Url = $Url
            Status = 0
            Ok = $false
            Message = $_.Exception.Message
        }
    }
}

$checks = @(
    (Test-HttpStatus -Name "Backend health" -Url "$BackendUrl/health"),
    (Test-HttpStatus -Name "Product workspace" -Url "$FrontendUrl/guga-os-preview"),
    (Test-HttpStatus -Name "Technical workspace" -Url "$FrontendUrl/guga-os-technical")
)

Write-Host "Guga local status" -ForegroundColor Cyan
foreach ($item in $checks) {
    $color = if ($item.Ok) { "Green" } else { "Red" }
    $status = if ($item.Ok) { $item.Status } else { "DOWN" }
    Write-Host ("- {0}: {1} ({2})" -f $item.Name, $status, $item.Url) -ForegroundColor $color
    if (-not $item.Ok) {
        Write-Host ("  {0}" -f $item.Message) -ForegroundColor DarkYellow
    }
}

if ($checks.Ok -contains $false) {
    Write-Host ""
    Write-Host "Some services are not ready. Start backend on 8201 and frontend on 3000, then run this check again." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "All Guga local services are reachable." -ForegroundColor Green
