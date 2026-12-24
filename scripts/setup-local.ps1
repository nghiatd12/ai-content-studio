# AI Content Studio — Setup Local Environment (Windows PowerShell)
param(
    [switch]$SkipFrontendInstall
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

Write-Host "=== AI Content Studio — Cài đặt môi trường cục bộ (Windows) ===" -ForegroundColor Cyan

# Ensure user-space Python / Node paths are visible if installed there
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

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Không tìm thấy Python 3.12+. Hãy cài đặt Python 3.12+ rồi chạy lại."
}
Write-Host "[OK] Python: $(& python --version)" -ForegroundColor Green

$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
    throw "Không tìm thấy Node.js. Hãy cài đặt Node.js 20/22 LTS rồi chạy lại."
}
Write-Host "[OK] Node.js: $(& node --version)" -ForegroundColor Green

# 1. Create .env from .env.example if missing
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[INFO] Đã tạo tệp .env từ .env.example. Hãy điền GEMINI_API_KEY vào .env để dùng Gemini API thật." -ForegroundColor Yellow
}

# 2. Backend virtual environment & dependencies
Push-Location "backend"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[INFO] Đang tạo Python venv tại backend\.venv..."
    & python -m venv .venv
}
Write-Host "[INFO] Cài đặt dependencies backend..."
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Write-Host "[INFO] Chạy Alembic migration (SQLite WAL)..."
& .\.venv\Scripts\alembic.exe upgrade head
Pop-Location

# 3. Frontend & Remotion dependencies
if (-not $SkipFrontendInstall) {
    Push-Location "frontend"
    Write-Host "[INFO] Cài đặt dependencies frontend..."
    & npm.cmd install
    Pop-Location

    if (Test-Path "remotion\package.json") {
        Push-Location "remotion"
        Write-Host "[INFO] Cài đặt dependencies Remotion Video Engine (M10)..."
        & npm.cmd install
        Pop-Location
    }
}

Write-Host "=== Hoàn tất cài đặt! Chạy .\scripts\start-local.ps1 để khởi động ứng dụng. ===" -ForegroundColor Green
