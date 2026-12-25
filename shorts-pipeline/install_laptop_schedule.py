r"""
노트북 PC 원클릭 일일 쇼츠 스케줄 설치기
사용법 (노트북 터미널에서 git pull 후 1회 실행):
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\install_laptop_schedule.py
  (또는 python shorts-pipeline\install_laptop_schedule.py)

자동으로 수행하는 작업:
  1) Google Drive(`G:\내 드라이브\woojinhome\_shorts_handoff`)에서 staff_main / insil_van_sig 음성 프로필 자동 동기화
  2) 현재 노트북의 실제 저장소 경로·Python 실행 파일·출력 폴더를 자동 감지
  3) Antigravity 예약 자동화(`%USERPROFILE%\.gemini\config\sidecars\daily-youtube-shorts-autopilot\sidecar.json`) 등록
     - 매일 오전 9:13 (Asia/Seoul — 안전 규칙 v2026.12 정각 :00 회피) 실행
     - 최초 생성 시 비활성화(DISABLED) 상태 -> Antigravity Automations에서 'Enable' 클릭해 활성화!
  4) Antigravity가 꺼져 있어도 Windows 작업 스케줄러로 자동 실행할 수 있는 1줄 명령도 함께 안내
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from daily_shorts_autopilot import DRIVE_HANDOFF_ROOT, REPORTS_ROOT, ensure_local_voices_from_drive


def detect_python_exe() -> Path:
    venv_py = HERE / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists():
        return venv_py
    return Path(sys.executable).resolve()


def main() -> None:
    print("=== 우진토탈하우징 노트북 PC 일일 쇼츠 자동화 설치 ===")
    ensure_local_voices_from_drive()

    py_exe = detect_python_exe()
    script_path = (HERE / "daily_shorts_autopilot.py").resolve()
    repo_uri = REPO_ROOT.resolve().as_uri()
    reports_dir = REPORTS_ROOT
    reports_dir.mkdir(parents=True, exist_ok=True)
    reports_posix = reports_dir.as_posix()

    sidecar_dir = Path.home() / ".gemini" / "config" / "sidecars" / "daily-youtube-shorts-autopilot"
    sidecar_dir.mkdir(parents=True, exist_ok=True)
    sidecar_json = sidecar_dir / "sidecar.json"

    py_cmd = str(py_exe)
    run_cmd = f'"{py_cmd}" -u "{script_path}" --mode full --count 3 --selection-mode studio_random --voice-engine auto --auto-upload --upload-engine api'
    prompt = (
        f"PRIORITY #1 RULE: Enforce SNS Automation Safety Rules v2026.12 (.agents/rules/sns-upload-safety.md) without exception. "
        f"Run `{run_cmd}` to collect live views, likes, and comments from @인실반 YouTube Shorts, "
        f"randomly pick 3 distinct unused projects x 3 distinct Shorts Studio formats (`studio_random`) into {reports_dir}\\YYYY-MM-DD\\, "
        f"and schedule-upload them ONLY via official APIs (YouTube Data API v3 private + 6~24h jittered publishAt + Instagram Graph API +2~4h cross-offset queue; zero browser RPA). "
        f"Then read today's {reports_dir}\\YYYY-MM-DD\\daily_report.md and report a concise Korean summary with clickable file:// links and YouTube upload links."
    )

    cfg = {
        "builtin": "schedule",
        "args": [
            "CRON_TZ=Asia/Seoul 13 9 * * *",
            "--reuse-conversation",
            "agentapi",
            "new-conversation",
            "--",
            prompt,
        ],
        "restart_policy": "always",
        "display_name": "Daily YouTube Shorts Autopilot",
        "description": (
            f"Every day at 9:13 AM (Asia/Seoul, non-:00 jittered) on this laptop, checks @인실반 YouTube Shorts views and engagement, "
            f"generates 3 new Shorts across diverse formats into {reports_dir}\\YYYY-MM-DD\\, and schedules official API uploads under Safety Rules v2026.12."
        ),
        "agent_permissions": {
            "workspace_uris": [repo_uri],
            "access_grants": [
                f"command({py_cmd} -u)",
                "command(python -u)",
                f"read_file({reports_posix})",
            ],
        },
    }

    sidecar_json.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n[1/2] 노트북용 Antigravity 예약 자동화 설정 완료!")
    print(f"  - 저장소 경로 : {REPO_ROOT}")
    print(f"  - Python 경로 : {py_exe}")
    print(f"  - 리포트/출력 : {reports_dir}")
    print(f"  - Drive 미러  : {DRIVE_HANDOFF_ROOT / '_daily_reports'}")
    print(f"  - 설정 파일   : {sidecar_json}")

    print("\n[2/2] 다음 단계 (노트북에서 딱 1번 클릭):")
    print("  1) 노트북 Antigravity -> Automations 대시보드에서 'Daily YouTube Shorts Autopilot' 을 켜주세요(Enable).")
    print("  2) (선택) Antigravity가 꺼져 있어도 매일 오전 9:13(정각 회피) 자동 실행하려면 아래 명령을 노트북 PowerShell에 1회 붙여넣으세요:")
    bat_path = (HERE / "run_daily_autopilot.bat").resolve()
    print(f'     schtasks /Create /TN "WoojinDailyShortsAutopilot" /TR "\\"{bat_path}\\"" /SC DAILY /ST 09:13 /F')
    print("\n  ※ 중복 실행 방지를 위해 Antigravity Automations 또는 Windows 작업 스케줄러 중 한 곳만 켜두세요.")


if __name__ == "__main__":
    main()
