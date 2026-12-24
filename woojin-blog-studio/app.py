import json
import os
import shutil
import socket
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

from core.analyzer import BlogStudioAnalyzer
from core.db import (
    bootstrap_database,
    compute_w_index,
    get_conn,
    ingest_stats_excel,
    STATS_UPLOADS_DIR,
    STUDIO_DIR,
    STYLE_DNA_PATH,
)
from core.keyword_api import (
    analyze_keywords_api,
    analyze_keywords_manual,
    export_keywords_excel,
    get_api_config,
)
from core.naver_checker import (
    compare_target_morphemes,
    get_visibility_job,
    MAX_BATCH_LIMIT,
    MAX_DELAY_SEC,
    MIN_DELAY_SEC,
    start_visibility_job,
)

KST = timezone(timedelta(hours=9))
STATIC_DIR = os.path.join(STUDIO_DIR, "static")

# Initialize SQLite + auto-import 287 posts + 12 stats Excels + 49 LOCKED whitelist
bootstrap_database()
analyzer = BlogStudioAnalyzer()

app = FastAPI(title="우진토탈하우징 블로그 스튜디오 v1", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# --- Pydantic Models ---
class LockToggleRequest(BaseModel):
    is_locked: bool
    lock_reason: Optional[str] = ""


class EditLogRequest(BaseModel):
    log_no: str
    edit_summary: str
    force: bool = False


class DraftAnalyzeRequest(BaseModel):
    title: str
    body: str
    image_count: int = 25
    target_keyword: Optional[str] = ""
    editing_log_no: Optional[str] = ""
    cta_rotation: Optional[str] = None


class VisibilityCheckRequest(BaseModel):
    log_nos: List[str]


class KeywordApiRequest(BaseModel):
    keywords: List[str]
    include_related: bool = True
    max_related: int = 25


class KeywordManualItem(BaseModel):
    keyword: str
    pcVolume: Optional[int] = 0
    moVolume: Optional[int] = 0
    blogDocCount: Optional[int] = 0


class KeywordManualRequest(BaseModel):
    items: List[KeywordManualItem]


class TargetMorphemeRequest(BaseModel):
    keyword: str
    draft_text: Optional[str] = ""
    sample_count: int = 5


class ExportExcelRequest(BaseModel):
    rows: List[dict]


# --- Routes ---
@app.get("/")
def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


def get_lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


@app.get("/api/health")
def health():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    locked = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
    uploads = conn.execute("SELECT COUNT(*) FROM stats_uploads").fetchone()[0]
    conn.close()
    cfg = get_api_config()
    port = int(os.getenv("STUDIO_PORT", "8765"))
    lan_ip = get_lan_ip()
    return {
        "ok": True,
        "app": "woojin-blog-studio",
        "version": "1.0.0",
        "lanIp": lan_ip,
        "lanUrl": f"http://{lan_ip}:{port}",
        "morphEngine": analyzer.morph_engine,
        "postsCount": total,
        "lockedCount": locked,
        "statsUploadsCount": uploads,
        "searchAdConfigured": cfg["searchAdConfigured"],
        "openApiConfigured": cfg["openApiConfigured"],
        "safetyPolicy": {
            "readOnlyNaverBlog": True,
            "delaySeconds": f"{int(MIN_DELAY_SEC)}~{int(MAX_DELAY_SEC)}",
            "maxBatchLimit": MAX_BATCH_LIMIT,
            "instantAbortOnCaptcha": True,
        },
    }


# --- Tab 1: Dashboard & W-Index & Stats Excel Upload ---
@app.get("/api/dashboard")
def get_dashboard():
    conn = get_conn()
    data = compute_w_index(conn)
    conn.close()
    return data


@app.post("/api/stats/upload")
async def upload_stats_excel(files: List[UploadFile] = File(...)):
    os.makedirs(STATS_UPLOADS_DIR, exist_ok=True)
    conn = get_conn()
    results = []
    for f in files:
        if not f.filename.lower().endswith((".xlsx", ".xls")):
            results.append({"ok": False, "filename": f.filename, "error": "엑셀(.xlsx) 파일만 업로드 가능합니다."})
            continue
        dest = os.path.join(STATS_UPLOADS_DIR, os.path.basename(f.filename))
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)
        res = ingest_stats_excel(conn, dest, auto_lock_top30=True, lock_months_only=None)
        results.append(res)
    dashboard = compute_w_index(conn)
    conn.close()
    return {"ok": True, "results": results, "dashboard": dashboard}


# --- Tab 2: 287 Posts Audit, LOCK Whitelist, Cooldown Manager, Safe Visibility Check ---
@app.get("/api/posts")
def list_posts(
    grade: Optional[str] = Query(None),
    locked: Optional[str] = Query(None),
    batch: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
):
    conn = get_conn()
    sql = "SELECT * FROM posts WHERE 1=1"
    params = []
    if grade and grade != "ALL":
        sql += " AND grade_code = ?"
        params.append(grade)
    if locked == "LOCKED":
        sql += " AND is_locked = 1"
    elif locked == "UNLOCKED":
        sql += " AND is_locked = 0"
    if batch and batch != "ALL":
        sql += " AND batch_status = ?"
        params.append(batch)
    if q:
        like = f"%{q.strip()}%"
        sql += " AND (title LIKE ? OR log_no LIKE ? OR category_name LIKE ? OR target_keyword LIKE ? OR deduction_summary LIKE ?)"
        params.extend([like, like, like, like, like])
    sql += " ORDER BY seq_index ASC"
    rows = conn.execute(sql, params).fetchall()

    # Fetch active cooldown map
    today_str = datetime.now(KST).strftime("%Y-%m-%d")
    edit_rows = conn.execute("SELECT * FROM edit_logs ORDER BY id DESC").fetchall()
    latest_edit = {}
    for er in edit_rows:
        if er["log_no"] not in latest_edit:
            latest_edit[er["log_no"]] = dict(er)

    items = []
    for r in rows:
        d = dict(r)
        # omit heavy full body_text from list view (returned in detail endpoint)
        d.pop("body_text", None)
        d.pop("paragraphs_json", None)
        d.pop("image_urls_json", None)
        el = latest_edit.get(d["log_no"])
        d["cooldown"] = None
        if el:
            d["cooldown"] = {
                "editedAt": el["edited_at"],
                "summary": el["edit_summary"],
                "nextCheck7d": el["next_check_7d"],
                "nextCheck14d": el["next_check_14d"],
                "lockUntil14d": el["lock_until_14d"],
                "isIn14dLock": el["lock_until_14d"] >= today_str,
            }
        items.append(d)

    conn.close()
    return {"total": len(items), "items": items}


@app.get("/api/posts/{log_no}")
def get_post_detail(log_no: str):
    conn = get_conn()
    row = conn.execute("SELECT * FROM posts WHERE log_no = ?", (log_no,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")
    d = dict(row)
    d["hashtags"] = json.loads(d.pop("hashtags_json", "[]") or "[]")
    d["bodyHashtags"] = json.loads(d.pop("body_hashtags_json", "[]") or "[]")
    d["externalLinks"] = json.loads(d.pop("external_links_json", "[]") or "[]")
    d["imageUrls"] = json.loads(d.pop("image_urls_json", "[]") or "[]")
    d.pop("paragraphs_json", None)
    edits = [dict(x) for x in conn.execute("SELECT * FROM edit_logs WHERE log_no = ? ORDER BY id DESC", (log_no,)).fetchall()]
    d["editHistory"] = edits
    conn.close()
    return d


@app.post("/api/posts/{log_no}/lock")
def toggle_post_lock(log_no: str, req: LockToggleRequest):
    conn = get_conn()
    row = conn.execute("SELECT log_no FROM posts WHERE log_no = ?", (log_no,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")
    reason = req.lock_reason if req.is_locked else ""
    if req.is_locked and not reason:
        reason = "수동 보호 잠금"
    conn.execute("UPDATE posts SET is_locked = ?, lock_reason = ? WHERE log_no = ?", (1 if req.is_locked else 0, reason, log_no))
    conn.commit()
    locked_cnt = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]
    conn.close()
    return {"ok": True, "logNo": log_no, "isLocked": req.is_locked, "lockReason": reason, "totalLocked": locked_cnt}


@app.get("/api/cooldown")
def get_cooldown_status():
    conn = get_conn()
    now = datetime.now(KST)
    monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
    today_str = now.strftime("%Y-%m-%d")

    logs = [
        dict(r)
        for r in conn.execute("""
        SELECT e.*, p.title, p.grade_code
        FROM edit_logs e
        LEFT JOIN posts p ON e.log_no = p.log_no
        ORDER BY e.id DESC
        """).fetchall()
    ]
    conn.close()

    weekly_logs = [l for l in logs if l["edited_at"][:10] >= monday]
    active_14d_locks = [l for l in logs if l["lock_until_14d"] >= today_str]
    due_checks = [
        l for l in logs
        if (not l["check_7d_done"] and l["next_check_7d"] <= today_str)
        or (not l["check_14d_done"] and l["next_check_14d"] <= today_str)
    ]

    return {
        "weeklyLimit": 3,
        "weeklyUsed": len(weekly_logs),
        "weeklyRemaining": max(0, 3 - len(weekly_logs)),
        "weekStart": monday,
        "today": today_str,
        "active14dLocks": active_14d_locks,
        "dueChecks": due_checks,
        "allLogs": logs[:30],
    }


@app.post("/api/cooldown/log")
def add_edit_log(req: EditLogRequest):
    conn = get_conn()
    post = conn.execute("SELECT log_no, title, is_locked, lock_reason FROM posts WHERE log_no = ?", (req.log_no,)).fetchone()
    if not post:
        conn.close()
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")
    if post["is_locked"]:
        conn.close()
        raise HTTPException(status_code=400, detail=f"영구 보호(LOCKED) 게시글은 수정 등록할 수 없습니다: {post['lock_reason']}")

    now = datetime.now(KST)
    today_str = now.strftime("%Y-%m-%d")
    monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")

    # Enforce 14-day cooldown lock
    existing_lock = conn.execute(
        "SELECT lock_until_14d FROM edit_logs WHERE log_no = ? AND lock_until_14d >= ? ORDER BY id DESC LIMIT 1",
        (req.log_no, today_str),
    ).fetchone()
    if existing_lock and not req.force:
        conn.close()
        raise HTTPException(status_code=400, detail=f"14일 재수정 금지 쿨다운 중입니다 (해제일: {existing_lock['lock_until_14d']}).")

    # Check weekly 3-post limit
    weekly_cnt = conn.execute("SELECT COUNT(*) FROM edit_logs WHERE substr(edited_at, 1, 10) >= ?", (monday,)).fetchone()[0]
    if weekly_cnt >= 3 and not req.force:
        conn.close()
        raise HTTPException(status_code=400, detail="금주 안전 수정 한도(주 3편)에 도달했습니다. 다음 주에 진행하세요.")

    d7 = (now + timedelta(days=7)).strftime("%Y-%m-%d")
    d14 = (now + timedelta(days=14)).strftime("%Y-%m-%d")
    conn.execute("""
    INSERT INTO edit_logs (log_no, edited_at, edit_summary, next_check_7d, next_check_14d, lock_until_14d)
    VALUES (?,?,?,?,?,?)
    """, (req.log_no, now.isoformat(), req.edit_summary.strip(), d7, d14, d14))
    conn.commit()
    conn.close()
    return {"ok": True, "logNo": req.log_no, "nextCheck7d": d7, "nextCheck14d": d14, "lockUntil14d": d14}


@app.post("/api/visibility/check")
def trigger_visibility_check(req: VisibilityCheckRequest):
    if not req.log_nos:
        raise HTTPException(status_code=400, detail="조회할 게시글을 1개 이상 선택하세요.")
    if len(req.log_nos) > 10:
        raise HTTPException(status_code=400, detail="UI 1회 안전 조회는 최대 10건까지 권장합니다 (하드코딩 절대 상한 50건).")
    job = start_visibility_job(req.log_nos)
    return job


@app.get("/api/visibility/jobs/{job_id}")
def poll_visibility_job(job_id: str):
    job = get_visibility_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="조회 작업을 찾을 수 없습니다.")
    return job


# --- Tab 3: Pre-Publish Draft, Morpheme, Style DNA & Similarity Analyzer ---
@app.get("/api/style-dna")
def get_style_dna():
    if os.path.exists(STYLE_DNA_PATH):
        with open(STYLE_DNA_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


@app.post("/api/draft/analyze")
def analyze_draft_endpoint(req: DraftAnalyzeRequest):
    return analyzer.analyze_draft(
        title=req.title,
        body=req.body,
        image_count=req.image_count,
        target_keyword=req.target_keyword or "",
        editing_log_no=req.editing_log_no or "",
        cta_rotation=req.cta_rotation,
    )


@app.post("/api/cta-rotation/advance")
def advance_cta_rotation():
    order = ["A", "B", "C"]
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key='next_cta_rotation'").fetchone()
    cur_v = row["value"] if row else "A"
    nxt = order[(order.index(cur_v) + 1) % 3] if cur_v in order else "A"
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('next_cta_rotation', ?)", (nxt,))
    conn.commit()
    conn.close()
    return {"ok": True, "previous": cur_v, "nextRotation": nxt}


# --- Tab 4: Keyword Analysis & Target Top 1~5 Morpheme Comparison ---
@app.get("/api/keywords/status")
def keyword_api_status():
    cfg = get_api_config()
    return {
        "searchAdConfigured": cfg["searchAdConfigured"],
        "openApiConfigured": cfg["openApiConfigured"],
        "envPath": os.path.join(STUDIO_DIR, ".env"),
    }


@app.post("/api/keywords/analyze")
def keyword_analyze_endpoint(req: KeywordApiRequest):
    return analyze_keywords_api(req.keywords, req.include_related, req.max_related)


@app.post("/api/keywords/manual")
def keyword_manual_endpoint(req: KeywordManualRequest):
    return analyze_keywords_manual([it.model_dump() for it in req.items])


@app.post("/api/keywords/export")
def keyword_export_endpoint(req: ExportExcelRequest):
    xlsx_bytes = export_keywords_excel(req.rows)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=woojin_keywords_analysis.xlsx"},
    )


@app.post("/api/keywords/target-morphemes")
def target_morphemes_endpoint(req: TargetMorphemeRequest):
    return compare_target_morphemes(req.keyword, req.draft_text or "", analyzer, req.sample_count)


if __name__ == "__main__":
    host = os.getenv("STUDIO_HOST", "0.0.0.0")
    port = int(os.getenv("STUDIO_PORT", "8765"))
    lan_ip = get_lan_ip()
    print(f"[woojin-blog-studio] Local:  http://localhost:{port}")
    print(f"[woojin-blog-studio] Office: http://{lan_ip}:{port}  (morphEngine={analyzer.morph_engine})")
    uvicorn.run(app, host=host, port=port, log_level="info")
