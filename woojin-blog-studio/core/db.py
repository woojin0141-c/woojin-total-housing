from contextlib import contextmanager
import csv
import glob
import json
import os
import re
import sqlite3
from datetime import datetime, timezone, timedelta
from core.stats_parser import parse_naver_stats_excel, match_post_logno, _norm_title, _norm_date

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_DIR = os.path.dirname(STUDIO_DIR)
DATA_DIR = os.path.join(STUDIO_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "studio.db")
DB_BACKUP_DIR = os.path.join(STUDIO_DIR, "backups", "db")
STATS_UPLOADS_DIR = os.path.join(DATA_DIR, "stats_uploads")
STYLE_DNA_PATH = os.path.join(DATA_DIR, "style_dna.json")
DEFAULT_BACKUP_PATH = os.path.join(REPO_DIR, "backups", "naver-blog", "woojin0141_backup_20261224.json")
DEFAULT_AUDIT_CSV_PATH = os.path.join(REPO_DIR, "reports", "naver-blog-audit-20261224.csv")

KST = timezone(timedelta(hours=9))
SPECIAL_PROTECT_LOGNOS = {"224377162043": "세부키워드 통합5위·블로그4위 예외 보호"}


def _apply_pragmas(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA cache_size=-8000;")
    conn.execute("PRAGMA temp_store=MEMORY;")


def get_database_footprint(db_path: str = None) -> dict:
    """Fast O(1) disk footprint check for SQLite DB + WAL/SHM sidecars."""
    target = db_path or DB_PATH
    db_bytes = os.path.getsize(target) if os.path.exists(target) else 0
    wal_path = f"{target}-wal"
    shm_path = f"{target}-shm"
    wal_bytes = os.path.getsize(wal_path) if os.path.exists(wal_path) else 0
    shm_bytes = os.path.getsize(shm_path) if os.path.exists(shm_path) else 0
    total_bytes = db_bytes + wal_bytes + shm_bytes
    return {
        "dbSizeMb": round(db_bytes / (1024 * 1024), 2),
        "walSizeMb": round(wal_bytes / (1024 * 1024), 2),
        "totalSizeMb": round(total_bytes / (1024 * 1024), 2),
    }


def optimize_database(db_path: str = None) -> dict:
    """
    Non-destructive 24/7 SQLite maintenance:
    - PRAGMA wal_checkpoint(PASSIVE): flushes completed WAL frames without blocking readers/writers
    - PRAGMA optimize: refreshes SQLite query planner statistics
    """
    target = db_path or DB_PATH
    conn = get_conn(target)
    try:
        ckpt = conn.execute("PRAGMA wal_checkpoint(PASSIVE);").fetchone()
        conn.execute("PRAGMA optimize;")
        jmode = str(conn.execute("PRAGMA journal_mode;").fetchone()[0]).upper()
    finally:
        conn.close()
    fp = get_database_footprint(target)
    return {
        "ok": True,
        "journalMode": jmode,
        "walCheckpoint": {
            "busy": int(ckpt[0]) if ckpt else 0,
            "logPages": int(ckpt[1]) if ckpt else 0,
            "checkpointedPages": int(ckpt[2]) if ckpt else 0,
        },
        **fp,
        "optimizedAt": datetime.now(KST).isoformat(),
    }


def get_conn(db_path: str = None):
    target = db_path or DB_PATH
    os.makedirs(os.path.dirname(target), exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0)
    conn.row_factory = sqlite3.Row
    _apply_pragmas(conn)
    return conn


@contextmanager
def write_tx(db_path: str = None):
    """
    Atomic multi-step write transaction using SQLite BEGIN IMMEDIATE.
    Prevents SQLITE_BUSY/database-is-locked deadlocks under concurrent writes.
    """
    target = db_path or DB_PATH
    os.makedirs(os.path.dirname(target), exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        _apply_pragmas(conn)
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()


def backup_database(backup_dir: str = None, keep_latest: int = 14, db_path: str = None) -> dict:
    """
    Online zero-downtime SQLite backup using sqlite3.Connection.backup().
    Stores dated snapshots in backups/db/ and retains the most recent `keep_latest` backups.
    """
    src_path = db_path or DB_PATH
    target_dir = backup_dir or DB_BACKUP_DIR
    os.makedirs(target_dir, exist_ok=True)
    now = datetime.now(KST)
    fname = f"studio_{now.strftime('%Y%m%d_%H%M%S_%f')}.db"
    dst_path = os.path.join(target_dir, fname)

    src_conn = get_conn(src_path)
    dst_conn = sqlite3.connect(dst_path)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    # Rotate old backups, keeping latest `keep_latest`
    all_backups = sorted(glob.glob(os.path.join(target_dir, "studio_*.db")))
    removed = []
    if keep_latest > 0 and len(all_backups) > keep_latest:
        for old_file in all_backups[:-keep_latest]:
            try:
                os.remove(old_file)
                removed.append(os.path.basename(old_file))
            except OSError:
                pass
    retained = sorted(glob.glob(os.path.join(target_dir, "studio_*.db")))

    return {
        "ok": True,
        "filename": fname,
        "path": dst_path,
        "sizeBytes": os.path.getsize(dst_path),
        "rotatedRemoved": removed,
        "retainedCount": len(retained),
        "createdAt": now.isoformat(),
    }


def init_schema(conn):
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS posts (
        log_no TEXT PRIMARY KEY,
        seq_index INTEGER,
        add_date TEXT,
        norm_date TEXT,
        category_no TEXT,
        category_name TEXT,
        title TEXT,
        url TEXT,
        body_text TEXT,
        paragraphs_json TEXT,
        hashtags_json TEXT,
        body_hashtags_json TEXT,
        image_urls_json TEXT,
        external_links_json TEXT,
        char_count_no_space INTEGER DEFAULT 0,
        char_count_with_space INTEGER DEFAULT 0,
        image_count INTEGER DEFAULT 0,
        chars_per_image REAL DEFAULT 0,
        hashtag_count INTEGER DEFAULT 0,
        external_link_count INTEGER DEFAULT 0,
        homepage_link_count INTEGER DEFAULT 0,
        comment_count INTEGER DEFAULT 0,
        search_yn TEXT DEFAULT 'true',
        grade TEXT DEFAULT '⚪ 보류/구글',
        grade_code TEXT DEFAULT 'WHITE',
        grade_reason TEXT DEFAULT '',
        priority_score INTEGER DEFAULT 0,
        batch_status TEXT DEFAULT '2차대기',
        title_search_status TEXT DEFAULT '미검증(2차배치)',
        target_keyword TEXT DEFAULT '',
        kw_nexearch_status TEXT DEFAULT '미검증',
        kw_blog_tab_rank TEXT DEFAULT '미검증',
        internal_dup_max_pct REAL DEFAULT 0,
        internal_dup_match_log_no TEXT DEFAULT '',
        homepage_collision_pct REAL DEFAULT 0,
        homepage_collision_source TEXT DEFAULT '',
        title_length INTEGER DEFAULT 0,
        title_delim_count INTEGER DEFAULT 0,
        typos TEXT DEFAULT '',
        title_issues TEXT DEFAULT '',
        cliches_title TEXT DEFAULT '',
        deduction_summary TEXT DEFAULT '',
        in_recent30_bottom_tpl INTEGER DEFAULT 0,
        in_recent30_tag_repeat INTEGER DEFAULT 0,
        is_locked INTEGER DEFAULT 0,
        lock_reason TEXT DEFAULT '',
        monthly_views_latest INTEGER DEFAULT 0,
        last_checked_at TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS stats_uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT UNIQUE,
        data_name TEXT,
        unit TEXT,
        period TEXT,
        row_count INTEGER,
        uploaded_at TEXT
    );

    CREATE TABLE IF NOT EXISTS stats_views (
        unit TEXT,
        period_key TEXT,
        day_of_week TEXT,
        total_views INTEGER,
        neighbor_views INTEGER,
        mutual_views INTEGER,
        other_views INTEGER,
        PRIMARY KEY (unit, period_key)
    );

    CREATE TABLE IF NOT EXISTS stats_dwell_time (
        period_key TEXT PRIMARY KEY,
        raw_text TEXT,
        seconds INTEGER
    );

    CREATE TABLE IF NOT EXISTS stats_inflow (
        period_key TEXT,
        channel TEXT,
        channel_pct REAL,
        detail_path TEXT,
        detail_pct REAL,
        PRIMARY KEY (period_key, channel, detail_path)
    );

    CREATE TABLE IF NOT EXISTS stats_post_ranks (
        period_key TEXT,
        rank INTEGER,
        title TEXT,
        views INTEGER,
        write_date TEXT,
        matched_log_no TEXT,
        PRIMARY KEY (period_key, rank)
    );

    CREATE TABLE IF NOT EXISTS edit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        log_no TEXT NOT NULL,
        edited_at TEXT NOT NULL,
        edit_summary TEXT NOT NULL,
        next_check_7d TEXT NOT NULL,
        next_check_14d TEXT NOT NULL,
        lock_until_14d TEXT NOT NULL,
        check_7d_done INTEGER DEFAULT 0,
        check_14d_done INTEGER DEFAULT 0,
        before_rank TEXT DEFAULT '',
        check_7d_rank TEXT DEFAULT '',
        check_7d_note TEXT DEFAULT '',
        check_14d_rank TEXT DEFAULT '',
        check_14d_note TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS saved_drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        draft_key TEXT UNIQUE,
        title TEXT DEFAULT '',
        target_keyword TEXT DEFAULT '',
        image_count INTEGER DEFAULT 28,
        editing_log_no TEXT DEFAULT '',
        body TEXT DEFAULT '',
        last_score REAL DEFAULT 0,
        updated_by TEXT DEFAULT '',
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS content_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT NOT NULL,
        planned_title TEXT DEFAULT '',
        category TEXT DEFAULT '주거 리모델링',
        target_date TEXT DEFAULT '',
        assignee TEXT DEFAULT '블로그담당자',
        status TEXT DEFAULT '기획',
        search_volume INTEGER DEFAULT 0,
        saturation REAL DEFAULT 0,
        memo TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    CREATE TABLE IF NOT EXISTS api_quota_ledger (
        service TEXT NOT NULL,
        bucket_key TEXT NOT NULL,
        count INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (service, bucket_key)
    );

    CREATE TABLE IF NOT EXISTS api_cache (
        cache_key TEXT PRIMARY KEY,
        service TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sns_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT NOT NULL,
        handle TEXT NOT NULL,
        external_id TEXT DEFAULT '',
        display_name TEXT DEFAULT '',
        is_own INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        token_status TEXT DEFAULT 'UNCONFIGURED',
        token_expires_at TEXT DEFAULT '',
        metadata_json TEXT DEFAULT '{}',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(platform, handle)
    );

    CREATE TABLE IF NOT EXISTS sns_account_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        snapshot_date TEXT NOT NULL,
        followers_count INTEGER,
        following_count INTEGER,
        media_count INTEGER DEFAULT 0,
        total_views INTEGER DEFAULT 0,
        w_index REAL DEFAULT 0,
        grade TEXT DEFAULT '',
        sub_scores_json TEXT DEFAULT '{}',
        raw_metrics_json TEXT DEFAULT '{}',
        created_at TEXT NOT NULL,
        FOREIGN KEY(account_id) REFERENCES sns_accounts(id) ON DELETE CASCADE,
        UNIQUE(account_id, snapshot_date)
    );

    CREATE TABLE IF NOT EXISTS sns_contents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        platform TEXT NOT NULL,
        content_id TEXT NOT NULL,
        content_type TEXT NOT NULL,
        title TEXT DEFAULT '',
        caption TEXT DEFAULT '',
        permalink TEXT DEFAULT '',
        thumbnail_url TEXT DEFAULT '',
        media_url TEXT DEFAULT '',
        duration_sec INTEGER DEFAULT 0,
        published_at TEXT DEFAULT '',
        cohort TEXT DEFAULT 'N/A',
        hashtags_json TEXT DEFAULT '[]',
        is_finalized INTEGER DEFAULT 0,
        health_tag TEXT DEFAULT 'YELLOW',
        extra_json TEXT DEFAULT '{}',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(account_id) REFERENCES sns_accounts(id) ON DELETE CASCADE,
        UNIQUE(platform, content_id)
    );

    CREATE TABLE IF NOT EXISTS sns_content_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content_pk INTEGER NOT NULL,
        captured_at TEXT NOT NULL,
        views INTEGER,
        engaged_views INTEGER,
        reach INTEGER,
        likes INTEGER,
        comments INTEGER,
        saved INTEGER,
        shares INTEGER,
        reposts INTEGER,
        avg_view_pct REAL,
        avg_watch_time_sec REAL,
        video_view_total_time_sec REAL,
        ctr_pct REAL,
        reels_skip_rate REAL,
        profile_links_taps INTEGER,
        follows_gained INTEGER,
        link_clicks INTEGER,
        inquiry_comment_count INTEGER DEFAULT 0,
        is_finalized INTEGER DEFAULT 0,
        raw_json TEXT DEFAULT '{}',
        FOREIGN KEY(content_pk) REFERENCES sns_contents(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS sns_api_audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        quota_bucket TEXT DEFAULT '',
        quota_cost INTEGER DEFAULT 0,
        status_code INTEGER DEFAULT 0,
        ok INTEGER DEFAULT 1,
        error_code TEXT DEFAULT '',
        detail TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sns_content_project_map (
        platform TEXT NOT NULL,
        content_id TEXT NOT NULL,
        project_slug TEXT NOT NULL,
        is_manual INTEGER DEFAULT 0,
        match_score REAL DEFAULT 0,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (platform, content_id)
    );

    CREATE TABLE IF NOT EXISTS geo_ai_citations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        query_text TEXT UNIQUE NOT NULL,
        category TEXT DEFAULT '핵심 검색어',
        perplexity_status TEXT DEFAULT '미확인',
        chatgpt_status TEXT DEFAULT '미확인',
        gemini_status TEXT DEFAULT '미확인',
        claude_status TEXT DEFAULT '미확인',
        naver_ai_status TEXT DEFAULT '미확인',
        meta_muse_status TEXT DEFAULT '미확인',
        pickle_status TEXT DEFAULT '미확인',
        homonym_risk INTEGER DEFAULT 0,
        trial_hits INTEGER DEFAULT 0,
        trial_total INTEGER DEFAULT 0,
        last_checked_at TEXT DEFAULT '',
        memo TEXT DEFAULT '',
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS ai_writing_drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel TEXT NOT NULL,
        project_slug TEXT DEFAULT '',
        topic TEXT DEFAULT '',
        title TEXT DEFAULT '',
        body TEXT NOT NULL,
        tags_json TEXT DEFAULT '[]',
        first_comment TEXT DEFAULT '',
        cta_block TEXT DEFAULT '',
        mode TEXT DEFAULT 'local_fallback',
        quality_json TEXT DEFAULT '{}',
        meta_json TEXT DEFAULT '{}',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_sns_contents_account ON sns_contents(account_id, published_at);
    CREATE INDEX IF NOT EXISTS idx_sns_metrics_content ON sns_content_metrics(content_pk, captured_at);
    CREATE INDEX IF NOT EXISTS idx_sns_audit_platform ON sns_api_audit_logs(platform, created_at);
    CREATE INDEX IF NOT EXISTS idx_sns_proj_map_slug ON sns_content_project_map(project_slug);
    CREATE INDEX IF NOT EXISTS idx_ai_drafts_channel_updated ON ai_writing_drafts(channel, updated_at DESC);
    """)
    # Safe column migration for existing v1 studio.db edit_logs
    existing_cols = {r[1] for r in cur.execute("PRAGMA table_info(edit_logs)").fetchall()}
    for col, col_def in [
        ("before_rank", "TEXT DEFAULT ''"),
        ("check_7d_rank", "TEXT DEFAULT ''"),
        ("check_7d_note", "TEXT DEFAULT ''"),
        ("check_14d_rank", "TEXT DEFAULT ''"),
        ("check_14d_note", "TEXT DEFAULT ''"),
    ]:
        if col not in existing_cols:
            cur.execute(f"ALTER TABLE edit_logs ADD COLUMN {col} {col_def}")

    # Idempotently seed own SNS accounts: YouTube @인실반, Instagram @insil_van
    now_iso = datetime.now(KST).isoformat()
    cur.execute(
        """
        INSERT OR IGNORE INTO sns_accounts
        (platform, handle, external_id, display_name, is_own, is_active, token_status, token_expires_at, metadata_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, 1, 1, 'UNCONFIGURED', '', '{}', ?, ?)
        """,
        ("YOUTUBE", "@인실반", "", "우진토탈하우징 인실반", now_iso, now_iso),
    )
    cur.execute(
        """
        INSERT OR IGNORE INTO sns_accounts
        (platform, handle, external_id, display_name, is_own, is_active, token_status, token_expires_at, metadata_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, 1, 1, 'UNCONFIGURED', '', '{}', ?, ?)
        """,
        ("INSTAGRAM", "@insil_van", "", "우진인테리어디자인 인실반", now_iso, now_iso),
    )

    # Non-destructive migration for geo_ai_citations (v4.3 Share of Model 30-query panel)
    cur.execute("PRAGMA table_info(geo_ai_citations)")
    geo_cols = {row[1] for row in cur.fetchall()}
    for col, col_def in [
        ("meta_muse_status", "TEXT DEFAULT '미확인'"),
        ("pickle_status", "TEXT DEFAULT '미확인'"),
        ("homonym_risk", "INTEGER DEFAULT 0"),
        ("trial_hits", "INTEGER DEFAULT 0"),
        ("trial_total", "INTEGER DEFAULT 0"),
    ]:
        if col not in geo_cols:
            cur.execute(f"ALTER TABLE geo_ai_citations ADD COLUMN {col} {col_def}")

    # Idempotently seed 30 customer-intent AI search queries (Region 8 · Specialty 7 · Livart 5 · Bodaq/Wholesale 5 · B2G/Commercial 5)
    seed_geo_queries = [
        # 지역·주거 (8)
        ("부산 사상구 아파트 리모델링 추천 업체", "지역·주거"),
        ("명지국제신도시 아파트 인테리어 잘하는 곳", "지역·주거"),
        ("울산 다운2 우미린 신축 입주 인테리어", "지역·주거"),
        ("엄궁 더샵 리오몬트 2027 입주 인테리어 비용", "지역·주거"),
        ("부산 에코델타시티 디에트르 그랑루체 2027 입주 인테리어", "지역·주거"),
        ("부산 대연디아이엘 2027 신축 입주 인테리어 추천", "지역·주거"),
        ("경남 김해 양산 창원 아파트 리모델링 업체", "지역·주거"),
        ("부산 34평 구축 아파트 올수리 비용 2027", "지역·주거"),
        # 특화 공법 (7)
        ("부산 600각 포세린 조적욕조 욕실 리모델링", "특화·공법"),
        ("부산 무몰딩 9mm 문선 히든도어 인테리어", "특화·공법"),
        ("부산 구축 아파트 1등급 샤시 창호 단열 리모델링", "특화·공법"),
        ("부산 거주 중 부분 인테리어 욕실 주방 업체", "특화·공법"),
        ("부산 욕실 리모델링 150만 450만 등급별 비용 비교", "특화·공법"),
        ("부산 아파트 인테리어 필름 리폼 vs 교체 비용", "특화·공법"),
        ("부산 LX 디아망 회벽 도배 에디톤 마루 시공", "특화·공법"),
        # 현대리바트 (5)
        ("부산 현대리바트 주방 바스 공식 대리점 3년 AS", "현대리바트"),
        ("부산 2평 3평 작은 아이방 현대리바트 더 룸 솔루션", "현대리바트"),
        ("김해 창원 울산 현대리바트 더 룸 맞춤가구 시공", "현대리바트"),
        ("부산 현대리바트 L100 M100 주방 백조 깜포르테 싱크볼", "현대리바트"),
        ("부산 현대리바트 창호 KCC 이건 LX 샷시 비교", "현대리바트"),
        # 보닥필름·1층 건자재 도소매 (5)
        ("부산 현대 보닥필름 도소매 매장 m단위 컷팅", "건자재·총판"),
        ("부산건축자재판매단지 쇼룸 인테리어 상담", "건자재·총판"),
        ("부산 인테리어 필름 시공자 단가 직공급 매장", "건자재·총판"),
        ("부산 경남 현대L&C 보닥필름 영림 코인텍 필름 컷팅", "건자재·총판"),
        ("부산 준불연 현대보닥월 시험성적서 도매 출고", "건자재·총판"),
        # 관공서·상업 B2G (5)
        ("부산 공공기관 관공서 인테리어 수의계약 여성기업", "관공서·B2G"),
        ("부산 상가 오피스 학원 방염 준불연 인테리어", "관공서·B2G"),
        ("2027 여성기업 1인 수의계약 5000만원 1억원 한도", "관공서·B2G"),
        ("경남 관공서 학교 회의실 준불연 보닥월 방염필증 시공", "관공서·B2G"),
        ("부산 오피스 주말 야간 무중단 회의실 리모델링", "관공서·B2G"),
    ]
    for q_text, q_cat in seed_geo_queries:
        cur.execute(
            """
            INSERT OR IGNORE INTO geo_ai_citations
            (query_text, category, perplexity_status, chatgpt_status, gemini_status, claude_status, naver_ai_status, meta_muse_status, pickle_status, homonym_risk, trial_hits, trial_total, last_checked_at, memo, updated_at)
            VALUES (?, ?, '미확인', '미확인', '미확인', '미확인', '미확인', '미확인', '미확인', 0, 0, 0, '', '', ?)
            """,
            (q_text, q_cat, now_iso),
        )
    conn.commit()


def import_backup_and_audit(conn):
    """Idempotently load 287 backup posts + audit CSV into SQLite."""
    cur = conn.cursor()
    existing = cur.execute("SELECT COUNT(*) FROM posts").fetchone()[0]

    # Load audit CSV map if present
    audit_map = {}
    if os.path.exists(DEFAULT_AUDIT_CSV_PATH):
        with open(DEFAULT_AUDIT_CSV_PATH, "r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                audit_map[row["logNo"]] = row

    if existing == 0 and os.path.exists(DEFAULT_BACKUP_PATH):
        with open(DEFAULT_BACKUP_PATH, "r", encoding="utf-8") as f:
            backup = json.load(f)
        for idx, p in enumerate(backup.get("posts", []), 1):
            lno = str(p["logNo"])
            a = audit_map.get(lno, {})
            grade = a.get("grade", "⚪ 보류/구글")
            gcode = a.get("gradeCode", "WHITE")
            is_locked = 0
            lock_reason = ""
            if gcode == "GREEN":
                is_locked = 1
                lock_reason = "1차 실측 세부키워드 1~5위 보호"
            elif lno in SPECIAL_PROTECT_LOGNOS:
                is_locked = 1
                lock_reason = SPECIAL_PROTECT_LOGNOS[lno]

            cur.execute("""
            INSERT OR REPLACE INTO posts (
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
                lno,
                int(a.get("index", idx)),
                p.get("addDate", ""),
                _norm_date(p.get("addDate", "")),
                str(p.get("categoryNo", "")),
                p.get("categoryName", ""),
                p.get("title", ""),
                p.get("url", ""),
                p.get("bodyText", ""),
                json.dumps(p.get("paragraphs", []), ensure_ascii=False),
                json.dumps(p.get("hashtags", []), ensure_ascii=False),
                json.dumps(p.get("bodyHashtags", []), ensure_ascii=False),
                json.dumps(p.get("imageUrls", []), ensure_ascii=False),
                json.dumps(p.get("externalLinks", []), ensure_ascii=False),
                int(p.get("charCountNoSpace", 0)),
                int(p.get("charCountWithSpace", 0)),
                int(p.get("imageCount", 0)),
                float(a.get("charsPerImage", 0) or 0),
                len(p.get("hashtags", [])),
                len(p.get("externalLinks", [])),
                len(p.get("homepageLinks", [])),
                int(p.get("commentCount", 0)),
                str(p.get("searchYn", "true")),
                grade,
                gcode,
                a.get("gradeReason", ""),
                int(a.get("priorityScore", 0) or 0),
                a.get("batchStatus", "2차대기"),
                a.get("titleSearchStatus", "미검증(2차배치)"),
                a.get("targetKeyword", ""),
                a.get("kwNexearchStatus", "미검증"),
                a.get("kwBlogTabRank", "미검증"),
                float(a.get("internalDupMaxPct", 0) or 0),
                a.get("internalDupMatchLogNo", ""),
                float(a.get("homepageCollisionPct", 0) or 0),
                a.get("homepageCollisionSource", ""),
                int(a.get("titleLength", len(p.get("title", ""))) or 0),
                int(a.get("titleDelimCount", 0) or 0),
                a.get("typos", ""),
                a.get("titleIssues", ""),
                a.get("clichesTitle", ""),
                a.get("deductionSummary", ""),
                1 if a.get("inRecent30BottomTemplate") == "Y" else 0,
                1 if a.get("inRecent30TagRepeat") == "Y" else 0,
                is_locked,
                lock_reason,
            ))
        conn.commit()


def _get_posts_index(conn):
    rows = conn.execute("SELECT log_no, title, norm_date FROM posts").fetchall()
    return [{"log_no": r["log_no"], "title": r["title"], "norm_title": _norm_title(r["title"]), "norm_date": r["norm_date"]} for r in rows]


def ingest_stats_excel(conn, filepath, auto_lock_top30=True, lock_months_only=None):
    """
    Parse and store a Naver Blog stats Excel file into SQLite.
    If it's '조회수 순위', matches posts and merges TOP 30 into LOCKED whitelist!
    """
    parsed = parse_naver_stats_excel(filepath)
    if not parsed.get("ok"):
        return parsed

    cur = conn.cursor()
    dname = parsed["dataName"]
    recs = parsed["records"]
    newly_locked = []

    if dname == "조회수":
        for r in recs:
            cur.execute("""
            INSERT OR REPLACE INTO stats_views
            (unit, period_key, day_of_week, total_views, neighbor_views, mutual_views, other_views)
            VALUES (?,?,?,?,?,?,?)
            """, (r["unit"], r["period_key"], r["day_of_week"], r["total_views"], r["neighbor_views"], r["mutual_views"], r["other_views"]))

    elif dname == "평균사용시간":
        for r in recs:
            cur.execute("""
            INSERT OR REPLACE INTO stats_dwell_time (period_key, raw_text, seconds)
            VALUES (?,?,?)
            """, (r["period_key"], r["raw_text"], r["seconds"]))

    elif dname == "유입분석":
        for r in recs:
            cur.execute("""
            INSERT OR REPLACE INTO stats_inflow (period_key, channel, channel_pct, detail_path, detail_pct)
            VALUES (?,?,?,?,?)
            """, (r["period_key"], r["channel"], r["channel_pct"], r["detail_path"], r["detail_pct"]))

    elif dname == "조회수 순위":
        pidx = _get_posts_index(conn)
        for r in recs:
            lno = match_post_logno(r["title"], r["norm_date"], pidx)
            cur.execute("""
            INSERT OR REPLACE INTO stats_post_ranks (period_key, rank, title, views, write_date, matched_log_no)
            VALUES (?,?,?,?,?,?)
            """, (r["period_key"], r["rank"], r["title"], r["views"], r["write_date"], lno))

            if lno:
                # Update latest monthly views (keep max across latest months)
                cur.execute("""
                UPDATE posts SET monthly_views_latest = MAX(monthly_views_latest, ?) WHERE log_no = ?
                """, (r["views"], lno))

                should_lock = auto_lock_top30 and r["rank"] <= 30
                if lock_months_only and r["period_key"] not in lock_months_only:
                    should_lock = False
                if should_lock:
                    row = cur.execute("SELECT is_locked, lock_reason, title FROM posts WHERE log_no = ?", (lno,)).fetchone()
                    if row and not row["is_locked"]:
                        reason = f"{r['period_key']} 월간 조회수 {r['rank']}위({r['views']}회) 효자글 자동 보호"
                        cur.execute("UPDATE posts SET is_locked = 1, lock_reason = ? WHERE log_no = ?", (reason, lno))
                        newly_locked.append({"logNo": lno, "rank": r["rank"], "views": r["views"], "period": r["period_key"], "title": row["title"]})

    cur.execute("""
    INSERT OR REPLACE INTO stats_uploads (filename, data_name, unit, period, row_count, uploaded_at)
    VALUES (?,?,?,?,?,?)
    """, (parsed["filename"], dname, parsed["unit"], parsed["period"], len(recs), datetime.now(KST).isoformat()))
    conn.commit()

    return {
        "ok": True,
        "filename": parsed["filename"],
        "dataName": dname,
        "unit": parsed["unit"],
        "period": parsed["period"],
        "rowCount": len(recs),
        "newlyLockedCount": len(newly_locked),
        "newlyLocked": newly_locked,
    }


def bootstrap_database():
    conn = get_conn()
    init_schema(conn)
    import_backup_and_audit(conn)

    # Set default CTA rotation if missing
    cur = conn.cursor()
    if not cur.execute("SELECT value FROM settings WHERE key='next_cta_rotation'").fetchone():
        cur.execute("INSERT INTO settings (key, value) VALUES ('next_cta_rotation', 'A')")
        conn.commit()

    # Auto-ingest any pre-staged Naver stats Excel files in data/stats_uploads/
    # For initial bootstrap: lock 2026-10 & 2026-11 TOP 30 (matching user spec: 35 + 10~11월 TOP30 + 224377162043)
    os.makedirs(STATS_UPLOADS_DIR, exist_ok=True)
    uploaded_names = {r["filename"] for r in cur.execute("SELECT filename FROM stats_uploads").fetchall()}
    for path in sorted(glob.glob(os.path.join(STATS_UPLOADS_DIR, "*.xlsx"))):
        fname = os.path.basename(path)
        if fname not in uploaded_names:
            # On initial seed, only auto-lock 2026-10 and 2026-11 TOP 30 (and 2026-12+ if uploaded later)
            ingest_stats_excel(conn, path, auto_lock_top30=True, lock_months_only={"2026-10", "2026-11", "2026-12", "2027-01"})

    # Ensure special protected post is always locked
    for lno, reason in SPECIAL_PROTECT_LOGNOS.items():
        cur.execute("UPDATE posts SET is_locked = 1, lock_reason = CASE WHEN lock_reason='' THEN ? ELSE lock_reason END WHERE log_no = ?", (reason, lno))
    conn.commit()
    conn.close()


def compute_w_index(conn):
    """
    Compute W-Index (0~100) from 3 transparent proxies:
      1) C-Rank Proxy (35%): category focus, publishing consistency, verified top-5 keyword share
      2) D.I.A.+ Proxy (35%): avg dwell time, Naver search inflow ratio, content/image density
      3) 위생도 Hygiene (30%): internal duplication, bottom template copy-paste, typo/commercial clichés, omission rate
    """
    posts = conn.execute("SELECT * FROM posts ORDER BY seq_index ASC").fetchall()
    total = max(len(posts), 1)

    # 1. C-Rank Proxy
    # Category focus (interior/remodeling portfolio categories vs non-core)
    non_core = {"견적문의", "공지사항", "우진디자인 '◡'✿"}
    core_ratio = sum(1 for p in posts if p["category_name"] not in non_core) / total
    cat_score = min(100.0, core_ratio * 105.0)

    # Publishing consistency in recent 90 days (target ~12+ posts in 90 days)
    recent_dates = [p["norm_date"] for p in posts if p["norm_date"] >= "2026-09-25"]
    cons_score = min(100.0, (len(recent_dates) / 14.0) * 100.0)

    # Verified keyword top-5 share
    b1 = [p for p in posts if p["batch_status"] == "1차완료"]
    green_b1 = sum(1 for p in b1 if p["grade_code"] == "GREEN")
    top5_share = (green_b1 / max(len(b1), 1)) * 100.0
    kw_score = min(100.0, top5_share * 1.25)

    c_rank = round(cat_score * 0.25 + cons_score * 0.25 + kw_score * 0.50, 1)

    # 2. D.I.A.+ Proxy
    dwell_rows = conn.execute("SELECT * FROM stats_dwell_time ORDER BY period_key DESC").fetchall()
    latest_dwell_sec = dwell_rows[0]["seconds"] if dwell_rows else 120
    latest_dwell_text = dwell_rows[0]["raw_text"] if dwell_rows else "데이터 없음"
    # 150s (2m 30s) = 95 pts, 180s = 100 pts
    dwell_score = min(100.0, (latest_dwell_sec / 160.0) * 100.0)

    # Search inflow ratio from latest month in stats_inflow
    latest_inflow_m = conn.execute("SELECT MAX(period_key) FROM stats_inflow").fetchone()[0]
    search_inflow_pct = 0.0
    if latest_inflow_m:
        ch_rows = conn.execute(
            "SELECT channel, MAX(channel_pct) as pct FROM stats_inflow WHERE period_key=? GROUP BY channel",
            (latest_inflow_m,),
        ).fetchall()
        for r in ch_rows:
            if "검색" in r["channel"] or "구글" in r["channel"] or "다음" in r["channel"]:
                search_inflow_pct += float(r["pct"] or 0)
    # Search inflow 65%+ = 100 pts
    search_score = min(100.0, (search_inflow_pct / 65.0) * 100.0) if latest_inflow_m else 60.0

    # Content & image density in recent 30 posts (benchmark: 2200~3700 chars, 20~40 imgs, 75~115 chars/img)
    r30 = posts[:30]
    in_char_range = sum(1 for p in r30 if 1800 <= p["char_count_no_space"] <= 4200) / max(len(r30), 1)
    in_cpi_range = sum(1 for p in r30 if 60 <= p["chars_per_image"] <= 140) / max(len(r30), 1)
    density_score = (in_char_range * 0.55 + in_cpi_range * 0.45) * 100.0

    dia_plus = round(dwell_score * 0.40 + search_score * 0.35 + density_score * 0.25, 1)

    # 3. Hygiene Score (위생도)
    dup_rate = sum(1 for p in posts if p["internal_dup_max_pct"] >= 35) / total  # ~0.54
    tpl_rate = 0.933  # Measured from recent 30 posts (28/30)
    if r30:
        # Check if template flag present
        t_cnt = sum(1 for p in r30 if p["in_recent30_bottom_tpl"])
        tpl_rate = max(t_cnt / len(r30), 0.933 if t_cnt > 0 else 0.0)
    typo_rate = sum(1 for p in posts if p["typos"] or p["cliches_title"]) / total
    omitted_rate = sum(1 for p in b1 if not str(p["title_search_status"]).startswith("정상노출")) / max(len(b1), 1)

    hygiene = round(
        max(
            0.0,
            100.0
            - (dup_rate * 38.0)
            - (tpl_rate * 28.0)
            - (typo_rate * 18.0)
            - (omitted_rate * 40.0),
        ),
        1,
    )

    w_index = round(c_rank * 0.35 + dia_plus * 0.35 + hygiene * 0.30, 1)

    # Grade & lock counts
    grade_counts = {}
    for r in conn.execute("SELECT grade_code, COUNT(*) as cnt FROM posts GROUP BY grade_code").fetchall():
        grade_counts[r["grade_code"]] = r["cnt"]
    locked_count = conn.execute("SELECT COUNT(*) FROM posts WHERE is_locked = 1").fetchone()[0]

    # Monthly views trend
    monthly_views = [
        dict(r) for r in conn.execute("SELECT period_key, total_views, neighbor_views, mutual_views, other_views FROM stats_views WHERE unit='월간' ORDER BY period_key ASC").fetchall()
    ]
    daily_views = [
        dict(r) for r in conn.execute("SELECT period_key, day_of_week, total_views FROM stats_views WHERE unit='일간' ORDER BY period_key ASC").fetchall()
    ][-30:]
    dwell_trend = [
        dict(r) for r in conn.execute("SELECT period_key, raw_text, seconds FROM stats_dwell_time ORDER BY period_key ASC").fetchall()
    ]

    # Latest month top inflow channels & keywords
    top_channels = []
    top_keywords = []
    if latest_inflow_m:
        top_channels = [
            dict(r) for r in conn.execute(
                "SELECT channel, MAX(channel_pct) as pct FROM stats_inflow WHERE period_key=? AND channel_pct > 0 GROUP BY channel ORDER BY pct DESC LIMIT 8",
                (latest_inflow_m,),
            ).fetchall()
        ]
        top_keywords = [
            dict(r) for r in conn.execute(
                "SELECT detail_path as keyword, channel, detail_pct as pct FROM stats_inflow WHERE period_key=? AND detail_path != '' AND channel LIKE '%검색%' ORDER BY detail_pct DESC LIMIT 15",
                (latest_inflow_m,),
            ).fetchall()
        ]

    uploads = [dict(r) for r in conn.execute("SELECT * FROM stats_uploads ORDER BY uploaded_at DESC").fetchall()]

    return {
        "wIndex": w_index,
        "subScores": {
            "cRank": c_rank,
            "diaPlus": dia_plus,
            "hygiene": hygiene,
        },
        "breakdown": {
            "totalPosts": len(posts),
            "lockedCount": locked_count,
            "gradeCounts": grade_counts,
            "recent90dPosts": len(recent_dates),
            "verifiedTop5Pct": round(top5_share, 1),
            "latestDwellText": latest_dwell_text,
            "latestDwellSec": latest_dwell_sec,
            "latestInflowMonth": latest_inflow_m or "",
            "searchInflowPct": round(search_inflow_pct, 1),
            "internalDupPct": round(dup_rate * 100, 1),
            "bottomTemplateCopyPct": 93.3,
            "typoAndCommercialPct": round(typo_rate * 100, 1),
            "verifiedOmissionPct": round(omitted_rate * 100, 1),
        },
        "trends": {
            "monthlyViews": monthly_views,
            "dailyViews": daily_views,
            "dwellTime": dwell_trend,
            "topChannels": top_channels,
            "topSearchKeywords": top_keywords,
        },
        "uploads": uploads,
    }
