<#
.SYNOPSIS
    Starts the complete Quantify demo stack (Postgres + Doppler-keyed FastAPI + React UI) in one command.
.EXAMPLE
    .\start-demo.ps1
    .\start-demo.ps1 -NoBrowser
#>
param(
    [switch]$NoBrowser,
    [int]$ApiPort = 8000,
    [int]$WebPort = 5173
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$env:HF_HUB_OFFLINE = "1"
$env:USE_HUB_KERNELS = "NO"

Write-Host "[1/4] Ensuring Postgres (pgvector) is running..." -ForegroundColor Cyan
docker compose -f infra/docker-compose.yml up -d | Out-Null

$uvicorn = Join-Path $Root ".venv\Scripts\uvicorn.exe"
if (-not (Test-Path $uvicorn)) {
    throw "Python venv not found at $uvicorn. Run 'uv sync --all-extras' first."
}

$hasDoppler = [bool](Get-Command doppler -ErrorAction SilentlyContinue)
$apiProc = $null
$webProc = $null

try {
    Write-Host "[2/4] Starting FastAPI backend on :$ApiPort ($(if ($hasDoppler) { 'Doppler quantify/dev + .env' } else { '.env only' }))..." -ForegroundColor Cyan
    if ($hasDoppler) {
        $apiProc = Start-Process -FilePath "doppler" -ArgumentList @("run", "-p", "quantify", "-c", "dev", "--", $uvicorn, "api.main:app", "--port", "$ApiPort") -WorkingDirectory $Root -PassThru -NoNewWindow
    } else {
        $apiProc = Start-Process -FilePath $uvicorn -ArgumentList @("api.main:app", "--port", "$ApiPort") -WorkingDirectory $Root -PassThru -NoNewWindow
    }

    Write-Host "[3/4] Starting React web app on :$WebPort..." -ForegroundColor Cyan
    $webDir = Join-Path $Root "web"
    $webProc = Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "dev", "--", "--port", "$WebPort") -WorkingDirectory $webDir -PassThru -NoNewWindow

    Write-Host "[4/4] Waiting for services to become ready..." -ForegroundColor Cyan
    $deadline = (Get-Date).AddSeconds(60)
    $apiReady = $false
    $webReady = $false
    while ((Get-Date) -lt $deadline) {
        if (-not $apiReady) {
            try {
                $h = Invoke-RestMethod "http://127.0.0.1:$ApiPort/health" -TimeoutSec 2
                if ($h.status -eq "ok") { $apiReady = $true }
            } catch {}
        }
        if (-not $webReady) {
            try {
                $r = Invoke-WebRequest "http://localhost:$WebPort" -UseBasicParsing -TimeoutSec 2
                if ($r.StatusCode -eq 200) { $webReady = $true }
            } catch {}
        }
        if ($apiReady -and $webReady) { break }
        Start-Sleep -Milliseconds 500
    }

    if (-not ($apiReady -and $webReady)) {
        throw "Timed out waiting for API ($apiReady) or Web ($webReady) to start."
    }

    $ov = Invoke-RestMethod "http://127.0.0.1:$ApiPort/overview" -TimeoutSec 5
    $activeModels = ($ov.models | Where-Object { $_.status -eq "active" }).Count
    Write-Host ""
    Write-Host "Quantify demo is LIVE!" -ForegroundColor Green
    Write-Host "  Web UI:   http://localhost:$WebPort"
    Write-Host "  API:      http://127.0.0.1:$ApiPort (repo: $($ov.repo))"
    Write-Host "  Data:     $($ov.counts.contracts) contracts, $($ov.counts.patterns) wording families, $($ov.counts.disputes.ToString('N0')) disputes"
    Write-Host "  Models:   $activeModels / $($ov.models.Count) active"
    Write-Host ""
    Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Yellow

    if (-not $NoBrowser) {
        Start-Process "http://localhost:$WebPort" | Out-Null
    }

    while (-not $apiProc.HasExited -and -not $webProc.HasExited) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host "`nStopping Quantify demo..." -ForegroundColor Cyan
    if ($webProc -and -not $webProc.HasExited) { Stop-Process -Id $webProc.Id -Force -ErrorAction SilentlyContinue }
    if ($apiProc -and -not $apiProc.HasExited) { Stop-Process -Id $apiProc.Id -Force -ErrorAction SilentlyContinue }
}
