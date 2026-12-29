r"""
우진토탈하우징 숏츠/릴스 스타일 프리셋 관리자 (CLI + Python 모듈)

사용 예시:
  1) 저장된 스타일 목록 보기:
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --list

  2) 특정 스타일 상세 설정 보기:
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --show insilvan_vlog
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --show magazine_editorial

  3) 기본 스타일 변경 (앞으로 스타일 생략 시 자동 적용):
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --set-default insilvan_vlog
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --set-default magazine_editorial

  4) 기존 스타일 복사해서 나만의 새 스타일(예: 직원목소리+인실반손글씨) 1초 만에 만들기:
     shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --create staff_vlog --base insilvan_vlog --voice-profile staff_main --font fonts/Gaegu-Bold.ttf
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
STYLES_DIR = HERE / "styles"
ACTIVE_FILE = STYLES_DIR / "active_style.json"

# 쉬운 번호(1~9) 및 한글 별명 매핑
STYLE_ORDER = [
    ("1", "insilvan_vlog", "인실반 브이로그"),
    ("2", "magazine_editorial", "매거진 쇼룸"),
    ("3", "viral_story_letterbox", "썰·레터박스"),
    ("4", "fast_list_tips", "초고속 꿀템 리스트"),
    ("5", "luxury_hometour_silent", "무자막 홈투어"),
    ("6", "before_after_detail_loop", "15초 비포애프터 루프"),
    ("7", "kinetic_whip_cinema", "키네틱 휩팬 시네마"),
    ("8", "hiroom_empathy_story", "히로움형 소비자 공감 스토리"),
    ("9", "formatB_3d_hybrid", "3D 시공 단면 하이브리드"),
    ("12", "luxury_detail_macro_16s", "16초 디테일 매크로 루프"),
    ("13", "regret_top2_hook", "구축 후회 인테리어 TOP 2"),
    ("14", "pro_trade_step_breakdown", "현장 실무 공정·치수 해부"),
    ("15", "physics_ab_3d_loop", "3D 하자·물리 원리 A/B 실험 루프"),
]

STYLE_ALIASES: dict[str, str] = {}
for _num, _sid, _kor in STYLE_ORDER:
    STYLE_ALIASES[_num] = _sid
    STYLE_ALIASES[f"{_num}번"] = _sid
    STYLE_ALIASES[_kor] = _sid
    STYLE_ALIASES[_kor.replace(" ", "")] = _sid


def resolve_style_id(style_input: str | None) -> str:
    if not style_input:
        return get_default_style_id()
    key = style_input.strip()
    return STYLE_ALIASES.get(key, STYLE_ALIASES.get(key.replace(" ", ""), key))


def list_style_ids() -> list[str]:
    if not STYLES_DIR.exists():
        return []
    ordered = [sid for _, sid, _ in STYLE_ORDER if (STYLES_DIR / f"{sid}.json").exists()]
    extras = sorted(
        p.stem for p in STYLES_DIR.glob("*.json")
        if p.name != "active_style.json" and p.stem not in ordered
    )
    return ordered + extras


def get_default_style_id() -> str:
    if ACTIVE_FILE.exists():
        data = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
        sid = data.get("default_style", "")
        if sid and (STYLES_DIR / f"{sid}.json").exists():
            return sid
    ids = list_style_ids()
    return ids[0] if ids else "insilvan_vlog"


def set_default_style_id(style_id: str) -> None:
    sid = resolve_style_id(style_id)
    target = STYLES_DIR / f"{sid}.json"
    if not target.exists():
        raise FileNotFoundError(f"스타일 '{style_id}'을(를) 찾을 수 없습니다. 사용 가능: {list_style_ids()}")
    ACTIVE_FILE.write_text(
        json.dumps(
            {
                "default_style": sid,
                "updated_at": datetime.date.today().isoformat(),
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )


def load_style(style_id: str | None = None) -> dict[str, Any]:
    sid = resolve_style_id(style_id)
    p = STYLES_DIR / f"{sid}.json"
    if not p.exists():
        raise FileNotFoundError(f"스타일 '{style_id}'이(가) 없습니다. 사용 가능: {list_style_ids()}")
    return json.loads(p.read_text(encoding="utf-8"))


def resolve_font_path(font_spec: str) -> Path:
    import os
    p = Path(font_spec)
    candidates = [
        p if p.is_absolute() else (HERE / p).resolve(),
        HERE / "fonts" / p.name,
        Path(r"C:\Windows\Fonts") / p.name,
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts" / p.name,
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def create_custom_style(
    new_id: str,
    base_id: str,
    name: str | None = None,
    voice_engine: str | None = None,
    voice_profile: str | None = None,
    speed: float | None = None,
    subtitle_font: str | None = None,
    bgm_style: str | None = None,
) -> Path:
    base = copy.deepcopy(load_style(base_id))
    base["id"] = new_id
    base["name"] = name or f"{base['name']} (커스텀: {new_id})"
    if voice_engine:
        base["voice"]["engine"] = voice_engine
    if voice_profile:
        base["voice"]["profile"] = voice_profile
    if speed is not None:
        base["voice"]["speed"] = speed
    if subtitle_font:
        base["fonts"]["subtitle"] = subtitle_font
    if bgm_style:
        base["audio"]["bgm_style"] = bgm_style

    out = STYLES_DIR / f"{new_id}.json"
    out.write_text(json.dumps(base, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def print_style_list() -> None:
    default_id = get_default_style_id()
    num_map = {sid: (num, kor) for num, sid, kor in STYLE_ORDER}
    print("=== 우진토탈하우징 9대 릴스/쇼츠 스타일 도감 ===\n")
    for sid in list_style_ids():
        st = load_style(sid)
        mark = " ★ [기본값]" if sid == default_id else ""
        num, kor = num_map.get(sid, ("-", st.get("name", sid)))
        print(f"[{num}번] {kor}  (ID: {sid}){mark}")
        print(f"  - 특징   : {st.get('description')}")
        v = st.get("voice", {})
        f = st.get("fonts", {})
        a = st.get("audio", {})
        print(f"  - 목소리 : {v.get('tone_guide', v.get('engine'))}")
        print(f"  - 폰트   : 자막={Path(f.get('subtitle', '')).name} / 커버={Path(f.get('cover_title', '')).name}")
        print(f"  - 사운드 : BGM={a.get('bgm_style')} · SFX={a.get('sfx_style')}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 릴스/쇼츠 스타일 프리셋 관리자")
    parser.add_argument("--list", action="store_true", help="저장된 스타일 목록 보기")
    parser.add_argument("--show", default=None, help="특정 스타일 상세 JSON 출력")
    parser.add_argument("--set-default", default=None, help="기본 스타일 변경 (예: insilvan_vlog / magazine_editorial)")
    parser.add_argument("--create", default=None, help="기존 스타일을 복제해 새 스타일 ID 생성")
    parser.add_argument("--base", default="insilvan_vlog", help="--create 시 기준 스타일 ID")
    parser.add_argument("--name", default=None, help="--create 시 한글 스타일 이름")
    parser.add_argument("--voice-engine", default=None, choices=["qwen", "tuned", "edge"])
    parser.add_argument("--voice-profile", default=None, help="예: insil_van_sig 또는 staff_main")
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--font", default=None, help="자막 폰트 경로 (예: fonts/Gaegu-Bold.ttf)")
    parser.add_argument("--bgm", default=None, choices=["cute_marimba", "warm_jazz", "none"])
    args = parser.parse_args()

    if args.set_default:
        set_default_style_id(args.set_default)
        print(f"[완료] 기본 스타일이 '{args.set_default}'(으)로 변경되었습니다.")
        return

    if args.create:
        out = create_custom_style(
            new_id=args.create,
            base_id=args.base,
            name=args.name,
            voice_engine=args.voice_engine,
            voice_profile=args.voice_profile,
            speed=args.speed,
            subtitle_font=args.font,
            bgm_style=args.bgm,
        )
        print(f"[완료] 새 스타일 프리셋 생성됨: {out}")
        return

    if args.show:
        st = load_style(args.show)
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return

    print_style_list()


if __name__ == "__main__":
    main()
