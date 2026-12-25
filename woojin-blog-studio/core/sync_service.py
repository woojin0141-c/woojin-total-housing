import json
import os
import random
import re
import shutil
import time
from datetime import datetime, timezone, timedelta
from glob import glob

import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET

from core.db import get_conn, write_tx, REPO_DIR
from core.naver_checker import fetch_logged_out_html
from core.stats_parser import _norm_date

KST = timezone(timedelta(hours=9))
BLOG_ID = "woojin0141"
RSS_URL = f"https://rss.blog.naver.com/{BLOG_ID}.xml"

DEFAULT_EXTERNAL_HOMEPAGE_DIRS = [
    r"d:\woojin home",
    r"D:\woojin home",
]


def detect_homepage_source_dir():
    """Find the freshest homepage project directory (env override -> external workspace -> bundled)."""
    env_dir = (os.getenv("HOMEPAGE_REPO_DIR") or "").strip()
    if env_dir and os.path.isdir(os.path.join(env_dir, "src", "content", "projects")):
        return env_dir
    for cand in DEFAULT_EXTERNAL_HOMEPAGE_DIRS:
        if os.path.isdir(os.path.join(cand, "src", "content", "projects")):
            return cand
    return REPO_DIR


def sync_homepage_corpus(analyzer):
    """
    Sync latest homepage project markdowns and llms files from detected homepage repo
    into bundled studio workspace copy (if external repo exists), then reload analyzer index.
    Never modifies the external homepage repo.
    """
    src_repo = detect_homepage_source_dir()
    src_projects_dir = os.path.join(src_repo, "src", "content", "projects")
    dst_projects_dir = os.path.join(REPO_DIR, "src", "content", "projects")
    os.makedirs(dst_projects_dir, exist_ok=True)

    copied_projects = 0
    total_projects = 0

    if os.path.isdir(src_projects_dir):
        src_files = sorted(glob(os.path.join(src_projects_dir, "*.md")))
        total_projects = len(src_files)
        if os.path.abspath(src_projects_dir).lower() != os.path.abspath(dst_projects_dir).lower():
            for sp in src_files:
                dp = os.path.join(dst_projects_dir, os.path.basename(sp))
                if not os.path.exists(dp) or os.path.getmtime(sp) > os.path.getmtime(dp) or os.path.getsize(sp) != os.path.getsize(dp):
                    shutil.copy2(sp, dp)
                    copied_projects += 1

    # Sync llms-full.txt or llms.txt if newer
    dst_dist = os.path.join(REPO_DIR, "dist")
    os.makedirs(dst_dist, exist_ok=True)
    llms_synced = []
    for fname in ("llms-full.txt", "llms.txt"):
        sp = os.path.join(src_repo, "dist", fname)
        dp = os.path.join(dst_dist, fname)
        if os.path.exists(sp) and os.path.abspath(sp).lower() != os.path.abspath(dp).lower():
            if not os.path.exists(dp) or os.path.getmtime(sp) > os.path.getmtime(dp):
                shutil.copy2(sp, dp)
                llms_synced.append(fname)

    analyzer.reload_index()

    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('last_homepage_sync_at', ?)", (now_iso,))
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('last_homepage_source', ?)", (src_repo,))

    return {
        "ok": True,
        "sourceDir": src_repo,
        "totalProjectsInSource": total_projects,
        "copiedOrUpdatedProjects": copied_projects,
        "llmsSynced": llms_synced,
        "loadedHomepageDocs": len(analyzer.hp_docs),
        "syncedAt": now_iso,
    }


def _parse_rss_items(xml_text):
    items = []
    root = ET.fromstring(xml_text)
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or link).strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        category = (item.findtext("category") or "").strip()
        desc = (item.findtext("description") or "").strip()
        m = re.search(r"/(\d+)(?:\?|$)", link) or re.search(r"logNo=(\d+)", link) or re.search(r"/(\d+)(?:\?|$)", guid)
        if not m:
            continue
        log_no = m.group(1)
        items.append({
            "logNo": log_no,
            "title": title,
            "url": f"https://blog.naver.com/{BLOG_ID}/{log_no}",
            "pubDate": pub_date,
            "category": category,
            "rssDesc": desc,
        })
    return items


def _parse_pub_date(pub_date_str):
    if not pub_date_str:
        now = datetime.now(KST)
        return now.strftime("%Y. %m. %d."), now.strftime("%Y-%m-%d")
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S"):
        try:
            dt = datetime.strptime(pub_date_str.strip(), fmt)
            return dt.strftime("%Y. %m. %d."), dt.strftime("%Y-%m-%d")
        except Exception:
            continue
    return pub_date_str[:16], _norm_date(pub_date_str)


def _fetch_mobile_post(log_no):
    url = f"https://m.blog.naver.com/{BLOG_ID}/{log_no}"
    html, err = fetch_logged_out_html(url, min_len=2000)
    if err:
        return None, err

    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one(".se-main-container") or soup.select_one("#postViewArea") or soup
    title_el = soup.select_one(".se-title-text, .tit_h3, meta[property='og:title']")
    title = ""
    if title_el:
        title = title_el.get("content", "").strip() if title_el.name == "meta" else title_el.get_text(" ", strip=True)

    paras = [p.get_text(" ", strip=True) for p in main.select(".se-text-paragraph") if p.get_text(strip=True)]
    body_text = "\n\n".join(paras) if paras else main.get_text("\n", strip=True)
    body_text = re.sub(r"\n{3,}", "\n\n", body_text).strip()

    imgs = [img.get("data-lazy-src") or img.get("src") or "" for img in main.select("img.se-image-resource")]
    imgs = [u for u in imgs if u]

    hashtags = []
    for a in soup.select(".post_tag a, .tag_area a, a[href*='tagName=']"):
        t = a.get_text(strip=True).lstrip("#").strip()
        if t and t not in hashtags:
            hashtags.append(t)
    body_hashtags = list(dict.fromkeys(re.findall(r"#([0-9A-Za-z가-힣_]+)", body_text)))
    if not hashtags and body_hashtags:
        hashtags = body_hashtags[:]

    ext_links = []
    hp_links = []
    for a in main.select("a[href]"):
        href = (a.get("href") or "").strip()
        if not href.startswith("http"):
            continue
        if "blog.naver.com/woojin0141" in href or "m.blog.naver.com/woojin0141" in href:
            continue
        if href not in ext_links:
            ext_links.append(href)
        if "woojin" in href.lower() or "pages.dev" in href.lower():
            hp_links.append(href)

    return {
        "title": title,
        "bodyText": body_text,
        "paragraphs": paras,
        "imageUrls": imgs,
        "imageCount": len(imgs),
        "hashtags": hashtags,
        "bodyHashtags": body_hashtags,
        "externalLinks": ext_links,
        "homepageLinks": hp_links,
    }, None


def sync_naver_blog_rss(analyzer, max_new=10):
    """
    Safely read official public Naver Blog RSS for woojin0141, find any new posts not in SQLite,
    fetch public mobile page with polite 1.5~2.5s delay, score with analyzer, and insert without touching existing rows.
    """
    max_new = max(1, min(int(max_new or 10), 15))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    try:
        # Explicit HTTP/1.1+ via httpx (compatible with Naver RSS endpoints)
        with httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=15.0) as client:
            resp = client.get(RSS_URL, headers=headers)
            resp.raise_for_status()
            xml_bytes = resp.content
        rss_items = _parse_rss_items(xml_bytes.decode("utf-8", errors="replace"))
    except Exception as e:
        return {"ok": False, "error": f"네이버 공식 RSS 조회 실패: {e}"}

    conn = get_conn()
    existing_ids = {r["log_no"] for r in conn.execute("SELECT log_no FROM posts").fetchall()}
    min_seq_row = conn.execute("SELECT MIN(seq_index) as m FROM posts").fetchone()
    next_seq = (min_seq_row["m"] - 1) if (min_seq_row and min_seq_row["m"] is not None) else 0

    new_candidates = [it for it in rss_items if it["logNo"] not in existing_ids]
    added = []
    errors = []

    for idx, it in enumerate(new_candidates[:max_new], 1):
        if idx > 1:
            time.sleep(random.uniform(1.5, 2.5))
        fetched, ferr = _fetch_mobile_post(it["logNo"])
        if ferr:
            errors.append({"logNo": it["logNo"], "title": it["title"], "error": ferr})
            if "CAPTCHA" in ferr or "HTTP_429" in ferr or "HTTP_403" in ferr:
                break
            # Fallback to RSS summary if mobile fetch failed cleanly
            body_text = BeautifulSoup(it["rssDesc"], "html.parser").get_text("\n", strip=True)
            fetched = {
                "title": it["title"],
                "bodyText": body_text,
                "paragraphs": [body_text] if body_text else [],
                "imageUrls": [],
                "imageCount": 0,
                "hashtags": [],
                "bodyHashtags": [],
                "externalLinks": [],
                "homepageLinks": [],
            }

        title = fetched["title"] or it["title"]
        body_text = fetched["bodyText"] or ""
        add_date, norm_date = _parse_pub_date(it["pubDate"])
        char_ns = len(re.sub(r"\s+", "", body_text))
        char_ws = len(body_text)
        img_cnt = fetched["imageCount"]
        cpi = round(char_ns / img_cnt, 1) if img_cnt > 0 else float(char_ns)

        # Run quick local similarity & penalty check using analyzer
        diag = analyzer.analyze_draft(
            title=title,
            body=body_text,
            image_count=img_cnt or 20,
            target_keyword="",
            editing_log_no=it["logNo"],
        )
        max_int = diag["similarity"]["maxInternalPct"]
        top_int_match = diag["similarity"]["internalMatches"][0]["logNo"] if diag["similarity"]["internalMatches"] else ""
        max_hp = diag["similarity"]["maxHomepagePct"]
        top_hp_src = diag["similarity"]["homepageMatches"][0]["source"] if diag["similarity"]["homepageMatches"] else ""
        penalties = [p["category"] + ": " + p["detail"] for p in diag.get("penalties", [])]
        deduction_summary = " / ".join(penalties)[:200] if penalties else "신규 동기화 (특이 감점 없음)"
        grade = "🟡 보정 검토" if (penalties or max_int >= 35 or max_hp >= 20) else "⚪ 신규동기화"
        grade_code = "YELLOW" if (penalties or max_int >= 35 or max_hp >= 20) else "WHITE"
        title_delims = len(re.findall(r"[,|ㅣ(\[]", title))

        conn.execute("""
        INSERT OR IGNORE INTO posts (
            log_no, seq_index, add_date, norm_date, category_no, category_name, title, url,
            body_text, paragraphs_json, hashtags_json, body_hashtags_json, image_urls_json, external_links_json,
            char_count_no_space, char_count_with_space, image_count, chars_per_image,
            hashtag_count, external_link_count, homepage_link_count, comment_count, search_yn,
            grade, grade_code, grade_reason, priority_score, batch_status,
            title_search_status, target_keyword, kw_nexearch_status, kw_blog_tab_rank,
            internal_dup_max_pct, internal_dup_match_log_no, homepage_collision_pct, homepage_collision_source,
            title_length, title_delim_count, typos, title_issues, cliches_title, deduction_summary,
            in_recent30_bottom_tpl, in_recent30_tag_repeat, is_locked, lock_reason
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            it["logNo"],
            next_seq,
            add_date,
            norm_date,
            "",
            it["category"] or "신규발행",
            title,
            it["url"],
            body_text,
            json.dumps(fetched["paragraphs"], ensure_ascii=False),
            json.dumps(fetched["hashtags"], ensure_ascii=False),
            json.dumps(fetched["bodyHashtags"], ensure_ascii=False),
            json.dumps(fetched["imageUrls"], ensure_ascii=False),
            json.dumps(fetched["externalLinks"], ensure_ascii=False),
            char_ns,
            char_ws,
            img_cnt,
            cpi,
            len(fetched["hashtags"]),
            len(fetched["externalLinks"]),
            len(fetched["homepageLinks"]),
            0,
            "true",
            grade,
            grade_code,
            f"RSS 신규 자동 동기화 (진단 {diag['overallScore']}점)",
            60 if grade_code == "YELLOW" else 20,
            "신규동기화",
            "미검증(신규)",
            "",
            "미검증",
            "미검증",
            max_int,
            top_int_match,
            max_hp,
            top_hp_src,
            len(title),
            title_delims,
            "",
            "",
            "",
            deduction_summary,
            0,
            0,
            0,
            "",
        ))
        next_seq -= 1
        added.append({
            "logNo": it["logNo"],
            "title": title,
            "addDate": add_date,
            "charCountNoSpace": char_ns,
            "imageCount": img_cnt,
            "overallScore": diag["overallScore"],
        })

    now_iso = datetime.now(KST).isoformat()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('last_blog_sync_at', ?)", (now_iso,))
    conn.commit()
    total_posts = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    conn.close()

    if added:
        analyzer.reload_index()

    return {
        "ok": True,
        "rssCheckedCount": len(rss_items),
        "newFoundCount": len(new_candidates),
        "addedCount": len(added),
        "added": added,
        "errors": errors,
        "totalPosts": total_posts,
        "syncedAt": now_iso,
    }
