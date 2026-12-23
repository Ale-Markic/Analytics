@echo off
chcp 65001 >nul
echo ======================================================
echo   Exportando Base de Datos Compartible - Muniz
echo ======================================================
if exist "%~dp0backend\.venv\Scripts\python.exe" (
    "%~dp0backend\.venv\Scripts\python.exe" "%~dp0exportar_base_datos.py"
) else if exist "%USERPROFILE%\anaconda3\python.exe" (
    "%USERPROFILE%\anaconda3\python.exe" "%~dp0exportar_base_datos.py"
) else (
    python "%~dp0exportar_base_datos.py"
)
echo.
if %ERRORLEVEL% EQU 0 (
    echo Abriendo carpeta base_datos_muniz...
    explorer "%~dp0base_datos_muniz"
) else (
    echo Hubo un error al exportar. Revisa el mensaje de arriba.
)
pause
