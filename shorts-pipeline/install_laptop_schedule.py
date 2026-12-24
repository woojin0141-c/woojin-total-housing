r"""
노트북 PC 원클릭 일일 쇼츠 스케줄 설치기
사용법 (노트북 터미널에서 git pull 후 1회 실행):
  shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\install_laptop_schedule.py
  (또는 python shorts-pipeline\install_laptop_schedule.py)

자동으로 수행하는 작업:
  1) Google Drive(`G:\내 드라이브\woojinhome\_shorts_handoff`)에서 staff_main / insil_van_sig 음성 프로필 자동 동기화
  2) 현재 노트북의 실제 저장소 경로·Python 실행 파일·출력 폴더를 자동 감지
  3) Antigravity 예약 자동화(`%USERPROFILE%\.gemini\config\sidecars\daily-youtube-shorts-autopilot\sidecar.json`) 등록
     - 매일 오전 9:00 (Asia/Seoul) 실행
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
    run_cmd = f'"{py_cmd}" -u "{script_path}" --mode full --count 3 --voice-engine auto --auto-upload --upload-engine hybrid --schedule-times 10:00,14:00,19:00'
    prompt = (
        f"Run `{run_cmd}` to collect live views, likes, and comments from @인실반 YouTube Shorts, "
        f"generate 3 fresh Shorts in 3 diverse formats (B안 Gemini 3.8 Kore single-pass + C-1안 CEO voice ceo_main single-pass + visual format) "
        f"from 3 distinct unused projects into {reports_dir}\\YYYY-MM-DD\\, and automatically schedule-upload them at 10:00, 14:00, and 19:00 KST "
        f"using the hybrid uploader (dedicated Chrome Studio profile -> official YouTube API v3 fallback). "
        f"Then read today's {reports_dir}\\YYYY-MM-DD\\daily_report.md and report a concise Korean summary with clickable file:// links and YouTube upload links."
    )

    cfg = {
        "builtin": "schedule",
        "args": [
            "CRON_TZ=Asia/Seoul 0 9 * * *",
            "--reuse-conversation",
            "agentapi",
            "new-conversation",
            "--",
            prompt,
        ],
        "restart_policy": "always",
        "display_name": "Daily YouTube Shorts Autopilot",
        "description": (
            f"Every day at 9:00 AM (Asia/Seoul) on this laptop, checks @인실반 YouTube Shorts views and engagement, "
            f"and generates 3 new Shorts across diverse formats (B안 Gemini 3.8 + C-1안 CEO voice + visual style) into {reports_dir}\\YYYY-MM-DD\\."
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
    print("  2) (선택) Antigravity가 꺼져 있어도 매일 오전 9시 자동 실행하려면 아래 명령을 노트북 PowerShell에 1회 붙여넣으세요:")
    tr_cmd = f'\\"{py_exe}\\" -u \\"{script_path}\\" --mode full --count 3 --voice-engine auto --auto-upload --upload-engine hybrid --schedule-times 10:00,14:00,19:00'
    print(f'     schtasks /Create /TN "WoojinDailyShortsAutopilot" /TR "{tr_cmd}" /SC DAILY /ST 09:00 /F')
    print("\n  ※ 사무실 PC의 'Daily YouTube Shorts Autopilot'은 비활성화(DISABLED) 상태로 두시면 중복 실행되지 않습니다.")


if __name__ == "__main__":
    main()
