"""
Control Center v5.0 Router:
- Non-developer Simple 3-Tab Mode APIs (`/api/v5/*`)
- Zero-Token Mobile PWA Direct Approval REST APIs (`/api/pwa/approvals*`)
- Domestic 5-Platform Guards (Soomgo Art. 12, Naver Table-to-WebP, Ohouse 51-Project Splitter)
- Unified Passive Customer Inbox (`/api/inbox/*` for MacroDroid / Phone Link mobile alerts)
- Monthly KRW Token Cost Circuit Breaker (`/api/system/token-budget`)
- Official Smartstore Commerce API & Daangn Ad OpenAPI status endpoints
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from collectors.daangn_ad_api import fetch_daangn_campaign_summary, get_daangn_status
from collectors.smartstore_commerce_api import fetch_customer_qnas, get_smartstore_status
from core.db import get_conn, write_tx
from services.control_dispatcher import (
    approve_staged_action,
    ensure_control_audit_tables,
)
from services.domestic_platforms_guard import (
    TABLE_CARDS_DIR,
    add_mobile_alert,
    ensure_inbox_table,
    format_project_for_ohouse,
    list_inbox_items,
    render_table_to_webp,
    update_inbox_status,
    validate_soomgo_outbound,
)
from services.oneclick_publisher import check_channel_cooldown
from services.project_sync import find_existing_blog_match_for_project, load_homepage_projects
from services.token_cost_optimizer import get_monthly_budget_status

KST = timezone(timedelta(hours=9))
router = APIRouter(tags=["control-center-v5"])


class SoomgoPreflightRequest(BaseModel):
    text: str
    attachment_names: Optional[List[str]] = None


class TableWebpRequest(BaseModel):
    headers: List[str]
    rows: List[List[str]]
    title: str = ""
    subtitle: str = "우진토탈하우징 시공·자재 기준표"
    width: int = 1080


class MobileAlertRequest(BaseModel):
    platform: str = "daangn"
    sender: str = ""
    title: str
    body: str = ""
    deep_link: str = ""
    urgency: str = "NORMAL"


class InboxStatusUpdateRequest(BaseModel):
    status: str


# ============================================================================
# 1. Tab 1 ("오늘의 할 일") Aggregated Summary — Zero LLM Tokens
# ============================================================================
@router.get("/api/v5/today-inbox")
def api_v5_today_inbox():
    ensure_control_audit_tables()
    ensure_inbox_table()
    conn = get_conn()
    try:
        locked_count = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
        total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        pending_approvals = [
            dict(r)
            for r in conn.execute(
                "SELECT approval_id, action, params_json, status, created_at FROM ai_control_approvals WHERE status = 'PENDING' ORDER BY created_at DESC LIMIT 20"
            ).fetchall()
        ]
        recent_drafts = conn.execute("SELECT COUNT(*) FROM ai_writing_drafts").fetchone()[0]
    finally:
        conn.close()

    inbox = list_inbox_items(status="OPEN", limit=20)
    budget = get_monthly_budget_status()
    projects_info = load_homepage_projects()

    cooldowns = {}
    for ch in ("instagram", "facebook", "youtube"):
        try:
            cooldowns[ch] = check_channel_cooldown(ch)
        except Exception:
            cooldowns[ch] = {"allowed": True, "reason": ""}

    return {
        "ok": True,
        "generatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "protection": {
            "lockedBlogPosts": int(locked_count),
            "totalBlogPosts": int(total_posts),
            "homepageProjects": int(projects_info.get("count", 0)),
        },
        "pendingApprovals": pending_approvals,
        "pendingApprovalCount": len(pending_approvals),
        "openInboxCount": inbox["openCount"],
        "openInboxItems": inbox["items"][:10],
        "draftsCount": int(recent_drafts),
        "channelCooldowns": cooldowns,
        "tokenBudget": budget,
        "connectors": {
            "smartstore": get_smartstore_status(),
            "daangn": get_daangn_status(),
        },
    }


# ============================================================================
# 2. Word-Order Reversal Blog Duplicate Check (Tab 2 Auto-Uncheck Guard)
# ============================================================================
@router.get("/api/v5/check-blog-duplicate")
def api_v5_check_blog_duplicate(
    query: str = Query("", description="현장명 또는 키워드 (예: 주례럭키아파트)"),
    slug: str = Query("", description="프로젝트 슬러그"),
):
    return find_existing_blog_match_for_project((query or slug).strip())


# ============================================================================
# 3. Soomgo Article 12 15-Rule Mechanical Blocker
# ============================================================================
@router.post("/api/v5/soomgo/preflight")
def api_v5_soomgo_preflight(req: SoomgoPreflightRequest):
    return validate_soomgo_outbound(req.text, attachment_names=req.attachment_names)


# ============================================================================
# 4. Naver SmartEditor ONE Table-to-WebP Baker
# ============================================================================
@router.post("/api/v5/blog/table-webp")
def api_v5_blog_table_webp(req: TableWebpRequest):
    try:
        res = render_table_to_webp(
            headers=req.headers,
            rows=req.rows,
            title=req.title,
            subtitle=req.subtitle,
            width=req.width,
        )
        res["downloadUrl"] = f"/api/v5/blog/table-webp/{res['fileName']}"
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/v5/blog/table-webp/{file_name}")
def api_v5_download_table_webp(file_name: str):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+\.webp", file_name or ""):
        raise HTTPException(status_code=400, detail="유효하지 않은 파일명입니다.")
    target = (TABLE_CARDS_DIR / file_name).resolve()
    if TABLE_CARDS_DIR.resolve() not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="생성된 표 이미지를 찾을 수 없습니다.")
    return FileResponse(str(target), media_type="image/webp", filename=file_name)


# ============================================================================
# 5. Today's House (Ohouse) 51-Project Field Splitter
# ============================================================================
@router.get("/api/v5/ohouse/project/{slug}")
def api_v5_ohouse_project(slug: str):
    res = format_project_for_ohouse(slug)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("detail", "프로젝트 없음"))
    return res


# ============================================================================
# 6. Unified Passive Customer Inbox (MacroDroid / Phone Link Mobile Alerts)
# ============================================================================
@router.post("/api/inbox/mobile-alert")
def api_inbox_mobile_alert(req: MobileAlertRequest):
    return add_mobile_alert(
        platform=req.platform,
        sender=req.sender,
        title=req.title,
        body=req.body,
        deep_link=req.deep_link,
        urgency=req.urgency,
    )


@router.get("/api/inbox/items")
def api_inbox_list(
    status: str = Query("OPEN"),
    platform: str = Query(""),
    limit: int = Query(50, ge=1, le=200),
):
    return list_inbox_items(status=status, platform=platform, limit=limit)


@router.patch("/api/inbox/items/{item_id}")
def api_inbox_update_status(item_id: int, req: InboxStatusUpdateRequest):
    res = update_inbox_status(item_id, req.status)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("detail", "업데이트 실패"))
    return res


# ============================================================================
# 7. Token Cost Circuit Breaker & Zero-Token Mobile PWA Approvals
# ============================================================================
@router.get("/api/system/token-budget")
def api_system_token_budget():
    return get_monthly_budget_status()


@router.get("/api/pwa/approvals")
def api_pwa_list_approvals():
    """Zero-Token Mobile PWA: LLM 토큰 0으로 승인 대기 목록을 직접 조회합니다."""
    ensure_control_audit_tables()
    conn = get_conn()
    try:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT approval_id, action, params_json, status, created_at, resolved_at FROM ai_control_approvals ORDER BY CASE status WHEN 'PENDING' THEN 0 ELSE 1 END, created_at DESC LIMIT 30"
            ).fetchall()
        ]
    finally:
        conn.close()
    for r in rows:
        try:
            r["params"] = json.loads(r.get("params_json") or "{}")
        except Exception:
            r["params"] = {}
    pending = [r for r in rows if r.get("status") == "PENDING"]
    return {
        "ok": True,
        "zeroTokenDirectApi": True,
        "pendingCount": len(pending),
        "items": rows,
    }


@router.post("/api/pwa/approvals/{approval_id}/approve")
def api_pwa_approve(approval_id: str):
    """Zero-Token Mobile PWA: 대표님 1클릭 즉시 승인 실행 (토큰 소모 0)."""
    res = approve_staged_action(approval_id)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("detail", "승인 처리 실패"))
    return {**res, "zeroTokenDirectApi": True}


@router.post("/api/pwa/approvals/{approval_id}/reject")
def api_pwa_reject(approval_id: str):
    ensure_control_audit_tables()
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        cur = conn.execute(
            "UPDATE ai_control_approvals SET status = 'REJECTED', resolved_at = ? WHERE approval_id = ? AND status = 'PENDING'",
            (now_iso, approval_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="대기 중인 승인 항목을 찾을 수 없습니다.")
    return {"ok": True, "approvalId": approval_id, "status": "REJECTED", "zeroTokenDirectApi": True}


# ============================================================================
# 8. Official Smartstore Commerce API & Daangn Ad OpenAPI Status
# ============================================================================
@router.get("/api/v5/smartstore/status")
def api_v5_smartstore_status():
    return get_smartstore_status()


@router.get("/api/v5/smartstore/qnas")
def api_v5_smartstore_qnas(days: int = Query(7, ge=1, le=30)):
    return fetch_customer_qnas(days=days, answered=False)


@router.get("/api/v5/daangn/status")
def api_v5_daangn_status():
    return get_daangn_status()


@router.get("/api/v5/daangn/campaigns")
def api_v5_daangn_campaigns():
    return fetch_daangn_campaign_summary()
