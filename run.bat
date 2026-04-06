@echo off
cd /d "%~dp0"

echo ====================================
echo   File Backup Manager - Starting...
echo ====================================

:: Read conda_env from config.json using system python
set "CONDA_ENV="
for /f "usebackq delims=" %%a in (`python -c "import json,sys; c=json.load(open('config.json',encoding='utf-8')); v=c.get('conda_env',''); v and print(v)" 2^>nul`) do (
    set "CONDA_ENV=%%a"
)

if defined CONDA_ENV (
    echo Conda env: %CONDA_ENV%
    echo.
    conda run -n %CONDA_ENV% python main.py
) else (
    echo Using default Python
    echo.
    python main.py
)

echo.
echo Exited.
pause
