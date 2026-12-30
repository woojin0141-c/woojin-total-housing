"""
자유 주제 글쓰기용 AI 참고 시안 이미지 생성 서비스 (Gemini Nano Banana Image API).
- 공식 google-genai SDK + GEMINI_API_KEY 사용
- 실제 우진 쇼룸/시공 현장 사칭 금지 원칙 준수: 모든 생성 이미지에 "이해를 돕기 위한 AI 생성 참고 시안" 캡션 강제 첨부
- exports/ai_images/ 하위에 WebP(최대 1280px, EXIF 제거)로 안전 저장 및 경로 탈출 방지
"""
from __future__ import annotations

import io
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent.parent
AI_IMAGES_DIR = STUDIO_DIR / "exports" / "ai_images"
AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

KST = timezone(timedelta(hours=9))

IMAGE_MODEL_CANDIDATES = [
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-2.5-flash-image",
]

STYLE_GUIDES = {
    "interior_concept": (
        "Photorealistic Korean luxury minimalist apartment interior architecture photography, "
        "warm ivory and soft oak tones, clean molding-free ceiling, recessed linear lighting, "
        "natural morning daylight, architectural magazine editorial quality, NO text, NO watermark, NO logos."
    ),
    "material_detail": (
        "Macro architectural interior detail photography of Korean residential finishing materials: "
        "matte interior film doors, 600x600 porcelain tile joints, 9mm slim door frame, recessed LED cove lighting, "
        "clean studio daylight, crisp texture, NO text, NO watermark, NO logos."
    ),
    "before_after_mood": (
        "Clean bright modern Korean apartment renovation showcase photo, airy open living room and kitchen layout, "
        "built-in matte white cabinetry, warm neutral flooring, natural sunlight, ultra-clean architectural framing, "
        "NO text, NO watermark, NO logos."
    ),
}

CUT_THEMES = [
    ("거실·메인 공간 시안", "Wide-angle view of the living room and open circulation space"),
    ("주방·수납 디테일 시안", "Modern built-in kitchen cabinetry, clean countertop, warm pendant and indirect lighting"),
    ("욕실·타일 마감 시안", "Hotel-style Korean apartment bathroom with 600mm large-format porcelain tiles, indirect mirror lighting, clean glass partition"),
    ("현관·중문·조명 시안", "Minimalist apartment entryway with slim glass sliding door, floating shoe cabinet with warm under-glow lighting, porcelain floor tiles"),
]

INTENT_CUT_PROFILES: Dict[str, Dict[str, Any]] = {
    "new_apt": {
        "label": "신축 입주 아파트 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: BRAND-NEW 2026 Korean luxury high-rise apartment move-in interior (신축 아파트 입주). "
            "Pristine brand-new pale oak flooring, brand-new white walls, crisp modern window frames, brand-new architectural finishes. "
            "NEGATIVE CONSTRAINT: STRICTLY NO old dated apartment, NO worn floors, NO 1990s cherry/dark brown molding, NO outdated radiators, NO cramped old rooms."
        ),
        "cuts": [
            ("신축 거실 우물천장 간접등·실링팬 시안", "Brand-new spacious Korean apartment living room with recessed tray ceiling, warm 3000K indirect LED cove lighting, matte white ceiling fan, wide sheer curtains, bright sunlight"),
            ("신축 현관 초슬림 중문·신발장 간접등 시안", "Brand-new Korean apartment entryway with ultra-slim champagne-gold glass sliding middle door, floating matte white shoe cabinet with warm under-glow lighting, clean porcelain floor"),
            ("신축 주방 키친핏 냉장고장·팬트리 리폼 시안", "Brand-new Korean apartment kitchen with flush kitchen-fit Bespoke/Objet built-in refrigerator cabinetry, matte interior film finish, clean engineered stone countertop, indirect under-cabinet lighting"),
            ("신축 욕실 에폭시 줄눈·간접거울 시안", "Brand-new pristine Korean apartment bathroom with crisp large-format light beige tiles, clean epoxy grout lines, round backlit LED mirror, glass shower booth"),
        ],
    },
    "bathroom": {
        "label": "욕실·화장실 리모델링 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: ONLY Korean luxury hotel-style apartment BATHROOM interior photography. "
            "600x600 large-format warm beige/greige porcelain tiles, 45-degree jolly-cut corners, indirect mirror lighting, sleek frameless glass partition or tiled built-in bathtub. "
            "NEGATIVE CONSTRAINT: DO NOT show living room, bedroom, or kitchen — BATHROOM ONLY."
        ),
        "cuts": [
            ("600각 포세린 호텔식 욕실 전경 시안", "Luxury Korean hotel-style apartment bathroom with 600x600 warm greige porcelain tiles, wall-hung vanity, backlit LED mirror, bright clean architectural lighting"),
            ("샤워부스·조적욕조·매립선반 디테일 시안", "Minimalist Korean apartment bathroom shower zone with 45-degree jolly-cut recessed tile niche, matte nickel rain shower, frameless clear glass partition"),
            ("세면대·상부장 간접조명·도기 시안", "Close-up of modern Korean bathroom countertop ceramic basin, matte brushed nickel faucet, floating oak/white cabinet with warm under-glow"),
            ("천장 복합환풍기·타일 줄눈 마감 시안", "Upper architectural view of modern Korean bathroom flat ceiling with sleek recessed exhaust unit, diffused waterproof downlights, seamless porcelain tile wall"),
        ],
    },
    "kitchen": {
        "label": "주방·싱크대·아일랜드 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: ONLY modern Korean apartment KITCHEN interior photography. "
            "Matte white/warm-gray built-in cabinetry, facing island counter, flush kitchen-fit refrigerator cabinets, square stainless sink with sleek gooseneck faucet, warm indirect under-cabinet lighting. "
            "NEGATIVE CONSTRAINT: DO NOT show bathroom, bedroom, or entryway — KITCHEN ONLY."
        ),
        "cuts": [
            ("대면형 아일랜드 주방 전경 시안", "Modern Korean apartment open kitchen with wide facing island counter, matte warm-white cabinetry, minimalist linear pendant light"),
            ("키친핏 냉장고장·팬트리 수납벽 시안", "Built-in kitchen-fit refrigerator cabinet wall and tall pantry storage with handleless matte doors and seamless alignment"),
            ("사각싱크볼·상부장 간접조명 디테일 시안", "Modern Korean kitchen countertop with clean square stainless sink, brushed nickel gooseneck faucet, large porcelain backsplash, warm 3000K under-cabinet LED strip"),
            ("주방 홈바 카페장·다이닝 공간 시안", "Warm wood and matte white built-in kitchen home-bar cafe cabinet with recessed coffee station and soft indirect lighting"),
        ],
    },
    "kids_room": {
        "label": "아이방·맞춤가구·더룸 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: ONLY modern Korean apartment KIDS / STUDY ROOM custom built-in furniture interior photography. "
            "Space-saving integrated built-in bed, study desk, bookshelf, and matte white/light oak wardrobe in a bright, tidy compact Korean apartment bedroom. "
            "NEGATIVE CONSTRAINT: DO NOT show living room, kitchen, or bathroom — KIDS/STUDY ROOM ONLY."
        ),
        "cuts": [
            ("아이방 침대·책상·붙박이장 일체형 시안", "Bright compact Korean apartment kids room with custom space-saving built-in loft/storage bed, integrated white and light-oak desk, and tall wardrobe"),
            ("아이방 학습 책상·책장 수납 디테일 시안", "Clean Korean student study desk integrated with upper bookshelves, warm task LED lighting, natural daylight from window"),
            ("맞춤 붙박이장·숨은 파우더 수납 시안", "Matte cream handleless custom wardrobe with built-in niche vanity mirror and neat drawers in a Korean apartment bedroom"),
            ("자녀방 전체 동선·채광 시안", "Wide angle of a bright, tidy Korean apartment kids bedroom with warm neutral wallpaper, light wood flooring, and built-in custom furniture"),
        ],
    },
    "public": {
        "label": "관공서·공공시설·상업공간 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: ONLY modern Korean PUBLIC INSTITUTION / CULTURAL FACILITY / COMMERCIAL OFFICE interior photography. "
            "Fire-retardant architectural wall film panels, modular acoustic tile carpet flooring, clean LED linear ceiling lighting, professional conference room or public lobby counter. "
            "NEGATIVE CONSTRAINT: DO NOT show residential home, bed, sofa, or home kitchen — PUBLIC/COMMERCIAL SPACE ONLY."
        ),
        "cuts": [
            ("공공기관·회의실 방염 벽면·타일카펫 시안", "Modern Korean public institution conference and lecture hall with dark wood & matte gray fire-retardant architectural wall panels and acoustic tile carpet"),
            ("문화시설·로비 안내데스크·필름 마감 시안", "Clean Korean public cultural center reception lobby with minimalist architectural film counter, recessed linear ceiling lights, glass partition"),
            ("조정실·대기실 반사필름·우드 리폼 시안", "Modern Korean performance hall VIP waiting lounge with matte architectural wood film cabinetry, glass door frosted etching film, acoustic floor"),
            ("상업·오피스 복도 및 유리 파티션 시안", "Bright modern Korean commercial office corridor with slim glass partitions, clean fire-retardant wall panels, uniform modular carpet tiles"),
        ],
    },
    "old_remodel": {
        "label": "구축 아파트 올수리·창호·단열 전용 시안",
        "directive": (
            "STRICT CONSTRAINT: Completely renovated Korean apartment full remodeling (구축 올수리 완료) interior photography. "
            "New double-glazed energy-efficient white window sash, molding-free flat ceiling, 9mm ultra-slim door frames, seamless warm-white wallpaper and wide oak flooring, bright clean result."
        ),
        "cuts": [
            ("구축 올수리 거실·1등급 창호·무몰딩 시안", "Fully renovated Korean apartment living room with brand-new double-glazed insulated white window sash, molding-free flat ceiling, recessed downlights, warm oak floor"),
            ("9mm 문선·히든도어·보닥필름 복도 시안", "Renovated Korean apartment hallway featuring 9mm ultra-slim door frames, matte white interior film doors, seamless baseboard-free wall finish"),
            ("올수리 주방·아일랜드·타일 마감 시안", "Renovated Korean apartment kitchen with fresh matte cabinets, large-format porcelain wall tiles, clean dining pendant lighting"),
            ("올수리 현관 중문·단열 터닝도어 시안", "Renovated Korean apartment entryway with slim glass sliding middle door, insulated turning door to balcony, bright porcelain floor tiles"),
        ],
    },
}


def classify_topic_intent(topic: str = "", region: str = "", pyeong: str = "", field_notes: str = "") -> str:
    text = f"{topic} {region} {pyeong} {field_notes}".lower()
    if any(k in text for k in ("관공서", "공공", "수의계약", "아트센터", "미술관", "회의실", "오피스", "상가", "방염", "보닥월", "타일카펫")):
        return "public"
    if any(k in text for k in ("신축", "입주", "무옵션", "디아이엘", "리오몬트", "에코델타", "우미린", "사전점검", "입주박람회", "신축아파트")):
        return "new_apt"
    if any(k in text for k in ("아이방", "자녀방", "더룸", "더룸솔루션", "공부방", "학생방", "초등")):
        return "kids_room"
    if any(k in text for k in ("욕실", "화장실", "조적욕조", "휴젠뜨")) and not any(k in text for k in ("올수리", "전체 리모델링", "전체리모델링")):
        return "bathroom"
    if any(k in text for k in ("주방", "싱크대", "냉장고장", "아일랜드")) and not any(k in text for k in ("올수리", "전체 리모델링", "전체리모델링")):
        return "kitchen"
    if any(k in text for k in ("구축", "창호", "샤시", "단열", "올수리", "9mm", "무몰딩")):
        return "old_remodel"
    return "general"


def _extract_image_bytes(resp: Any) -> Optional[bytes]:
    candidates = getattr(resp, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            inline = getattr(part, "inline_data", None)
            if inline is not None:
                data = getattr(inline, "data", None)
                if isinstance(data, (bytes, bytearray)) and len(data) > 1000:
                    return bytes(data)
    return None


def resolve_safe_ai_image_path(filename: str) -> Optional[Path]:
    """Safely resolve a generated AI image filename inside exports/ai_images/."""
    name = os.path.basename(str(filename or "").strip())
    if not name or not re.match(r"^[a-zA-Z0-9_\-\.]+\.(webp|png|jpg|jpeg)$", name):
        return None
    AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    target = (AI_IMAGES_DIR / name).resolve()
    root = AI_IMAGES_DIR.resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


def generate_free_topic_images(
    *,
    topic: str,
    region: str = "",
    pyeong: str = "",
    style: str = "interior_concept",
    count: int = 2,
    field_notes: str = "",
) -> Dict[str, Any]:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key.lower() in ("your_key_here", "none"):
        return {
            "ok": False,
            "error": "GEMINI_API_KEY가 설정되어 있지 않아 AI 참고 시안 이미지를 생성할 수 없습니다.",
            "images": [],
        }

    try:
        from google import genai
        from google.genai import types
    except Exception as exc:
        return {
            "ok": False,
            "error": f"google-genai SDK를 불러올 수 없습니다: {exc}",
            "images": [],
        }

    n_count = max(1, min(4, int(count or 2)))
    style_key = style if style in STYLE_GUIDES else "interior_concept"
    style_prompt = STYLE_GUIDES[style_key]
    clean_topic = (topic or "부산 아파트 인테리어").strip()[:80]
    context_line = " ".join(x for x in [region, pyeong, clean_topic] if x).strip()
    notes_hint = (field_notes or "").strip()[:180]

    intent_key = classify_topic_intent(clean_topic, region, pyeong, notes_hint)
    intent_profile = INTENT_CUT_PROFILES.get(intent_key)
    cuts_pool = intent_profile["cuts"] if intent_profile else CUT_THEMES
    intent_directive = intent_profile["directive"] if intent_profile else ""
    intent_label = intent_profile["label"] if intent_profile else "일반 인테리어 참고 시안"

    AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    client = genai.Client(api_key=api_key)
    ts = datetime.now(KST).strftime("%Y%m%d_%H%M%S")

    results: List[Dict[str, Any]] = []
    model_used = ""
    last_err = ""

    for idx in range(n_count):
        cut_label, cut_en = cuts_pool[idx % len(cuts_pool)]
        prompt = (
            f"{style_prompt}\n"
            f"{intent_directive}\n"
            f"Scene focus (MUST match title topic strictly): {cut_en}.\n"
            f"Design theme context: {context_line}."
        )
        if notes_hint:
            prompt += f"\nKey material/feature cues: {notes_hint}."

        img_bytes: Optional[bytes] = None
        for m_name in IMAGE_MODEL_CANDIDATES:
            try:
                resp = client.models.generate_content(
                    model=m_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                )
                img_bytes = _extract_image_bytes(resp)
                if img_bytes:
                    model_used = m_name
                    break
            except Exception as exc:
                last_err = f"{m_name}: {type(exc).__name__} ({str(exc)[:120]})"
                continue

        if not img_bytes:
            continue

        # Convert to clean WebP (max width 1280px, strip EXIF)
        try:
            im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            if im.width > 1280:
                nh = int(im.height * (1280 / im.width))
                im = im.resize((1280, nh), Image.LANCZOS)
            fname = f"ai_ref_{ts}_{idx + 1:02d}.webp"
            out_path = AI_IMAGES_DIR / fname
            im.save(out_path, format="WEBP", quality=86, method=4)
            caption = f"※ 이해를 돕기 위한 AI 생성 참고 시안입니다 ({clean_topic} — {cut_label})"
            results.append({
                "index": idx + 1,
                "label": cut_label,
                "filename": fname,
                "url": f"/api/ai/generated-image/{fname}",
                "caption": caption,
                "placementMarker": f"[AI 참고 시안 {idx + 1:02d}: {cut_label} — 이해를 돕기 위한 AI 생성 참고 이미지입니다]",
                "width": im.width,
                "height": im.height,
            })
        except Exception as exc:
            last_err = f"WebP 저장 실패: {exc}"
            continue

        if idx + 1 < n_count:
            time.sleep(0.3)

    if not results:
        return {
            "ok": False,
            "error": last_err or "AI 이미지 생성에 실패했습니다.",
            "images": [],
        }

    return {
        "ok": True,
        "modelUsed": model_used,
        "count": len(results),
        "images": results,
        "notice": f"AI 참고 시안 이미지 {len(results)}장 생성 완료 ({model_used}) — 블로그 삽입 시 'AI 참고 시안' 안내 문구를 함께 표기하세요.",
    }
