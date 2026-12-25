@echo off
chcp 65001 >nul
cd /d "%~dp0"
set STUDIO_PORT=8766
echo ============================================================
echo   우진토탈하우징 통합관리센터 v4.0 (http://localhost:8766)
echo   홈페이지 GEO · 블로그 · 유튜브 · 인스타 · 견적 포털 관제
echo ============================================================
if not exist ".venv\Scripts\python.exe" (
    echo [Setup] 가상환경 생성 및 필수 패키지 설치 중...
    py -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)
start "" http://localhost:8766
.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8766 --workers 1
pause
