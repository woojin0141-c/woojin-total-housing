"""
Token & API Cost Optimization Engine (v5.0 Week 1):
1. SHA-256 request deduplication cache (`ai_response_cache` SQLite table) -> 0 cost on duplicate clicks.
2. Monthly KRW Budget Circuit Breaker (`ai_token_usage_ledger`):
   - >= 15,000 KRW: automatically downgrade to Tier-1 light model (Claude Haiku 5.5 / Gemini Flash-Lite)
   - >= 20,000 KRW: hard circuit breaker -> `local_fallback` (0 KRW)
3. Static-Front Prompt Prefix builder (maximizes 90~95% prompt cache hit rates across Claude/GPT/Gemini).
4. Paragraph-level JSON Diff partial patcher (saves 80%+ output tokens vs full-article regeneration).
5. Gemini 4 one-off `cache_control={"mode": "off"}` helper (avoids 2027.01.12 1.25x cache write surcharge).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from core.db import get_conn, write_tx

KST = timezone(timedelta(hours=9))
USD_TO_KRW = 1450.0
BUDGET_WARN_KRW = 15000.0
BUDGET_HARD_CAP_KRW = 20000.0

# Reference 2026.12~2027.01 per-1M token USD pricing table
MODEL_PRICING_USD_PER_1M: Dict[str, Dict[str, float]] = {
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "cache_read": 0.01},
    "claude-sonnet-5-6": {"in": 2.00, "out": 10.00, "cache_read": 0.10},
    "gpt-6-luna": {"in": 0.10, "out": 0.50, "cache_read": 0.01},
    "gpt-6.2-sol": {"in": 1.75, "out": 10.00, "cache_read": 0.09},
    "gemini-3.5-flash-lite": {"in": 0.25, "out": 1.50, "cache_read": 0.025},
    "gemini-3.8-flash": {"in": 1.50, "out": 7.50, "cache_read": 0.15},
    "gemini-4-hydrogen": {"in": 1.50, "out": 7.50, "cache_read": 0.15},
    "local_fallback": {"in": 0.0, "out": 0.0, "cache_read": 0.0},
}


def ensure_token_optimizer_tables(db_path: Optional[str] = None) -> None:
    with write_tx(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_response_cache (
                cache_key TEXT PRIMARY KEY,
                channel TEXT NOT NULL,
                model TEXT NOT NULL,
                response_json TEXT NOT NULL,
                hit_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_hit_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_token_usage_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month_ym TEXT NOT NULL,
                model TEXT NOT NULL,
                task TEXT NOT NULL,
                input_tokens INTEGER NOT NULL DEFAULT 0,
                cache_read_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                cost_usd REAL NOT NULL DEFAULT 0.0,
                cost_krw REAL NOT NULL DEFAULT 0.0,
                created_at TEXT NOT NULL
            );
            """
        )


def compute_request_cache_key(
    *,
    normalized_input: str,
    channel: str,
    style_version: str = "v3-deep",
    model: str = "auto",
) -> str:
    payload = f"{(channel or '').lower()}|{style_version}|{model}|{(normalized_input or '').strip()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def lookup_cached_response(cache_key: str, *, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    ensure_token_optimizer_tables(db_path)
    conn = get_conn(db_path)
    try:
        row = conn.execute("SELECT response_json, hit_count FROM ai_response_cache WHERE cache_key = ?", (cache_key,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        conn.execute(
            "UPDATE ai_response_cache SET hit_count = hit_count + 1, last_hit_at = ? WHERE cache_key = ?",
            (now_iso, cache_key),
        )
    try:
        data = json.loads(row["response_json"])
        if isinstance(data, dict):
            data["cacheHit"] = True
        return data
    except Exception:
        return None


def store_cached_response(
    cache_key: str,
    *,
    channel: str,
    model: str,
    response_obj: Dict[str, Any],
    db_path: Optional[str] = None,
) -> None:
    ensure_token_optimizer_tables(db_path)
    now_iso = datetime.now(KST).isoformat()
    with write_tx(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO ai_response_cache (cache_key, channel, model, response_json, hit_count, created_at, last_hit_at)
            VALUES (?, ?, ?, ?, 0, ?, ?)
            """,
            (cache_key, channel, model, json.dumps(response_obj, ensure_ascii=False), now_iso, now_iso),
        )


def estimate_cost_krw(
    model: str,
    *,
    input_tokens: int = 0,
    cache_read_tokens: int = 0,
    output_tokens: int = 0,
) -> Dict[str, float]:
    rates = MODEL_PRICING_USD_PER_1M.get(model) or MODEL_PRICING_USD_PER_1M["gemini-3.5-flash-lite"]
    uncached_in = max(0, int(input_tokens) - int(cache_read_tokens))
    usd = (
        (uncached_in / 1_000_000.0) * rates["in"]
        + (max(0, int(cache_read_tokens)) / 1_000_000.0) * rates["cache_read"]
        + (max(0, int(output_tokens)) / 1_000_000.0) * rates["out"]
    )
    return {"costUsd": round(usd, 6), "costKrw": round(usd * USD_TO_KRW, 2)}


def record_token_usage(
    *,
    model: str,
    task: str,
    input_tokens: int = 0,
    cache_read_tokens: int = 0,
    output_tokens: int = 0,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_token_optimizer_tables(db_path)
    now = datetime.now(KST)
    ym = now.strftime("%Y-%m")
    est = estimate_cost_krw(
        model,
        input_tokens=input_tokens,
        cache_read_tokens=cache_read_tokens,
        output_tokens=output_tokens,
    )
    with write_tx(db_path) as conn:
        conn.execute(
            """
            INSERT INTO ai_token_usage_ledger
              (month_ym, model, task, input_tokens, cache_read_tokens, output_tokens, cost_usd, cost_krw, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ym, model, task, int(input_tokens), int(cache_read_tokens), int(output_tokens), est["costUsd"], est["costKrw"], now.isoformat()),
        )
    return {"ok": True, "month": ym, **est}


def get_monthly_budget_status(
    *,
    month_ym: Optional[str] = None,
    warn_krw: float = BUDGET_WARN_KRW,
    hard_cap_krw: float = BUDGET_HARD_CAP_KRW,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    ensure_token_optimizer_tables(db_path)
    ym = month_ym or datetime.now(KST).strftime("%Y-%m")
    conn = get_conn(db_path)
    try:
        row = conn.execute(
            """
            SELECT
              COALESCE(SUM(input_tokens), 0) AS total_in,
              COALESCE(SUM(cache_read_tokens), 0) AS total_cache_read,
              COALESCE(SUM(output_tokens), 0) AS total_out,
              COALESCE(SUM(cost_usd), 0.0) AS total_usd,
              COALESCE(SUM(cost_krw), 0.0) AS total_krw,
              COUNT(*) AS call_count
            FROM ai_token_usage_ledger
            WHERE month_ym = ?
            """,
            (ym,),
        ).fetchone()
        cache_hits = conn.execute("SELECT COALESCE(SUM(hit_count), 0) FROM ai_response_cache").fetchone()[0]
    finally:
        conn.close()

    total_in = int(row["total_in"] or 0)
    total_cache = int(row["total_cache_read"] or 0)
    total_krw = round(float(row["total_krw"] or 0.0), 1)
    cache_hit_pct = round(100.0 * total_cache / max(1, total_in), 1) if total_in > 0 else 0.0

    if total_krw >= hard_cap_krw:
        routing_tier = "local_fallback"
        circuit_state = "HARD_CAP_OPEN"
    elif total_krw >= warn_krw:
        routing_tier = "tier1_light"
        circuit_state = "WARN_DOWNGRADED"
    else:
        routing_tier = "normal"
        circuit_state = "HEALTHY"

    return {
        "ok": True,
        "month": ym,
        "callCount": int(row["call_count"] or 0),
        "inputTokens": total_in,
        "cacheReadTokens": total_cache,
        "outputTokens": int(row["total_out"] or 0),
        "promptCacheHitPct": cache_hit_pct,
        "exactHashCacheHits": int(cache_hits or 0),
        "costUsd": round(float(row["total_usd"] or 0.0), 4),
        "costKrw": total_krw,
        "warnCapKrw": warn_krw,
        "hardCapKrw": hard_cap_krw,
        "routingTier": routing_tier,
        "circuitState": circuit_state,
    }


def apply_paragraph_diff_patches(original_text: str, patches: List[Dict[str, Any]]) -> str:
    """
    Paragraph-level JSON Diff partial revision:
    Replaces ONLY the targeted paragraph indices (`p_id`) instead of regenerating the full 2,500-char article.
    """
    raw = str(original_text or "").replace("\r\n", "\n").replace("\r", "\n")
    paras = [p.strip() for p in raw.split("\n\n") if p.strip()]
    for patch in patches or []:
        try:
            pid = int(patch.get("p_id"))
        except (TypeError, ValueError):
            continue
        new_text = str(patch.get("replacement") or "").strip()
        if 0 <= pid < len(paras) and new_text:
            paras[pid] = new_text
    return "\n\n".join(paras)


def build_static_front_prompt(static_rules: str, dynamic_context: str, *, is_one_off_gemini4: bool = False) -> Dict[str, Any]:
    """
    Enforces Static-Front / Dynamic-Back ordering so prefix caches hit at 90~95% discount.
    Sets `cache_control={"mode": "off"}` for one-off Gemini 4 calls (avoids 2027.01.12 1.25x cache write surcharge).
    """
    return {
        "staticPrefix": (static_rules or "").strip(),
        "dynamicSuffix": (dynamic_context or "").strip(),
        "cacheControl": {"mode": "off"} if is_one_off_gemini4 else {"mode": "ephemeral"},
    }
