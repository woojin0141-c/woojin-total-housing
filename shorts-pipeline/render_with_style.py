r"""
스타일 프리셋 기반 원클릭 릴스/쇼츠 렌더 런처
- 저장된 스타일 프리셋(`styles/insilvan_vlog.json`, `styles/magazine_editorial.json` 등) 중 하나를 골라
  한 줄 명령으로 렌더링합니다.
- 스타일을 생략하면 `styles/active_style.json`에 설정된 기본 스타일을 자동 사용합니다.

사용 예시:
  1) 기본 스타일로 바로 실행:
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py

  2) 스타일 지정해서 실행:
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style insilvan_vlog
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style magazine_editorial

  3) 스타일 설정 일부만 즉석 덮어쓰기 (예: 인실반 브이로그 스타일에 직원 목소리 적용):
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style insilvan_vlog --voice-profile staff_main

  4) 실제 렌더링 전 프리셋 설정만 미리 확인 (--dry-run):
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style insilvan_vlog --dry-run
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from style_manager import get_default_style_id, list_style_ids, load_style, resolve_font_path, resolve_style_id

HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 스타일 프리셋 기반 원클릭 릴스/쇼츠 런처")
    parser.add_argument("--style", default=None, help=f"스타일 프리셋 ID (생략 시 기본값 사용. 목록: {', '.join(list_style_ids())})")
    parser.add_argument("--voice-engine", default=None, choices=["qwen", "tuned", "edge", "none"], help="목소리 엔진 즉석 오버라이드")
    parser.add_argument("--voice-profile", default=None, help="Qwen 복제 프로필 오버라이드 (예: insil_van_sig / staff_main)")
    parser.add_argument("--speed", type=float, default=None, help="말하기 속도 오버라이드")
    parser.add_argument("--reuse-voices", action="store_true", help="기존 생성된 음성 클립 재사용 (빠른 화면 재렌더링)")
    parser.add_argument("--dry-run", action="store_true", help="실행 명령과 폰트·목소리 유효성만 검증하고 종료")
    args = parser.parse_args()

    style_id = resolve_style_id(args.style)
    st = load_style(style_id)

    voice_engine = args.voice_engine or st["voice"]["engine"]
    voice_profile = args.voice_profile or st["voice"].get("profile", "insil_van_sig")
    speed = args.speed if args.speed is not None else float(st["voice"].get("speed", 1.03))
    builder = HERE / st.get("builder_script", "build_instagram_reel_v2.py")

    # Validate key assets before starting render
    sub_font = resolve_font_path(st["fonts"]["subtitle"])
    cover_font = resolve_font_path(st["fonts"]["cover_title"])
    print(f"=== 스타일 적용: [{style_id}] {st['name']} ===")
    print(f"• 빌더 스크립트 : {builder.name} (exists={builder.exists()})")
    print(f"• 자막 폰트     : {sub_font.name} (exists={sub_font.exists()})")
    print(f"• 커버 폰트     : {cover_font.name} (exists={cover_font.exists()})")
    print(f"• 목소리 엔진   : {voice_engine} (profile={voice_profile}, speed={speed}x)")
    print(f"• BGM / SFX     : {st['audio']['bgm_style']} / {st['audio']['sfx_style']} (무BGM본={st['audio']['export_nobgm_copy']})")

    if not builder.exists():
        raise FileNotFoundError(f"빌더 스크립트가 없습니다: {builder}")
    if not sub_font.exists() or not cover_font.exists():
        raise FileNotFoundError(f"폰트 파일을 확인해 주세요: sub={sub_font}, cover={cover_font}")

    cmd = [sys.executable, str(builder)]
    if builder.name == "build_instagram_reel_v2.py":
        eng = "qwen" if voice_engine == "qwen" else "tuned"
        cmd += ["--style", style_id, "--voice-engine", eng, "--voice-profile", voice_profile, "--speed", f"{speed:.2f}"]
        if args.reuse_voices:
            cmd.append("--reuse-voices")
    elif builder.name == "universal_style_builder.py":
        cmd += ["--style", style_id]
        if args.dry_run:
            cmd.append("--dry-run")
    elif builder.name == "daily_shorts_autopilot.py":
        eng = "gemini" if voice_engine in ("gemini", "tuned", "edge") else "qwen"
        cmd += ["--mode", "full", "--count", "1", "--format", style_id, "--voice-engine", eng]
        if eng == "qwen":
            cmd += ["--voice-profile", voice_profile]

    print(f"• 실행 명령     : {' '.join(cmd)}")
    if args.dry_run:
        if builder.name == "universal_style_builder.py":
            subprocess.run(cmd, check=True)
        print("\n[DRY-RUN 완료] 프리셋·폰트·빌더 검증 통과!")
        return

    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
