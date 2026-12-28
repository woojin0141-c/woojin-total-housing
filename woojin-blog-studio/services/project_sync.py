import glob
import io
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
import openpyxl

from collectors.sns_config import KST
from collectors.youtube_collector import YouTubeCollector
from core.db import DATA_DIR, REPO_DIR, compute_w_index, get_conn, write_tx
from core.security import sanitize_spreadsheet_row
from engines.comment_intent_kiwi import classify_inquiry_comments
from engines.instagram_w_index import compute_instagram_overview_from_db, score_instagram_account
from engines.youtube_w_index import compute_youtube_overview_from_db, score_youtube_channel

REMOTE_LLMS_FULL_URL = "https://woojin-total-housing.pages.dev/llms-full.txt"
MANUAL_PROJECTS_FALLBACK_PATH = os.path.join(DATA_DIR, "projects_fallback.json")

GENERIC_PROJECT_TOKENS = {
    "부산", "부산광역시", "경남", "경상남도", "울산", "울산광역시", "광역시", "아파트", "리모델링", "인테리어", "시공",
    "올수리", "올리모델링", "전체", "부분", "주거", "상업", "관공서", "공공기관", "공공", "문화시설", "공공문화시설",
    "미니멀", "모던", "화이트", "아이보리", "다크", "그레이", "블랙", "우드", "내추럴", "우진", "우진토탈하우징",
    "욕실", "화장실", "주방", "거실", "안방", "작은방", "학생방", "드레스룸", "서재", "공부방", "복도", "라운지",
    "도배", "필름", "보닥", "보닥필름", "리바트", "현대리바트", "더룸", "솔루션", "포세린", "타일", "타일카펫", "방염필름",
    "마감", "후기", "사례", "구축", "신축", "입주", "맞춤", "가구", "맞춤가구", "붙박이장", "침대", "책상", "냉장고장",
    "평형", "평", "전용", "대형평수", "중대형", "부모님집", "주상복합", "타운하우스", "복층", "주택",
    "무몰딩", "문선", "중문", "라인조명", "간접천장", "실링팬", "아트월", "아일랜드", "대면형", "아치", "니치",
    "라운드", "블룸", "스톤", "체리", "몰딩", "철거", "전면", "호텔", "모루유리", "마그네틱", "포인트", "카운터",
    "회의실", "강의실", "로비", "환경개선", "리폼", "조명", "바닥", "파티션", "조적", "욕조",
    # Broad regions/districts — never sufficient by themselves to link a blog post to a different complex
    "강서구", "사상구", "사하구", "해운대구", "수영구", "동래구", "부산진구", "북구", "남구", "연제구", "금정구", "기장군", "중구", "영도구",
    "성산구", "울주군", "김해시", "창원시", "거제시", "양산시", "명지", "명지동", "하단", "하단동", "장림", "장림동", "엄궁", "엄궁동",
    "신평", "신평동", "주례", "주례동", "가야", "가야동", "전포", "전포동", "서면", "범천동", "다대", "다대동", "정관", "정관읍",
    "일광", "일광읍", "광안", "광안동", "안락", "안락동", "명륜", "명륜동", "반여", "반여동", "화명", "화명동", "좌동",
    "대연", "대연동", "삼계", "삼계동", "센텀", "범서읍", "중앙동", "을숙도", "김해", "창원", "양산", "거제",
}

ENGLISH_GENERIC_TOKENS = {
    "busan", "gyeongnam", "ulsan", "remodeling", "interior", "public", "bathroom", "kitchen",
    "custom", "furniture", "office", "conference", "lecture", "room", "kids", "study", "full",
    "gangseo", "sasang", "saha", "haeundae", "suyeong", "dongnae", "busanjingu", "bukgu", "namgu",
    "geumjeong", "gijang", "gimhae", "changwon", "myeongji", "jangrim", "hadan", "eomgung", "umgung",
    "daedae", "jeonggwan", "jwadong", "seomyeon", "jeonpo", "anlak", "myeongryun", "gaya", "daeyeon",
}


def resolve_homepage_repo_path(repo_path: Optional[str] = None) -> str:
    env_path = (os.getenv("WOOJIN_HOMEPAGE_REPO_PATH") or "").strip()
    for cand in (repo_path, env_path, REPO_DIR):
        if cand and os.path.isdir(os.path.join(cand, "src", "content", "projects")):
            return cand
    return repo_path or env_path or REPO_DIR


def _parse_frontmatter(raw_md: str) -> Dict[str, str]:
    parts = raw_md.split("---", 2)
    if len(parts) < 3:
        return {}
    fm_block = parts[1]
    out: Dict[str, str] = {}
    for line in fm_block.splitlines():
        m = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.*)$", line.strip())
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if not val or val.startswith("[") or val.startswith("{"):
            continue
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        out[key] = val.strip()
    return out


def _extract_log_no_from_url(url: str) -> str:
    m = re.search(r"blog\.naver\.com/woojin0141/(\d{9,15})", url or "")
    if m:
        return m.group(1)
    m2 = re.search(r"logNo=(\d{9,15})", url or "")
    return m2.group(1) if m2 else ""


def _extract_all_explicit_log_nos(raw_md: str, frontmatter_blog_url: str = "") -> List[str]:
    """Extract all explicit Naver blog logNos from frontmatter blogUrl and markdown body."""
    found: List[str] = []
    first = _extract_log_no_from_url(frontmatter_blog_url)
    if first:
        found.append(first)
    for m in re.finditer(r"blog\.naver\.com/woojin0141/(\d{9,15})", raw_md or ""):
        lno = m.group(1)
        if lno not in found:
            found.append(lno)
    for m in re.finditer(r"logNo=(\d{9,15})", raw_md or ""):
        lno = m.group(1)
        if lno not in found:
            found.append(lno)
    return found


def _norm_title_key(title: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", (title or "").lower())


def _parse_rank_num(rank_str: str) -> int:
    m = re.search(r"(\d+)\s*위", str(rank_str or ""))
    if m and "20위밖" not in str(rank_str or ""):
        return int(m.group(1))
    return 999


def _blog_post_priority_key(post: Dict[str, Any], private_lognos: set) -> tuple:
    """
    Priority ranker for Principle 2 (GREEN/locked original over RED/private duplicate):
    1) Non-private over private (비공개 전환 제외)
    2) GREEN grade first
    3) is_locked=1 protection whitelist
    4) Grade ordering: GREEN > YELLOW > WHITE > RED
    5) Better numeric blog-tab rank (1위 > 2위 > ... > unranked)
    6) Higher monthly views
    """
    lno = str(post.get("log_no") or "")
    gcode = str(post.get("grade_code") or "WHITE").upper()
    is_not_private = 0 if lno in private_lognos else 1
    is_green = 1 if gcode == "GREEN" else 0
    is_locked = 1 if int(post.get("is_locked") or 0) == 1 else 0
    grade_rank = {"GREEN": 4, "YELLOW": 3, "WHITE": 2, "RED": 1}.get(gcode, 0)
    neg_rank = -_parse_rank_num(post.get("kw_blog_tab_rank") or "")
    views = int(post.get("monthly_views_latest") or 0)
    return (is_not_private, is_green, is_locked, grade_rank, neg_rank, views)


_KOREAN_COMPOUND_SYNONYMS: Dict[str, List[str]] = {
    "럭키주례": ["주례럭키", "주례 럭키", "럭키 주례"],
    "주례럭키": ["럭키주례", "주례 럭키", "럭키 주례"],
    "거제도": ["거제 복층", "거제시", "거제 주택", "거제"],
    "센텀sk": ["센텀 sk", "센텀sk뷰", "센텀 욕실"],
    "센텀sk뷰": ["센텀sk", "센텀 sk뷰", "센텀 욕실"],
}


def _expand_word_order_variants(tokens: Any) -> List[str]:
    """Generate word-order-reversed Korean compound variants (e.g., 럭키주례 <-> 주례럭키, 거제도 <-> 거제)."""
    if isinstance(tokens, str):
        tok_list = [t for t in re.split(r"[^0-9A-Za-z가-힣]+", tokens) if len(t) >= 2]
    else:
        tok_list = list(tokens or [])
    expanded: List[str] = list(tok_list)
    for t in list(tok_list):
        low = re.sub(r"\s+", "", str(t)).lower()
        for key, syns in _KOREAN_COMPOUND_SYNONYMS.items():
            if key == low or key in low:
                for syn in syns:
                    if syn not in expanded:
                        expanded.append(syn)
        # 4-char pure Hangul compound swap: AABB -> BBAA (e.g., 럭키주례 -> 주례럭키)
        if re.fullmatch(r"[가-힣]{4}", low):
            swapped = low[2:] + low[:2]
            if swapped not in expanded:
                expanded.append(swapped)
    return expanded


def find_existing_blog_match_for_project(project_slug_or_title: str, *, db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Word-order-agnostic check against all 288 blog posts in `studio.db`.
    Used by v5.0 3-Step Wizard to auto-uncheck Naver Blog when the site already has a blog post.
    """
    q = str(project_slug_or_title or "").strip()
    if not q:
        return {"matched": False}
    raw_toks = [t for t in re.split(r"[^0-9A-Za-z가-힣]+", q) if len(t) >= 2 and t not in GENERIC_PROJECT_TOKENS and t.lower() not in ENGLISH_GENERIC_TOKENS]
    variants = _expand_word_order_variants(raw_toks)
    if not variants:
        return {"matched": False}

    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            "SELECT log_no, title, grade_code, is_locked, monthly_views_latest FROM posts ORDER BY is_locked DESC, COALESCE(monthly_views_latest, 0) DESC"
        ).fetchall()
    finally:
        conn.close()

    for r in rows:
        b_title = str(r["title"] or "")
        b_compact = re.sub(r"\s+", "", b_title).lower()
        hits = [v for v in variants if len(v) >= 2 and (v.lower() in b_title.lower() or re.sub(r"\s+", "", v).lower() in b_compact)]
        if any(len(h) >= 4 for h in hits) or len(set(hits)) >= 2:
            return {
                "matched": True,
                "logNo": str(r["log_no"]),
                "title": b_title,
                "grade": str(r["grade_code"] or ""),
                "isLocked": bool(r["is_locked"]),
                "matchedTokens": hits[:5],
                "message": "이미 블로그에 등록된 현장입니다 — 유사문서 방지를 위해 미발행 SNS 채널만 선택했습니다.",
            }
    return {"matched": False}


def _extract_site_tokens(project: Dict[str, Any], site_name_only: bool = False) -> List[str]:
    """
    Extract distinctive complex/facility/site tokens.
    When `site_name_only=True` (used for Pass 2 blog auto-matching), extracts tokens strictly
    from `siteName` and `folderName` so marketing adjectives in `title` (e.g. '600각', '월넛',
    '체리몰딩') never falsely link an unrelated blog post.
    """
    parts = [
        str(project.get("siteName") or ""),
        str(project.get("folderName") or ""),
    ]
    if not site_name_only:
        parts.append(str(project.get("title") or ""))
    raw = " ".join(parts)
    tokens: List[str] = []

    def _add_tok(tok: str) -> None:
        t = tok.strip()
        if len(t) < 2:
            return
        if t in GENERIC_PROJECT_TOKENS or t.lower() in ENGLISH_GENERIC_TOKENS:
            return
        if re.fullmatch(r"\d+(?:평형?|py|㎡|차|단지|개소|각|mm)?", t, re.IGNORECASE):
            return
        if t not in tokens:
            tokens.append(t)

    district_prefixes = (
        "명지", "장림", "하단", "엄궁", "신평", "주례", "가야", "전포", "서면", "다대",
        "정관", "일광", "광안", "안락", "명륜", "반여", "화명", "좌동", "대연", "삼계",
        "부산", "울산", "김해", "창원", "양산", "거제",
    )
    for tok in re.findall(r"[가-힣A-Za-z0-9]{2,20}", raw):
        cleaned = re.sub(r"\d+(?:py|평형?|개소|단지|차)$", "", tok, flags=re.IGNORECASE).strip()
        if cleaned:
            _add_tok(cleaned)
            for pref in district_prefixes:
                if cleaned.startswith(pref) and len(cleaned) - len(pref) >= 2:
                    _add_tok(cleaned[len(pref):])
            # Only add raw token if cleaned base itself is NOT generic (prevents '욕실2개소' -> generic base)
            if cleaned not in GENERIC_PROJECT_TOKENS and cleaned.lower() not in ENGLISH_GENERIC_TOKENS:
                _add_tok(tok)
        else:
            _add_tok(tok)
    return tokens


def _assign_blog_posts_to_projects(projects: List[Dict[str, Any]], db_path: Optional[str] = None) -> None:
    """
    Enforce the 3 strict project <-> blog mapping principles:
      1) Explicit markdown URL (`blogUrl` / body `blog.naver.com/woojin0141/<logNo>`) has top priority.
      2) GREEN / locked original promotion: if an explicit or matched post is RED/private or has a
         GREEN twin (via `internal_dup_match_log_no` or identical title), promote to the GREEN original.
      3) Strict 1:1 non-duplicate assignment: a `logNo` already assigned to one project is NEVER
         reused for another project; unmatched sites cleanly remain unlinked (`blogLogNo = ""`).
    """
    conn = get_conn(db_path)
    try:
        blog_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT log_no, title, grade_code, kw_blog_tab_rank, title_search_status,
                       monthly_views_latest, is_locked, add_date,
                       internal_dup_max_pct, internal_dup_match_log_no
                FROM posts
                """
            ).fetchall()
        ]
        private_lognos = {
            str(r["log_no"])
            for r in conn.execute(
                "SELECT log_no FROM edit_logs WHERE edit_summary LIKE '%비공개%'"
            ).fetchall()
        }
    finally:
        conn.close()

    blog_by_no: Dict[str, Dict[str, Any]] = {str(r["log_no"]): r for r in blog_rows}
    posts_by_title: Dict[str, List[Dict[str, Any]]] = {}
    for r in blog_rows:
        tk = _norm_title_key(r.get("title") or "")
        if tk:
            posts_by_title.setdefault(tk, []).append(r)

    def _expand_green_twins(lno: str) -> List[Dict[str, Any]]:
        cands: List[Dict[str, Any]] = []
        seen = set()
        base = blog_by_no.get(lno)
        if not base:
            return cands
        for item in [base]:
            seen.add(str(item["log_no"]))
            cands.append(item)
        # Follow internal_dup_match_log_no when high duplication (>=65%) or RED/private
        dup_no = str(base.get("internal_dup_match_log_no") or "").strip()
        dup_pct = float(base.get("internal_dup_max_pct") or 0.0)
        if dup_no and dup_no in blog_by_no and (dup_pct >= 65.0 or base.get("grade_code") == "RED" or lno in private_lognos):
            if dup_no not in seen:
                seen.add(dup_no)
                cands.append(blog_by_no[dup_no])
        # Also check exact normalized title twins (catches 100% duplicate copies)
        tk = _norm_title_key(base.get("title") or "")
        for twin in posts_by_title.get(tk, []):
            tno = str(twin["log_no"])
            if tno not in seen:
                seen.add(tno)
                cands.append(twin)
        return cands

    claimed_lognos: set = set()
    # Pre-register EVERY project's full markdown URL pool (1편·2편·3편 + duplicate twins)
    # before Pass 1 & Pass 2 so no series post can ever be auto-assigned to another site.
    reserved_explicit_owner: Dict[str, str] = {}
    for p in projects:
        p["blogLogNo"] = ""
        p["blogPost"] = None
        p["blogMatchMethod"] = "unlinked"
        pool: List[str] = []
        for lno in p.get("explicitBlogLogNos") or []:
            s_lno = str(lno).strip()
            if not s_lno:
                continue
            if s_lno not in pool:
                pool.append(s_lno)
            reserved_explicit_owner.setdefault(s_lno, p["slug"])
            for twin in _expand_green_twins(s_lno):
                tno = str(twin["log_no"])
                if tno not in pool:
                    pool.append(tno)
                reserved_explicit_owner.setdefault(tno, p["slug"])
        p["ownedBlogLogNos"] = pool

    # --- PASS 1: Explicit Markdown URLs with GREEN Original Promotion (Principles 1 & 2) ---
    for p in projects:
        exp_list = p.get("explicitBlogLogNos") or []
        if not exp_list:
            continue
        candidate_posts: List[Dict[str, Any]] = []
        seen_c = set()
        for lno in p.get("ownedBlogLogNos") or exp_list:
            cand = blog_by_no.get(str(lno))
            if not cand:
                continue
            cno = str(cand["log_no"])
            owner = reserved_explicit_owner.get(cno)
            if owner and owner != p["slug"]:
                continue
            if cno not in seen_c and cno not in claimed_lognos:
                seen_c.add(cno)
                candidate_posts.append(cand)
        # Always lock the entire explicit series pool (1·2·3편) into claimed_lognos
        for pool_lno in p.get("ownedBlogLogNos") or exp_list:
            claimed_lognos.add(str(pool_lno))
        if not candidate_posts:
            continue
        candidate_posts.sort(key=lambda x: _blog_post_priority_key(x, private_lognos), reverse=True)
        chosen = candidate_posts[0]
        cno = str(chosen["log_no"])
        p["blogLogNo"] = cno
        p["blogPost"] = chosen
        p["blogMatchMethod"] = "explicit_green_promoted" if cno != exp_list[0] else "explicit_url"
        claimed_lognos.add(cno)

    # --- PASS 2: Strict 1:1 Auto-Matching on Distinctive Site/Facility Tokens (Principles 2 & 3) ---
    candidate_edges: List[Tuple[float, tuple, int, Dict[str, Any]]] = []
    for idx, p in enumerate(projects):
        if p["blogLogNo"]:
            continue
        toks = _expand_word_order_variants(_extract_site_tokens(p, site_name_only=True))
        # Only use distinctive complex/facility tokens (>=3 chars) from the site name itself
        strong_toks = [t for t in toks if len(t) >= 3]
        if not strong_toks:
            continue
        loc_hint = str(p.get("location") or "")
        for r in blog_rows:
            lno = str(r["log_no"])
            if lno in claimed_lognos or lno in private_lognos:
                continue
            owner = reserved_explicit_owner.get(lno)
            if owner and owner != p["slug"]:
                continue
            b_title = str(r.get("title") or "")
            if "총정리" in b_title or "모음" in b_title:
                continue
            b_title_compact = re.sub(r"\s+", "", b_title).lower()
            matched_strong = [
                t for t in strong_toks
                if t.lower() in b_title.lower() or re.sub(r"\s+", "", t).lower() in b_title_compact
            ]
            if not matched_strong:
                continue
            # Require at least one high-specificity complex/facility token (len >= 4) OR 2+ distinct tokens
            max_tok_len = max(len(t) for t in matched_strong)
            if max_tok_len < 4 and len(matched_strong) < 2:
                continue
            score = sum(3.0 if len(t) >= 4 else 1.5 for t in matched_strong)
            # Bonus if title also matches location district
            for dist in ("강서", "명지", "사하", "사상", "해운대", "수영", "동래", "부산진", "북구", "남구", "기장", "울산", "창원", "김해", "거제"):
                if dist in loc_hint and dist in b_title:
                    score += 0.5
                    break
            candidate_edges.append((score, _blog_post_priority_key(r, private_lognos), idx, r))

    # Global greedy 1:1 assignment (highest token match score, then GREEN/rank priority)
    candidate_edges.sort(key=lambda x: (x[0], x[1]), reverse=True)
    for score, _pkey, idx, post in candidate_edges:
        p = projects[idx]
        lno = str(post["log_no"])
        if p["blogLogNo"] or lno in claimed_lognos:
            continue
        # If this auto-matched post has a better unclaimed GREEN twin (not owned by another project's explicit pool), promote it
        twins = [
            t for t in _expand_green_twins(lno)
            if str(t["log_no"]) not in claimed_lognos
            and reserved_explicit_owner.get(str(t["log_no"]), p["slug"]) == p["slug"]
        ]
        twins.sort(key=lambda x: _blog_post_priority_key(x, private_lognos), reverse=True)
        chosen = twins[0] if twins else post
        cno = str(chosen["log_no"])
        p["blogLogNo"] = cno
        p["blogPost"] = chosen
        p["blogMatchMethod"] = "auto_unique"
        p["ownedBlogLogNos"] = list(dict.fromkeys((p.get("ownedBlogLogNos") or []) + [cno]))
        claimed_lognos.add(cno)
        claimed_lognos.add(lno)


def _parse_projects_from_llms_full(text: str) -> List[Dict[str, Any]]:
    """Fallback parser extracting projects from https://woojin-total-housing.pages.dev/llms-full.txt."""
    projects: List[Dict[str, Any]] = []
    seen = set()
    # Pattern: headings or bullet links referencing /projects/<slug>
    for m in re.finditer(r"([^\n#]{4,120})\s*\(https?://[^)\s]+/projects/([a-z0-9\-]+)/?\)", text or ""):
        title = re.sub(r"^[\-\*\d\.\s]+", "", m.group(1)).strip()
        slug = m.group(2).strip()
        if slug in seen:
            continue
        seen.add(slug)
        projects.append({
            "slug": slug,
            "title": title,
            "siteName": title,
            "category": "",
            "location": "",
            "area": "",
            "completedDate": "",
            "blogUrl": "",
            "blogLogNo": "",
            "folderName": "",
            "source": "remote_llms_full",
        })
    return projects


def clean_site_name(raw_name: str, area: str = "") -> str:
    """
    Strip leading folder-sorting date/number prefixes (e.g. '26.03.09 ', '.09 ', '24.06 ', '01_', '[09] ')
    and append concise pyeong suffix (e.g. '45평') when available and not already present.
    """
    s = (raw_name or "").strip()
    # Strip multi-part numeric dates/ordering prefixes like 26.03.09, 2026-03-09, 24.06, .09, 09., 01_, [09]
    s = re.sub(r"^(?:\[\d{1,4}\]|\d{2,4}(?:[.\-_/]\d{1,2})+|\d{1,2}[.\-_]|(?:\.\d{1,2})+)\s*", "", s)
    s = re.sub(r"^[.\-_/]+\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if s and area and not re.search(r"\d+\s*(?:평|py)\b", s, re.IGNORECASE):
        m_py = re.search(r"(\d+(?:\.\d+)?)\s*평", area)
        if m_py:
            py_num = m_py.group(1)
            if len(s) <= 46:
                s = f"{s} {py_num}평"
    return s[:60]


def load_homepage_projects(
    repo_path: Optional[str] = None,
    allow_remote_fallback: bool = True,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Dynamically load ALL homepage construction projects (currently 39+, automatically grows).
    Order of precedence:
      1) Local `woojin-total-housing/src/content/projects/*.md` + `src/data/synced-folders.json`
      2) Local manual fallback JSON (`data/projects_fallback.json`)
      3) Remote `https://woojin-total-housing.pages.dev/llms-full.txt`
    Also enriches `blogLogNo` via `blogUrl` or title/site-token matching against local SQLite `posts`.
    """
    resolved_repo = resolve_homepage_repo_path(repo_path)
    proj_dir = os.path.join(resolved_repo, "src", "content", "projects")
    synced_json_path = os.path.join(resolved_repo, "src", "data", "synced-folders.json")

    synced_by_slug: Dict[str, dict] = {}
    if os.path.exists(synced_json_path):
        try:
            with open(synced_json_path, "r", encoding="utf-8") as f:
                sdata = json.load(f)
            for item in sdata.get("synced") or []:
                if item.get("slug"):
                    synced_by_slug[item["slug"]] = item
        except Exception:
            pass

    projects: List[Dict[str, Any]] = []
    source = "local_repo"

    if os.path.isdir(proj_dir):
        md_files = sorted(glob.glob(os.path.join(proj_dir, "*.md")))
        for path in md_files:
            slug = os.path.splitext(os.path.basename(path))[0]
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read()
            except Exception:
                continue
            fm = _parse_frontmatter(raw)
            s_info = synced_by_slug.get(slug, {})
            title = fm.get("title") or s_info.get("title") or slug
            folder_name = s_info.get("maskedFolderName") or ""
            blog_url = fm.get("blogUrl") or ""
            explicit_log_nos = _extract_all_explicit_log_nos(raw, blog_url)
            blog_log_no = explicit_log_nos[0] if explicit_log_nos else ""

            # Derive clean siteName from folderName (strip leading 26.03.09 / .09 / 24.06 / 01_ prefixes) or title
            area_str = fm.get("area") or ""
            site_name = clean_site_name(folder_name, area_str) if folder_name else ""
            if not site_name:
                # Extract clean short name from title (often after comma or em-dash)
                if "," in title:
                    raw_sn = title.split(",")[-1].strip()
                elif "—" in title:
                    raw_sn = title.split("—")[-1].strip()
                else:
                    raw_sn = title
                site_name = clean_site_name(raw_sn, area_str)

            p_obj = {
                "slug": slug,
                "title": title,
                "siteName": site_name[:60],
                "category": fm.get("category") or "",
                "location": fm.get("location") or "",
                "area": area_str,
                "completedDate": fm.get("completedDate") or "",
                "summary": fm.get("summary") or "",
                "blogUrl": blog_url,
                "blogLogNo": blog_log_no,
                "explicitBlogLogNos": explicit_log_nos,
                "folderName": folder_name,
                "homepageUrl": f"https://woojin-total-housing.pages.dev/projects/{slug}",
                "source": "local_repo",
            }
            p_obj["matchTokens"] = _extract_site_tokens(p_obj)
            projects.append(p_obj)

    if not projects and os.path.exists(MANUAL_PROJECTS_FALLBACK_PATH):
        source = "manual_json"
        with open(MANUAL_PROJECTS_FALLBACK_PATH, "r", encoding="utf-8") as f:
            raw_list = json.load(f)
        for item in raw_list if isinstance(raw_list, list) else raw_list.get("projects", []):
            p_obj = {
                "slug": item.get("slug", ""),
                "title": item.get("title", ""),
                "siteName": item.get("siteName") or item.get("title", ""),
                "category": item.get("category", ""),
                "location": item.get("location", ""),
                "area": item.get("area", ""),
                "completedDate": item.get("completedDate", ""),
                "blogUrl": item.get("blogUrl", ""),
                "blogLogNo": item.get("blogLogNo") or _extract_log_no_from_url(item.get("blogUrl", "")),
                "folderName": item.get("folderName", ""),
                "homepageUrl": f"https://woojin-total-housing.pages.dev/projects/{item.get('slug', '')}",
                "source": "manual_json",
            }
            p_obj["matchTokens"] = _extract_site_tokens(p_obj)
            if p_obj["slug"]:
                projects.append(p_obj)

    if not projects and allow_remote_fallback:
        source = "remote_llms_full"
        try:
            with httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=12.0) as client:
                resp = client.get(REMOTE_LLMS_FULL_URL)
                if resp.status_code == 200:
                    projects = _parse_projects_from_llms_full(resp.text)
                    for p in projects:
                        p["matchTokens"] = _extract_site_tokens(p)
        except Exception:
            pass

    # Assign blog posts via strict 3-principle 1:1 GREEN-first engine
    try:
        _assign_blog_posts_to_projects(projects, db_path=db_path)
    except Exception:
        for p in projects:
            p.setdefault("blogPost", None)

    projects.sort(key=lambda x: (x.get("completedDate") or "", x.get("slug") or ""), reverse=True)
    return {
        "ok": True,
        "source": source,
        "repoPath": resolved_repo,
        "count": len(projects),
        "projects": projects,
    }


def match_text_to_project(text: str, projects: List[Dict[str, Any]]) -> Tuple[Optional[str], float]:
    """Match a YouTube title/description or Instagram caption to a homepage project_slug."""
    hay = (text or "").lower()
    if not hay or not projects:
        return None, 0.0

    best_slug = None
    best_score = 0.0
    for p in projects:
        slug = p["slug"]
        # Direct URL/slug reference = 100% certainty
        if slug.lower() in hay:
            return slug, 1.0
        toks = p.get("matchTokens") or _extract_site_tokens(p)
        if not toks:
            continue
        score = 0.0
        matched_cnt = 0
        for tok in toks:
            if tok.lower() in hay:
                matched_cnt += 1
                score += 0.45 if len(tok) >= 4 else 0.25
        # Require at least one distinctive 4+ char token OR 2+ shorter tokens
        if score > best_score and (score >= 0.45 or matched_cnt >= 2):
            best_score = min(0.99, round(score, 2))
            best_slug = slug

    return best_slug, best_score


def save_manual_content_mapping(
    platform: str,
    content_id: str,
    project_slug: str,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    plat = (platform or "").strip().upper()
    cid = (content_id or "").strip()
    slug = (project_slug or "").strip()
    now_iso = datetime.now(KST).isoformat()

    with write_tx(db_path) as conn:
        if not slug:
            conn.execute(
                "DELETE FROM sns_content_project_map WHERE platform=? AND content_id=?",
                (plat, cid),
            )
            return {"ok": True, "platform": plat, "contentId": cid, "projectSlug": "", "action": "cleared"}

        conn.execute(
            """
            INSERT INTO sns_content_project_map (platform, content_id, project_slug, is_manual, match_score, updated_at)
            VALUES (?, ?, ?, 1, 1.0, ?)
            ON CONFLICT(platform, content_id) DO UPDATE SET
                project_slug=excluded.project_slug,
                is_manual=1,
                match_score=1.0,
                updated_at=excluded.updated_at
            """,
            (plat, cid, slug, now_iso),
        )
    return {"ok": True, "platform": plat, "contentId": cid, "projectSlug": slug, "isManual": True}


def build_demo_sns_payload(projects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Realistic non-destructive demo dataset for Tabs 6, 7, 8 when YouTube/Meta API keys
    are not yet configured in `.env`. Uses real homepage project titles so ROI mapping previews cleanly.
    """
    p_sample = projects[:6] if projects else [
        {"slug": "busan-gangseo-myeongji-thesharp-firstworld2-remodeling", "siteName": "명지 더샵퍼스트월드2단지", "location": "부산 강서구"},
        {"slug": "busan-bukgu-hwamyeong-kolon-45py", "siteName": "화명코오롱하늘채 45평", "location": "부산 북구"},
        {"slug": "busan-gangseo-nakdong-art-center-public", "siteName": "낙동아트센터", "location": "부산 강서구"},
    ]
    def _s(idx, default_name):
        return p_sample[idx]["siteName"] if idx < len(p_sample) else default_name
    def _slug(idx, default_slug):
        return p_sample[idx]["slug"] if idx < len(p_sample) else default_slug

    yt_contents = [
        {
            "content_id": "demo_yt_01",
            "content_type": "YT_SHORTS",
            "title": f"{_s(0, '명지 34평')} 무몰딩·보닥필름 비포애프터 58초 요약",
            "caption": "부산 사상구 쇼룸 051-311-0141 https://woojin-total-housing.pages.dev",
            "published_at": "2026-12-18",
            "cohort": "POST_20260824",
            "duration_sec": 58,
            "views": 6840,
            "engaged_views": 5320,
            "likes": 312,
            "comments": 24,
            "inquiry_comment_count": 9,
            "avg_view_pct": 84.2,
            "ctr_pct": 6.8,
            "project_slug": _slug(0, ""),
        },
        {
            "content_id": "demo_yt_02",
            "content_type": "YT_LONG",
            "title": f"{_s(1, '화명 45평')} 구축 아파트 전체 리모델링 풀투어 & 자재 스펙",
            "caption": "현대리바트 주방 + 디아망 도배 https://woojin-total-housing.pages.dev/projects 051-311-0141",
            "published_at": "2026-12-08",
            "cohort": "POST_20260824",
            "duration_sec": 412,
            "views": 3420,
            "engaged_views": 2710,
            "likes": 168,
            "comments": 19,
            "inquiry_comment_count": 7,
            "avg_view_pct": 49.5,
            "ctr_pct": 5.9,
            "project_slug": _slug(1, ""),
        },
        {
            "content_id": "demo_yt_03",
            "content_type": "YT_SHORTS",
            "title": f"{_s(2, '낙동아트센터')} 공공기관 방염필름·타일카펫 시공기",
            "caption": "여성기업확인서 수의계약 051-311-0141",
            "published_at": "2026-11-26",
            "cohort": "POST_20260824",
            "duration_sec": 92,
            "views": 2950,
            "engaged_views": 2120,
            "likes": 118,
            "comments": 11,
            "inquiry_comment_count": 4,
            "avg_view_pct": 71.4,
            "ctr_pct": 4.9,
            "project_slug": _slug(2, ""),
        },
        {
            "content_id": "demo_yt_04",
            "content_type": "YT_SHORTS",
            "title": f"{_s(3, '가야센트레빌')} 600각 포세린 조적욕조 디테일 3가지",
            "caption": "부산 욕실 리모델링 실측 상담 https://woojin-total-housing.pages.dev/guides/busan-bathroom-remodeling-guide 051-311-0141",
            "published_at": "2026-08-12",
            "cohort": "PRE_20260824",
            "duration_sec": 47,
            "views": 4910,
            "engaged_views": 3740,
            "likes": 225,
            "comments": 16,
            "inquiry_comment_count": 6,
            "avg_view_pct": 79.0,
            "ctr_pct": 6.1,
            "project_slug": _slug(3, ""),
        },
        {
            "content_id": "demo_yt_05",
            "content_type": "YT_LONG",
            "title": "인테리어 후회 TOP 3 — 구축 샷시·단열 놓치면 생기는 일",
            "caption": "구축 아파트 체크리스트 (홈페이지 링크 누락 예시)",
            "published_at": "2026-10-19",
            "cohort": "POST_20260824",
            "duration_sec": 305,
            "views": 1120,
            "engaged_views": 740,
            "likes": 39,
            "comments": 5,
            "inquiry_comment_count": 1,
            "avg_view_pct": 31.2,
            "ctr_pct": 3.4,
            "project_slug": _slug(4, ""),
        },
    ]
    yt_scored = score_youtube_channel(yt_contents, subscribers=2850, is_public_competitor=False)
    yt_scored["demoMode"] = True
    yt_scored["twoWeekDelta"] = +4.6
    yt_scored["weeklyTrend"] = [
        {"week": "11/16", "score": 71.2},
        {"week": "11/23", "score": 73.8},
        {"week": "11/30", "score": 75.4},
        {"week": "12/07", "score": 77.9},
        {"week": "12/14", "score": 79.1},
        {"week": "12/21", "score": yt_scored["wYtIndex"]},
    ]
    yt_scored["competitorComparison"] = [
        {"handle": "@busan_interior_A", "displayName": "부산리모델링A(샘플)", "scores": [74, 62, 68, 70, 58], "wYtIndex": 68.5},
        {"handle": "@gyeongnam_home_B", "displayName": "경남인테리어B(샘플)", "scores": [66, 55, 61, 80, 52], "wYtIndex": 64.2},
        {"handle": "@ulsan_design_C", "displayName": "울산하우징C(샘플)", "scores": [82, 58, 72, 64, 60], "wYtIndex": 71.0},
    ]
    sample_comments = [
        {"author": "명지입주예정", "text": "부산 명지 34평형 전체 리모델링 견적 비용이 대략 어느 정도 나올까요?"},
        {"author": "사상구주민", "text": "보닥필름 사상 쇼룸 방문해서 샘플 볼 수 있나요? 연락처 부탁드립니다"},
        {"author": "울산맘88", "text": "울산 다운2지구 우미린 입주인데 리바트 주방 시공 가격 궁금합니다!"},
        {"author": "해운대리모델링", "text": "디아망 벽지랑 600각 포세린 욕실 자재 시공 문의요"},
        {"author": "인테리어구경", "text": "영상 너무 깔끔하고 색감이 예쁘네요 잘 봤습니다!"},
        {"author": "부산디자인팬", "text": "구독 좋아요 눌렀어요 다음 현장도 기대할게요"},
    ]
    yt_scored["inquiryComments"] = classify_inquiry_comments(sample_comments)

    ig_contents = [
        {
            "content_id": "demo_ig_01",
            "content_type": "IG_REELS",
            "title": f"{_s(0, '명지 34평')} 화이트·우드 필름 리폼 릴스",
            "caption": f"{_s(0, '명지 34평')} 보닥필름과 무몰딩 마감 전후 공개! 상담은 프로필 링크 또는 051-311-0141 #부산인테리어 #명지인테리어 #보닥필름 #무몰딩인테리어 #우진토탈하우징",
            "published_at": "2026-12-19",
            "views": 5420,
            "reach": 3210,
            "likes": None,  # Hidden likes demonstration
            "comments": 21,
            "saved": 148,
            "shares": 84,
            "reposts": 29,
            "reels_skip_rate": 41.2,
            "profile_links_taps": 46,
            "follows_gained": 28,
            "inquiry_comment_count": 8,
            "is_finalized": 1,
            "project_slug": _slug(0, ""),
        },
        {
            "content_id": "demo_ig_02",
            "content_type": "IG_REELS",
            "title": f"{_s(1, '화명 45평')} 대면형 아일랜드 주방 3초 컷",
            "caption": f"{_s(1, '화명 45평')} 현대리바트 주방 + 라인조명 시공기! #부산주방인테리어 #화명동인테리어 #리바트주방 #우진토탈하우징",
            "published_at": "2026-12-11",
            "views": 3890,
            "reach": 2540,
            "likes": 142,
            "comments": 14,
            "saved": 96,
            "shares": 51,
            "reposts": 16,
            "reels_skip_rate": 52.8,
            "profile_links_taps": 31,
            "follows_gained": 19,
            "inquiry_comment_count": 5,
            "is_finalized": 1,
            "project_slug": _slug(1, ""),
        },
        {
            "content_id": "demo_ig_03",
            "content_type": "IG_REELS",
            "title": f"{_s(3, '가야센트레빌')} 구축 욕실 철거부터 방수까지",
            "caption": "구축 욕실 리모델링 체크포인트 #부산욕실 #사상구 #가야동 #포세린타일 #욕실방수 #우진인테리어",
            "published_at": "2026-12-23",
            "views": 1680,
            "reach": 1350,
            "likes": 48,
            "comments": 6,
            "saved": 24,
            "shares": 11,
            "reposts": 3,
            "reels_skip_rate": 67.4,  # Red warning demonstration!
            "profile_links_taps": 9,
            "follows_gained": 4,
            "inquiry_comment_count": 2,
            "is_finalized": 0,
            "project_slug": _slug(3, ""),
        },
        {
            "content_id": "demo_ig_04",
            "content_type": "IG_CAROUSEL",
            "title": f"{_s(2, '낙동아트센터')} 공공 문화시설 방염필름 스펙 카드",
            "caption": "관공서·문화시설 방염 기준 정리 프로필 링크 참고 #부산관공서인테리어 #방염필름 #타일카펫 #우진토탈하우징",
            "published_at": "2026-11-28",
            "views": 2150,
            "reach": 1620,
            "likes": 77,
            "comments": 8,
            "saved": 65,
            "shares": 32,
            "reposts": 12,
            "reels_skip_rate": None,
            "profile_links_taps": 18,
            "follows_gained": 11,
            "inquiry_comment_count": 3,
            "is_finalized": 1,
            "project_slug": _slug(2, ""),
        },
    ]
    ig_scored = score_instagram_account(ig_contents, followers=1640)
    ig_scored["demoMode"] = True
    ig_scored["conversionBreakdown"] = {
        "callTaps": 42,
        "directionsTaps": 23,
        "reservationTaps": 39,
        "totalProfileLinksTaps": 104,
    }
    ig_scored["competitorComparison"] = [
        {"handle": "@busan_space_A", "displayName": "부산스페이스A(샘플)", "avgReelsViews": 3100, "publicErPct": 3.4, "scores": [68, 64, 70, 55, 78]},
        {"handle": "@haeundae_home_B", "displayName": "해운대홈B(샘플)", "avgReelsViews": 4600, "publicErPct": 4.1, "scores": [76, 72, 74, 62, 70]},
        {"handle": "@myeongji_design_C", "displayName": "명지디자인C(샘플)", "avgReelsViews": 2250, "publicErPct": 2.8, "scores": [58, 55, 62, 48, 65]},
    ]
    return {"youtube": yt_scored, "instagram": ig_scored}


def build_3channel_roi_matrix(
    db_path: Optional[str] = None,
    repo_path: Optional[str] = None,
    demo_mode: bool = False,
) -> Dict[str, Any]:
    """
    Build unified 3-channel (Naver Blog + YouTube + Instagram) ROI matrix keyed dynamically
    by every homepage project (`src/content/projects/*.md`, currently 39+ and growing).
    """
    proj_res = load_homepage_projects(repo_path=repo_path, db_path=db_path)
    projects = proj_res["projects"]

    conn = get_conn(db_path)
    try:
        blog_dash = compute_w_index(conn)
        manual_maps = {
            (r["platform"], r["content_id"]): r["project_slug"]
            for r in conn.execute("SELECT platform, content_id, project_slug FROM sns_content_project_map").fetchall()
        }
    finally:
        conn.close()

    yt_ov = compute_youtube_overview_from_db("@인실반", db_path=db_path)
    ig_ov = compute_instagram_overview_from_db("@insil_van", db_path=db_path)
    yt_oauth_present = bool(YouTubeCollector().is_configured().get("oauthTokenPresent", False))

    if demo_mode:
        demo = build_demo_sns_payload(projects)
        yt_items = demo["youtube"]["contents"]
        ig_items = demo["instagram"]["contents"]
        yt_score = demo["youtube"]["wYtIndex"]
        ig_score = demo["instagram"]["wIgIndex"]
        yt_oauth_ready = True
    else:
        yt_items = yt_ov.get("contents", []) if yt_ov.get("ok") else []
        ig_items = ig_ov.get("contents", []) if ig_ov.get("ok") else []
        yt_score = float(yt_ov.get("wYtIndex", 0.0)) if yt_ov.get("ok") else 0.0
        ig_score = float(ig_ov.get("wIgIndex", 0.0)) if ig_ov.get("ok") else 0.0
        yt_oauth_ready = yt_oauth_present or any(int(x.get("engaged_views") or 0) > 0 for x in yt_items)

    # Map every YouTube & Instagram content to a project_slug (manual override > auto match)
    yt_by_slug: Dict[str, List[dict]] = {}
    ig_by_slug: Dict[str, List[dict]] = {}
    unmapped_contents: List[dict] = []

    for item in yt_items:
        cid = str(item.get("content_id") or "")
        manual_slug = manual_maps.get(("YOUTUBE", cid))
        if manual_slug:
            slug, score, is_manual = manual_slug, 1.0, True
        elif item.get("project_slug"):
            slug, score, is_manual = item["project_slug"], 0.95, False
        else:
            slug, score = match_text_to_project(f"{item.get('title', '')} {item.get('caption', '')}", projects)
            is_manual = False
        item["mappedProjectSlug"] = slug or ""
        item["mappedIsManual"] = is_manual
        item["mappedScore"] = score
        if slug:
            yt_by_slug.setdefault(slug, []).append(item)
        else:
            unmapped_contents.append({"platform": "YOUTUBE", "contentId": cid, "title": item.get("title", "")})

    for item in ig_items:
        cid = str(item.get("content_id") or "")
        manual_slug = manual_maps.get(("INSTAGRAM", cid))
        if manual_slug:
            slug, score, is_manual = manual_slug, 1.0, True
        elif item.get("project_slug"):
            slug, score, is_manual = item["project_slug"], 0.95, False
        else:
            slug, score = match_text_to_project(f"{item.get('title', '')} {item.get('caption', '')}", projects)
            is_manual = False
        item["mappedProjectSlug"] = slug or ""
        item["mappedIsManual"] = is_manual
        item["mappedScore"] = score
        if slug:
            ig_by_slug.setdefault(slug, []).append(item)
        else:
            unmapped_contents.append({"platform": "INSTAGRAM", "contentId": cid, "title": item.get("title", "")})

    rows: List[Dict[str, Any]] = []
    blog_w_index = float(blog_dash.get("wIndex", 0.0))

    for p in projects:
        slug = p["slug"]
        bp = p.get("blogPost")
        y_list = yt_by_slug.get(slug, [])
        i_list = ig_by_slug.get(slug, [])

        yt_views = sum(int(x.get("views") or 0) for x in y_list)
        yt_engaged = sum(int(x.get("engaged_views") or 0) for x in y_list)
        yt_inquiries = sum(int(x.get("inquiry_comment_count") or 0) for x in y_list)

        ig_reach = sum(int(x.get("reach") or 0) for x in i_list)
        ig_saved = sum(int(x.get("saved") or 0) for x in i_list)
        ig_shares = sum(int(x.get("shares") or 0) for x in i_list)
        ig_inquiries = sum(int(x.get("inquiry_comment_count") or 0) for x in i_list)

        total_inquiries = yt_inquiries + ig_inquiries
        channels_covered = int(bool(bp)) + int(bool(y_list)) + int(bool(i_list))

        rows.append({
            "slug": slug,
            "siteName": p["siteName"],
            "title": p["title"],
            "category": p["category"],
            "location": p["location"],
            "area": p["area"],
            "completedDate": p["completedDate"],
            "homepageUrl": p.get("homepageUrl", ""),
            "channelsCovered": channels_covered,
            "blog": {
                "logNo": bp["log_no"] if bp else "",
                "gradeCode": bp["grade_code"] if bp else "",
                "blogTabRank": bp["kw_blog_tab_rank"] if bp else "-",
                "titleSearchStatus": bp["title_search_status"] if bp else "미연결",
                "monthlyViews": int(bp["monthly_views_latest"] or 0) if bp else 0,
                "isLocked": bool(bp["is_locked"]) if bp else False,
                "wIndex": blog_w_index,
            },
            "youtube": {
                "videoCount": len(y_list),
                "views": yt_views,
                "engagedViews": yt_engaged if yt_oauth_ready else None,
                "oauthConnected": yt_oauth_ready,
                "publicViewsDisplay": f"{yt_views:,}회 / {len(y_list)}편" if y_list else "미제작",
                "engagedViewsDisplay": (f"{yt_engaged:,}회" if yt_oauth_ready else "OAuth 대기") if y_list else "-",
                "inquiryComments": yt_inquiries,
            },
            "instagram": {
                "mediaCount": len(i_list),
                "reach": ig_reach,
                "saved": ig_saved,
                "shares": ig_shares,
                "inquiryComments": ig_inquiries,
            },
            "totalInquiryComments": total_inquiries,
        })

    # Sort sites with multi-channel coverage & inquiry activity to top, prioritizing public views + reach
    rows.sort(
        key=lambda r: (r["channelsCovered"], r["totalInquiryComments"], r["youtube"]["views"] + r["instagram"]["reach"], r["completedDate"]),
        reverse=True,
    )

    total_yt_views = sum(r["youtube"]["views"] for r in rows)
    total_yt_engaged = sum(int(r["youtube"]["engagedViews"] or 0) for r in rows) if yt_oauth_ready else None

    return {
        "ok": True,
        "demoMode": demo_mode,
        "projectSource": proj_res["source"],
        "projectCount": len(projects),
        "summary": {
            "blogWIndex": blog_w_index,
            "youtubeWYtIndex": yt_score,
            "instagramWIgIndex": ig_score,
            "youtubeOauthConnected": yt_oauth_ready,
            "mappedBlogCount": sum(1 for r in rows if r["blog"]["logNo"]),
            "mappedYoutubeCount": sum(1 for r in rows if r["youtube"]["videoCount"] > 0),
            "mappedInstagramCount": sum(1 for r in rows if r["instagram"]["mediaCount"] > 0),
            "totalYoutubeViews": total_yt_views,
            "totalEngagedViews": total_yt_engaged,
            "totalIgReach": sum(r["instagram"]["reach"] for r in rows),
            "totalIgSaved": sum(r["instagram"]["saved"] for r in rows),
            "totalIgShares": sum(r["instagram"]["shares"] for r in rows),
            "totalInquiryComments": sum(r["totalInquiryComments"] for r in rows),
        },
        "rows": rows,
        "unmappedContents": unmapped_contents,
        "youtubeContents": yt_items,
        "instagramContents": ig_items,
    }


def export_weekly_roi_excel(matrix_data: Dict[str, Any]) -> bytes:
    """
    Export unified 3-channel weekly ROI report to `.xlsx` with Stage 1 formula-injection defense
    (`sanitize_spreadsheet_row` on every cell).
    """
    wb = openpyxl.Workbook()

    # Sheet 1: Executive Summary
    ws1 = wb.active
    ws1.title = "3채널_통합_요약"
    s = matrix_data.get("summary", {})
    ws1.append(sanitize_spreadsheet_row(["지표 항목", "현재 수치", "비고"]))
    yt_oauth_ok = bool(s.get("youtubeOauthConnected"))
    yt_eng_note = f"실질 시청수 {int(s.get('totalEngagedViews') or 0):,}회" if yt_oauth_ok else "실질 시청수 OAuth 대기"
    summary_rows = [
        ["생성 시각", datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "데모 모드" if matrix_data.get("demoMode") else "실데이터 기준"],
        ["동적 연동 홈페이지 시공 사례 수", matrix_data.get("projectCount", 0), f"소스: {matrix_data.get('projectSource', '')}"],
        ["네이버 블로그 W-Index", s.get("blogWIndex", 0), f"매핑된 블로그 글 {s.get('mappedBlogCount', 0)}건"],
        ["유튜브 W-YT Index (@인실반)", s.get("youtubeWYtIndex", 0), f"매핑된 현장 {s.get('mappedYoutubeCount', 0)}건 / 공개 조회수 {int(s.get('totalYoutubeViews') or 0):,}회 ({yt_eng_note})"],
        ["인스타그램 W-IG Index (@insil_van)", s.get("instagramWIgIndex", 0), f"매핑된 현장 {s.get('mappedInstagramCount', 0)}건 / 도달 {s.get('totalIgReach', 0):,}"],
        ["3채널 통합 문의 댓글 합계", s.get("totalInquiryComments", 0), "kiwipiepy 견적·자재 문의 의도 탐지"],
    ]
    for r in summary_rows:
        ws1.append(sanitize_spreadsheet_row(r))

    # Sheet 2: Site-level ROI Matrix
    ws2 = wb.create_sheet("현장별_ROI_매트릭스")
    ws2.append(sanitize_spreadsheet_row([
        "프로젝트 슬러그",
        "현장명",
        "지역",
        "평형",
        "준공월",
        "연결 채널수",
        "블로그 글번호",
        "블로그 등급",
        "블로그탭 순위",
        "블로그 월조회수",
        "유튜브 영상수",
        "유튜브 공개 조회수",
        "유튜브 실질 시청수 (OAuth)",
        "인스타 게시물수",
        "인스타 도달",
        "인스타 저장",
        "인스타 공유",
        "문의 댓글 합계",
    ]))
    for row in matrix_data.get("rows", []):
        y = row["youtube"]
        eng_cell = y["engagedViews"] if (yt_oauth_ok and y["engagedViews"] is not None) else ("OAuth 대기" if y["videoCount"] > 0 else "-")
        ws2.append(sanitize_spreadsheet_row([
            row["slug"],
            row["siteName"],
            row["location"],
            row["area"],
            row["completedDate"],
            row["channelsCovered"],
            row["blog"]["logNo"],
            row["blog"]["gradeCode"],
            row["blog"]["blogTabRank"],
            row["blog"]["monthlyViews"],
            y["videoCount"],
            y["views"],
            eng_cell,
            row["instagram"]["mediaCount"],
            row["instagram"]["reach"],
            row["instagram"]["saved"],
            row["instagram"]["shares"],
            row["totalInquiryComments"],
        ]))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_notebooklm_markdown(matrix_data: Dict[str, Any]) -> str:
    """Export clean structured Markdown backup optimized for Google NotebookLM ingestion."""
    now_str = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    s = matrix_data.get("summary", {})
    mode_lbl = "샘플 미리보기 모드" if matrix_data.get("demoMode") else "실데이터 기준"

    yt_oauth_ok = bool(s.get("youtubeOauthConnected"))
    yt_eng_summary = (
        f" / 실질 시청수 {int(s.get('totalEngagedViews') or 0):,}회"
        if yt_oauth_ok
        else " (실질 시청수: OAuth 대기)"
    )

    lines = [
        f"# 우진토탈하우징 3채널 통합 성과 & 현장 ROI 리포트 ({now_str})",
        "",
        f"- **기준 모드:** {mode_lbl}",
        f"- **동적 연동 홈페이지 시공 사례:** 총 {matrix_data.get('projectCount', 0)}건 (소스: `{matrix_data.get('projectSource', '')}`)",
        "",
        "## 1. 채널별 종합 지수 요약",
        "| 채널 | 계정 | 종합 지수 | 현장 매핑 수 | 핵심 성과 |",
        "|---|---|---:|---:|---|",
        f"| 네이버 블로그 | `woojin0141` | **{s.get('blogWIndex', 0)}점** | {s.get('mappedBlogCount', 0)}건 | 검색 상위·효자글 보호 운영 |",
        f"| 유튜브 | `@인실반` | **{s.get('youtubeWYtIndex', 0)}점** | {s.get('mappedYoutubeCount', 0)}건 | 공개 조회수 {int(s.get('totalYoutubeViews') or 0):,}회{yt_eng_summary} |",
        f"| 인스타그램 | `@insil_van` | **{s.get('instagramWIgIndex', 0)}점** | {s.get('mappedInstagramCount', 0)}건 | 도달 {s.get('totalIgReach', 0):,} / 저장 {s.get('totalIgSaved', 0):,} / 공유 {s.get('totalIgShares', 0):,} |",
        "",
        f"- **3채널 총 문의 의도 댓글 (`kiwipiepy`):** {s.get('totalInquiryComments', 0)}건",
        "",
        "## 2. 홈페이지 시공 사례별 3채널 통합 매트릭스",
        "| 현장명 | 지역·평형 | 블로그(등급/순위) | 유튜브 공개 조회수 (편수) | 인스타 도달/저장/공유 | 문의 댓글 |",
        "|---|---|---|---|---|---:|",
    ]
    for r in matrix_data.get("rows", []):
        b = r["blog"]
        y = r["youtube"]
        ig = r["instagram"]
        b_txt = f"{b['logNo']} ({b['gradeCode'] or '-'} / {b['blogTabRank']})" if b["logNo"] else "미연결"
        if y["videoCount"] > 0:
            eng_part = f" · 실질 {int(y['engagedViews'] or 0):,}회" if (yt_oauth_ok and y.get("engagedViews") is not None) else " · OAuth 대기"
            yt_txt = f"{int(y['views'] or 0):,}회 / {y['videoCount']}편{eng_part}"
        else:
            yt_txt = "미제작"
        ig_txt = f"{ig['reach']:,} / {ig['saved']:,} / {ig['shares']:,}" if ig["mediaCount"] else "-"
        loc_area = " · ".join(x for x in (r["location"], r["area"]) if x) or "-"
        safe_site = str(r["siteName"]).replace("|", "/")
        lines.append(
            f"| {safe_site} | {loc_area} | {b_txt} | {yt_txt} | {ig_txt} | {r['totalInquiryComments']} |"
        )

    lines.extend([
        "",
        "## 3. 주간 실행 권장 액션",
        "1. **블로그→유튜브/인스타 미확장 현장 우선 제작:** 블로그만 연결되고 유튜브·인스타 영상이 없는 최신 시공 현장을 60초 쇼츠·릴스로 우선 제작하세요.",
        "2. **문의 댓글 즉시 회신:** `kiwipiepy`로 추출된 견적·평형·자재·쇼룸 질문 댓글에 24시간 내 공식 홈페이지 해당 현장 링크 및 대표전화(051-311-0141)를 안내하세요.",
        "3. **위생 수칙 유지:** 인스타 해시태그 5개 이하, 유튜브 설명란 공식 홈페이지 링크 포함, 블로그 주 3편 저속 수정 규칙을 유지하세요.",
        "",
    ])
    return "\n".join(lines)
