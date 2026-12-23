# AI Content Studio — Start Backend, Worker & Frontend locally on Windows (Zero Admin Required)
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173,
    [switch]$NoWorker
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

$extraPaths = @(
    "$env:LOCALAPPDATA\Programs\Python\Python312",
    "$env:LOCALAPPDATA\Programs\Python\Python312\Scripts",
    "$env:LOCALAPPDATA\Programs\nodejs",
    "$env:LOCALAPPDATA\Programs\ffmpeg\bin"
)
foreach ($p in $extraPaths) {
    if ((Test-Path $p) -and ($env:PATH -notlike "*$p*")) {
        $env:PATH = "$p;$env:PATH"
    }
}

function Test-PortInUse {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return ($null -ne $conn)
}

function Find-AvailablePort {
    param([int]$StartPort, [int]$MaxAttempts = 15)
    for ($i = 0; $i -lt $MaxAttempts; $i++) {
        $cand = $StartPort + $i
        if (-not (Test-PortInUse -Port $cand)) {
            return $cand
        }
    }
    throw "Không tìm thấy cổng trống quanh cổng $StartPort."
}

$venvPython = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
$venvAlembic = Join-Path $RepoRoot "backend\.venv\Scripts\alembic.exe"
if (-not (Test-Path $venvPython)) {
    throw "Chưa có backend\.venv. Hãy chạy .\scripts\setup-local.ps1 trước."
}

$actualBackendPort = Find-AvailablePort -StartPort $BackendPort
if ($actualBackendPort -ne $BackendPort) {
    Write-Host "Cảnh báo: Cổng backend $BackendPort đang bận. Tự động chuyển sang cổng $actualBackendPort." -ForegroundColor Yellow
}

$actualFrontendPort = Find-AvailablePort -StartPort $FrontendPort
if ($actualFrontendPort -ne $FrontendPort) {
    Write-Host "Cảnh báo: Cổng frontend $FrontendPort đang bận. Tự động chuyển sang cổng $actualFrontendPort." -ForegroundColor Yellow
}

# Ensure migrations are up to date
Push-Location (Join-Path $RepoRoot "backend")
& $venvAlembic upgrade head
Pop-Location

$logsDir = Join-Path $RepoRoot "logs"
New-Item -ItemType Directory -Force -Path $logsDir | Out-Null
$dataDir = Join-Path $RepoRoot "data"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

Write-Host "Khởi động Backend FastAPI tại http://127.0.0.1:$actualBackendPort ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $venvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$actualBackendPort" `
    -WorkingDirectory (Join-Path $RepoRoot "backend") `
    -PassThru

# Wait for backend health check
$healthy = $false
for ($try = 0; $try -lt 25; $try++) {
    Start-Sleep -Milliseconds 400
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$actualBackendPort/health" -TimeoutSec 2 -ErrorAction Stop
        if ($resp.status -eq "ok") {
            $healthy = $true
            break
        }
    } catch {
        continue
    }
}
if (-not $healthy) {
    Write-Host "Cảnh báo: Backend chưa phản hồi /health trong 10 giây. Tiếp tục khởi động frontend..." -ForegroundColor Yellow
}

$workerProc = $null
if (-not $NoWorker) {
    Write-Host "Khởi động Background Worker (SQLite Job Queue)..." -ForegroundColor Cyan
    $workerProc = Start-Process -FilePath $venvPython `
        -ArgumentList "-m", "app.worker.runner" `
        -WorkingDirectory (Join-Path $RepoRoot "backend") `
        -PassThru
}

Write-Host "Khởi động Frontend Vite tại http://127.0.0.1:$actualFrontendPort (API proxy -> $actualBackendPort) ..." -ForegroundColor Cyan
$env:VITE_API_PROXY = "http://127.0.0.1:$actualBackendPort"
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "$actualFrontendPort", "--strictPort" `
    -WorkingDirectory (Join-Path $RepoRoot "frontend") `
    -PassThru

$pidRecord = @{
    started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    backend_port   = $actualBackendPort
    frontend_port  = $actualFrontendPort
    backend_pid    = $backendProc.Id
    worker_pid     = if ($workerProc) { $workerProc.Id } else { $null }
    frontend_pid   = $frontendProc.Id
}
$pidFile = Join-Path $dataDir ".running_pids.json"
$pidRecord | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Write-Host ""
Write-Host "AI Content Studio đang chạy:" -ForegroundColor Green
Write-Host "  Giao diện web : http://127.0.0.1:$actualFrontendPort"
Write-Host "  API & Docs    : http://127.0.0.1:$actualBackendPort/docs"
Write-Host "  Health check  : http://127.0.0.1:$actualBackendPort/health"
Write-Host ""
Write-Host "Nhấn Enter tại cửa sổ này (hoặc chạy .\scripts\stop-local.ps1) để dừng toàn bộ tiến trình cục bộ..." -ForegroundColor Yellow
Read-Host

foreach ($proc in @($frontendProc, $workerProc, $backendProc)) {
    if ($proc -and -not $proc.HasExited) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
}
Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
Write-Host "Đã dừng AI Content Studio." -ForegroundColor Green
