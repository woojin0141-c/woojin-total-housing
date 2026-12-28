"""
우진토탈하우징 공식 페이스북 페이지(`인테리어 실무반` / insilvan.woojin)
공식 Meta Graph API v22.0+ 연동 수집·검증·발행 모듈.
- 브라우저 RPA 및 비공식 API 영구 금지 (공식 Graph API 전용).
- 토큰 미설정 시에도 공식 페이지 상태·GEO 연동·품질 게이트 검사는 100% 정상 동작.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

from collectors.sns_config import KST
from core.db import get_conn, write_tx
from core.quality_rules import apply_typo_fixes, load_quality_rules

GRAPH_BASE = "https://graph.facebook.com/v22.0"
DEFAULT_FB_PAGE_URL = "https://www.facebook.com/insilvan.woojin"
DEFAULT_FB_PAGE_NAME = "인테리어 실무반"
DEFAULT_FB_HANDLE = "insilvan.woojin"


def _normalize_with_ssot(text: str) -> tuple[str, List[str], List[str]]:
    rules = load_quality_rules()
    cleaned, typos_fixed = apply_typo_fixes(text, rules=rules)
    legacy_found: List[str] = []
    for phrase in (rules.get("legacyShowroomPhrases") or rules.get("legacyForbidden") or ["동래점 쇼룸", "동래점"]):
        if phrase and phrase in cleaned:
            legacy_found.append(phrase)
    return cleaned, typos_fixed, legacy_found


class FacebookCollector:
    """Official Meta Graph API collector & publisher for Woojin Facebook Page."""

    def __init__(self) -> None:
        self.access_token = (
            os.getenv("META_FB_PAGE_ACCESS_TOKEN")
            or os.getenv("META_GRAPH_ACCESS_TOKEN")
            or ""
        ).strip()
        self.page_id = (os.getenv("META_FB_PAGE_ID") or "").strip()
        self.page_url = (os.getenv("FB_PAGE_URL") or DEFAULT_FB_PAGE_URL).strip()
        self.page_name = (os.getenv("FB_PAGE_NAME") or DEFAULT_FB_PAGE_NAME).strip()
        self.handle = (os.getenv("FB_PAGE_HANDLE") or DEFAULT_FB_HANDLE).strip()

    def is_configured(self) -> Dict[str, Any]:
        return {
            "hasToken": bool(self.access_token),
            "hasPageId": bool(self.page_id),
            "ready": bool(self.access_token and self.page_id),
            "pageUrl": self.page_url,
            "pageName": self.page_name,
            "handle": self.handle,
            "graphVersion": "v22.0",
        }

    def _resolve_page_token_and_id(self, client: httpx.Client) -> tuple[str, str]:
        if not self.access_token:
            raise ValueError("META_GRAPH_ACCESS_TOKEN (또는 META_FB_PAGE_ACCESS_TOKEN)이 .env에 설정되지 않았습니다.")

        # If a User Access Token was provided, automatically exchange it for the target Page Access Token via /me/accounts
        try:
            res = client.get(
                f"{GRAPH_BASE}/me/accounts",
                params={"access_token": self.access_token, "fields": "id,name,access_token,link"},
                timeout=15.0,
            )
            if res.status_code == 200:
                pages = (res.json() or {}).get("data") or []
                for p in pages:
                    pid = str(p.get("id") or "")
                    name = str(p.get("name") or "")
                    link = str(p.get("link") or "")
                    if (self.page_id and pid == self.page_id) or (self.handle in link) or ("인테리어 실무반" in name):
                        if p.get("access_token"):
                            return pid, str(p["access_token"])
                if pages and pages[0].get("access_token"):
                    return str(pages[0]["id"]), str(pages[0]["access_token"])
        except Exception:
            pass

        if self.page_id:
            return self.page_id, self.access_token
        raise RuntimeError("연동 가능한 Facebook 페이지를 찾을 수 없습니다. Meta 앱 권한(pages_show_list, pages_read_engagement, pages_manage_posts)을 확인해 주세요.")

    def get_overview_from_db(self) -> Dict[str, Any]:
        cfg = self.is_configured()
        conn = get_conn()
        try:
            acc = conn.execute(
                """
                SELECT id, platform, handle, display_name, external_id,
                       token_status, metadata_json, updated_at
                FROM sns_accounts
                WHERE platform = 'FACEBOOK' AND is_own = 1
                ORDER BY id DESC LIMIT 1
                """
            ).fetchone()
        finally:
            conn.close()

        meta: Dict[str, Any] = {}
        if acc and acc["metadata_json"]:
            try:
                meta = json.loads(acc["metadata_json"])
            except Exception:
                meta = {}

        posts: List[Dict[str, Any]] = meta.get("recentPosts") or []
        followers = int(meta.get("followers") or 0)
        total_likes = sum(int(p.get("likes") or 0) for p in posts)
        total_comments = sum(int(p.get("comments") or 0) for p in posts)
        total_shares = sum(int(p.get("shares") or 0) for p in posts)

        return {
            "ok": True,
            "configured": cfg,
            "page": {
                "name": (acc["display_name"] if acc else cfg["pageName"]),
                "handle": (acc["handle"] if acc else cfg["handle"]),
                "url": cfg["pageUrl"],
                "externalId": (acc["external_id"] if acc else self.page_id) or "",
                "followers": followers,
                "postCount": len(posts),
                "updatedAt": (acc["updated_at"] if acc else None),
            },
            "summary": {
                "totalLikes": total_likes,
                "totalComments": total_comments,
                "totalShares": total_shares,
                "totalEngagement": total_likes + total_comments + total_shares,
            },
            "geoLinks": {
                "homepageSameAs": True,
                "llmsTxt": True,
                "googleBusinessProfile": True,
                "estimateUrl": "https://woojin-total-housing.pages.dev/estimate",
            },
            "posts": posts,
        }

    def sync_page(self, limit: int = 20) -> Dict[str, Any]:
        if not self.access_token:
            return {
                "ok": False,
                "needsToken": True,
                "message": ".env에 META_GRAPH_ACCESS_TOKEN(또는 META_FB_PAGE_ACCESS_TOKEN)을 설정하면 공식 Meta Graph API로 자동 동기화됩니다.",
                **self.get_overview_from_db(),
            }

        now_iso = datetime.now(KST).isoformat()
        with httpx.Client(http2=False, timeout=15.0) as client:
            page_id, page_token = self._resolve_page_token_and_id(client)
            info_res = client.get(
                f"{GRAPH_BASE}/{page_id}",
                params={
                    "access_token": page_token,
                    "fields": "id,name,fan_count,followers_count,link",
                },
            )
            info = info_res.json()
            if info_res.status_code != 200 or "error" in info:
                msg = (info.get("error") or {}).get("message") or f"HTTP {info_res.status_code}"
                raise RuntimeError(f"Facebook 페이지 정보 조회 실패: {msg}")

            posts_res = client.get(
                f"{GRAPH_BASE}/{page_id}/posts",
                params={
                    "access_token": page_token,
                    "limit": max(1, min(int(limit), 50)),
                    "fields": "id,message,created_time,permalink_url,shares",
                },
            )
            posts_data = posts_res.json()
            if posts_res.status_code != 200 or "error" in posts_data:
                posts_res = client.get(
                    f"{GRAPH_BASE}/{page_id}/posts",
                    params={
                        "access_token": page_token,
                        "limit": max(1, min(int(limit), 50)),
                        "fields": "id,message,created_time,permalink_url",
                    },
                )
                posts_data = posts_res.json()
            posts_warning = ""
            if posts_res.status_code != 200 or "error" in posts_data:
                posts_warning = (posts_data.get("error") or {}).get("message") or f"HTTP {posts_res.status_code}"
                items = []
            else:
                items = posts_data.get("data") or []

        followers = int(info.get("followers_count") or info.get("fan_count") or 0)
        display_name = str(info.get("name") or self.page_name)

        recent_posts: List[Dict[str, Any]] = []
        for it in items:
            cid = str(it.get("id") or "")
            if not cid:
                continue
            msg = str(it.get("message") or "").strip()
            recent_posts.append({
                "content_id": cid,
                "title": (msg.splitlines()[0][:120] if msg else "(이미지/링크 게시물)"),
                "url": str(it.get("permalink_url") or self.page_url),
                "published_at": str(it.get("created_time") or now_iso),
                "likes": int(((it.get("likes") or {}).get("summary") or {}).get("total_count") or 0),
                "comments": int(((it.get("comments") or {}).get("summary") or {}).get("total_count") or 0),
                "shares": int((it.get("shares") or {}).get("count") or 0),
            })

        meta_json = json.dumps(
            {"followers": followers, "recentPosts": recent_posts},
            ensure_ascii=False,
        )

        with write_tx() as conn:
            row = conn.execute(
                "SELECT id FROM sns_accounts WHERE platform = 'FACEBOOK' AND is_own = 1 LIMIT 1"
            ).fetchone()
            if row:
                conn.execute(
                    """
                    UPDATE sns_accounts
                    SET handle = ?, display_name = ?, external_id = ?,
                        token_status = 'VALID', metadata_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (self.handle, display_name, page_id, meta_json, now_iso, row["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO sns_accounts
                      (platform, handle, external_id, display_name, is_own, is_active, token_status, metadata_json, created_at, updated_at)
                    VALUES ('FACEBOOK', ?, ?, ?, 1, 1, 'VALID', ?, ?, ?)
                    """,
                    (self.handle, page_id, display_name, meta_json, now_iso, now_iso),
                )

        overview = self.get_overview_from_db()
        overview["syncedCount"] = len(recent_posts)
        return overview

    def check_post_draft(self, message: str) -> Dict[str, Any]:
        raw = (message or "").strip()
        if not raw:
            return {"ok": False, "passed": False, "warnings": ["게시물 본문을 입력해 주세요."], "cleaned": ""}

        cleaned, typos, legacy = _normalize_with_ssot(raw)
        hashtags = re.findall(r"#[^\s#]+", cleaned)
        warnings: List[str] = []
        if typos:
            warnings.append(f"우진 7대 표기 자동 교정됨: {', '.join(typos)}")
        if legacy:
            warnings.append(f"구 주소/폐지 문구 감지: {', '.join(legacy)}")
        if len(hashtags) > 5:
            warnings.append(f"해시태그가 {len(hashtags)}개입니다. 5개 이하로 줄이는 것을 권장합니다.")
        if "051-311-0141" not in cleaned:
            warnings.append("대표전화(051-311-0141)를 포함하면 상담 전환율이 올라갑니다.")
        if "woojin-total-housing.pages.dev" not in cleaned:
            warnings.append("홈페이지 또는 1분 셀프 견적기 링크(woojin-total-housing.pages.dev/estimate)를 포함해 주세요.")

        return {
            "ok": True,
            "passed": not legacy and len(hashtags) <= 5,
            "cleaned": cleaned,
            "typosFixed": typos,
            "legacyFound": legacy,
            "hashtagCount": len(hashtags),
            "warnings": warnings,
        }

    def publish_post(self, message: str, link: Optional[str] = None) -> Dict[str, Any]:
        check = self.check_post_draft(message)
        if not check["ok"] or check["legacyFound"]:
            raise ValueError("품질 게이트를 통과하지 못했습니다: " + "; ".join(check["warnings"]))
        if not self.access_token:
            return {
                "ok": False,
                "needsToken": True,
                "cleaned": check["cleaned"],
                "message": ".env에 META_GRAPH_ACCESS_TOKEN(pages_manage_posts 권한)을 설정하면 원클릭 자동 발행이 가능합니다. 현재는 검사된 본문을 복사해 페이스북 페이지에 바로 붙여넣기 하실 수 있습니다.",
            }

        with httpx.Client(http2=False, timeout=15.0) as client:
            page_id, page_token = self._resolve_page_token_and_id(client)
            payload: Dict[str, Any] = {
                "message": check["cleaned"],
                "access_token": page_token,
            }
            if link and link.strip():
                payload["link"] = link.strip()
            res = client.post(f"{GRAPH_BASE}/{page_id}/feed", data=payload)
            data = res.json()
            if res.status_code != 200 or "error" in data:
                msg = (data.get("error") or {}).get("message") or f"HTTP {res.status_code}"
                raise RuntimeError(f"Facebook 게시물 발행 실패: {msg}")

        return {
            "ok": True,
            "postId": data.get("id"),
            "pageUrl": self.page_url,
            "cleaned": check["cleaned"],
            "message": "공식 Meta Graph API로 페이스북 페이지에 게시물을 발행했습니다.",
        }
