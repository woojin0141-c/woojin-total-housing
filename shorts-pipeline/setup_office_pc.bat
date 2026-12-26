@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================
echo   우진토탈하우징 사무실 PC 최신화 및 쇼츠 중복 실행 방지 스크립트
echo ============================================================
echo.

REM 1) Locate repos on Office PC (supports Antigravity scratch or D:\woojin home)
set "HOUSING_DIR="
for %%D in (
    "%USERPROFILE%\.gemini\antigravity\scratch\woojin-total-housing"
    "D:\woojin home"
    "D:\woojin-total-housing"
) do (
    if exist "%%~D\.git" if not defined HOUSING_DIR set "HOUSING_DIR=%%~D"
)

set "PORTAL_DIR="
for %%D in (
    "%USERPROFILE%\.gemini\antigravity\scratch\woojin-contract-portal"
    "D:\woojin-contract-portal"
) do (
    if exist "%%~D\.git" if not defined PORTAL_DIR set "PORTAL_DIR=%%~D"
)

if defined HOUSING_DIR (
    echo [1/4] woojin-total-housing 최신 코드 받기: "!HOUSING_DIR!"
    git -C "!HOUSING_DIR!" pull --ff-only origin main
) else (
    echo [1/4] woojin-total-housing 로컬 폴더를 찾지 못했습니다 (건너뜀).
)
echo.

if defined PORTAL_DIR (
    echo [2/4] woojin-contract-portal 최신 코드 받기: "!PORTAL_DIR!"
    git -C "!PORTAL_DIR!" pull --ff-only origin main
) else (
    echo [2/4] woojin-contract-portal 로컬 폴더를 찾지 못했습니다 (건너뜀).
)
echo.

REM 2) Ensure Office PC does NOT run duplicate 9:00 AM Windows Task Scheduler job (Laptop is primary!)
echo [3/4] 사무실 PC 중복 쇼츠 스케줄(WoojinDailyShortsAutopilot) 비활성화 확인 중...
schtasks /Query /TN "WoojinDailyShortsAutopilot" >nul 2>&1
if %ERRORLEVEL%==0 (
    schtasks /Delete /TN "WoojinDailyShortsAutopilot" /F
    echo   -> 사무실 PC의 중복 Windows 작업 스케줄을 삭제했습니다 (노트북 단독 09:00 실행).
) else (
    echo   -> 사무실 PC에 중복 Windows 작업 스케줄 없음 (정상).
)
echo.

REM 3) Sync voice profiles from Google Drive + recycle port 8766 Control Center so new 12-format previews load!
if defined HOUSING_DIR (
    if exist "!HOUSING_DIR!\shorts-pipeline\.venv\Scripts\python.exe" (
        echo [4/5] Google Drive 공용 음성 프로필 동기화 중...
        "!HOUSING_DIR!\shorts-pipeline\.venv\Scripts\python.exe" -c "import sys; sys.path.insert(0, r'!HOUSING_DIR!\shorts-pipeline'); from daily_shorts_autopilot import ensure_local_voices_from_drive; ensure_local_voices_from_drive(); print('  -> 음성 프로필 동기화 완료!')"
    ) else (
        echo [4/5] Python 가상환경 미감지 (필요 시 install_office_control_center.bat 실행).
    )
    if exist "!HOUSING_DIR!\woojin-blog-studio\start_background.ps1" (
        echo [5/5] 통합관리센터(포트 8766) 최신 12대 숏츠·2.8초 미리보기 반영 재기동 중...
        powershell -NoProfile -ExecutionPolicy Bypass -Command "$c = Get-NetTCPConnection -LocalPort 8766 -State Listen -ErrorAction SilentlyContinue; foreach ($x in $c) { Stop-Process -Id $x.OwningProcess -Force -ErrorAction SilentlyContinue }"
        timeout /t 1 /nobreak >nul
        powershell -NoProfile -ExecutionPolicy Bypass -File "!HOUSING_DIR!\woojin-blog-studio\start_background.ps1"
        echo   -> 통합관리센터(http://127.0.0.1:8766) 재기동 완료!
    )
)

echo.
echo ============================================================
echo [완료] 사무실 PC 동기화 및 중복 실행 방지 점검이 끝났습니다!
echo  * 사무실 PC Antigravity -> Automations 에서
echo    'Daily YouTube Shorts Autopilot' 이 DISABLED 상태인지 확인해 주세요.
echo  * 매일 09:00 자동 3편 생성 + 10/14/19시 예약 발행은 노트북이 담당합니다.
echo ============================================================
pause
