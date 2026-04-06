@echo off
cd /d "%~dp0"

set "PORT=8080"
for /f "usebackq delims=" %%p in (`python -c "import json; print(json.load(open('config.json',encoding='utf-8')).get('port',8080))" 2^>nul`) do set "PORT=%%p"

echo ====================================
echo   File Backup Manager
echo ====================================
echo.
echo   Open in browser when ready:
echo   http://localhost:%PORT%/
echo.
echo   (Port is read from config.json)
echo ====================================
echo.

set "CONDA_ENV="
for /f "usebackq delims=" %%a in (`python -c "import json,sys; c=json.load(open('config.json',encoding='utf-8')); v=c.get('conda_env',''); v and print(v)" 2^>nul`) do (
    set "CONDA_ENV=%%a"
)

if defined CONDA_ENV (
    echo Using conda env: %CONDA_ENV%
    echo.
    conda run -n %CONDA_ENV% python main.py
) else (
    echo Using default Python
    echo.
    python main.py
)

echo.
echo Process exited. Press any key to close.
pause >nul
