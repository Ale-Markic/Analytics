@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

echo ============================================================
echo   Handball Tactical Studio - Arranque local (Windows)
echo ============================================================

if not exist "%ROOT_DIR%\backend\.venv\Scripts\python.exe" (
    echo [ERROR] No se encontro backend\.venv\Scripts\python.exe
    echo Ejecuta primero la configuracion del entorno virtual.
    pause
    exit /b 1
)

if not exist "%ROOT_DIR%\frontend\node_modules" (
    echo [INFO] Instalando dependencias del frontend...
    pushd "%ROOT_DIR%\frontend"
    call npm.cmd install
    if errorlevel 1 (
        popd
        echo [ERROR] Fallo npm install en frontend.
        pause
        exit /b 1
    )
    popd
)

echo [1/3] Aplicando migraciones de base de datos (Alembic)...
pushd "%ROOT_DIR%\backend"
"%ROOT_DIR%\backend\.venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
    popd
    echo [ERROR] Fallo la migracion de Alembic.
    pause
    exit /b 1
)
popd

echo [2/3] Iniciando Backend FastAPI en http://127.0.0.1:8000 ...
start "Handball Backend (FastAPI)" cmd /k "cd /d "%ROOT_DIR%\backend" && "%ROOT_DIR%\backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [3/3] Iniciando Frontend Vite en http://localhost:5173 ...
start "Handball Frontend (Vite)" cmd /k "cd /d "%ROOT_DIR%\frontend" && npm.cmd run dev"

echo Esperando 3 segundos para abrir el navegador...
timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Aplicacion iniciada. Cerra las ventanas de Backend/Frontend para detener los servidores.
endlocal
