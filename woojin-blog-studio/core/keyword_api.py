import base64
import hashlib
import hmac
import io
import os
import time
import urllib.parse
import openpyxl
import requests
from dotenv import load_dotenv

from core.db import get_conn, STUDIO_DIR

ENV_PATH = os.path.join(STUDIO_DIR, ".env")


def get_api_config():
    load_dotenv(ENV_PATH, override=True)
    sa_cid = (os.getenv("NAVER_SEARCHAD_CUSTOMER_ID") or "").strip()
    sa_key = (os.getenv("NAVER_SEARCHAD_ACCESS_LICENSE") or "").strip()
    sa_sec = (os.getenv("NAVER_SEARCHAD_SECRET_KEY") or "").strip()
    # Support both new NAVER API HUB (NCP, since 2026-06) and legacy Naver OpenAPI
    hub_id = (os.getenv("NAVER_APIHUB_KEY_ID") or "").strip()
    hub_sec = (os.getenv("NAVER_APIHUB_KEY") or "").strip()
    oa_id = (os.getenv("NAVER_OPENAPI_CLIENT_ID") or "").strip()
    oa_sec = (os.getenv("NAVER_OPENAPI_CLIENT_SECRET") or "").strip()
    return {
        "searchAdConfigured": bool(sa_cid and sa_key and sa_sec),
        "openApiConfigured": bool((hub_id and hub_sec) or (oa_id and oa_sec)),
        "apiHubConfigured": bool(hub_id and hub_sec),
        "sa_cid": sa_cid,
        "sa_key": sa_key,
        "sa_sec": sa_sec,
        "hub_id": hub_id,
        "hub_sec": hub_sec,
        "oa_id": oa_id,
        "oa_sec": oa_sec,
    }


def _sa_headers(method, uri, cfg):
    ts = str(int(time.time() * 1000))
    msg = f"{ts}.{method}.{uri}"
    sig = base64.b64encode(
        hmac.new(cfg["sa_sec"].encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).digest()
    ).decode("utf-8")
    return {
        "Content-Type": "application/json; charset=UTF-8",
        "X-Timestamp": ts,
        "X-API-KEY": cfg["sa_key"],
        "X-Customer": cfg["sa_cid"],
        "X-Signature": sig,
    }


def _parse_vol(v):
    if v is None:
        return 0
    s = str(v).strip()
    if s.startswith("<"):
        return 10
    try:
        return int(float(s.replace(",", "")))
    except Exception:
        return 0


def _count_woojin_posts_for_keyword(kw):
    conn = get_conn()
    toks = [t for t in kw.strip().split() if len(t) >= 2]
    rows = conn.execute("SELECT log_no, title, kw_blog_tab_rank FROM posts").fetchall()
    conn.close()
    if not toks:
        return 0, []
    matched = []
    for r in rows:
        t_low = (r["title"] or "").lower()
        if all(tok.lower() in t_low for tok in toks):
            matched.append({"logNo": r["log_no"], "title": r["title"], "rank": r["kw_blog_tab_rank"]})
    return len(matched), matched[:3]


def fetch_blog_doc_count(keyword, cfg):
    if cfg.get("apiHubConfigured"):
        url = f"https://naverapihub.apigw.ntruss.com/search/v1/blog?query={urllib.parse.quote(keyword)}&display=1&format=json"
        try:
            r = requests.get(
                url,
                headers={
                    "X-NCP-APIGW-API-KEY-ID": cfg["hub_id"],
                    "X-NCP-APIGW-API-KEY": cfg["hub_sec"],
                },
                timeout=10,
            )
            if r.status_code == 200:
                return int(r.json().get("total", 0))
        except Exception:
            pass
    if cfg.get("oa_id") and cfg.get("oa_sec"):
        url = f"https://openapi.naver.com/v1/search/blog.json?query={urllib.parse.quote(keyword)}&display=1"
        try:
            r = requests.get(
                url,
                headers={
                    "X-Naver-Client-Id": cfg["oa_id"],
                    "X-Naver-Client-Secret": cfg["oa_sec"],
                },
                timeout=10,
            )
            if r.status_code == 200:
                return int(r.json().get("total", 0))
        except Exception:
            pass
    return None


def analyze_keywords_api(seed_keywords, include_related=True, max_related=25):
    cfg = get_api_config()
    seeds = [k.strip() for k in seed_keywords if k and k.strip()]
    if not seeds:
        return {"ok": False, "error": "조회할 키워드를 1개 이상 입력해 주세요."}

    if not cfg["searchAdConfigured"] and not cfg["openApiConfigured"]:
        # Fallback: local blog coverage + manual guide
        rows = []
        for kw in seeds[:30]:
            w_cnt, w_matches = _count_woojin_posts_for_keyword(kw)
            rows.append({
                "keyword": kw,
                "pcVolume": None,
                "moVolume": None,
                "totalVolume": None,
                "blogDocCount": None,
                "saturation": None,
                "grade": "API 미설정 (수동입력 가능)",
                "woojinPostCount": w_cnt,
                "woojinMatches": w_matches,
            })
        return {
            "ok": True,
            "mode": "unconfigured_local",
            "searchAdConfigured": False,
            "openApiConfigured": False,
            "rows": rows,
            "notice": ".env에 네이버 검색광고 API / 오픈API 키가 설정되지 않아 로컬 블로그 보유 현황만 표시했습니다. 수동 분석 모드 또는 .env 설정을 이용해 주세요.",
        }

    results_map = {}
    if cfg["searchAdConfigured"]:
        uri = "/keywordstool"
        hint = ",".join(s.replace(" ", "") for s in seeds[:5])
        url = f"https://api.searchad.naver.com{uri}?hintKeywords={urllib.parse.quote(hint)}&showDetail=1"
        try:
            r = requests.get(url, headers=_sa_headers("GET", uri, cfg), timeout=15)
            if r.status_code != 200:
                return {"ok": False, "error": f"네이버 검색광고 API 오류 (HTTP {r.status_code}): {r.text[:200]}"}
            klist = r.json().get("keywordList", [])
            limit = max_related if include_related else len(seeds)
            for item in klist[:limit]:
                kw = item.get("relKeyword", "").strip()
                pc = _parse_vol(item.get("monthlyPcQcCnt"))
                mo = _parse_vol(item.get("monthlyMobileQcCnt"))
                results_map[kw] = {"keyword": kw, "pcVolume": pc, "moVolume": mo, "totalVolume": pc + mo}
        except Exception as e:
            return {"ok": False, "error": f"네이버 검색광고 API 호출 실패: {e}"}
    else:
        for kw in seeds[:max_related]:
            results_map[kw] = {"keyword": kw, "pcVolume": None, "moVolume": None, "totalVolume": None}

    # Enrich with Naver OpenAPI blog document count & saturation
    rows = []
    for kw, row in results_map.items():
        doc_cnt = fetch_blog_doc_count(kw, cfg)
        tot_vol = row["totalVolume"]
        sat = round(doc_cnt / max(tot_vol, 1), 2) if (doc_cnt is not None and tot_vol is not None) else None
        if sat is None:
            grade = "참고"
        elif sat <= 1.0 and tot_vol >= 200:
            grade = "🔥 황금키워드"
        elif sat <= 3.0 and tot_vol >= 100:
            grade = "🟢 공략 추천"
        elif sat <= 10.0:
            grade = "🟡 보통 경쟁"
        else:
            grade = "🔴 레드오션"

        w_cnt, w_matches = _count_woojin_posts_for_keyword(kw)
        row.update({
            "blogDocCount": doc_cnt,
            "saturation": sat,
            "grade": grade,
            "woojinPostCount": w_cnt,
            "woojinMatches": w_matches,
        })
        rows.append(row)
        if cfg["openApiConfigured"]:
            time.sleep(0.12)

    return {
        "ok": True,
        "mode": "api",
        "searchAdConfigured": cfg["searchAdConfigured"],
        "openApiConfigured": cfg["openApiConfigured"],
        "rows": rows,
    }


def analyze_keywords_manual(items):
    """
    Manual analysis mode (works 100% without API keys):
    items: list of {keyword, pcVolume, moVolume, blogDocCount}
    """
    rows = []
    for it in items:
        kw = str(it.get("keyword") or "").strip()
        if not kw:
            continue
        pc = _parse_vol(it.get("pcVolume"))
        mo = _parse_vol(it.get("moVolume"))
        tot = pc + mo
        doc = _parse_vol(it.get("blogDocCount"))
        sat = round(doc / max(tot, 1), 2) if (doc > 0 and tot > 0) else None
        if sat is None:
            grade = "수치 미입력"
        elif sat <= 1.0 and tot >= 200:
            grade = "🔥 황금키워드"
        elif sat <= 3.0 and tot >= 100:
            grade = "🟢 공략 추천"
        elif sat <= 10.0:
            grade = "🟡 보통 경쟁"
        else:
            grade = "🔴 레드오션"

        w_cnt, w_matches = _count_woojin_posts_for_keyword(kw)
        rows.append({
            "keyword": kw,
            "pcVolume": pc,
            "moVolume": mo,
            "totalVolume": tot,
            "blogDocCount": doc,
            "saturation": sat,
            "grade": grade,
            "woojinPostCount": w_cnt,
            "woojinMatches": w_matches,
        })
    return {"ok": True, "mode": "manual", "rows": rows}


def export_keywords_excel(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "키워드_검색분석"
    ws.append(["키워드", "PC 월검색량", "MO 월검색량", "합계 월검색량", "블로그 총 문서수", "포화도(문서수/검색량)", "공략 판정", "우진 기존글 수"])
    for r in rows:
        ws.append([
            r.get("keyword", ""),
            r.get("pcVolume", ""),
            r.get("moVolume", ""),
            r.get("totalVolume", ""),
            r.get("blogDocCount", ""),
            r.get("saturation", ""),
            r.get("grade", ""),
            r.get("woojinPostCount", 0),
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()
