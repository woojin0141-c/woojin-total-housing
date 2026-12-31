"""
Tests for v5.2 Writing Studio Upgrade:
1. Woojin 49-post exact blog style DNA extraction (category accuracy, hashtags, middle excerpts, style match score).
2. Blog draft generator (`style_mode="woojin_exact"`) matching real Woojin blog template without robotic `## 1.` headers.
3. Existing photo AI element remix & cryptographic/perceptual hash changer (`SHA-256`, `dHash`, EXIF strip) + API endpoints.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import app
from services.ai_image_gen import (
    batch_rehash_photos,
    compute_dhash,
    remix_photo_with_ai_elements,
)
from services.ai_writing_studio import generate_blog_draft
from services.author_style_learner import (
    _classify_post_category,
    build_dynamic_style_prompt_block,
    compute_woojin_style_match_score,
)


def _make_sample_interior_jpeg_bytes(seed_shift: int = 0) -> bytes:
    """Create a synthetic realistic textured interior test image with non-uniform gradients."""
    img = Image.new("RGB", (640, 480), (236, 232, 224))
    draw = ImageDraw.Draw(img)
    # Wall panel, oak floor, window, recessed ceiling light
    draw.rectangle((0, 310, 640, 480), fill=(186, 154, 118))
    for x in range(0, 640, 40):
        draw.line((x, 310, x + 20, 480), fill=(160, 130, 96), width=2)
    draw.rectangle((60 + seed_shift, 70, 260 + seed_shift, 250), fill=(210, 228, 240), outline=(120, 120, 120), width=4)
    draw.rectangle((340, 90, 560, 305), fill=(245, 244, 240), outline=(190, 185, 178), width=3)
    draw.ellipse((420, 20, 490, 45), fill=(255, 246, 220))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_category_classification_separates_new_movein_from_old_remodel():
    assert _classify_post_category(
        "부산구축 아파트 인테리어 | 샤시포함 장림윌더하임 28평",
        "2005년에 입주를 시작해 21년 차에 접어든 구축 아파트입니다.",
    ) == "all_remodeling"
    assert _classify_post_category(
        "[울산 우미린더시그니처 33평] 무옵션세대 신축아파트 입주인테리어",
        "신축 입주 필수 공정 안내",
    ) == "new_movein"
    assert _classify_post_category(
        "[부산 관공서 인테리어] 국립수산물품질관리원 회의실 보닥월",
        "관공서 수의계약 방염 시공",
    ) == "public_material"
    assert _classify_post_category(
        "정관 파스텔라 여학생방 맞춤가구 더룸 시공후기",
        "아이방 책상 붙박이장",
    ) == "kids_room"


def test_blog_draft_woojin_exact_format_and_high_style_match_score():
    res = generate_blog_draft(
        engine="local_fallback",
        topic="사상구 엄궁 리오몬트 34평 입주 인테리어",
        region="부산 사상구",
        pyeong="34평형",
        main_keywords=["부산 사상구 인테리어", "엄궁 리오몬트 34평", "보닥필름"],
        photo_count=22,
        style_mode="woojin_exact",
    )
    assert res["ok"] is True
    body = res["body"]
    assert "Woojin design Interior" in body
    assert "안녕하세요! 우진디자인입니다." in body
    assert "▶개요:" in body
    assert "네이버 톡톡" in body
    assert "## 1." not in body

    sm = res["quality_report"]["styleMatch"]
    assert sm["score"] >= 85
    assert sm["aiClichesFound"] == []


def test_dynamic_style_prompt_block_for_blog_includes_exact_5_part_template():
    block = build_dynamic_style_prompt_block(category="all_remodeling", style_mode="woojin_exact", channel="blog")
    assert "Woojin design Interior" in block
    assert "▶개요:" in block
    assert "필수 5단 우진 블로그 실제 양식" in block


def test_hash_only_pro_changes_sha256_and_dhash_and_strips_exif(tmp_path: Path):
    src_path = tmp_path / "site_living.jpg"
    raw = _make_sample_interior_jpeg_bytes()
    src_path.write_bytes(raw)
    b64 = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")

    res = remix_photo_with_ai_elements(
        image_base64=b64,
        element_preset="hash_only_pro",
        topic="부산 사상구 34평 거실",
        hash_strength="medium",
    )
    assert res["ok"] is True
    assert res["aiApplied"] is False
    assert res["exifStripped"] is True
    hc = res["hashChange"]
    assert hc["sha256Changed"] is True
    assert hc["origSha256"] != hc["newSha256"]
    assert hc["dhashDistance"] >= 1
    out_file = Path(res["localPath"])
    assert out_file.is_file()
    with Image.open(out_file) as out_im:
        assert len(out_im.getexif()) == 0


def test_ai_element_remix_with_mocked_gemini_image_to_image():
    src_bytes = _make_sample_interior_jpeg_bytes(seed_shift=0)
    edited_bytes = _make_sample_interior_jpeg_bytes(seed_shift=45)
    b64 = "data:image/jpeg;base64," + base64.b64encode(src_bytes).decode("ascii")

    class _FakeModels:
        def generate_content(self, model, contents, config):
            # Verify both prompt and PIL image were passed to Gemini image-to-image
            assert isinstance(contents, list) and len(contents) == 2
            assert isinstance(contents[1], Image.Image)
            part = SimpleNamespace(inline_data=SimpleNamespace(data=edited_bytes))
            return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])

    fake_client = SimpleNamespace(models=_FakeModels())
    res = remix_photo_with_ai_elements(
        image_base64=b64,
        element_preset="plants_staging",
        custom_instruction="거실 창가에 올리브 나무 화분 자연스럽게 추가",
        topic="부산 34평 거실",
        client_factory=lambda _key: fake_client,
    )
    assert res["ok"] is True
    assert res["aiApplied"] is True
    assert res["hashChange"]["sha256Changed"] is True
    assert res["hashChange"]["dhashDistance"] >= 1
    assert res["url"].startswith("/api/ai/generated-image/airemix_")


def test_style_references_and_remix_api_endpoints():
    client = TestClient(app)

    r_ref = client.get("/api/ai/style-references?limit=10")
    assert r_ref.status_code == 200
    d_ref = r_ref.json()
    assert d_ref["ok"] is True
    assert isinstance(d_ref["posts"], list)

    raw = _make_sample_interior_jpeg_bytes()
    b64 = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
    r_rmx = client.post(
        "/api/ai/remix-photo",
        json={
            "image_base64": b64,
            "element_preset": "hash_only_pro",
            "topic": "API 테스트 거실",
        },
    )
    assert r_rmx.status_code == 200
    d_rmx = r_rmx.json()
    assert d_rmx["ok"] is True
    assert d_rmx["hashChange"]["sha256Changed"] is True

    # Serve generated webp cleanly
    r_img = client.get(d_rmx["url"])
    assert r_img.status_code == 200
    assert "image/webp" in r_img.headers.get("content-type", "")
