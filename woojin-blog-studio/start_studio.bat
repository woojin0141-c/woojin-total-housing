@echo off
chcp 65001 >nul
cd /d "%~dp0"
set STUDIO_PORT=8766
echo ============================================================
echo   우진토탈하우징 통합관리센터 v4.0 (호환 실행기 · 포트 8766)
echo   권장 실행 파일: 우진통합관리센터.bat
echo ============================================================
if not exist ".venv\Scripts\python.exe" (
    echo [Setup] Creating virtual environment and installing dependencies...
    py -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)
start "" http://localhost:8766
.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8766 --workers 1
pause
