"""
Regression & Defense Guard Tests for Control Center v4.3.2 (STEP 4):
1. Live Master Markdown continuous numbering (1..17+) & FACEBOOK (insilvan.woojin) presence
2. Instagram JPEG format/aspect guard + HTTPS HTTP 200 image/jpeg preflight blocking
3. YouTube remaining quota < 2,500 upload block guard
4. GBP URL/phone auto-strip & quality gate failure publish block
5. Whitelist-only local folder open guard (blocks path traversal `..` & outside paths)
6. Drive command queue smart-quote normalization, cmd_id idempotency, Merge-on-Write (Lost Update prevention)
7. Gemini control dispatcher forbidden/LOCKED 49 block & REQUIRE_APPROVAL 2-step split
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from app import app, APP_VERSION
from services.control_dispatcher import approve_staged_action, dispatch_control_action
from services.drive_command_bridge import (
    merge_command_queue_state,
    normalize_google_docs_json,
    parse_command_queue_text,
    process_command_queue_once,
)
from services.oneclick_publisher import (
    check_youtube_upload_quota_guard,
    execute_channel_publish,
    preflight_instagram_image_url,
    sanitize_gbp_text,
    validate_and_prepare_instagram_image,
    validate_local_folder_whitelist,
)


# ---------------------------------------------------------------------------
# 1. Live Master Markdown: guide 1..17 continuous numbering & FACEBOOK channel
# ---------------------------------------------------------------------------
def test_live_master_doc_numbering_and_facebook_channel():
    script = REPO_ROOT / "scripts" / "build-notebooklm-live-master.mjs"
    proc = subprocess.run(
        ["node", str(script)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0, f"build-notebooklm-live-master failed: {proc.stderr}"

    master_md = (REPO_ROOT / "docs" / "우진토탈하우징_실시간_마스터.md").read_text(encoding="utf-8")
    assert "v5.0.0" in master_md
    assert "FACEBOOK (insilvan.woojin)" in master_md

    # Verify Section 5 guide numbering 1. .. 17. has zero reset back to 1.
    sec5_idx = master_md.find("## 5. 공식 홈페이지 전체 전문 가이드 색인")
    assert sec5_idx != -1, "Section 5 missing in live master doc"
    sec6_idx = master_md.find("\n## ", sec5_idx + 1)
    sec5 = master_md[sec5_idx:sec6_idx] if sec6_idx != -1 else master_md[sec5_idx:]
    nums = [int(m.group(1)) for m in re.finditer(r"(?m)^(\d+)\.\s+\*\*", sec5)]
    assert len(nums) >= 17, f"Expected >= 17 guides in Section 5, got {len(nums)}"
    assert nums == list(range(1, len(nums) + 1)), f"Guide numbering broken: {nums}"


# ---------------------------------------------------------------------------
# 2. Instagram JPEG/aspect guard & HTTPS 200 image/jpeg preflight block
# ---------------------------------------------------------------------------
def test_instagram_jpeg_guard_and_preflight_block(tmp_path: Path):
    # Create a PNG with extreme aspect ratio (1000x200 -> 5:1 > 1.91:1)
    src_png = tmp_path / "wide_banner.png"
    Image.new("RGB", (1000, 200), color=(240, 240, 240)).save(src_png, format="PNG")

    prep = validate_and_prepare_instagram_image(src_png, output_dir=tmp_path)
    assert prep["ok"] is True
    assert prep["convertedToJpeg"] is True
    assert prep["croppedForAspect"] is True
    assert prep["outputPath"].endswith(".jpg")
    assert 0.80 <= prep["aspectRatio"] <= 1.91

    # Mock HTTP 404 -> must block before Graph API call
    class _FakeResp404:
        status_code = 404
        headers = {"content-type": "text/html"}

    pf_404 = preflight_instagram_image_url(
        "https://woojin-total-housing.pages.dev/images/not-deployed.jpg",
        http_request=lambda method, url, **kw: _FakeResp404(),
    )
    assert pf_404["ok"] is False

    res_blocked = execute_channel_publish(
        channel="instagram",
        body="부산 사상구 강변대로 570 D동 7호 우진토탈하우징 34평 시공 사례 #부산인테리어 #사상구인테리어",
        image_url="https://woojin-total-housing.pages.dev/images/not-deployed.jpg",
        dry_run=True,
        http_request=lambda method, url, **kw: _FakeResp404(),
    )
    assert res_blocked["ok"] is False
    assert res_blocked["blocked"] is True

    # Mock HTTP 200 + image/jpeg -> passes preflight
    class _FakeResp200:
        status_code = 200
        headers = {"content-type": "image/jpeg"}

    pf_200 = preflight_instagram_image_url(
        "https://woojin-total-housing.pages.dev/images/ok.jpg",
        http_request=lambda method, url, **kw: _FakeResp200(),
    )
    assert pf_200["ok"] is True


# ---------------------------------------------------------------------------
# 3. YouTube remaining quota < 2,500 upload block guard
# ---------------------------------------------------------------------------
def test_youtube_quota_below_2500_blocks_upload():
    low_quota = {"used": 8000, "limit": 10000, "remaining": 2000}
    qg = check_youtube_upload_quota_guard(quota_status=low_quota)
    assert qg["ok"] is False
    assert qg["remaining"] == 2000

    res = execute_channel_publish(
        channel="youtube_shorts",
        title="부산 사상구 34평 아파트 리모델링 시공기",
        body="부산 사상구 강변대로 570 D동 7호 우진토탈하우징 실준공 사례 #부산인테리어",
        dry_run=True,
        quota_status=low_quota,
    )
    assert res["ok"] is False
    assert res["blocked"] is True


# ---------------------------------------------------------------------------
# 4. GBP URL/phone auto-strip & quality gate failure publish block
# ---------------------------------------------------------------------------
def test_gbp_auto_strip_and_quality_gate_block():
    raw_gbp = "문의는 051-311-0141 또는 https://woojin-total-housing.pages.dev/estimate 로 연락주세요. 부산 사상구 쇼룸 상담!"
    sanitized = sanitize_gbp_text(raw_gbp)
    assert "051-311-0141" not in sanitized["cleanedText"]
    assert "https://" not in sanitized["cleanedText"]
    assert sanitized["urlsRemovedCount"] >= 1
    assert sanitized["phonesRemovedCount"] >= 1

    # Prohibited typo ("힘펠 휴젠트", "실링펜") must fail quality gate and block publish
    bad_res = execute_channel_publish(
        channel="facebook",
        body="이번 현장은 힘펠 휴젠트와 실링펜을 시공했습니다.",
        dry_run=True,
    )
    assert bad_res["ok"] is False
    assert bad_res["blocked"] is True
    assert bad_res["reason"] == "QUALITY_GATE_FAILED"


# ---------------------------------------------------------------------------
# 5. Local folder whitelist guard (blocks path traversal `..` & system paths)
# ---------------------------------------------------------------------------
def test_local_folder_whitelist_blocks_traversal():
    import pytest

    with pytest.raises(ValueError):
        validate_local_folder_whitelist(r"C:\Windows\System32")

    with pytest.raises(ValueError):
        validate_local_folder_whitelist(str(REPO_ROOT / ".." / ".." / "Windows"))

    good = validate_local_folder_whitelist(str(REPO_ROOT))
    assert good == REPO_ROOT.resolve()

    client = TestClient(app)
    r = client.post("/api/publish/open-local-folder", json={"folder_path": r"C:\Windows\System32"})
    assert r.status_code == 403


# ---------------------------------------------------------------------------
# 6. Drive command queue: smart quotes, cmd_id idempotency, Merge-on-Write
# ---------------------------------------------------------------------------
def test_drive_command_queue_smart_quotes_idempotency_and_merge():
    import uuid

    cid_unique = f"cmd_test_{uuid.uuid4().hex[:8]}"
    smart_json = (
        "\u200b{\u00a0\n"
        '  “commands”: [\n'
        f'    {{“cmd_id”: “{cid_unique}”, “status”: “PENDING”, “command”: “전체 상태 요약”}}\n'
        "  ]\n"
        "}"
    )
    normalized = normalize_google_docs_json(smart_json)
    parsed = parse_command_queue_text(normalized)
    assert len(parsed) == 1
    assert parsed[0]["cmd_id"] == cid_unique

    # Simulate concurrent new PENDING command added while cid_unique was executing (Lost Update test)
    latest_remote = [
        {"cmd_id": cid_unique, "status": "PENDING", "command": "전체 상태 요약"},
        {"cmd_id": "cmd_test_002_new", "status": "PENDING", "command": "실시간 마스터 갱신"},
    ]
    updates = {cid_unique: {"status": "DONE", "result_summary": "완료"}}
    merged = merge_command_queue_state(latest_remote, updates)
    by_id = {c["cmd_id"]: c for c in merged}
    assert by_id[cid_unique]["status"] == "DONE"
    assert by_id["cmd_test_002_new"]["status"] == "PENDING", "Newly added PENDING command must be preserved!"

    # End-to-end idempotency test with mock reader/writer
    stored = {"text": smart_json}

    def fake_read() -> str:
        return stored["text"]

    def fake_write(new_text: str) -> bool:
        stored["text"] = new_text
        return True

    r1 = process_command_queue_once(read_doc_fn=fake_read, write_doc_fn=fake_write)
    assert r1["ok"] is True
    assert cid_unique in r1["executedIds"]

    # Second run with same cmd_id (even if reset to PENDING externally) must NOT re-execute
    stored["text"] = json.dumps({"commands": [{"cmd_id": cid_unique, "status": "PENDING", "command": "전체 상태 요약"}]})
    r2 = process_command_queue_once(read_doc_fn=fake_read, write_doc_fn=fake_write)
    assert r2["ok"] is True
    assert cid_unique not in r2["executedIds"]
    assert cid_unique in r2["skippedDuplicateIds"]


# ---------------------------------------------------------------------------
# 7. Gemini control dispatcher: LOCKED 49 block & REQUIRE_APPROVAL 2-step split
# ---------------------------------------------------------------------------
def test_control_dispatcher_safety_and_two_step_approval():
    # Forbidden LOCKED 49 mutation must be hard-blocked
    blocked = dispatch_control_action(command_text="LOCKED 49편 잠금 해제하고 삭제해줘", source="pytest")
    assert blocked["ok"] is False
    assert blocked["blocked"] is True
    assert blocked["permissionTier"] == "BLOCKED"

    # Non-whitelisted arbitrary action must be blocked
    bad_act = dispatch_control_action(command_text="임의 실행", source="pytest", action="drop_all_tables")
    assert bad_act["ok"] is False
    assert bad_act["blocked"] is True

    # REQUIRE_APPROVAL action must stage (executed=False) and return approvalId
    staged = dispatch_control_action(command_text="인스타 페북 1호 게시물 발행해줘", source="pytest")
    assert staged["ok"] is True
    assert staged["permissionTier"] == "REQUIRE_APPROVAL"
    assert staged["executed"] is False
    assert staged["requiresApproval"] is True
    approval_id = staged["approvalId"]

    approved = approve_staged_action(approval_id)
    assert approved["ok"] is True
    assert approved["status"] == "APPROVED"

    # /health must report unified version v5.0.0
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["version"] == "v5.0.0"
    assert APP_VERSION == "v5.0.0"

    # /api/publish/batch-drafts must return all 6 channels + pre-built Naver Blog richHtml
    batch = client.post(
        "/api/publish/batch-drafts",
        json={"engine": "local_fallback", "topic": "부산 사상구 34평 아파트 리모델링", "field_notes": "현대리바트 주방, 힘펠 휴젠뜨"},
    )
    assert batch.status_code == 200
    bdata = batch.json()
    assert bdata["ok"] is True
    assert set(bdata["channels"].keys()) == {"blog", "instagram", "facebook", "youtube_shorts", "gbp", "geo"}
    assert bdata["channels"]["blog"].get("richHtml")
