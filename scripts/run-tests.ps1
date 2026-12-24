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

Write-Host "[1/4] Kiểm tra Alembic migration..." -ForegroundColor Cyan
Push-Location "backend"
& .\.venv\Scripts\alembic.exe upgrade head
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

Write-Host "[2/4] Chạy pytest backend..." -ForegroundColor Cyan
& .\.venv\Scripts\pytest.exe -v
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "[3/4] Kiểm tra TypeScript gói Remotion (M10)..." -ForegroundColor Cyan
Push-Location "remotion"
& npm.cmd run typecheck
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "[4/4] Kiểm tra TypeScript & Build frontend..." -ForegroundColor Cyan
Push-Location "frontend"
& npm.cmd run typecheck
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
& npm.cmd run build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "=== Tất cả kiểm thử và build đều PASS! ===" -ForegroundColor Green
