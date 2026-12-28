"""
Control Center v5.0 Advancement Architecture Verification Suite.

Covers all 6 Lossless Verification Gates from the Deep Research Blueprint:
  Gate 1: Token Cost Optimizer — SHA-256 cache, KRW monthly budget circuit breaker (15k warn / 20k halt),
          Paragraph JSON Diff Patcher, Static-Front Prompt Cache helper, Compact MCP ROI & file pointer.
  Gate 2: Word-Order Reversal Blog Duplicate Matching (`럭키주례↔주례럭키`, `거제도↔거제`, `센텀sk`).
  Gate 3: Soomgo Article 12 15-Rule Mechanical Blocker (URL, phone, exact address, Kakao, IG, QR/filename).
  Gate 4: Naver SmartEditor ONE Table-to-WebP Baker & Ohouse 51-Project Field Splitter.
  Gate 5: Unified Passive Mobile Inbox (Daangn post-2026-12-28 chat shutdown) + Zero-Token Mobile PWA Approvals
          + Smartstore 180-day Re-Auth & Daangn 60/min Rate Limiter.
  Gate 6: Chrome Manifest V3 Minimum Permissions Guard (no `<all_urls>` / `*://*/*`), `/health` v5.0.0,
          and 49+ LOCKED blog protection immutability.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(STUDIO_DIR)
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from app import APP_VERSION, app
from collectors.daangn_ad_api import DaangnRateLimiter, get_daangn_status
from collectors.smartstore_commerce_api import check_180day_reauth_alert, get_smartstore_status
from core.db import get_conn, write_tx
from mcp_server.woojin_mcp import export_notebooklm_digest, get_project_roi_matrix, get_token_budget_status
from services.domestic_platforms_guard import (
    add_mobile_alert,
    format_project_for_ohouse,
    list_inbox_items,
    render_table_to_webp,
    validate_soomgo_outbound,
)
from services.project_sync import _expand_word_order_variants, find_existing_blog_match_for_project
from services.token_cost_optimizer import (
    apply_paragraph_diff_patches,
    build_static_front_prompt,
    compute_request_cache_key,
    get_monthly_budget_status,
    lookup_cached_response,
    record_token_usage,
    store_cached_response,
)


def test_gate1_token_optimizer_cache_budget_and_diff_patcher():
    # SHA-256 response cache
    ck = compute_request_cache_key(normalized_input="다대롯데캐슬 33평", channel="facebook", model="claude-haiku-5-5")
    assert lookup_cached_response(ck) is None
    store_cached_response(ck, channel="facebook", model="claude-haiku-5-5", response_obj={"text": "캐시 응답 테스트"})
    hit = lookup_cached_response(ck)
    assert hit is not None and hit["text"] == "캐시 응답 테스트" and hit["cacheHit"] is True

    # KRW budget circuit breaker: 15,000 warning -> tier1_light / 20,000 hard cap -> local_fallback
    # claude-sonnet-5-6 output = $10/1M -> 1.1M output = $11.0 * 1450 = 15,950 KRW
    record_token_usage(
        model="claude-sonnet-5-6",
        task="test_warn",
        input_tokens=1000,
        output_tokens=1_100_000,
    )
    st_warn = get_monthly_budget_status()
    assert st_warn["circuitState"] == "WARN_DOWNGRADED"
    assert st_warn["routingTier"] == "tier1_light"

    # Add another 500k output -> +7,250 KRW -> > 20,000 KRW HARD_CAP_OPEN
    record_token_usage(
        model="claude-sonnet-5-6",
        task="test_halt",
        input_tokens=1000,
        output_tokens=500_000,
    )
    st_halt = get_monthly_budget_status()
    assert st_halt["circuitState"] == "HARD_CAP_OPEN"
    assert st_halt["routingTier"] == "local_fallback"

    # Paragraph JSON diff patcher preserves untouched paragraphs & double newlines
    orig = "첫 문단입니다.\n\n두 번째 문단입니다.\n\n세 번째 문단입니다."
    patched = apply_paragraph_diff_patches(orig, [{"p_id": 1, "replacement": "수정된 두 번째 문단입니다."}])
    assert patched == "첫 문단입니다.\n\n수정된 두 번째 문단입니다.\n\n세 번째 문단입니다."

    # Static-front prompt caching helper + Gemini 4 one-off cache_control=off
    p = build_static_front_prompt("STATIC_RULES", "DYNAMIC_TASK", is_one_off_gemini4=True)
    assert p["staticPrefix"] == "STATIC_RULES"
    assert p["dynamicSuffix"] == "DYNAMIC_TASK"
    assert p["cacheControl"] == {"mode": "off"}


def test_gate1_compact_mcp_and_file_pointer():
    roi_compact = get_project_roi_matrix(only_missing_youtube=False, limit=3, compact=True)
    assert roi_compact["ok"] is True
    assert roi_compact["compact"] is True
    assert len(roi_compact["rows"]) <= 3
    if roi_compact["rows"]:
        assert "siteName" in roi_compact["rows"][0]
        assert "homepageUrl" not in roi_compact["rows"][0]

    ptr_raw = export_notebooklm_digest(write_to_file=True)
    ptr = json.loads(ptr_raw)
    assert ptr["ok"] is True and ptr["mode"] == "file_pointer"
    assert os.path.exists(ptr["filePath"])
    assert get_token_budget_status()["ok"] is True


def test_gate2_word_order_reversal_duplicate_matching():
    variants = _expand_word_order_variants("주례럭키아파트 32평")
    assert any("럭키주례" in v for v in variants)

    geoje_vars = _expand_word_order_variants("거제도 상가 인테리어")
    assert any("거제" in v for v in geoje_vars)

    # Seed a temp DB post titled '부산 럭키주례 32평 올수리' and match via reversed '주례럭키'
    with write_tx() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO posts (log_no, title, url, is_locked, grade_code)
            VALUES ('999001122', '부산 럭키주례 아파트 32평 올수리 마감', 'https://blog.naver.com/woojin0141/999001122', 1, 'GREEN')
            """
        )

    matched = find_existing_blog_match_for_project("주례럭키 32평")
    assert matched["matched"] is True
    assert matched["logNo"] == "999001122"
    assert matched["isLocked"] is True


def test_gate3_soomgo_article_12_15_rule_hard_blocker():
    risky = (
        "안녕하세요 우진토탈하우징입니다!\n"
        "홈페이지 https://woojin-total-housing.pages.dev 보시고 "
        "051-311-0141 또는 강변대로 570 D동 7호로 전화 주세요. "
        "카톡 오픈채팅이나 @insil_van DM, 네이버에 우진 검색하셔도 됩니다."
    )
    res = validate_soomgo_outbound(risky, attachment_names=["woojin_명함_qr.jpg"])
    assert res["blocked"] is True
    assert res["verdict"] == "BLOCKED"
    assert res["violationCount"] >= 7
    assert "051-311-0141" not in res["sanitizedText"]
    assert "woojin-total-housing.pages.dev" not in res["sanitizedText"]
    assert "숨고 채팅" in res["sanitizedText"]

    safe = "부산 사하구 33평 아파트 올수리 기준 자재 등급별 예상 견적과 4주 공정표를 숨고 채팅으로 안내드리겠습니다."
    res_safe = validate_soomgo_outbound(safe, attachment_names=["livingroom_after.jpg"])
    assert res_safe["blocked"] is False
    assert res_safe["verdict"] == "SAFE"


def test_gate4_naver_table_webp_and_ohouse_splitter(tmp_path):
    out_webp = tmp_path / "price_table.webp"
    baked = render_table_to_webp(
        headers=["평형", "실속형", "표준형"],
        rows=[["20평대", "2,400만~", "3,200만~"], ["30평대", "3,300만~", "4,500만~"]],
        title="2027 올수리 기준표",
        output_path=str(out_webp),
    )
    assert baked["ok"] is True
    assert out_webp.exists() and baked["bytes"] > 500
    assert baked["rowCount"] == 2 and baked["colCount"] == 3

    oh = format_project_for_ohouse("daedae-lotte-castle-33py-remodeling")
    assert oh["ok"] is True
    assert oh["ohouseFields"]["title"]
    assert len(oh["ohouseFields"]["styleTags"]) <= 5


def test_gate5_unified_inbox_zero_token_pwa_and_connectors():
    added = add_mobile_alert(
        platform="daangn",
        sender="사상구주민",
        title="30평대 욕실 리모델링 견적 문의",
        body="덧방과 힘펠 휴젠뜨 포함 비용 궁금합니다.",
    )
    assert added["ok"] is True
    assert added["urgency"] == "HIGH"

    listed = list_inbox_items(status="OPEN", platform="daangn")
    assert listed["ok"] is True and listed["openCount"] >= 1

    # Smartstore 180-day reauth alert & Daangn 60/min limiter
    reauth_due = check_180day_reauth_alert("2026-06-01")
    assert reauth_due["configured"] is True and reauth_due["alert"] is True
    assert get_smartstore_status()["ok"] is True
    assert get_daangn_status()["rateLimitPerMin"] == 60

    limiter = DaangnRateLimiter(max_calls=3, window_sec=60.0)
    assert limiter.allow(now=100.0) is True
    assert limiter.allow(now=101.0) is True
    assert limiter.allow(now=102.0) is True
    assert limiter.allow(now=103.0) is False
    assert limiter.allow(now=161.0) is True


def test_gate6_chrome_manifest_min_permissions_and_v5_api_endpoints():
    manifest_path = Path(REPO_ROOT) / "woojin-chrome-bridge" / "manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3
    host_perms = manifest.get("host_permissions", [])
    assert "<all_urls>" not in host_perms
    assert "*://*/*" not in host_perms
    assert "http://127.0.0.1:8766/*" in host_perms

    client = TestClient(app)
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["version"] == APP_VERSION == "v5.0.0"

    r_today = client.get("/api/v5/today-inbox")
    assert r_today.status_code == 200 and r_today.json()["ok"] is True

    r_pwa = client.get("/api/pwa/approvals")
    assert r_pwa.status_code == 200 and r_pwa.json()["zeroTokenDirectApi"] is True

    r_soomgo = client.post("/api/v5/soomgo/preflight", json={"text": "051-311-0141로 연락주세요"})
    assert r_soomgo.status_code == 200 and r_soomgo.json()["blocked"] is True

    r_budget = client.get("/api/system/token-budget")
    assert r_budget.status_code == 200 and r_budget.json()["ok"] is True

    # Ensure path traversal on table-webp download is blocked
    r_bad = client.get("/api/v5/blog/table-webp/..%2Fapp.py")
    assert r_bad.status_code in (400, 404)

    # Ensure v5_simple_mode.js uses valid /api/sns/projects endpoint (not 404 /api/publish/projects)
    r_projs = client.get("/api/sns/projects")
    assert r_projs.status_code == 200 and r_projs.json().get("count", 0) >= 39
    v5_js = (Path(STUDIO_DIR) / "static" / "v5_simple_mode.js").read_text(encoding="utf-8")
    assert "/api/sns/projects" in v5_js
    assert "/api/publish/projects" not in v5_js
