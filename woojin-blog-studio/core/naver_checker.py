import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup

from core.db import get_conn

BLOG_ID = "woojin0141"
KST = timezone(timedelta(hours=9))

# HARDCODED ABSOLUTE SAFETY GUARDRAILS (NEVER BYPASS)
MIN_DELAY_SEC = 8.0
MAX_DELAY_SEC = 15.0
MAX_BATCH_LIMIT = 50

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edg/131.0.0.0 Safari/537.36",
]

BLOCK_MARKERS = [
    "자동입력 방지 문자",
    "보안문자 입력",
    "ncpt.naver.com/captcha",
    "비정상적인 접근",
    "일시적으로 이용이 제한",
    "서비스 이용이 제한",
]

JOBS = {}
JOBS_LOCK = threading.Lock()


def fetch_logged_out_html(url, min_len=20000):
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "Cache-Control": "no-cache",
    }
    opener = urllib.request.build_opener()  # Strictly cookie-less (logged-out)
    req = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(req, timeout=20) as resp:
            final_url = resp.geturl()
            status = getattr(resp, "status", 200)
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return None, f"HTTP_{e.code}"
    except Exception as e:
        return None, f"NET_ERR:{e}"

    if status in (429, 403, 503):
        return None, f"HTTP_{status}"
    if "nid.naver.com" in final_url or "captcha" in final_url.lower():
        return None, f"REDIRECT_BLOCK:{final_url}"
    for m in BLOCK_MARKERS:
        if m in html:
            return None, f"CAPTCHA_OR_BLOCK:{m}"
    if len(html) < min_len:
        return None, f"SHORT_HTML_BLOCK:{len(html)}"
    return html, None


def extract_blog_ranks(html):
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("#main_pack") or soup.select_one("#content") or soup
    ordered = []
    seen = set()
    for a in root.select("a[href]"):
        href = a.get("href") or ""
        m = re.match(r"^https?://(?:m\.)?blog\.naver\.com/([A-Za-z0-9_]+)/(\d+)", href)
        if not m:
            m2 = re.search(r"blogId=([A-Za-z0-9_]+).*?logNo=(\d+)", href)
            if not m2:
                continue
            bid, lno = m2.group(1).lower(), m2.group(2)
        else:
            bid, lno = m.group(1).lower(), m.group(2)
        key = (bid, lno)
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def _run_visibility_job(job_id, log_nos):
    conn = get_conn()
    req_count = 0
    for idx, lno in enumerate(log_nos, 1):
        row = conn.execute("SELECT log_no, title, target_keyword FROM posts WHERE log_no = ?", (lno,)).fetchone()
        if not row:
            continue
        title = row["title"]
        kw = (row["target_keyword"] or title[:24]).strip()

        with JOBS_LOCK:
            JOBS[job_id]["currentLogNo"] = lno
            JOBS[job_id]["currentTitle"] = title
            JOBS[job_id]["progress"] = f"{idx}/{len(log_nos)} 조회 중 (8~15초 안전 대기)"

        # 1. Title exact match in blog tab
        if req_count > 0:
            time.sleep(random.uniform(MIN_DELAY_SEC, MAX_DELAY_SEC))
        q1 = urllib.parse.quote(title)
        html1, err1 = fetch_logged_out_html(f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q1}")
        req_count += 1
        if err1:
            with JOBS_LOCK:
                JOBS[job_id]["status"] = "ABORTED"
                JOBS[job_id]["abortedReason"] = f"차단/캡차 감지로 즉시 중단: {err1}"
                JOBS[job_id]["finishedAt"] = datetime.now(KST).isoformat()
            conn.close()
            return

        ranks1 = extract_blog_ranks(html1)
        exact_rank = next((i for i, (b, l) in enumerate(ranks1, 1) if b == BLOG_ID and l == lno), None)
        if exact_rank and exact_rank <= 10:
            t_status = f"정상노출({exact_rank}위)"
        elif exact_rank:
            t_status = f"10위밖({exact_rank}위)"
        else:
            t_status = "완전누락"

        # 2. Keyword blog tab rank
        time.sleep(random.uniform(MIN_DELAY_SEC, MAX_DELAY_SEC))
        q2 = urllib.parse.quote(kw)
        html2, err2 = fetch_logged_out_html(f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q2}")
        req_count += 1
        if err2:
            with JOBS_LOCK:
                JOBS[job_id]["status"] = "ABORTED"
                JOBS[job_id]["abortedReason"] = f"차단/캡차 감지로 즉시 중단: {err2}"
                JOBS[job_id]["finishedAt"] = datetime.now(KST).isoformat()
            conn.close()
            return

        ranks2 = extract_blog_ranks(html2)
        kw_rank = next((i for i, (b, l) in enumerate(ranks2, 1) if b == BLOG_ID and l == lno), None)
        kw_blog_str = f"{kw_rank}위" if kw_rank else "20위밖/미노출"

        now_iso = datetime.now(KST).isoformat()
        conn.execute("""
        UPDATE posts SET
            batch_status = '1차완료',
            title_search_status = ?,
            kw_blog_tab_rank = ?,
            last_checked_at = ?
        WHERE log_no = ?
        """, (t_status, kw_blog_str, now_iso, lno))
        conn.commit()

        item_res = {
            "logNo": lno,
            "title": title,
            "targetKeyword": kw,
            "titleStatus": t_status,
            "kwBlogTabRank": kw_blog_str,
            "checkedAt": now_iso,
        }
        with JOBS_LOCK:
            JOBS[job_id]["completedCount"] += 1
            JOBS[job_id]["results"].append(item_res)

    conn.close()
    with JOBS_LOCK:
        JOBS[job_id]["status"] = "DONE"
        JOBS[job_id]["progress"] = f"완료 ({len(log_nos)}/{len(log_nos)})"
        JOBS[job_id]["finishedAt"] = datetime.now(KST).isoformat()


def start_visibility_job(log_nos):
    # Strictly enforce MAX_BATCH_LIMIT (50) and deduplicate
    clean_ids = []
    for x in log_nos:
        s = str(x).strip()
        if s and s not in clean_ids:
            clean_ids.append(s)
    if len(clean_ids) > MAX_BATCH_LIMIT:
        clean_ids = clean_ids[:MAX_BATCH_LIMIT]

    job_id = str(uuid.uuid4())[:8]
    with JOBS_LOCK:
        JOBS[job_id] = {
            "jobId": job_id,
            "status": "RUNNING",
            "totalCount": len(clean_ids),
            "completedCount": 0,
            "currentLogNo": "",
            "currentTitle": "",
            "progress": "시작 준비 중...",
            "abortedReason": None,
            "delayPolicy": f"{int(MIN_DELAY_SEC)}~{int(MAX_DELAY_SEC)}초 무작위 지연 / 최대 {MAX_BATCH_LIMIT}건 / 캡차 즉시 중단",
            "startedAt": datetime.now(KST).isoformat(),
            "finishedAt": None,
            "results": [],
        }

    t = threading.Thread(target=_run_visibility_job, args=(job_id, clean_ids), daemon=True)
    t.start()
    return JOBS[job_id]


def get_visibility_job(job_id):
    with JOBS_LOCK:
        return JOBS.get(job_id)


def compare_target_morphemes(keyword, draft_text, analyzer, sample_count=5):
    """
    Low-load competitor top 1~5 public blog morpheme sampler (logged-out).
    Samples up to 5 top public blog posts for `keyword`, extracts common nouns via Kiwi,
    and recommends 3~5 missing high-value keywords not present in `draft_text`.
    """
    keyword = (keyword or "").strip()
    if not keyword:
        return {"ok": False, "error": "타겟 키워드를 입력해 주세요."}
    sample_count = max(1, min(int(sample_count or 5), 5))

    q = urllib.parse.quote(keyword)
    search_html, err = fetch_logged_out_html(
        f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}"
    )
    if err:
        return {"ok": False, "aborted": True, "error": f"네이버 검색 차단/캡차 감지로 즉시 중단되었습니다 ({err})."}

    ranks = extract_blog_ranks(search_html)
    targets = ranks[:sample_count]
    if not targets:
        return {"ok": False, "error": "해당 키워드의 공개 네이버 블로그 결과를 찾지 못했습니다."}

    sampled_posts = []
    doc_freq = Counter()
    total_noun_freq = Counter()

    for idx, (bid, lno) in enumerate(targets, 1):
        # Polite low-load delay between mobile blog post reads
        if idx > 1:
            time.sleep(random.uniform(2.0, 3.5))
        mob_url = f"https://m.blog.naver.com/{bid}/{lno}"
        html, berr = fetch_logged_out_html(mob_url, min_len=3000)
        if berr:
            if "CAPTCHA" in berr or "HTTP_429" in berr or "HTTP_403" in berr:
                return {
                    "ok": False,
                    "aborted": True,
                    "error": f"상위글 샘플링 중 차단/캡차 감지({berr})로 즉시 중단되었습니다.",
                    "sampledSoFar": sampled_posts,
                }
            continue
        soup = BeautifulSoup(html, "html.parser")
        main = soup.select_one(".se-main-container") or soup.select_one("#postViewArea") or soup
        title_el = soup.select_one(".se-title-text, .tit_h3, title")
        ptitle = title_el.get_text(" ", strip=True) if title_el else f"{bid}/{lno}"
        paras = [p.get_text(" ", strip=True) for p in main.select(".se-text-paragraph") if p.get_text(strip=True)]
        text = "\n".join(paras) if paras else main.get_text("\n", strip=True)
        chars_ns = len(re.sub(r"\s+", "", text))
        img_cnt = len(main.select("img.se-image-resource"))

        nouns, _ = analyzer.extract_nouns(f"{ptitle}\n{text}")
        uniq_nouns = set(nouns)
        for n in uniq_nouns:
            doc_freq[n] += 1
        for n in nouns:
            total_noun_freq[n] += 1

        sampled_posts.append({
            "rank": idx,
            "blogId": bid,
            "logNo": lno,
            "url": f"https://blog.naver.com/{bid}/{lno}",
            "title": ptitle[:70],
            "charCountNoSpace": chars_ns,
            "imageCount": img_cnt,
            "topNouns": [w for w, _ in Counter(nouns).most_common(8)],
        })

    if not sampled_posts:
        return {"ok": False, "error": "공개 상위글 본문을 추출하지 못했습니다."}

    # Common nouns appearing in >= 2 top posts (or top freq if sample_count == 1)
    min_df = 2 if len(sampled_posts) >= 2 else 1
    common = [
        {"word": w, "docCount": df, "totalFreq": total_noun_freq[w]}
        for w, df in doc_freq.items()
        if df >= min_df
    ]
    common.sort(key=lambda x: (x["docCount"], x["totalFreq"]), reverse=True)

    draft_nouns, _ = analyzer.extract_nouns(draft_text or "")
    draft_noun_set = set(draft_nouns)
    draft_lower = (draft_text or "").lower()

    missing = [
        c for c in common
        if c["word"] not in draft_noun_set and c["word"].lower() not in draft_lower
    ]
    present = [
        c for c in common
        if c["word"] in draft_noun_set or c["word"].lower() in draft_lower
    ]

    avg_chars = round(sum(p["charCountNoSpace"] for p in sampled_posts) / len(sampled_posts))
    avg_imgs = round(sum(p["imageCount"] for p in sampled_posts) / len(sampled_posts), 1)

    return {
        "ok": True,
        "keyword": keyword,
        "morphEngine": analyzer.morph_engine,
        "sampledCount": len(sampled_posts),
        "competitorBenchmarks": {
            "avgCharCountNoSpace": avg_chars,
            "avgImageCount": avg_imgs,
        },
        "sampledPosts": sampled_posts,
        "commonTopMorphemes": common[:20],
        "presentInDraft": present[:12],
        "missingRecommended": missing[:8],
        "top5MissingWords": [x["word"] for x in missing[:5]],
    }
