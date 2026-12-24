# AI Content Studio — Run Backend Tests, Migration Check & Frontend Build
# An toàn: mọi bước chạy trên database và storage TẠM. Script từ chối chạy nếu
# DATABASE_URL hoặc STORAGE_ROOT trỏ tới data\ hoặc storage\ thật của dự án.
# Không gọi API trả phí: API key bị xóa khỏi môi trường của script.
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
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

# --- Môi trường kiểm thử cô lập ------------------------------------------------
$TestRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("acs_run_tests_" + (Get-Date -Format "yyyyMMdd_HHmmss_fff"))
New-Item -ItemType Directory -Path $TestRoot | Out-Null
$env:DATABASE_URL = "sqlite:///" + ($TestRoot -replace '\\', '/') + "/migration_check.db"
$env:STORAGE_ROOT = Join-Path $TestRoot "storage"
$env:AUDIO_MODE = "FREE_ONLY"
$env:ALLOW_PAID_PROVIDERS = "false"
$env:ALLOW_PAID_API_CALLS = "false"
$env:ENABLE_AUTO_BILLING = "false"
$env:GEMINI_BILLING_TIER = "UNKNOWN"
$env:RUN_LIVE_GEMINI_SMOKE = "0"
foreach ($k in @("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "MUREKA_API_KEY", "KLING_ACCESS_KEY", "KLING_SECRET_KEY", "GOOGLE_CLOUD_TTS_CREDENTIALS")) {
    Set-Item -Path "env:$k" -Value ""
}

$ProtectedDirs = @(
    [System.IO.Path]::GetFullPath((Join-Path $RepoRoot "data")),
    [System.IO.Path]::GetFullPath((Join-Path $RepoRoot "storage"))
)
function Test-Protected([string]$PathValue) {
    if ([string]::IsNullOrWhiteSpace($PathValue)) { return $true }
    $full = [System.IO.Path]::GetFullPath($PathValue).TrimEnd('\')
    foreach ($d in $ProtectedDirs) {
        $dd = $d.TrimEnd('\')
        if ($full -ieq $dd -or $full.StartsWith($dd + '\', [System.StringComparison]::OrdinalIgnoreCase)) { return $true }
    }
    return $false
}

Push-Location "backend"
try {
    # Hỏi chính backend xem nó sẽ dùng DB/storage nào (sau khi áp dụng biến môi trường ở trên).
    $resolved = & .\.venv\Scripts\python.exe -c "from app.core.config import get_settings as g; s=g(); print(s.resolved_database_url); print(s.resolved_storage_root)"
    if ($LASTEXITCODE -ne 0) { throw "Không đọc được cấu hình backend." }
    $resolvedDb = ($resolved[0] -replace '^sqlite:///', '') -replace '/', '\'
    $resolvedStorage = $resolved[1]
    if ((Test-Protected $resolvedDb) -or (Test-Protected $resolvedStorage)) {
        Write-Host "DỪNG: cấu hình kiểm thử đang trỏ tới dữ liệu thật." -ForegroundColor Red
        Write-Host "  DATABASE: $resolvedDb" -ForegroundColor Red
        Write-Host "  STORAGE : $resolvedStorage" -ForegroundColor Red
        Write-Host "Không chạy migration hoặc test để bảo vệ database local." -ForegroundColor Red
        exit 2
    }
    Write-Host "Database tạm: $resolvedDb" -ForegroundColor DarkGray

    Write-Host "[1/4] Kiểm tra Alembic migration trên database tạm (upgrade -> downgrade base -> upgrade)..." -ForegroundColor Cyan
    & .\.venv\Scripts\alembic.exe upgrade head
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & .\.venv\Scripts\alembic.exe downgrade base
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & .\.venv\Scripts\alembic.exe upgrade head
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[2/4] Chạy pytest backend (mock provider, database tạm)..." -ForegroundColor Cyan
    & .\.venv\Scripts\pytest.exe -v -p no:cacheprovider --basetemp (Join-Path $TestRoot "pytest")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

Write-Host "[3/4] Kiểm tra TypeScript gói Remotion (M10)..." -ForegroundColor Cyan
Push-Location "remotion"
try {
    & npm.cmd run typecheck
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }

Write-Host "[4/4] Kiểm tra TypeScript & Build frontend (output vào thư mục tạm)..." -ForegroundColor Cyan
Push-Location "frontend"
try {
    & npm.cmd run typecheck
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & npx.cmd vite build --outDir (Join-Path $TestRoot "frontend-dist") --emptyOutDir
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }

Remove-Item -LiteralPath $TestRoot -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "=== Tất cả kiểm thử và build đều PASS! ===" -ForegroundColor Green
