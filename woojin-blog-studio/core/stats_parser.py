import os
import re
import warnings
from datetime import datetime, timezone, timedelta
import openpyxl

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
KST = timezone(timedelta(hours=9))


def _norm_title(s):
    s = re.sub(r"\s+", "", str(s or "")).lower()
    s = re.sub(r"[|\u3163·•,.\[\]()\"'!?~]", "", s)
    return s


def _norm_date(s):
    # "2026.08.20. (목)" or "2026. 8. 20." -> "2026-08-20"
    m = re.search(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})", str(s or ""))
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


def _parse_int(val):
    try:
        s = str(val or "").replace(",", "").strip()
        if not s or s == "-":
            return 0
        return int(float(s))
    except Exception:
        return 0


def _parse_float(val):
    try:
        s = str(val or "").replace(",", "").replace("%", "").strip()
        if not s or s == "-":
            return 0.0
        return float(s)
    except Exception:
        return 0.0


def _parse_dwell_seconds(raw):
    # e.g. "2m 27s", "1h 2m 5s", "45s"
    s = str(raw or "").strip()
    total = 0
    hm = re.search(r"(\d+)\s*h", s)
    mm = re.search(r"(\d+)\s*m", s)
    sm = re.search(r"(\d+)\s*s", s)
    if hm:
        total += int(hm.group(1)) * 3600
    if mm:
        total += int(mm.group(1)) * 60
    if sm:
        total += int(sm.group(1))
    return total


def _extract_period_ym(period_raw, filename):
    m = re.search(r"(\d{4})[.\-](\d{2})", str(period_raw or ""))
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m2 = re.search(r"(\d{4})-(\d{2})", filename or "")
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}"
    return str(period_raw or "").strip()


def parse_naver_stats_excel(filepath):
    """
    Parse any of the 4 official Naver Blog Statistics Excel exports:
      - 조회수 (월간 / 주간 / 일간)
      - 조회수 순위 (월간 게시물 TOP 100)
      - 유입분석 (월간)
      - 평균사용시간 (월간)
    Returns structured dict ready for SQLite upsert.
    """
    filename = os.path.basename(filepath)
    wb = openpyxl.load_workbook(filepath, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        sheet_name = wb.sheetnames[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()

    meta = {}
    for r in rows[:7]:
        if len(r) >= 2 and r[0]:
            meta[str(r[0]).strip()] = str(r[1] or "").strip()

    data_name = meta.get("데이터명", "")
    unit = meta.get("데이터 단위", "")
    period = meta.get("데이터 기간", "")

    # Fallback detection from sheet name or filename
    if not data_name:
        if "순위" in sheet_name or "순위" in filename:
            data_name = "조회수 순위"
        elif "유입" in sheet_name or "유입" in filename:
            data_name = "유입분석"
        elif "사용시간" in sheet_name or "사용시간" in filename:
            data_name = "평균사용시간"
        elif "조회수" in sheet_name or "조회수" in filename:
            data_name = "조회수"

    # Find header row
    header_idx = None
    for idx, r in enumerate(rows[:15]):
        joined = " ".join(str(x or "") for x in r)
        if any(k in joined for k in ("유입경로", "순위", "사용시간", "피이웃", "서로이웃")):
            header_idx = idx
            break
    if header_idx is None:
        return {"ok": False, "error": f"지원되지 않는 네이버 통계 엑셀 형식입니다 ({filename})"}

    data_rows = rows[header_idx + 1 :]
    parsed = {
        "ok": True,
        "filename": filename,
        "dataName": data_name,
        "unit": unit or "월간",
        "period": period,
        "records": [],
    }

    if data_name == "조회수":
        for r in data_rows:
            if not r or not r[0]:
                continue
            pkey = str(r[0]).strip()
            if pkey in ("합계", "평균", "총계"):
                continue
            dow = str(r[1] or "").strip() if len(r) > 1 else ""
            total_v = _parse_int(r[2] if len(r) > 2 else 0)
            neigh_v = _parse_int(r[3] if len(r) > 3 else 0)
            mut_v = _parse_int(r[4] if len(r) > 4 else 0)
            oth_v = _parse_int(r[5] if len(r) > 5 else 0)
            parsed["records"].append({
                "unit": unit or ("일간" if "일간" in filename else ("주간" if "주간" in filename else "월간")),
                "period_key": pkey,
                "day_of_week": dow,
                "total_views": total_v,
                "neighbor_views": neigh_v,
                "mutual_views": mut_v,
                "other_views": oth_v,
            })

    elif data_name == "평균사용시간":
        for r in data_rows:
            if not r or not r[0]:
                continue
            pkey = str(r[0]).strip()
            raw_t = str(r[2] if len(r) > 2 and r[2] else (r[1] if len(r) > 1 else "")).strip()
            secs = _parse_dwell_seconds(raw_t)
            if secs > 0:
                parsed["records"].append({
                    "period_key": pkey,
                    "raw_text": raw_t,
                    "seconds": secs,
                })

    elif data_name == "유입분석":
        ym = _extract_period_ym(period, filename)
        current_channel = ""
        current_ch_pct = 0.0
        for r in data_rows:
            if not r or not any(r):
                continue
            ch = str(r[0] or "").strip()
            ch_pct = _parse_float(r[1] if len(r) > 1 else 0)
            det = str(r[2] or "").strip() if len(r) > 2 else ""
            det_pct = _parse_float(r[3] if len(r) > 3 else 0)
            if ch:
                current_channel = ch
                current_ch_pct = ch_pct
            if current_channel:
                parsed["records"].append({
                    "period_key": ym,
                    "channel": current_channel,
                    "channel_pct": current_ch_pct if ch else 0.0,
                    "detail_path": det,
                    "detail_pct": det_pct,
                })

    elif data_name == "조회수 순위":
        ym = _extract_period_ym(period, filename)
        for r in data_rows:
            if not r or not r[0]:
                continue
            rk = _parse_int(r[0])
            title = str(r[1] or "").strip() if len(r) > 1 else ""
            views = _parse_int(r[2] if len(r) > 2 else 0)
            wdate = str(r[3] or "").strip() if len(r) > 3 else ""
            if rk > 0 and title:
                parsed["records"].append({
                    "period_key": ym,
                    "rank": rk,
                    "title": title,
                    "norm_title": _norm_title(title),
                    "views": views,
                    "write_date": wdate,
                    "norm_date": _norm_date(wdate),
                })

    else:
        return {"ok": False, "error": f"알 수 없는 데이터명: {data_name}"}

    return parsed


def match_post_logno(title, norm_date, posts_index):
    """
    Match a Naver stats '조회수 순위' row to one of the 287 posts in SQLite.
    posts_index: list of dicts {log_no, title, norm_title, norm_date}
    """
    nt = _norm_title(title)
    # 1. Exact normalized title + exact date
    for p in posts_index:
        if p["norm_title"] == nt and (not norm_date or p["norm_date"] == norm_date):
            return p["log_no"]
    # 2. Exact normalized title (any date)
    for p in posts_index:
        if p["norm_title"] == nt:
            return p["log_no"]
    # 3. Prefix/substring match (Naver sometimes truncates very long titles) + exact date
    if norm_date:
        for p in posts_index:
            if p["norm_date"] == norm_date and (nt[:20] in p["norm_title"] or p["norm_title"][:20] in nt):
                return p["log_no"]
    # 4. Prefix match without date
    if len(nt) >= 16:
        for p in posts_index:
            if nt[:18] in p["norm_title"] or p["norm_title"][:18] in nt:
                return p["log_no"]
    return None
