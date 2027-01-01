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
from dotenv import load_dotenv

from collectors.sns_config import KST
from core.db import STUDIO_DIR, get_conn, write_tx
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
    """Official Meta Graph API collector & publisher for Woojin Facebook Pages (인테리어 실무반 / 우진토탈하우징)."""

    def __init__(
        self,
        *,
        page_key: str = "insilvan",
        page_id: Optional[str] = None,
        access_token: Optional[str] = None,
        page_name: Optional[str] = None,
    ) -> None:
        # Ensure .env is always loaded even in standalone scripts / background workers
        load_dotenv(os.path.join(STUDIO_DIR, ".env"), override=False)
        pk = (page_key or "insilvan").strip().lower()
        self.page_key = "woojin" if pk in ("woojin", "woojin_totalhousing", "우진토탈하우징") else "insilvan"

        if self.page_key == "woojin":
            env_tok = (
                os.getenv("META_FB_PAGE_ACCESS_TOKEN_WOOJIN")
                or os.getenv("META_GRAPH_ACCESS_TOKEN")
                or ""
            ).strip()
            env_pid = (os.getenv("META_FB_PAGE_ID_WOOJIN") or "").strip()
            default_name = (os.getenv("FB_PAGE_NAME_WOOJIN") or "우진토탈하우징").strip()
            default_url = (os.getenv("FB_PAGE_URL_WOOJIN") or "https://www.facebook.com/woojintotalhousing").strip()
            default_handle = (os.getenv("FB_PAGE_HANDLE_WOOJIN") or "woojintotalhousing").strip()
        else:
            env_tok = (
                os.getenv("META_FB_PAGE_ACCESS_TOKEN_INSILVAN")
                or os.getenv("META_FB_PAGE_ACCESS_TOKEN")
                or os.getenv("META_GRAPH_ACCESS_TOKEN")
                or ""
            ).strip()
            env_pid = (os.getenv("META_FB_PAGE_ID_INSILVAN") or os.getenv("META_FB_PAGE_ID") or "").strip()
            default_name = (os.getenv("FB_PAGE_NAME") or DEFAULT_FB_PAGE_NAME).strip()
            default_url = (os.getenv("FB_PAGE_URL") or DEFAULT_FB_PAGE_URL).strip()
            default_handle = (os.getenv("FB_PAGE_HANDLE") or DEFAULT_FB_HANDLE).strip()

        self.access_token = (access_token if access_token is not None else env_tok).strip()
        self.page_id = (page_id if page_id is not None else env_pid).strip()
        # Fallback: inspect SQLite sns_accounts (FACEBOOK) if env page_id/token missing for default page
        if self.page_key == "insilvan" and (not self.page_id or not self.access_token):
            try:
                conn = get_conn()
                try:
                    acc = conn.execute(
                        "SELECT external_id, metadata_json FROM sns_accounts WHERE platform = 'FACEBOOK' AND is_own = 1 ORDER BY id DESC LIMIT 1"
                    ).fetchone()
                finally:
                    conn.close()
                if acc:
                    if not self.page_id and acc["external_id"]:
                        self.page_id = str(acc["external_id"]).strip()
                    if not self.access_token and acc["metadata_json"]:
                        meta = json.loads(acc["metadata_json"])
                        tok = str(meta.get("pageAccessToken") or meta.get("accessToken") or "").strip()
                        if tok:
                            self.access_token = tok
            except Exception:
                pass
        self.page_url = default_url
        self.page_name = (page_name or default_name).strip()
        self.handle = default_handle

    def publish_local_photo(self, message: str, file_path: str) -> Dict[str, Any]:
        """Upload a locally enhanced JPEG directly to Graph API /{page_id}/photos."""
        if not self.access_token:
            return {
                "ok": False,
                "needsToken": True,
                "message": ".env에 META_FB_PAGE_ACCESS_TOKEN(또는 META_GRAPH_ACCESS_TOKEN)을 설정해 주세요.",
            }
        cleaned, _, legacy_found = _normalize_with_ssot(message)
        if not (cleaned or "").strip():
            return {"ok": False, "blocked": True, "reason": "EMPTY_MESSAGE", "message": "페이스북 게시물 본문(message)이 비어 있어 발행을 차단했습니다."}
        if legacy_found:
            return {"ok": False, "blocked": True, "message": f"구 매장 표기({', '.join(legacy_found)}) 차단"}
        try:
            with httpx.Client(http1=True, http2=False, timeout=30.0) as client:
                page_id, page_token = self._resolve_page_token_and_id(client)
                with open(file_path, "rb") as f:
                    files = {"source": (os.path.basename(file_path), f, "image/jpeg")}
                    data = {"caption": cleaned, "access_token": page_token}
                    res = client.post(f"{GRAPH_BASE}/{page_id}/photos", data=data, files=files)
                body = res.json() if res.content else {}
                if res.status_code != 200 or "error" in body:
                    return {"ok": False, "statusCode": res.status_code, "error": body.get("error") or body}
                post_id = str(body.get("post_id") or body.get("id") or "")
                return {"ok": True, "id": post_id, "postId": post_id, "permalink": f"https://www.facebook.com/{post_id}" if post_id else ""}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def publish_multi_local_photos(
        self,
        message: str,
        file_paths: List[str],
        *,
        http_client: Optional[httpx.Client] = None,
    ) -> Dict[str, Any]:
        """
        Official Facebook Graph API v26.0 Multi-Photo Post (2~6 photos):
        1) Upload each photo to /{page_id}/photos with published=false -> media_fbid
        2) Publish combined post to /{page_id}/feed with attached_media[0..N-1]
        """
        valid_paths = [p for p in (file_paths or []) if p and os.path.exists(p)][:6]
        if len(valid_paths) == 1:
            return self.publish_local_photo(message, valid_paths[0])
        if len(valid_paths) < 2:
            return {"ok": False, "error": "다중 사진 발행을 위해 최소 2장의 로컬 이미지 파일이 필요합니다."}
        if not self.access_token:
            return {"ok": False, "needsToken": True, "message": ".env에 META_FB_PAGE_ACCESS_TOKEN을 설정해 주세요."}

        cleaned, _, legacy_found = _normalize_with_ssot(message)
        if not (cleaned or "").strip():
            return {"ok": False, "blocked": True, "reason": "EMPTY_MESSAGE", "message": "페이스북 게시물 본문(message)이 비어 있어 발행을 차단했습니다."}
        if legacy_found:
            return {"ok": False, "blocked": True, "message": f"구 매장 표기({', '.join(legacy_found)}) 차단"}

        own_client = http_client is None
        client = http_client or httpx.Client(http1=True, http2=False, timeout=30.0)
        try:
            page_id, page_token = self._resolve_page_token_and_id(client)
            media_ids: List[str] = []
            for idx, fp in enumerate(valid_paths):
                with open(fp, "rb") as f:
                    files = {"source": (os.path.basename(fp), f, "image/jpeg")}
                    data = {"published": "false", "access_token": page_token}
                    r = client.post(f"{GRAPH_BASE}/{page_id}/photos", data=data, files=files)
                body = r.json() if r.content else {}
                if r.status_code != 200 or "id" not in body:
                    return {"ok": False, "stage": f"fb_photo_upload_{idx}", "statusCode": r.status_code, "error": body.get("error") or body}
                media_ids.append(str(body["id"]))

            feed_data: Dict[str, Any] = {"message": cleaned, "access_token": page_token}
            for idx, mid in enumerate(media_ids):
                feed_data[f"attached_media[{idx}]"] = json.dumps({"media_fbid": mid})

            r_feed = client.post(f"{GRAPH_BASE}/{page_id}/feed", data=feed_data)
            bf = r_feed.json() if r_feed.content else {}
            if r_feed.status_code != 200 or "id" not in bf:
                return {"ok": False, "stage": "fb_feed_publish", "statusCode": r_feed.status_code, "error": bf.get("error") or bf}

            post_id = str(bf["id"])
            return {
                "ok": True,
                "id": post_id,
                "postId": post_id,
                "photoCount": len(media_ids),
                "permalink": f"https://www.facebook.com/{post_id}",
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        finally:
            if own_client:
                client.close()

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
                    if (self.page_id and pid == self.page_id) or (self.handle in link) or ("실무반" in name):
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

    def publish_post(
        self,
        message: str,
        link: Optional[str] = None,
        photo_url: Optional[str] = None,
    ) -> Dict[str, Any]:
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

        with httpx.Client(http2=False, timeout=20.0) as client:
            page_id, page_token = self._resolve_page_token_and_id(client)
            clean_photo = (photo_url or "").strip()
            if clean_photo and (clean_photo.startswith("https://") or clean_photo.startswith("http://")):
                # Official Meta Graph API photo post with caption
                res = client.post(
                    f"{GRAPH_BASE}/{page_id}/photos",
                    data={
                        "url": clean_photo,
                        "caption": check["cleaned"],
                        "access_token": page_token,
                    },
                )
            else:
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
            "postId": data.get("post_id") or data.get("id"),
            "pageUrl": self.page_url,
            "photoAttached": bool(clean_photo),
            "cleaned": check["cleaned"],
            "message": (
                "공식 Meta Graph API로 사진 첨부 페이스북 게시물을 발행했습니다."
                if clean_photo
                else "공식 Meta Graph API로 페이스북 페이지에 게시물을 발행했습니다."
            ),
        }

    def suggest_posts(self, limit: int = 5) -> Dict[str, Any]:
        """Generate ready-to-publish Facebook post recommendations from real Woojin homepage projects + high-intent themes."""
        from services.project_sync import load_homepage_projects

        loaded = load_homepage_projects()
        projects = loaded.get("projects") or []

        suggestions: List[Dict[str, Any]] = []

        # 1) Top real project case studies (up to 3)
        for p in projects[:3]:
            slug = str(p.get("slug") or "").strip()
            title = str(p.get("title") or "부산 아파트 리모델링").strip()
            location = str(p.get("location") or "부산·경남").strip()
            area = str(p.get("area") or "").strip()
            summary = str(p.get("summary") or "1층 건자재 직영 공급과 2층 예약제 쇼룸 1:1 설계로 완성한 실준공 현장입니다.").strip()
            link = f"https://woojin-total-housing.pages.dev/projects/{slug}" if slug else "https://woojin-total-housing.pages.dev/projects"
            area_txt = f" ({area})" if area else ""
            raw_msg = (
                f"[{location} 실준공 사례] {title}{area_txt}\n\n"
                f"{summary}\n\n"
                f"부산 사상구 엄궁동 1층 건자재 도소매 · 2층 예약제 상담 쇼룸에서 실물 자재를 직접 비교하고 투명한 공정별 견적으로 진행합니다.\n\n"
                f"▶ 현장 사진·스펙 전체 보기: {link}\n"
                f"▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate\n"
                f"▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n\n"
                f"#부산인테리어 #우진토탈하우징 #부산리모델링 #사상구인테리어 #현대리바트"
            )
            cleaned, _, _ = _normalize_with_ssot(raw_msg)
            cover = str(p.get("coverImage") or "").strip()
            photo_url = (
                f"https://woojin-total-housing.pages.dev{cover}"
                if cover.startswith("/")
                else (cover or "https://woojin-total-housing.pages.dev/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp")
            )
            suggestions.append({
                "id": f"proj-{slug or len(suggestions)}",
                "badge": "실준공 사례",
                "theme": "case",
                "title": f"{title}{area_txt}",
                "link": link,
                "photoUrl": photo_url,
                "message": cleaned,
            })

        # 2) High-intent evergreen / seasonal themes
        theme_presets = [
            {
                "id": "theme-new-apt",
                "badge": "신축 입주 인기",
                "theme": "new_apt",
                "title": "엄궁·사상·사하 신축 아파트 입주 맞춤 시공 안내",
                "link": "https://woojin-total-housing.pages.dev/guides/eomgung-thesharp-riomont-new-apartment-interior",
                "photoUrl": "https://woojin-total-housing.pages.dev/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp",
                "message": (
                    "신축 아파트 입주 전, 꼭 필요한 공정만 깔끔하게 정리하는 방법!\n\n"
                    "엄궁 더샵 리오몬트 등 사상·사하·명지 신축 입주 고객님들이 가장 많이 선택하시는 현대리바트 더룸 아이방·맞춤 수납가구, LX하우시스 디아망 도배, 현대L&C 보닥필름, COB 매립등·라인조명까지 2층 쇼룸에서 실물 자재로 한 번에 설계해 드립니다.\n\n"
                    "▶ 신축 입주 가이드 & 가격 기준: https://woojin-total-housing.pages.dev/guides/eomgung-thesharp-riomont-new-apartment-interior\n"
                    "▶ 1분 셀프 견적: https://woojin-total-housing.pages.dev/estimate\n"
                    "▶ 대표전화: 051-311-0141 (부산 사상구 강변대로 570, D동 7호)\n\n"
                    "#부산신축인테리어 #엄궁인테리어 #우진토탈하우징 #리바트더룸 #보닥필름"
                ),
            },
            {
                "id": "theme-window-film",
                "badge": "비용 절감 추천",
                "theme": "film",
                "title": "1등급 창호 교체 + 현대L&C 보닥필름 원톤 리폼",
                "link": "https://woojin-total-housing.pages.dev/estimate",
                "photoUrl": "https://woojin-total-housing.pages.dev/images/projects/busan-saha-jangrim-wilderheim-28py-remodeling/cover.webp",
                "message": (
                    "구축 아파트 외풍·결로는 잡고, 예산은 스마트하게 줄이는 조합!\n\n"
                    "외창은 현대L&C·현대리바트·KCC·이건창호·LX하우시스 5대 브랜드 1등급 로이유리 창호로 단열을 높이고, 상태가 좋은 내창·문틀·싱크대는 현대L&C 보닥필름(경남 총판 직영)으로 원톤 리폼하면 교체 대비 50~70% 비용을 절감할 수 있습니다.\n\n"
                    "▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate\n"
                    "▶ 대표전화 무료 실측: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
                    "▶ 2층 예약제 쇼룸: 부산 사상구 강변대로 570, D동 7호\n\n"
                    "#부산창호교체 #보닥필름 #부산구축인테리어 #우진토탈하우징 #사상구인테리어"
                ),
            },
        ]

        for tp in theme_presets:
            cleaned, _, _ = _normalize_with_ssot(tp["message"])
            suggestions.append({**tp, "message": cleaned})

        return {
            "ok": True,
            "count": len(suggestions[:limit]),
            "recommendations": suggestions[:limit],
        }

    def generate_draft(
        self,
        theme: str = "case",
        project_slug: Optional[str] = None,
        custom_memo: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Auto-generate a quality-gate-verified Facebook post draft by theme or project slug."""
        theme_key = (theme or "case").strip().lower()
        memo = (custom_memo or "").strip()

        templates = {
            "new_apt": (
                "https://woojin-total-housing.pages.dev/guides/eomgung-thesharp-riomont-new-apartment-interior",
                "신축 아파트 입주 전 필수 체크! 3D 설계부터 마감까지 원스톱 진행\n\n"
                "거실 라인조명·COB 매립등, 현대L&C 보닥필름 톤 통일, 현대리바트 더룸 아이방·맞춤가구까지 필요한 공정만 투명하게 설계합니다.",
                "#부산신축인테리어 #우진토탈하우징 #리바트더룸 #보닥필름 #부산인테리어",
            ),
            "window": (
                "https://woojin-total-housing.pages.dev/guides/busan-apartment-window-sash-comparison",
                "부산 구축 아파트 1등급 로이유리 창호 5대 브랜드 비교 안내\n\n"
                "현대L&C · 현대리바트 · KCC · 이건창호 · LX하우시스 5대 브랜드 실물 단면을 2층 쇼룸에서 직접 비교하고 우리 집 예산에 맞는 최적의 단열 창호를 선택하세요.",
                "#부산창호교체 #1등급창호 #우진토탈하우징 #부산리모델링 #사상구인테리어",
            ),
            "bath": (
                "https://woojin-total-housing.pages.dev/guides/busan-bathroom-remodeling-grade-comparison",
                "욕실 리모델링, 300×600 표준형부터 600각 포세린·45도 졸리컷 호텔형까지\n\n"
                "아덱스 방수·현대리바트 바스(본사 직영 최대 3년 A/S)·힘펠 휴젠뜨·아메리칸스탠다드 도기까지 실물 타일과 함께 1:1 맞춤 설계해 드립니다.",
                "#부산욕실리모델링 #600각포세린 #우진토탈하우징 #현대리바트 #부산인테리어",
            ),
            "film": (
                "https://woojin-total-housing.pages.dev/guides/busan-interior-film-reform-vs-replace",
                "교체 대비 50~70% 절감! 현대L&C 보닥필름 경남 총판 직영 리폼\n\n"
                "현관문·방문틀·샷시·싱크대·신발장까지 철거 없이 1~3일 만에 새 집처럼 깔끔한 원톤 마감으로 완성합니다.",
                "#보닥필름 #인테리어필름 #우진토탈하우징 #부산부분인테리어 #사상구인테리어",
            ),
            "case": (
                "https://woojin-total-housing.pages.dev/projects",
                "부산·경남·울산 주거·상업·공공 공간 51건+ 실준공 포트폴리오\n\n"
                "부산 사상구 엄궁동 1층 건자재 도소매 · 2층 예약제 쇼룸을 직접 운영하는 우진토탈하우징(우진인테리어디자인)입니다.",
                "#부산인테리어 #우진토탈하우징 #부산리모델링 #사상구인테리어 #현대리바트",
            ),
        }

        link, body_head, tags = templates.get(theme_key, templates["case"])
        memo_block = f"\n\n[현장 포인트]\n{memo}" if memo else ""
        raw_msg = (
            f"{body_head}{memo_block}\n\n"
            f"▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate\n"
            f"▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            f"▶ 위치: 부산 사상구 강변대로 570, D동 7호 (부산건축자재판매단지)\n\n"
            f"{tags}"
        )
        theme_photos = {
            "new_apt": "https://woojin-total-housing.pages.dev/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp",
            "window": "https://woojin-total-housing.pages.dev/images/projects/busan-saha-jangrim-wilderheim-28py-remodeling/cover.webp",
            "bath": "https://woojin-total-housing.pages.dev/images/projects/busan-gangseo-myeongji-daebang-34py-bathroom/cover.webp",
            "film": "https://woojin-total-housing.pages.dev/images/projects/busan-saha-jangrim-wilderheim-24py-reform/cover.webp",
            "case": "https://woojin-total-housing.pages.dev/images/projects/busan-dongnae-anlak-skview-74py-remodeling/cover.webp",
        }
        check = self.check_post_draft(raw_msg)
        return {
            "ok": True,
            "theme": theme_key,
            "link": link,
            "photoUrl": theme_photos.get(theme_key, theme_photos["case"]),
            "message": check["cleaned"],
            "quality": check,
        }

    def suggest_blog_posts(self, limit: int = 5) -> Dict[str, Any]:
        """Generate Naver Blog post recommendations with auto-attached real Woojin photos."""
        from services.project_sync import load_homepage_projects

        loaded = load_homepage_projects()
        projects = loaded.get("projects") or []
        items: List[Dict[str, Any]] = []

        for p in projects[:limit]:
            slug = str(p.get("slug") or "").strip()
            title = str(p.get("title") or "부산 아파트 리모델링 시공 후기").strip()
            location = str(p.get("location") or "부산·경남").strip()
            area = str(p.get("area") or "").strip()
            summary = str(p.get("summary") or "부산 사상구 1층 건자재 도소매 · 2층 예약제 쇼룸 직영 시공 사례입니다.").strip()
            cover = str(p.get("coverImage") or "").strip()
            photos: List[str] = []
            if cover:
                photos.append(f"https://woojin-total-housing.pages.dev{cover}" if cover.startswith("/") else cover)
            for g in (p.get("gallery") or [])[:4]:
                src = str(g.get("src") if isinstance(g, dict) else g or "").strip()
                if src:
                    url = f"https://woojin-total-housing.pages.dev{src}" if src.startswith("/") else src
                    if url not in photos:
                        photos.append(url)
            if not photos:
                photos.append("https://woojin-total-housing.pages.dev/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp")

            blog_title = f"[{location}] {title}"[:44]
            raw_body = (
                f"안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다.\n\n"
                f"오늘은 {location} {area} 현장의 실제 시공 완료 사례를 정리해 드립니다.\n\n"
                f"1. 현장 핵심 요약\n"
                f"{summary}\n\n"
                f"2. 자재 및 마감 포인트\n"
                f"- 1층 건자재 도소매 직영 공급(현대L&C 보닥필름 경남 총판 · 현대리바트 공식점)\n"
                f"- 2층 예약제 쇼룸에서 실물 자재 비교 후 1:1 도면·3D 설계 진행\n"
                f"- 정밀한 실측과 빈틈없는 밀착 마감으로 사후 관리까지 책임 시공\n\n"
                f"3. 상담 및 무료 실측 안내\n"
                f"- 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate\n"
                f"- 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
                f"- 위치: 부산광역시 사상구 강변대로 570, D동 7호 (부산건축자재판매단지)"
            )
            cleaned_body, _, _ = _normalize_with_ssot(raw_body)
            items.append({
                "id": f"blog-{slug or len(items)}",
                "badge": "실준공 사례",
                "title": blog_title,
                "body": cleaned_body,
                "tags": "#부산인테리어 #우진토탈하우징 #부산리모델링 #사상구인테리어 #현대리바트 #보닥필름 #아파트인테리어 #부산시공사례",
                "photos": photos,
                "projectSlug": slug,
            })

        return {"ok": True, "count": len(items), "recommendations": items}

    def generate_blog_draft(self, theme: str = "case", custom_memo: Optional[str] = None) -> Dict[str, Any]:
        """Auto-generate a Naver Blog draft + real photo pack by theme."""
        fb = self.generate_draft(theme=theme, custom_memo=custom_memo)
        theme_titles = {
            "new_apt": "부산 엄궁·사상 신축 아파트 입주 맞춤 시공 가이드",
            "window": "부산 구축 아파트 1등급 창호 5대 브랜드 비교 정리",
            "bath": "부산 욕실 리모델링 600각 포세린·졸리컷 스펙 비교",
            "film": "현대L&C 보닥필름 원톤 리폼 비용 절감 시공 후기",
            "case": "부산·경남 아파트 올수리 실준공 사례 및 견적 기준",
        }
        tkey = (theme or "case").strip().lower()
        return {
            "ok": True,
            "theme": tkey,
            "title": theme_titles.get(tkey, theme_titles["case"]),
            "body": fb["message"],
            "tags": "#부산인테리어 #우진토탈하우징 #부산리모델링 #사상구인테리어 #현대리바트 #보닥필름 #1분셀프견적 #부산쇼룸",
            "photos": [fb["photoUrl"]],
        }

