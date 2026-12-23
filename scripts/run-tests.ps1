# AI Content Studio — Run Backend Tests, Migration Check & Frontend Build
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

Write-Host "[1/3] Kiểm tra Alembic migration..." -ForegroundColor Cyan
Push-Location "backend"
& .\.venv\Scripts\alembic.exe upgrade head
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

Write-Host "[2/3] Chạy pytest backend..." -ForegroundColor Cyan
& .\.venv\Scripts\pytest.exe -v
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "[3/3] Kiểm tra TypeScript & Build frontend..." -ForegroundColor Cyan
Push-Location "frontend"
& npm.cmd run typecheck
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
& npm.cmd run build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "=== Tất cả kiểm thử và build đều PASS! ===" -ForegroundColor Green
