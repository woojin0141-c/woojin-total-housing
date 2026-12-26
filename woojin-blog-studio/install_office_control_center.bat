@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title 우진토탈하우징 통합관리센터 v4.1 사무실 PC 원클릭 설치기

echo ============================================================
echo   우진토탈하우징 통합관리센터 v4.1 사무실 PC 원클릭 설치 및 동기화
echo   (홈페이지 GEO · 블로그 49편 보호 · 3채널 ROI · 쇼츠 · MCP)
echo ============================================================
echo.

REM 1) 저장소 위치 자동 탐색 또는 신규 클론
set "HOUSING_DIR="
for %%D in (
    "%USERPROFILE%\.gemini\antigravity\scratch\woojin-total-housing"
    "D:\woojin home"
    "D:\woojin-total-housing"
    "C:\woojin-total-housing"
) do (
    if exist "%%~D\.git" if not defined HOUSING_DIR set "HOUSING_DIR=%%~D"
)

if defined HOUSING_DIR (
    echo [1/6] 기존 저장소 최신화: "!HOUSING_DIR!"
    git -C "!HOUSING_DIR!" fetch origin
    git -C "!HOUSING_DIR!" pull --ff-only origin main
) else (
    set "HOUSING_DIR=%USERPROFILE%\.gemini\antigravity\scratch\woojin-total-housing"
    echo [1/6] 저장소 신규 클론 중: "!HOUSING_DIR!"
    if not exist "%USERPROFILE%\.gemini\antigravity\scratch" mkdir "%USERPROFILE%\.gemini\antigravity\scratch"
    git clone https://github.com/woojin0141-c/woojin-total-housing.git "!HOUSING_DIR!"
    if errorlevel 1 (
        echo [오류] git clone 실패! Git 설치 및 로그인 상태를 확인해 주세요.
        pause
        exit /b 1
    )
)
echo.

REM 2) 사무실 PC 중복 쇼츠 스케줄 원천 차단 (노트북 단독 09:13 실행 원칙)
echo [2/6] 사무실 PC 중복 쇼츠 자동 스케줄 차단 점검 중...
schtasks /Query /TN "WoojinDailyShortsAutopilot" >nul 2>&1
if %ERRORLEVEL%==0 (
    schtasks /Delete /TN "WoojinDailyShortsAutopilot" /F >nul 2>&1
    echo   -> 중복 Windows 작업 스케줄(WoojinDailyShortsAutopilot)을 삭제했습니다.
) else (
    echo   -> 중복 Windows 작업 스케줄 없음 (정상 - 노트북 단독 실행).
)
echo.

REM 3) Google Drive 비공개 전용 폴더(_woojin_private_sync)에서 DB(.db) · .env · 인증 파일 안전 동기화
set "STUDIO_DIR=!HOUSING_DIR!\woojin-blog-studio"
set "SHORTS_DIR=!HOUSING_DIR!\shorts-pipeline"
set "PRIV_DRIVE="
for %%G in (
    "G:\내 드라이브\_woojin_private_sync"
    "G:\My Drive\_woojin_private_sync"
    "G:\내 드라이브\woojinhome\_shorts_handoff\_control_center_handoff"
) do (
    if exist "%%~G" if not defined PRIV_DRIVE set "PRIV_DRIVE=%%~G"
)

echo [3/6] Google Drive 비공개 전용 폴더(_woojin_private_sync)에서 DB 및 인증 파일 동기화 중...
if defined PRIV_DRIVE (
    if not exist "!STUDIO_DIR!\data" mkdir "!STUDIO_DIR!\data"
    if not exist "!STUDIO_DIR!\secrets" mkdir "!STUDIO_DIR!\secrets"

    if exist "!PRIV_DRIVE!\.env" (
        if not exist "!STUDIO_DIR!\.env" (
            copy /Y "!PRIV_DRIVE!\.env" "!STUDIO_DIR!\.env" >nul
            echo   -> .env 동기화 완료
        ) else (
            echo   -> 기존 .env 유지 (덮어쓰기 방지)
        )
    )
    if exist "!PRIV_DRIVE!\studio.db" (
        if not exist "!STUDIO_DIR!\data\studio.db" (
            copy /Y "!PRIV_DRIVE!\studio.db" "!STUDIO_DIR!\data\studio.db" >nul
            echo   -> SQLite DB(studio.db: 블로그 287편 · 보호 49편 · 유튜브 97편) 초기 동기화 완료
        ) else (
            echo   -> 기존 data\studio.db 유지 (덮어쓰기 방지)
        )
    )
    if exist "!PRIV_DRIVE!\style_dna.json" (
        copy /Y "!PRIV_DRIVE!\style_dna.json" "!STUDIO_DIR!\data\style_dna.json" >nul
        echo   -> 문체 DNA(style_dna.json) 동기화 완료
    )
    if exist "!PRIV_DRIVE!\youtube_client_secret.json" (
        copy /Y "!PRIV_DRIVE!\youtube_client_secret.json" "!STUDIO_DIR!\secrets\youtube_client_secret.json" >nul
        echo   -> 통합관리센터 YouTube OAuth 파일 동기화 완료
    )
    if exist "!PRIV_DRIVE!\shorts_pipeline.env" (
        if not exist "!SHORTS_DIR!\.env" (
            copy /Y "!PRIV_DRIVE!\shorts_pipeline.env" "!SHORTS_DIR!\.env" >nul
            echo   -> shorts-pipeline\.env (Gemini TTS/Omni API 키) 동기화 완료
        ) else (
            echo   -> 기존 shorts-pipeline\.env 유지 (덮어쓰기 방지)
        )
    )
    if exist "!PRIV_DRIVE!\client_secrets.json" (
        copy /Y "!PRIV_DRIVE!\client_secrets.json" "!SHORTS_DIR!\client_secrets.json" >nul
    )
    if exist "!PRIV_DRIVE!\youtube_token.json" (
        copy /Y "!PRIV_DRIVE!\youtube_token.json" "!SHORTS_DIR!\youtube_token.json" >nul
    )
    echo   -> Google Drive 비공개 폴더 동기화 완료!
) else (
    echo   -> [안내] Google Drive(G:\내 드라이브\_woojin_private_sync)를 찾지 못했습니다.
    echo      Google Drive 데스크톱 로그인 후 다시 실행하면 DB와 API 키가 자동 동기화됩니다.
)
echo.

REM 4) Python 가상환경(.venv) 생성 및 필수 패키지 설치
echo [4/6] 통합관리센터 Python 가상환경 및 패키지 설치 확인 중...
cd /d "!STUDIO_DIR!"
if not exist ".venv\Scripts\python.exe" (
    echo   -> Python 가상환경(.venv) 생성 중...
    py -3.13 -m venv .venv >nul 2>&1
    if errorlevel 1 (
        py -3 -m venv .venv >nul 2>&1
        if errorlevel 1 (
            python -m venv .venv
        )
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo [오류] Python 3.11+ 설치가 필요합니다. python.org 에서 설치 후 다시 실행해 주세요.
    pause
    exit /b 1
)
echo   -> 필수 패키지(FastAPI, kiwipiepy, google-genai, mcp 등) 설치/업데이트 중...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 (
    echo [오류] 패키지 설치 중 문제가 발생했습니다. 위 로그를 확인해 주세요.
    pause
    exit /b 1
)
echo.

REM 4-B) 숏츠 파이프라인 가상환경(.venv) · 음성 프로필 · 2.8초 미리보기 점검
if not exist "!SHORTS_DIR!\.venv\Scripts\python.exe" (
    echo   -> shorts-pipeline 가상환경(.venv) 초기 생성 및 필수 패키지 설치 중...
    cd /d "!SHORTS_DIR!"
    py -3.11 -m venv .venv >nul 2>&1
    if errorlevel 1 py -3 -m venv .venv >nul 2>&1
    if errorlevel 1 python -m venv .venv
    if exist ".venv\Scripts\pip.exe" (
        ".venv\Scripts\pip.exe" install -r requirements.txt >nul 2>&1
    )
    cd /d "!STUDIO_DIR!"
)
if exist "!SHORTS_DIR!\.venv\Scripts\python.exe" (
    echo   -> Google Drive 공용 음성 프로필(ceo_main · insil_van_sig 등) 동기화 중...
    "!SHORTS_DIR!\.venv\Scripts\python.exe" -c "import sys; sys.path.insert(0, r'!SHORTS_DIR!'); from daily_shorts_autopilot import ensure_local_voices_from_drive; ensure_local_voices_from_drive()" >nul 2>&1
)
if exist "!SHORTS_DIR!\preview_clips\formatB_3d_hybrid.mp4" (
    echo   -> 12대 숏츠 2.8초 미리보기 영상(preview_clips) 준비 완료!
)
if exist "%LOCALAPPDATA%\Programs\Blender\blender-5.3.1-windows-x64\blender.exe" (
    echo   -> Portable Blender 5.3.1 (3D 시공 단면 엔진) 설치 확인 완료!
) else (
    echo   -> [선택] 3D 시공 단면 직접 렌더링 시 Blender 5.3.1 포터블이 필요합니다 (통합관리센터 UI/실사 숏츠는 즉시 작동).
)
echo.

REM 5) 바탕화면 바로가기 + Windows 부팅 시 자동실행(시작프로그램) 등록
echo [5/6] 바탕화면 바로가기 및 Windows 로그인 시 자동실행 등록 중...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $lnk = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\우진토탈하우징 통합관리센터.lnk'); $lnk.TargetPath = '!STUDIO_DIR!\우진통합관리센터.bat'; $lnk.WorkingDirectory = '!STUDIO_DIR!'; $lnk.Description = '우진토탈하우징 통합관리센터 v4.2 (http://localhost:8766)'; $lnk.Save(); $auto = $ws.CreateShortcut([Environment]::GetFolderPath('Startup') + '\우진토탈하우징 통합관리센터 자동실행.lnk'); $auto.TargetPath = 'powershell.exe'; $auto.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"!STUDIO_DIR!\start_background.ps1\"'; $auto.WorkingDirectory = '!STUDIO_DIR!'; $auto.WindowStyle = 7; $auto.Description = 'Windows 로그인 시 우진토탈하우징 통합관리센터 v4.2(포트 8766) 자동 백그라운드 실행'; $auto.Save()"
echo   -> 바탕화면 바로가기 + Windows 자동실행 등록 완료!
echo.

REM 6) 기존 구버전 포트 8766 서버가 실행 중이면 깔끔하게 재기동 후 통합관리센터 열기
echo [6/6] 기존 구버전 서버(포트 8766) 정리 후 최신 통합관리센터를 실행합니다...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c = Get-NetTCPConnection -LocalPort 8766 -State Listen -ErrorAction SilentlyContinue; foreach ($x in $c) { Stop-Process -Id $x.OwningProcess -Force -ErrorAction SilentlyContinue }"
timeout /t 1 /nobreak >nul
echo ============================================================
echo   * 조회수 순 12대 숏츠 포맷 · 2.8초 실시간 미리보기 · 감정/속도 제어
echo   * SNS 안전 운영 규칙(v2026.12) 적용 완료!
echo   * 사무실 PC Antigravity -> Automations 에서
echo     'Daily YouTube Shorts Autopilot' 은 DISABLED 상태를 유지해 주세요.
echo   * 사내 다른 PC에서도 접속하려면 open_office_firewall.bat 을 관리자 권한 실행하세요.
echo ============================================================
echo.
call "!STUDIO_DIR!\우진통합관리센터.bat"
