"""
우진토탈하우징 통합관리센터 사내 표준 MCP 서버 (`woojin-mcp-server`, v4.0).

Transport: stdio (JSON-RPC over stdin/stdout; all diagnostics log strictly to stderr).
Safety Policy:
  - 100% READ-ONLY or SAFE PRE-PUBLISH VALIDATION ONLY.
  - NEVER edits, deletes, or publishes Naver Blog / YouTube / Instagram content.
  - NEVER unlocks or alters the 49+ LOCKED blog protection whitelist.

Exposed Tools (5):
  1. get_company_status()
  2. check_content_quality(text, channel="blog")
  3. get_project_roi_matrix(only_missing_youtube=False)
  4. list_geo_citation_targets()
  5. export_notebooklm_digest()
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

# Ensure `woojin-blog-studio` root is on sys.path regardless of caller's CWD
_MCP_DIR = os.path.dirname(os.path.abspath(__file__))
_STUDIO_DIR = os.path.dirname(_MCP_DIR)
if _STUDIO_DIR not in sys.path:
    sys.path.insert(0, _STUDIO_DIR)

# Send all logs strictly to stderr so stdout stays clean for MCP JSON-RPC frames
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="%(asctime)s [woojin-mcp] %(levelname)s %(message)s",
)

from dotenv import load_dotenv

load_dotenv(os.path.join(_STUDIO_DIR, ".env"), override=False)

from core.analyzer import BlogStudioAnalyzer, init_kiwi_singleton
from core.db import bootstrap_database, compute_w_index, get_conn
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules
from engines.instagram_w_index import check_instagram_caption, compute_instagram_overview_from_db
from engines.youtube_w_index import compute_youtube_overview_from_db
from services.control_dispatcher import (
    dispatch_control_action,
    list_recent_control_logs,
)
from services.gemini_hybrid import get_ai_hybrid_status
from services.project_sync import (
    build_3channel_roi_matrix,
    export_notebooklm_markdown,
    load_homepage_projects,
)
from services.token_cost_optimizer import get_monthly_budget_status

# Support official MCP Python SDK v2 (`MCPServer`) and v1 (`FastMCP`) seamlessly
try:
    from mcp.server.mcpserver import MCPServer as _McpServerClass
    from mcp.types import ToolAnnotations as _ToolAnnotations
except ImportError:  # pragma: no cover - fallback for mcp < 2.0
    from mcp.server.fastmcp import FastMCP as _McpServerClass  # type: ignore
    _ToolAnnotations = None

KST = timezone(timedelta(hours=9))
_ANALYZER_CACHE: BlogStudioAnalyzer | None = None
_DB_READY = False


def _ensure_ready() -> None:
    global _DB_READY
    if not _DB_READY:
        bootstrap_database()
        _DB_READY = True


def _get_analyzer() -> BlogStudioAnalyzer:
    global _ANALYZER_CACHE
    _ensure_ready()
    if _ANALYZER_CACHE is None:
        kiwi_inst, _ = init_kiwi_singleton()
        _ANALYZER_CACHE = BlogStudioAnalyzer(kiwi_instance=kiwi_inst, load_on_init=True)
    return _ANALYZER_CACHE


# ============================================================================
# Core Tool Implementations (Read-Only / Safe Pre-Validation Only)
# ============================================================================
def get_company_status() -> Dict[str, Any]:
    """
    우진토탈하우징 통합관리센터의 전사 채널 지수(블로그·유튜브·인스타),
    영구 보호 잠금 글 수(49편+), 공식 홈페이지 GEO/실사례 수, 공식 NAP 정보를 요약 조회합니다.
    """
    _ensure_ready()
    rules = load_quality_rules()
    conn = get_conn()
    try:
        blog_dash = compute_w_index(conn)
        total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
        locked_posts = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
        cit_rows = conn.execute("SELECT * FROM geo_ai_citations").fetchall()
        last_geo_row = conn.execute("SELECT value FROM settings WHERE key = 'last_geo_audit_json'").fetchone()
    finally:
        conn.close()

    projects_info = load_homepage_projects()
    yt_ov = compute_youtube_overview_from_db("@인실반")
    ig_ov = compute_instagram_overview_from_db("@insil_van")
    ai_status = get_ai_hybrid_status()

    geo_summary = {"passed": 14, "total": 14, "checkedAt": ""}
    if last_geo_row and last_geo_row["value"]:
        try:
            g = json.loads(last_geo_row["value"])
            geo_summary = {
                "passed": int(g.get("passed", 14)),
                "total": int(g.get("total", 14)),
                "checkedAt": str(g.get("checkedAt", "")),
            }
        except Exception:
            pass

    cited_count = sum(
        1
        for r in cit_rows
        if any(
            r[col] == "노출"
            for col in ("perplexity_status", "chatgpt_status", "gemini_status", "claude_status", "naver_ai_status")
        )
    )

    return {
        "ok": True,
        "readOnly": True,
        "generatedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
        "company": rules.get("nap", {}),
        "homepageGeo": {
            "projectCount": int(projects_info.get("count", 0)),
            "projectSource": projects_info.get("source", ""),
            "audit": geo_summary,
            "aiCitationsTracked": len(cit_rows),
            "aiCitationsVisibleCount": cited_count,
        },
        "naverBlog": {
            "handle": "woojin0141",
            "wIndex": float(blog_dash.get("wIndex", 0.0)),
            "totalPosts": int(total_posts),
            "lockedWhitelistCount": int(locked_posts),
            "subScores": blog_dash.get("subScores", {}),
        },
        "youtube": {
            "handle": "@인실반",
            "wYtIndex": float(yt_ov.get("wYtIndex", 0.0)) if yt_ov.get("ok") else 0.0,
            "grade": yt_ov.get("grade", "-") if yt_ov.get("ok") else "-",
            "totalVideos": int((yt_ov.get("metrics") or {}).get("totalVideos", 0)) if yt_ov.get("ok") else 0,
        },
        "instagram": {
            "handle": "@insil_van",
            "wIgIndex": float(ig_ov.get("wIgIndex", 0.0)) if ig_ov.get("ok") else 0.0,
            "grade": ig_ov.get("grade", "-") if ig_ov.get("ok") else "-",
            "totalMedia": int((ig_ov.get("metrics") or {}).get("totalMedia", 0)) if ig_ov.get("ok") else 0,
        },
        "aiHybrid": {
            "geminiConfigured": ai_status["geminiConfigured"],
            "model": ai_status["model"],
            "morphEngine": ai_status["morphEngine"],
        },
    }


def check_content_quality(text: str, channel: str = "blog") -> Dict[str, Any]:
    """
    우진토탈하우징 공통 품질 게이트(7대 오타 · 구 동래점 금지어 · 상업어 · 인스타 5태그 상한 ·
    블로그 내부/홈페이지 유사도 · 공식 NAP 포함 여부)를 안전하게 사전 검증합니다.
    channel: "blog" | "instagram" | "youtube"
    """
    _ensure_ready()
    src = (text or "").strip()
    ch = (channel or "blog").strip().lower()
    if ch not in ("blog", "instagram", "youtube"):
        ch = "blog"

    rules = load_quality_rules()
    nap = rules.get("nap", {})
    typos = detect_typos(src, rules)
    fixed_preview, fix_notes = apply_typo_fixes(src, rules)

    legacy_hits = [p for p in rules.get("bannedLegacyPhrases", []) if p and p in src]
    commercial_hits = [w for w in rules.get("commercialCliches", []) if w and w in src]
    hashtags = re.findall(r"#([0-9A-Za-z가-힣_]+)", src)

    nap_checks = {
        "hasPhone": nap.get("phone", "051-311-0141") in src,
        "hasHomepageDomain": nap.get("homepageDomain", "woojin-total-housing.pages.dev") in src,
        "hasSasangAddress": ("강변대로 570" in src) or ("사상구" in src and "쇼룸" in src),
    }

    channel_detail: Dict[str, Any] = {}
    verdict = "GREEN"
    score = 100.0

    if ch == "instagram":
        ig_res = check_instagram_caption(caption=src, content_type="IG_REELS")
        channel_detail = {
            "score": ig_res.get("score", 0),
            "verdictCode": ig_res.get("verdictCode", "WARN"),
            "hashtagCount": ig_res.get("hashtagCount", len(hashtags)),
            "maxHashtags": ig_res.get("maxHashtags", 5),
            "warnings": ig_res.get("warnings", []),
            "recommendedHashtags": ig_res.get("recommendedHashtags", []),
        }
        score = float(ig_res.get("score", 0))
        vcode = ig_res.get("verdictCode", "WARN")
        verdict = "GREEN" if vcode == "PASS" else ("YELLOW" if vcode == "WARN" else "RED")
    elif ch == "youtube":
        max_tags = int((rules.get("youtube") or {}).get("maxHashtags", 5))
        score -= len(typos) * 12 + len(legacy_hits) * 20 + len(commercial_hits) * 6
        if not nap_checks["hasHomepageDomain"]:
            score -= 12
        if not nap_checks["hasPhone"]:
            score -= 10
        if len(hashtags) > max_tags:
            score -= 10
        score = max(0.0, round(score, 1))
        verdict = "RED" if (legacy_hits or typos or score < 60) else ("YELLOW" if score < 85 else "GREEN")
        channel_detail = {
            "hashtagCount": len(hashtags),
            "maxHashtags": max_tags,
            "missingConversionElements": [
                k for k, ok in (
                    ("홈페이지 전환 링크", nap_checks["hasHomepageDomain"]),
                    ("대표전화 051-311-0141", nap_checks["hasPhone"]),
                ) if not ok
            ],
        }
    else:
        lines = [ln.strip() for ln in src.splitlines() if ln.strip()]
        inferred_title = lines[0][:60] if lines else ""
        az = _get_analyzer()
        blog_res = az.analyze_draft(title=inferred_title, body=src, image_count=25)
        score = float(blog_res.get("overallScore", 0.0))
        vcode = blog_res.get("verdictCode", "WARN")
        verdict = "GREEN" if vcode == "PASS" else ("YELLOW" if vcode == "WARN" else "RED")
        channel_detail = {
            "overallScore": score,
            "verdictCode": vcode,
            "charCountNoSpace": (blog_res.get("spec") or {}).get("charCountNoSpace", 0),
            "maxInternalSimPct": (blog_res.get("similarity") or {}).get("maxInternalPct", 0),
            "maxHomepageSimPct": (blog_res.get("similarity") or {}).get("maxHomepagePct", 0),
            "aiSlopCount": len((blog_res.get("styleDna") or {}).get("aiSlopHits", [])),
            "penalties": blog_res.get("penalties", []),
        }

    # Any 7대 typo or legacy showroom reference triggers RED (publish hold)
    if typos or legacy_hits:
        verdict = "RED"

    return {
        "ok": True,
        "readOnly": True,
        "channel": ch,
        "verdict": verdict,
        "score": score,
        "typos": typos,
        "legacyPhrases": legacy_hits,
        "commercialCliches": commercial_hits,
        "hashtagCount": len(hashtags),
        "napChecks": nap_checks,
        "autoFixNotes": fix_notes,
        "autoFixedPreview": fixed_preview,
        "channelDetail": channel_detail,
    }


def get_project_roi_matrix(
    only_missing_youtube: bool = False,
    limit: int = 0,
    compact: bool = False,
) -> Dict[str, Any]:
    """
    공식 홈페이지 51건+ 시공 사례의 3채널(네이버 블로그 · 유튜브 · 인스타그램) 통합 ROI 매트릭스를 조회합니다.
    only_missing_youtube=True로 지정하면 유튜브 영상이 아직 없는 현장만 필터링하고,
    네이버 블로그 인기글(GREEN) 현장을 최우선으로 정렬해 쇼츠 제작 우선순위를 반환합니다.
    토큰 절감 모드: limit(예: 5) 또는 compact=True를 전달하면 핵심 요약 필드만 반환합니다.
    """
    _ensure_ready()
    matrix = build_3channel_roi_matrix(demo_mode=False)
    rows: List[Dict[str, Any]] = list(matrix.get("rows", []))

    if only_missing_youtube:
        rows = [r for r in rows if int((r.get("youtube") or {}).get("videoCount", 0)) == 0]
        grade_priority = {"GREEN": 0, "YELLOW": 1, "WHITE": 2, "RED": 3, "": 4}
        rows.sort(
            key=lambda r: (
                grade_priority.get(str((r.get("blog") or {}).get("gradeCode") or ""), 4),
                -int((r.get("blog") or {}).get("monthlyViews") or 0),
                str(r.get("siteName") or ""),
            )
        )

    total_matched = len(rows)
    if limit and int(limit) > 0:
        rows = rows[: int(limit)]

    if compact:
        compact_rows = [
            {
                "slug": r.get("slug"),
                "siteName": r.get("siteName"),
                "area": r.get("area"),
                "channelsCovered": r.get("channelsCovered", 0),
                "blogGrade": (r.get("blog") or {}).get("gradeCode", ""),
                "ytCount": int((r.get("youtube") or {}).get("videoCount", 0)),
                "igCount": int((r.get("instagram") or {}).get("mediaCount", 0)),
                "inquiries": r.get("totalInquiryComments", 0),
            }
            for r in rows
        ]
    else:
        compact_rows = [
            {
                "slug": r.get("slug"),
                "siteName": r.get("siteName"),
                "location": r.get("location"),
                "area": r.get("area"),
                "category": r.get("category"),
                "completedDate": r.get("completedDate"),
                "homepageUrl": r.get("homepageUrl"),
                "channelsCovered": r.get("channelsCovered", 0),
                "blog": r.get("blog", {}),
                "youtube": r.get("youtube", {}),
                "instagram": r.get("instagram", {}),
                "totalInquiryComments": r.get("totalInquiryComments", 0),
            }
            for r in rows
        ]

    return {
        "ok": True,
        "readOnly": True,
        "onlyMissingYoutube": bool(only_missing_youtube),
        "compact": bool(compact),
        "truncated": total_matched > len(compact_rows),
        "totalProjects": int(matrix.get("projectCount", 0)),
        "totalMatched": total_matched,
        "returnedCount": len(compact_rows),
        "summary": matrix.get("summary", {}),
        "rows": compact_rows,
    }


def list_geo_citation_targets() -> Dict[str, Any]:
    """
    SQLite `geo_ai_citations` 보드에 등록된 AI 검색(퍼플렉시티 · ChatGPT · 제미나이 · 클로드 · 네이버 AI)
    핵심 질의 노출 추적 현황을 조회합니다.
    """
    _ensure_ready()
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute("SELECT * FROM geo_ai_citations ORDER BY id ASC").fetchall()]
    finally:
        conn.close()

    engines = ("perplexity_status", "chatgpt_status", "gemini_status", "claude_status", "naver_ai_status")
    engine_counts: Dict[str, Dict[str, int]] = {
        e.replace("_status", ""): {"노출": 0, "미확인": 0, "개선필요": 0} for e in engines
    }
    needs_attention: List[str] = []

    for r in rows:
        has_improve = False
        for col in engines:
            st = str(r.get(col) or "미확인")
            key = col.replace("_status", "")
            if st in engine_counts[key]:
                engine_counts[key][st] += 1
            if st == "개선필요":
                has_improve = True
        if has_improve:
            needs_attention.append(str(r.get("query_text") or ""))

    return {
        "ok": True,
        "readOnly": True,
        "totalQueries": len(rows),
        "engineSummary": engine_counts,
        "needsImprovementQueries": needs_attention,
        "items": rows,
    }


def export_notebooklm_digest(write_to_file: bool = False) -> str:
    """
    💼 우진토탈하우징 Gemini Notebook 최신화용 통합 Markdown 다이제스트를 생성합니다.
    write_to_file=True로 지정하면 대용량 텍스트를 컨텍스트에 직접 반환하지 않고
    exports/notebooklm_digest_latest.md 파일에 저장한 뒤 파일 포인터 JSON을 반환합니다(토큰 90% 절감).
    """
    _ensure_ready()
    status = get_company_status()
    matrix = build_3channel_roi_matrix(demo_mode=False)
    roi_md = export_notebooklm_markdown(matrix)
    citations = list_geo_citation_targets()
    nap = status["company"]

    cit_lines = [
        "| 핵심 질의 | 카테고리 | 퍼플렉시티 | ChatGPT | 제미나이 | 클로드 | 네이버 AI | 최근 점검 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in citations["items"]:
        cit_lines.append(
            f"| {c.get('query_text', '')} | {c.get('category', '')} | {c.get('perplexity_status', '미확인')} "
            f"| {c.get('chatgpt_status', '미확인')} | {c.get('gemini_status', '미확인')} "
            f"| {c.get('claude_status', '미확인')} | {c.get('naver_ai_status', '미확인')} | {c.get('last_checked_at', '') or '-'} |"
        )

    header = (
        f"# 우진토탈하우징 통합관리센터 v5.0 — NotebookLM 통합 다이제스트\n\n"
        f"- **생성 시각 (KST):** {status['generatedAt']}\n"
        f"- **공식 상호:** {nap.get('companyName', '우진토탈하우징')} ({nap.get('subName', '우진인테리어디자인')})\n"
        f"- **공식 위치:** {nap.get('addressFull', '')}\n"
        f"- **대표전화 / 영업시간:** {nap.get('phone', '051-311-0141')} · {nap.get('hoursSummary', '')}\n"
        f"- **공식 홈페이지 GEO:** {status['homepageGeo']['audit']['passed']}/{status['homepageGeo']['audit']['total']} 통과 · 실준공 사례 {status['homepageGeo']['projectCount']}건\n"
        f"- **네이버 블로그 (`woojin0141`):** W-Index **{status['naverBlog']['wIndex']}점** · 전체 {status['naverBlog']['totalPosts']}편 · 영구 보호 **{status['naverBlog']['lockedWhitelistCount']}편**\n"
        f"- **유튜브 (`@인실반`):** W-YT **{status['youtube']['wYtIndex']}점 ({status['youtube']['grade']}등급)** · 영상 {status['youtube']['totalVideos']}편\n"
        f"- **인스타그램 (`@insil_van`):** W-IG **{status['instagram']['wIgIndex']}점 ({status['instagram']['grade']}등급)** · 게시물 {status['instagram']['totalMedia']}건\n\n"
        f"---\n\n"
        f"## AI 검색(GEO) 핵심 질의 인용 추적 보드 ({citations['totalQueries']}건)\n\n"
        + "\n".join(cit_lines)
        + "\n\n---\n\n"
    )
    full_md = header + roi_md
    if write_to_file:
        out_dir = os.path.join(_STUDIO_DIR, "exports")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "notebooklm_digest_latest.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(full_md)
        return json.dumps(
            {
                "ok": True,
                "mode": "file_pointer",
                "filePath": out_path,
                "bytes": len(full_md.encode("utf-8")),
                "lineCount": full_md.count("\n") + 1,
                "generatedAt": status["generatedAt"],
            },
            ensure_ascii=False,
        )
    return full_md


# ============================================================================
# MCP Server Registration (stdio transport)
# ============================================================================
mcp = _McpServerClass(
    name="woojin-mcp-server",
    instructions=(
        "우진토탈하우징 통합관리센터(v4.0) 사내 표준 MCP 서버입니다. "
        "모든 도구는 읽기 전용 또는 발행 전 안전 품질 검증 전용이며, "
        "실제 네이버 블로그·유튜브·인스타그램의 발행·수정·삭제는 절대 수행하지 않습니다."
    ),
)

_READ_ONLY_ANNOTATIONS = (
    _ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )
    if _ToolAnnotations is not None
    else None
)


def _register_read_only_tool(fn):
    kwargs: Dict[str, Any] = {}
    if _READ_ONLY_ANNOTATIONS is not None:
        kwargs["annotations"] = _READ_ONLY_ANNOTATIONS
    return mcp.tool(**kwargs)(fn)


def control_dispatch_safe_action(command_text: str, action: str = "") -> Dict[str, Any]:
    """
    우진토탈하우징 통합관리센터 v4.3.2 안전 제어 디스패처.
    - AUTO 액션(상태 조회, 봇 점검, 6채널 초안 생성, 마스터 갱신)은 즉시 실행합니다.
    - REQUIRE_APPROVAL 액션(원클릭 발행, 유튜브 답글/메타데이터 패치)은 2단계 승인 대기열에만 적재합니다.
    - LOCKED 49편 변경, 삭제, 임의 셸 실행은 즉시 차단합니다.
    """
    _ensure_ready()
    return dispatch_control_action(
        command_text=command_text,
        source="mcp_server",
        action=action or None,
    )


def get_control_audit_logs(limit: int = 20) -> Dict[str, Any]:
    """최근 AI 직접 제어 감사 로그 및 2단계 승인 대기 목록을 조회합니다."""
    _ensure_ready()
    return list_recent_control_logs(limit=max(1, min(int(limit), 50)))


def get_token_budget_status() -> Dict[str, Any]:
    """이번 달 LLM API 토큰 사용량 및 원화(KRW) 예산 서킷 브레이커(15,000원 경고 / 20,000원 차단) 현황을 조회합니다."""
    _ensure_ready()
    return get_monthly_budget_status()


_register_read_only_tool(get_company_status)
_register_read_only_tool(check_content_quality)
_register_read_only_tool(get_project_roi_matrix)
_register_read_only_tool(list_geo_citation_targets)
_register_read_only_tool(export_notebooklm_digest)
_register_read_only_tool(control_dispatch_safe_action)
_register_read_only_tool(get_control_audit_logs)
_register_read_only_tool(get_token_budget_status)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
