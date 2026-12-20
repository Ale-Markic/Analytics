# Arranque rapido para Windows PowerShell
# Si PowerShell tiene ExecutionPolicy restringida, ejecutar con:
#   powershell -ExecutionPolicy Bypass -File .\start.ps1

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Handball Tactical Studio - Arranque local (Windows PS)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

if (-not (Test-Path $VenvPython)) {
    Write-Error "No se encontro $VenvPython. Configura el entorno virtual primero."
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[INFO] Instalando dependencias del frontend con npm.cmd..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    npm.cmd install
    $installCode = $LASTEXITCODE
    Pop-Location
    if ($installCode -ne 0) {
        Write-Error "Fallo npm.cmd install en frontend."
        exit $installCode
    }
}

Write-Host "[1/3] Aplicando migraciones de base de datos (Alembic)..." -ForegroundColor Green
Push-Location $BackendDir
& $VenvPython -m alembic upgrade head
$alembicCode = $LASTEXITCODE
Pop-Location
if ($alembicCode -ne 0) {
    Write-Error "Fallo la migracion de Alembic."
    exit $alembicCode
}

Write-Host "[2/3] Levantando Backend FastAPI (http://127.0.0.1:8000)..." -ForegroundColor Green
$backendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "[3/3] Levantando Frontend Vite (http://localhost:5173)..." -ForegroundColor Green
$frontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/c", "npm.cmd run dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"

Write-Host ""
Write-Host "Servidores activos:" -ForegroundColor Cyan
Write-Host "  - Frontend: http://localhost:5173"
Write-Host "  - Backend:  http://127.0.0.1:8000/docs"
Write-Host "Presiona Ctrl+C para detener ambos servicios." -ForegroundColor Yellow

try {
    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }
} finally {
    Write-Host "`nDeteniendo servidores..." -ForegroundColor Yellow
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($frontendProc -and -not $frontendProc.HasExited) {
        Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
