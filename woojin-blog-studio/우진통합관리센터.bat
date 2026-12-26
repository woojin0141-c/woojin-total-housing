@echo off
chcp 65001 >nul
title Woojin Control Center v4.1
cd /d "%~dp0"
set "STUDIO_PORT=8766"

echo ============================================================
echo   우진토탈하우징 통합관리센터 v4.1 (http://localhost:8766)
echo   홈페이지 GEO · 블로그 · 유튜브 · 인스타 · 숏츠 · 포털 관제
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [Setup] 가상환경 생성 및 필수 패키지 설치 중...
    py -m venv .venv
    .venv\Scripts\pip.exe install -r requirements.txt
)

.venv\Scripts\python.exe -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/health', timeout=1.5)" >nul 2>&1
if %errorlevel%==0 (
    echo.
    echo [안내] 통합관리센터가 이미 8766 포트에서 실행 중입니다.
    echo        브라우저 화면을 바로 열어드립니다.
    echo.
    start "" "http://localhost:8766"
    timeout /t 3 >nul
    exit /b 0
)

echo [실행] 서버를 시작합니다. 잠시 후 브라우저가 자동으로 열립니다...
start "" "http://localhost:8766"
.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8766 --workers 1
if %errorlevel% neq 0 (
    echo.
    echo [오류] 서버가 비정상 종료되었습니다. 위 메시지를 확인해 주세요.
    pause
)
