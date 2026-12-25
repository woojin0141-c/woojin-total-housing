@echo off
chcp 65001 >nul
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "REPO_DIR=C:\Users\wooji\.gemini\antigravity\scratch\woojin-total-housing"
set "PY_EXE=%REPO_DIR%\shorts-pipeline\.venv\Scripts\python.exe"
set "SCRIPT=%REPO_DIR%\shorts-pipeline\daily_shorts_autopilot.py"
set "LOG_DIR=D:\숏츠\_daily_reports\logs"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "TODAY=%%i"
set "LOG_FILE=%LOG_DIR%\autopilot_%TODAY%.log"

echo ======================================================== >> "%LOG_FILE%"
echo [START] %DATE% %TIME% WoojinDailyShortsAutopilot (Official API Only / v2026.12) >> "%LOG_FILE%"
echo ======================================================== >> "%LOG_FILE%"

cd /d "%REPO_DIR%"
"%PY_EXE%" -u "%SCRIPT%" --mode full --count 3 --selection-mode studio_random --voice-engine auto --auto-upload --upload-engine api >> "%LOG_FILE%" 2>&1
set "EXIT_CODE=%ERRORLEVEL%"

echo [END] %DATE% %TIME% EXIT_CODE=%EXIT_CODE% >> "%LOG_FILE%"
exit /b %EXIT_CODE%
