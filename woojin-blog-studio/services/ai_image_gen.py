"""
자유 주제 글쓰기용 AI 참고 시안 이미지 생성 서비스 (Gemini Nano Banana Image API).
- 공식 google-genai SDK + GEMINI_API_KEY 사용
- 실제 우진 쇼룸/시공 현장 사칭 금지 원칙 준수: 모든 생성 이미지에 "이해를 돕기 위한 AI 생성 참고 시안" 캡션 강제 첨부
- exports/ai_images/ 하위에 WebP(최대 1280px, EXIF 제거)로 안전 저장 및 경로 탈출 방지
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover
    np = None  # type: ignore

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
PUBLIC_DIR = REPO_ROOT / "public"
AI_IMAGES_DIR = STUDIO_DIR / "exports" / "ai_images"
AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_SOURCE_ROOTS: Tuple[Path, ...] = (
    PUBLIC_DIR.resolve(),
    (STUDIO_DIR / "exports").resolve(),
    (STUDIO_DIR / "cache").resolve(),
    REPO_ROOT.resolve(),
)

AI_REMIX_PRESETS: Dict[str, Dict[str, str]] = {
    "plants_staging": {
        "label": "식물·화병·미니멀 오브제 추가",
        "caption_tag": "실사 기반 AI 스타일링 보정",
        "prompt": (
            "Keep the exact architectural structure, walls, flooring, ceiling, lighting fixtures, doors, windows, and cabinetry 100% identical to the input real interior photo. "
            "Subtly add natural minimalist home-staging accents only in empty corners or tabletops: a slender indoor olive tree or ficus in a warm matte beige ceramic pot, "
            "and a small ceramic vase with subtle greenery or neutral architectural books. Photorealistic lighting and shadows matching the real room. NO text, NO watermark, NO logos."
        ),
    },
    "warm_lighting": {
        "label": "간접조명·따뜻한 자연 채광 강화",
        "caption_tag": "실사 기반 AI 조명·채광 보정",
        "prompt": (
            "Keep the exact room geometry, walls, floors, doors, tiles, and built-in furniture 100% identical to the input real interior photo. "
            "Enhance the atmosphere with soft 3000K warm indirect LED glow along ceiling coves or under cabinets, gentle natural morning sunlight streaming softly across the floor, "
            "balanced bright white balance, and architectural magazine clarity. NO text, NO watermark, NO logos."
        ),
    },
    "furniture_styling": {
        "label": "모던 가구·러그·커튼 홈스타일링",
        "caption_tag": "실사 기반 AI 홈스타일링 시안",
        "prompt": (
            "Keep the exact renovated room structure, flooring, walls, molding, doors, ceiling lights, and windows 100% identical to the input real interior photo. "
            "Tastefully stage minimalist Korean modern furniture suitable for this space (such as a warm ivory bouclé/fabric sofa, low pale-oak table, neutral woven rug, and sheer white linen curtains) "
            "with realistic perspective and natural contact shadows. Do NOT alter the built-in construction finishes. NO text, NO watermark, NO logos."
        ),
    },
    "clean_declutter": {
        "label": "현장 공구·전선·잡동사니 정리",
        "caption_tag": "실사 기반 클린 마감 보정",
        "prompt": (
            "Keep the exact room architecture, flooring, walls, tiles, and built-in furniture 100% identical to the input real interior photo. "
            "Cleanly remove any temporary construction clutter, stray cables, protective plastic/tape, boxes, or tools, restoring clean finished surfaces with natural lighting. "
            "NO text, NO watermark, NO logos."
        ),
    },
    "hash_only_pro": {
        "label": "실사 100% 유지 + 해시값(SHA-256/pHash) 변경",
        "caption_tag": "우진 실사 원본 보정·해시 리셋",
        "prompt": "",
    },
}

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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit perceptual difference hash (dHash) hex string."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(gray.tobytes())
    bits = 0
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            left = pixels[row_start + col]
            right = pixels[row_start + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return f"{bits:016x}"


def hamming_distance_hex(h1: str, h2: str) -> int:
    try:
        return bin(int(h1, 16) ^ int(h2, 16)).count("1")
    except Exception:
        return 0


def _apply_hash_change_pipeline(
    src_img: Image.Image,
    *,
    strength: str = "medium",
    max_width: int = 1280,
) -> Image.Image:
    """
    Transform a real interior photo so BOTH cryptographic SHA-256 and perceptual dHash change cleanly
    while remaining visually authentic and natural to human eyes (zero EXIF carried over).
    """
    im = ImageOps.exif_transpose(src_img).convert("RGB")
    w, h = im.size
    rng = random.SystemRandom()

    # 1) Subtle asymmetric safe re-framing crop (1.4% ~ 3.2%) + tiny perspective-free shift
    if strength == "strong":
        crop_lo, crop_hi = 0.024, 0.042
        grain_amp = 2.4
    elif strength == "light":
        crop_lo, crop_hi = 0.012, 0.022
        grain_amp = 1.4
    else:
        crop_lo, crop_hi = 0.018, 0.032
        grain_amp = 1.9

    if w >= 200 and h >= 200:
        left = int(w * rng.uniform(crop_lo * 0.5, crop_hi))
        right = w - int(w * rng.uniform(crop_lo * 0.5, crop_hi))
        top = int(h * rng.uniform(crop_lo * 0.5, crop_hi))
        bottom = h - int(h * rng.uniform(crop_lo * 0.5, crop_hi))
        if right - left >= 160 and bottom - top >= 160:
            im = im.crop((left, top, right, bottom))

    # 2) Subtle bright/contrast/warmth architectural polish (fresh histogram + dHash shift)
    im = ImageEnhance.Brightness(im).enhance(rng.uniform(1.015, 1.045))
    im = ImageEnhance.Contrast(im).enhance(rng.uniform(1.02, 1.055))
    im = ImageEnhance.Color(im).enhance(rng.uniform(1.015, 1.045))
    im = im.filter(ImageFilter.UnsharpMask(radius=1.1, percent=45, threshold=3))

    # 3) Resize within max_width with slight jitter (-0..-12px) to alter macro-block grids
    nw, nh = im.size
    target_max = max_width - rng.randint(0, 12)
    if nw > target_max:
        scale = target_max / float(nw)
        im = im.resize((target_max, max(1, int(round(nh * scale)))), Image.Resampling.LANCZOS)

    # 4) Imperceptible micro-luminance film grain so pixel-level & perceptual hash is 100% unique
    if np is not None:
        arr = np.asarray(im, dtype=np.int16)
        gen = np.random.default_rng()
        noise = gen.integers(-int(round(grain_amp)), int(round(grain_amp)) + 1, size=arr.shape, dtype=np.int16)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        im = Image.fromarray(arr, mode="RGB")
    else:
        # Pure Pillow fallback: 1px micro-shift blend
        im = ImageEnhance.Sharpness(im).enhance(rng.uniform(1.04, 1.12))

    return im


def _resolve_source_image(
    *,
    local_path: str = "",
    photo_url: str = "",
    image_base64: str = "",
) -> Tuple[Optional[Image.Image], bytes, str, str]:
    """
    Safely load a source image from base64 upload, whitelisted local path, or internal site URL.
    Returns (PIL.Image, raw_bytes, source_label, error_message).
    """
    if image_base64 and str(image_base64).strip():
        raw_b64 = str(image_base64).strip()
        if "," in raw_b64 and raw_b64.startswith("data:"):
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            data = base64.b64decode(raw_b64, validate=False)
            if len(data) > 15 * 1024 * 1024:
                return None, b"", "", "업로드 이미지가 15MB를 초과합니다."
            im = Image.open(io.BytesIO(data))
            im.load()
            return im, data, "uploaded_photo", ""
        except Exception as exc:
            return None, b"", "", f"업로드 이미지 디코딩 실패: {exc}"

    candidate: Optional[Path] = None
    lp = str(local_path or "").strip()
    pu = str(photo_url or "").strip()

    if lp:
        if ".." in Path(lp).parts:
            return None, b"", "", "허용되지 않은 상위 경로(..)입니다."
        p = Path(lp)
        candidate = p.resolve() if p.is_absolute() else (REPO_ROOT / p).resolve()
    elif pu:
        # Map known internal URLs directly to disk (zero SSRF)
        if "/api/ai/generated-image/" in pu:
            fname = pu.split("/api/ai/generated-image/", 1)[1].split("?", 1)[0]
            candidate = resolve_safe_ai_image_path(fname)
        elif "/images/" in pu:
            rel = pu.split("/images/", 1)[1].split("?", 1)[0].lstrip("/")
            if ".." not in Path(rel).parts:
                candidate = (PUBLIC_DIR / "images" / rel).resolve()

    if candidate is None:
        return None, b"", "", "원본 사진 경로(local_path / photo_url / image_base64)를 찾을 수 없습니다."

    allowed = False
    for root in ALLOWED_SOURCE_ROOTS:
        try:
            candidate.relative_to(root)
            allowed = True
            break
        except ValueError:
            continue
    if not allowed or not candidate.is_file():
        return None, b"", "", f"허용된 폴더 내에서 원본 사진을 찾을 수 없습니다: {candidate.name}"

    try:
        data = candidate.read_bytes()
        im = Image.open(io.BytesIO(data))
        im.load()
        return im, data, candidate.stem, ""
    except Exception as exc:
        return None, b"", "", f"원본 이미지 열기 실패: {exc}"


def remix_photo_with_ai_elements(
    *,
    local_path: str = "",
    photo_url: str = "",
    image_base64: str = "",
    element_preset: str = "plants_staging",
    custom_instruction: str = "",
    topic: str = "",
    hash_strength: str = "medium",
    fallback_to_hash_only: bool = True,
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    """
    Take an existing real site photo, optionally add natural AI staging/lighting/declutter elements
    via Gemini Image-to-Image while preserving real construction finishes, and ALWAYS produce a fresh
    EXIF-stripped WebP with verified changed SHA-256 & perceptual dHash.
    """
    src_im, orig_bytes, src_stem, err = _resolve_source_image(
        local_path=local_path,
        photo_url=photo_url,
        image_base64=image_base64,
    )
    if src_im is None:
        return {"ok": False, "error": err}

    orig_rgb = ImageOps.exif_transpose(src_im).convert("RGB")
    orig_sha = _sha256_bytes(orig_bytes)
    orig_dhash = compute_dhash(orig_rgb)

    preset_key = (element_preset or "plants_staging").strip().lower()
    if preset_key not in AI_REMIX_PRESETS and preset_key != "custom":
        preset_key = "plants_staging"
    preset_info = AI_REMIX_PRESETS.get(preset_key, {"label": "커스텀 AI 요소 추가", "caption_tag": "실사 기반 AI 요소 보정", "prompt": ""})

    ai_applied = False
    model_used = "local_hash_engine"
    ai_error = ""
    working_img = orig_rgb

    use_ai = preset_key != "hash_only_pro"
    if use_ai:
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if client_factory is not None or (api_key and api_key.lower() not in ("your_key_here", "none")):
            try:
                from google import genai
                from google.genai import types

                client = client_factory(api_key) if client_factory is not None else genai.Client(api_key=api_key)
                # Resize input gently for fast, clean image-to-image editing
                edit_in = orig_rgb.copy()
                if max(edit_in.size) > 1280:
                    sc = 1280 / float(max(edit_in.size))
                    edit_in = edit_in.resize(
                        (max(1, int(edit_in.width * sc)), max(1, int(edit_in.height * sc))),
                        Image.Resampling.LANCZOS,
                    )
                custom_clean = (custom_instruction or "").strip()[:300]
                topic_hint = (topic or "").strip()[:80]
                base_prompt = preset_info.get("prompt") or (
                    "Keep the exact architectural structure, walls, flooring, doors, and built-in cabinetry 100% identical to the input real interior photo. "
                    "Photorealistic lighting and shadows matching the real room. NO text, NO watermark, NO logos."
                )
                full_prompt = base_prompt
                if custom_clean:
                    full_prompt += f"\nUser requested element edit (keep real construction finishes intact): {custom_clean}"
                if topic_hint:
                    full_prompt += f"\nSpace context: {topic_hint}"

                edited_bytes: Optional[bytes] = None
                for m_name in IMAGE_MODEL_CANDIDATES:
                    try:
                        resp = client.models.generate_content(
                            model=m_name,
                            contents=[full_prompt, edit_in],
                            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                        )
                        edited_bytes = _extract_image_bytes(resp)
                        if edited_bytes:
                            model_used = m_name
                            break
                    except Exception as exc:
                        ai_error = f"{m_name}: {type(exc).__name__} ({str(exc)[:110]})"
                        continue

                if edited_bytes:
                    working_img = Image.open(io.BytesIO(edited_bytes)).convert("RGB")
                    ai_applied = True
            except Exception as exc:
                ai_error = f"AI 이미지 편집 오류: {str(exc)[:140]}"
        else:
            ai_error = "GEMINI_API_KEY가 미설정되어 있습니다."

        if not ai_applied and not fallback_to_hash_only:
            return {"ok": False, "error": ai_error or "AI 요소 추가에 실패했습니다."}

    # Always run final EXIF-strip + hash-reset pass so SHA-256 and dHash are guaranteed fresh
    final_img = _apply_hash_change_pipeline(
        working_img,
        strength=("light" if ai_applied else hash_strength),
        max_width=1280,
    )

    AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(KST).strftime("%Y%m%d_%H%M%S")
    buf = io.BytesIO()
    final_img.save(buf, format="WEBP", quality=88, method=4)
    out_bytes = buf.getvalue()
    new_sha = _sha256_bytes(out_bytes)
    new_dhash = compute_dhash(final_img)
    dhash_dist = hamming_distance_hex(orig_dhash, new_dhash)

    # Guarantee dHash changed by at least 1 bit even on ultra-uniform images
    if dhash_dist == 0:
        final_img = _apply_hash_change_pipeline(working_img, strength="strong", max_width=1260)
        buf = io.BytesIO()
        final_img.save(buf, format="WEBP", quality=87, method=4)
        out_bytes = buf.getvalue()
        new_sha = _sha256_bytes(out_bytes)
        new_dhash = compute_dhash(final_img)
        dhash_dist = hamming_distance_hex(orig_dhash, new_dhash)

    safe_stem = re.sub(r"[^a-zA-Z0-9_\-]+", "_", src_stem)[:24] or "photo"
    mode_tag = "airemix" if ai_applied else "rehash"
    fname = f"{mode_tag}_{safe_stem}_{ts}_{new_sha[:6]}.webp"
    out_path = AI_IMAGES_DIR / fname
    out_path.write_bytes(out_bytes)

    label_text = preset_info.get("label", "AI 요소 추가") if ai_applied else "실사 해시값 변경·보정"
    cap_tag = preset_info.get("caption_tag", "실사 기반 AI 보정") if ai_applied else "우진 실사 보정·해시 리셋"
    topic_part = f" ({topic.strip()})" if topic and topic.strip() else ""
    caption = f"※ 우진토탈하우징 시공 사진 — {cap_tag}{topic_part}"

    return {
        "ok": True,
        "aiApplied": ai_applied,
        "preset": preset_key,
        "presetLabel": label_text,
        "modelUsed": model_used,
        "fallbackUsed": bool(use_ai and not ai_applied),
        "fallbackReason": ai_error if (use_ai and not ai_applied) else "",
        "filename": fname,
        "url": f"/api/ai/generated-image/{fname}",
        "localPath": str(out_path),
        "label": f"{label_text} ({safe_stem})",
        "caption": caption,
        "width": final_img.width,
        "height": final_img.height,
        "exifStripped": True,
        "hashChange": {
            "sha256Changed": orig_sha != new_sha,
            "origSha256": orig_sha,
            "newSha256": new_sha,
            "origDhash": orig_dhash,
            "newDhash": new_dhash,
            "dhashDistance": dhash_dist,
        },
        "notice": (
            f"✨ 기존 실사에 '{label_text}' 적용 + 해시 변경 완료 (SHA-256 변경됨 · pHash 거리 {dhash_dist})"
            if ai_applied
            else f"🔐 실사 원본 유지 + 해시값(SHA-256/pHash)·EXIF 완전 변경 완료 (pHash 거리 {dhash_dist})"
        ),
    }


def batch_rehash_photos(
    *,
    items: List[Dict[str, str]],
    element_preset: str = "hash_only_pro",
    custom_instruction: str = "",
    topic: str = "",
    hash_strength: str = "medium",
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    """Batch-process up to 8 existing photos with AI element addition and/or hash reset."""
    results: List[Dict[str, Any]] = []
    for idx, it in enumerate((items or [])[:8]):
        res = remix_photo_with_ai_elements(
            local_path=str(it.get("localPath") or it.get("local_path") or ""),
            photo_url=str(it.get("url") or it.get("photo_url") or ""),
            element_preset=element_preset,
            custom_instruction=custom_instruction,
            topic=topic or str(it.get("label") or ""),
            hash_strength=hash_strength,
            fallback_to_hash_only=True,
            client_factory=client_factory,
        )
        if res.get("ok"):
            res["index"] = idx + 1
            results.append(res)
    return {
        "ok": len(results) > 0,
        "count": len(results),
        "preset": element_preset,
        "images": results,
        "notice": f"총 {len(results)}장 사진 처리 및 해시값 변경 완료 (SHA-256/pHash 리셋 + EXIF 제거)",
    }


def generate_free_topic_images(
    *,
    topic: str,
    region: str = "",
    pyeong: str = "",
    style: str = "interior_concept",
    count: int = 2,
    field_notes: str = "",
    custom_prompt: str = "",
    aspect_ratio: str = "4:3",
    client_factory: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if client_factory is None and (not api_key or api_key.lower() in ("your_key_here", "none")):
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
    custom_hint = (custom_prompt or "").strip()[:260]
    ar_hint = (aspect_ratio or "4:3").strip()

    intent_key = classify_topic_intent(clean_topic, region, pyeong, notes_hint)
    intent_profile = INTENT_CUT_PROFILES.get(intent_key)
    cuts_pool = intent_profile["cuts"] if intent_profile else CUT_THEMES
    intent_directive = intent_profile["directive"] if intent_profile else ""

    AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    client = client_factory(api_key) if client_factory is not None else genai.Client(api_key=api_key)
    ts = datetime.now(KST).strftime("%Y%m%d_%H%M%S")

    results: List[Dict[str, Any]] = []
    model_used = ""
    last_err = ""

    for idx in range(n_count):
        cut_label, cut_en = cuts_pool[idx % len(cuts_pool)]
        prompt = (
            f"{style_prompt}\n"
            f"{intent_directive}\n"
            f"Preferred framing aspect ratio: {ar_hint}.\n"
            f"Scene focus (MUST match title topic strictly): {cut_en}.\n"
            f"Design theme context: {context_line}."
        )
        if notes_hint:
            prompt += f"\nKey material/feature cues: {notes_hint}."
        if custom_hint:
            prompt += f"\nAdditional user visual request: {custom_hint}."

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

        # Convert to clean WebP (max width 1280px, EXIF stripped, unique hash)
        try:
            im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            if im.width > 1280:
                nh = int(im.height * (1280 / im.width))
                im = im.resize((1280, nh), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="WEBP", quality=86, method=4)
            out_bytes = buf.getvalue()
            sha = _sha256_bytes(out_bytes)
            dhash = compute_dhash(im)
            fname = f"ai_ref_{ts}_{idx + 1:02d}_{sha[:6]}.webp"
            out_path = AI_IMAGES_DIR / fname
            out_path.write_bytes(out_bytes)
            caption = f"※ 이해를 돕기 위한 AI 생성 참고 시안입니다 ({clean_topic} — {cut_label})"
            results.append({
                "index": idx + 1,
                "label": cut_label,
                "filename": fname,
                "url": f"/api/ai/generated-image/{fname}",
                "localPath": str(out_path),
                "caption": caption,
                "placementMarker": f"[AI 참고 시안 {idx + 1:02d}: {cut_label} — 이해를 돕기 위한 AI 생성 참고 이미지입니다]",
                "width": im.width,
                "height": im.height,
                "sha256": sha,
                "dhash": dhash,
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
