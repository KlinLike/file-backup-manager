@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ════════════════════════════════════
echo   文件备份工具 - 启动中...
echo ════════════════════════════════════

:: ── 尝试从 config.json 读取 conda_env ──
set "CONDA_ENV="
for /f "usebackq delims=" %%a in (`conda run -n base python -c "import json; c=json.load(open('config.json','r',encoding='utf-8')); print(c.get('conda_env',''))" 2^>nul`) do (
    set "CONDA_ENV=%%a"
)

if not "%CONDA_ENV%"=="" (
    echo 使用 conda 环境: %CONDA_ENV%
    echo.
    conda run -n %CONDA_ENV% python main.py
) else (
    echo 使用默认 Python 环境
    echo.
    python main.py
)

echo.
echo 程序已退出。
pause
