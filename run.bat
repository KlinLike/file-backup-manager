@echo off
cd /d "%~dp0"

echo ====================================
echo   File Backup Manager - Starting...
echo ====================================

set "CONDA_ENV="
for /f "usebackq delims=" %%a in (`conda run -n base python -c "import json; c=json.load(open('config.json','r',encoding='utf-8')); print(c.get('conda_env',''))" 2^>nul`) do (
    set "CONDA_ENV=%%a"
)

if not "%CONDA_ENV%"=="" (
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
