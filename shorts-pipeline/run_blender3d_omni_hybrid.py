r"""
우진토탈하우징 공식 표준 CLI 실행기 — Blender 5.3.1 강체 3D + Gemini Omni V2V + 실물 100% 일치 (정상속도 1.00x)
=================================================================================================================
통합관리센터(`blender3d_real_100x`) 및 CLI에서 1회 호출로 동일한 검증 파이프라인을 재실행합니다.

영구 준수 원칙:
  1) Blender 5.3.1 OPTIX GPU 강체 3D -> Gemini Omni 1.2 Flash 1080p V2V 초실사화 (형태 왜곡·AI 손 0%)
  2) FFmpeg `zoompan` 영구 금지 -> `render_subpixel_smooth_cut` (0.000px 무흔들림) + 동일 현장·동일 공법 실물 100% 일치
  3) `Charon` 1.00x 정상 속도(가속 없음) + 음성/자막 무겹침·무잘림 하드 게이트 + 신규 화이트 로고(+50% 110px)
  4) 대표님 육안 검토·명시적 승인 전 유튜브/인스타 업로드·예약 큐 등록 절대 금지 (`REVIEW READY — NOT UPLOADED`)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
RENDER3D_DIR = HERE / "render3d"
SHORTS_WORK_ROOT = Path(r"D:\숏츠") if (os.name == "nt" and Path("D:/").exists()) else (HERE / "output" / "blender3d_hybrid")


def resolve_blender_exe() -> Path | None:
    """Cross-platform Blender executable resolver (Linux Ubuntu server + Windows PCs)."""
    for env_key in ("BLENDER_EXE", "BLENDER_BIN"):
        val = (os.environ.get(env_key) or "").strip()
        if val and Path(val).is_file():
            return Path(val)
    found = shutil.which("blender")
    if found and Path(found).is_file():
        return Path(found)
    candidates: list[Path] = []
    if os.name == "nt":
        pf = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Blender Foundation"
        if pf.is_dir():
            for d in sorted(pf.glob("Blender*"), reverse=True):
                candidates.append(d / "blender.exe")
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "Programs" / "Blender" / "blender-5.3.1-windows-x64" / "blender.exe")
            bdir = Path(local_app) / "Programs" / "Blender"
            if bdir.is_dir():
                candidates.extend(sorted(bdir.glob("*/blender.exe"), reverse=True))
    else:
        candidates.extend([
            Path("/usr/bin/blender"),
            Path("/usr/local/bin/blender"),
            Path("/snap/bin/blender"),
            Path("/opt/blender/blender"),
            Path.home() / "blender" / "blender",
            Path.home() / ".local" / "bin" / "blender",
        ])
    for c in candidates:
        if c.is_file():
            return c
    return None


def _get_ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise FileNotFoundError(
            "FFmpeg를 찾을 수 없습니다. `sudo apt-get install -y ffmpeg` 또는 `pip install imageio-ffmpeg`를 실행해 주세요."
        ) from exc


BLENDER_EXE = resolve_blender_exe()
OMNI_GEN_PY = Path.home() / ".gemini" / "config" / "plugins" / "gemini-api" / "skills" / "gemini-omni-flash-api" / "scripts" / "video" / "generate_video.py"

PRESETS = {
    "ep03_pa38_hwamyeong": {
        "name": "화명코오롱 45평 매립 블랙 라인조명 (PA-38)",
        "slug": "busan-bukgu-hwamyeong-kolon-45py",
        "blender_script": RENDER3D_DIR / "blender_ep03_pa38_line_led.py",
        "frames_dir": SHORTS_WORK_ROOT / "_pa38_hwamyeong_3d_20261229" / "_blender_frames",
        "raw_mp4": SHORTS_WORK_ROOT / "_pa38_hwamyeong_3d_20261229" / "_work" / "blender_pa38_raw.mp4",
        "omni_mp4": SHORTS_WORK_ROOT / "_pa38_hwamyeong_3d_20261229" / "_work" / "stage1_pa38_omni_v2v.mp4",
        "master_script": HERE / "build_pa38_hwamyeong_blender_master.py",
        "omni_prompt": (
            "Enhance this architectural 3D construction cutaway video into ultra-photorealistic luxury interior cinema footage "
            "while keeping EVERY rigid object trajectory, camera path, timing, and geometry 100% identical to the input video. "
            "Upgrade materials realistically: natural straight-grain European spruce timber battens, raw concrete ceiling slab, "
            "realistic dual-layer gypsum plasterboard with crisp chalk cut edges, fine satin anodized matte-black extruded aluminum "
            "recessed linear LED track channel, realistic metallic black drywall screws rotating cleanly into the aluminum flange, "
            "authentic woven fiberglass crack-prevention mesh tape, and smooth matte architectural eggshell white interior paint "
            "(ultra-even uniform warm-white tone, ZERO blotches, ZERO mottled concrete or stucco). "
            "Keep all 16 circular warm 3000K optical LED lenses razor-distinct. "
            "Pure disembodied 3D architectural CGI visualization: strictly ZERO human hands, ZERO fingers, ZERO tools, ZERO text, ZERO watermarks. "
            "Sound design: crisp mechanical architectural ASMR only. No dialogue, no background music."
        ),
    },
    "ep04_hiddendoor_hakjang": {
        "name": "학장 무학 32평 무문선 히든도어 (5단계 정밀 시공)",
        "slug": "busan-sasang-hakjang-muhak-32py-remodeling",
        "blender_script": RENDER3D_DIR / "blender_ep04_hiddendoor_hakjang.py",
        "blender_duration": "14.5",
        "frames_dir": SHORTS_WORK_ROOT / "_hiddendoor_hakjang_3d_20261229" / "_blender_frames_v2",
        "raw_mp4": SHORTS_WORK_ROOT / "_hiddendoor_hakjang_3d_20261229" / "_work" / "blender_hiddendoor_v2_raw.mp4",
        "omni_mp4": SHORTS_WORK_ROOT / "_hiddendoor_hakjang_3d_20261229" / "_work" / "stage1_hiddendoor_v2_omni_v2v.mp4",
        "master_script": HERE / "build_hiddendoor_hakjang_blender_master.py",
        "omni_prompt": (
            "Enhance this architectural 3D frameless hidden door construction cutaway video into ultra-photorealistic luxury interior cinema footage "
            "while keeping EVERY rigid object trajectory, camera path, timing, and geometry 100% identical to the input video. "
            "Upgrade materials realistically: natural straight-grain European spruce timber studs, dual-layer gypsum plasterboard with crisp chalk cut edges, "
            "fine satin anodized extruded aluminum concealed door jamb frame with black EPDM acoustic gasket, realistic metallic black drywall screws rotating cleanly into the aluminum flange, "
            "authentic crisp woven white fiberglass crack-prevention mesh tape, and smooth matte architectural eggshell light warm-greige interior wall paint "
            "(ultra-even uniform calm light warm-greige tone, ZERO blotches, ZERO mottled stucco or concrete). "
            "Pure disembodied 3D architectural CGI visualization: strictly ZERO human hands, ZERO fingers, ZERO tools, ZERO text, ZERO watermarks. "
            "Sound design: crisp mechanical architectural ASMR only. No dialogue, no background music."
        ),
    },
}


def resolve_preset(preset: str = "", slug: str = "") -> str | None:
    p = (preset or "").strip().lower()
    if p in PRESETS:
        return p
    s = (slug or "").strip().lower()
    if any(k in s for k in ("hakjang", "muhak", "hiddendoor", "히든도어")):
        return "ep04_hiddendoor_hakjang"
    if any(k in s for k in ("hwamyeong", "pa38", "kolon-45py", "화명")):
        return "ep03_pa38_hwamyeong"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="우진토탈하우징 Blender 5.3.1 + Omni V2V + 실물 100% 일치 (1.00x 표준)")
    parser.add_argument("--preset", default="", help="ep03_pa38_hwamyeong | ep04_hiddendoor_hakjang")
    parser.add_argument("--slug", default="", help="홈페이지 시공 현장 slug (자동 프리셋 매칭)")
    parser.add_argument("--force-blender", action="store_true", help="캐시된 Blender 3D MP4가 있어도 강제 재렌더링")
    parser.add_argument("--force-omni", action="store_true", help="캐시된 Omni V2V MP4가 있어도 강제 재생성")
    parser.add_argument("--video-pace", default="standard", help="속도 (표준: standard 1.00x)")
    parser.add_argument("--voice-emotion", default="luxury_architect")
    parser.add_argument("--voice-engine", default="gemini")
    parser.add_argument("--gemini-voice", default="Charon")
    args = parser.parse_args()

    for env_p in (HERE / ".env", HERE.parent / ".env", HERE.parent / "woojin-blog-studio" / ".env"):
        if env_p.exists():
            load_dotenv(env_p, override=False)
    if not os.getenv("GEMINI_API_KEY") and os.getenv("GOOGLE_API_KEY"):
        os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]

    preset_key = resolve_preset(args.preset, args.slug)
    if not preset_key:
        raise ValueError(
            f"선택한 현장(slug='{args.slug}') 전용 3D 하이브리드 프리셋이 없습니다. "
            f"지원 프리셋: {', '.join(PRESETS.keys())} "
            "(다른 현장은 통합관리센터의 일반 숏츠 포맷 또는 순수 3D physics_ab_3d_loop 모드를 사용해 주세요.)"
        )
    cfg = PRESETS[preset_key]
    print(f"[BLENDER3D_REAL_100X] preset={preset_key} | {cfg['name']} | pace={args.video_pace} | voice={args.gemini_voice}")

    # 1) Blender rigid 3D render (reuses cached raw MP4 unless --force-blender)
    raw_mp4: Path = cfg["raw_mp4"]
    if args.force_blender or not raw_mp4.exists() or raw_mp4.stat().st_size < 100_000:
        blender_exe = resolve_blender_exe()
        if not blender_exe or not blender_exe.is_file():
            install_hint = (
                "Ubuntu/Linux 서버에 Blender를 설치해 주세요: "
                "`sudo snap install blender --classic` 또는 `sudo apt-get update && sudo apt-get install -y blender` "
                "(또는 BLENDER_EXE 환경변수 지정)"
                if os.name != "nt"
                else "Windows에 Blender 5.3+를 설치하거나 BLENDER_EXE 환경변수를 지정해 주세요."
            )
            raise FileNotFoundError(f"Blender 실행 파일을 찾을 수 없습니다. {install_hint}")
        frames_dir: Path = cfg["frames_dir"]
        frames_dir.mkdir(parents=True, exist_ok=True)
        dur_str = str(cfg.get("blender_duration", "10.0"))
        print(f"[1/3] Rendering rigid Blender 3D ({blender_exe}) -> {frames_dir}")
        subprocess.run([
            str(blender_exe), "--background", "--python", str(cfg["blender_script"]),
            "--", "--mode", "full", "--fps", "24", "--duration", dur_str,
            "--width", "720", "--height", "1280", "--samples", "20", "--out-dir", str(frames_dir),
        ], check=True)
        raw_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            _get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", "24", "-i", str(frames_dir / "frame_%04d.jpg"),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(raw_mp4),
        ], check=True)
    else:
        print(f"[1/3] Reusing cached Blender 3D MP4: {raw_mp4}")

    # 2) Gemini Omni 1.2 Flash 1080p V2V photoreal re-skin (reuses cached V2V unless --force-omni)
    omni_mp4: Path = cfg["omni_mp4"]
    if args.force_omni or not omni_mp4.exists() or omni_mp4.stat().st_size < 100_000:
        if not OMNI_GEN_PY.exists():
            raise FileNotFoundError(
                f"Gemini Omni V2V 스킬 스크립트가 이 환경에 설치되어 있지 않습니다: {OMNI_GEN_PY}\n"
                "해결: (1) GPU·Omni 플러그인이 설치된 로컬 PC 통합관리센터에서 실행하거나, "
                "(2) API 비용 0원 순수 Blender 3D 모드(`physics_ab_3d_loop`)를 선택해 주세요."
            )
        print(f"[2/3] Running Gemini Omni 1.2 Flash 1080p V2V -> {omni_mp4}")
        subprocess.run([
            sys.executable, str(OMNI_GEN_PY), cfg["omni_prompt"],
            "--video", str(raw_mp4),
            "--aspect-ratio", "9:16",
            "--resolution", "1080p",
            "--timeout", "600",
            "--output", str(omni_mp4),
        ], check=True)
    else:
        print(f"[2/3] Reusing cached Omni V2V MP4: {omni_mp4}")

    # 3) Master at 1.00x calm normal speed + 0.000px subpixel real-site photos + 6-frame QA (NEVER auto-uploads!)
    print(f"[3/3] Mastering 1.00x normal speed & 6-frame QA -> {cfg['master_script'].name}")
    subprocess.run([sys.executable, str(cfg["master_script"])], check=True)
    print("[COMPLETE — REVIEW FIRST] 대표님 육안 검토 및 명시적 승인 후에만 업로드하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
