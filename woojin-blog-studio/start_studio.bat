@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   WOOJIN BLOG STUDIO v1 (http://localhost:8765)
echo   woojin0141 Read-Only Audit & Pre-Publish DNA Studio
echo ============================================================
if not exist ".venv\Scripts\python.exe" (
    echo [Setup] Creating virtual environment and installing dependencies...
    py -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)
start "" http://localhost:8765
.venv\Scripts\python.exe app.py
pause
