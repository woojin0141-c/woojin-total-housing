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

    AI_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    client = genai.Client(api_key=api_key)
    ts = datetime.now(KST).strftime("%Y%m%d_%H%M%S")

    results: List[Dict[str, Any]] = []
    model_used = ""
    last_err = ""

    for idx in range(n_count):
        cut_label, cut_en = CUT_THEMES[idx % len(CUT_THEMES)]
        prompt = (
            f"{style_prompt}\n"
            f"Scene focus: {cut_en}.\n"
            f"Design theme context (Korean residential interior reference concept): {context_line}."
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
