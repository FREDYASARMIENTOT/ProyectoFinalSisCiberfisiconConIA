@echo off
REM ============================================================================
REM  Lanzador de la webapp local - DOBLE CLIC, sin escribir comandos.
REM
REM  Uso:
REM    - Doble clic en este archivo, o
REM    - Desde VS Code: Ctrl+Shift+B, o
REM    - En PowerShell:  .\INICIAR.cmd
REM
REM  Arranca la web en http://127.0.0.1:8000 y abre el navegador.
REM  Estado de la ESP32-CAM y del cable USB se ven en la propia web.
REM ============================================================================
setlocal
cd /d "%~dp0"

echo.
echo ==============================================================
echo   SISTEMA CIBERFISICO - INICIO LOCAL
echo ==============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] No existe el entorno virtual .venv
    echo         Crealo con:  python -m venv .venv
    echo         Luego:       .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

echo   Web       : http://127.0.0.1:8000
echo   Wi-Fi     : Sarmiroa
echo   Puerto USB: COM11
echo.
echo   Arrancando... (cierra esta ventana para detener)
echo.

".venv\Scripts\python.exe" -m src.web.app --port COM11 --threshold 106 --wifi-ssid Sarmiroa --max-attempts 10

echo.
echo   El servidor se detuvo.
pause
endlocal