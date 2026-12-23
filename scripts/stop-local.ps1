# AI Content Studio — Safely stop local Backend, Worker & Frontend processes
$ErrorActionPreference = "SilentlyContinue"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$pidFile = Join-Path $RepoRoot "data\.running_pids.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "Không tìm thấy tệp ghi nhận tiến trình (data\.running_pids.json). Ứng dụng có thể đã dừng." -ForegroundColor Yellow
    exit 0
}

$info = Get-Content -Path $pidFile -Raw | ConvertFrom-Json
$pids = @($info.frontend_pid, $info.worker_pid, $info.backend_pid) | Where-Object { $_ -ne $null }

foreach ($procId in $pids) {
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Write-Host "Đã dừng tiến trình PID $procId ($($proc.ProcessName))." -ForegroundColor Cyan
    }
}

Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
Write-Host "Đã dừng toàn bộ tiến trình cục bộ của AI Content Studio." -ForegroundColor Green
