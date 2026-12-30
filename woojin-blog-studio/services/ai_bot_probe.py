"""
AI Bot Live Probe Service (STEP 1-4)
- Probes live deployed Woojin homepage endpoints with 8 major AI/search User-Agents
  and checks HTTP 200 status + Cloudflare challenge (`cf-mitigated`) headers.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

import httpx

KST = timezone(timedelta(hours=9))
DEFAULT_BASE_URL = "https://woojin-total-housing.pages.dev"

AI_BOT_USER_AGENTS: List[Dict[str, str]] = [
    {"name": "OAI-SearchBot", "ua": "Mozilla/5.0 (compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)"},
    {"name": "GPTBot", "ua": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot"},
    {"name": "Claude-SearchBot", "ua": "Mozilla/5.0 (compatible; Claude-SearchBot/1.0; +https://anthropic.com)"},
    {"name": "ClaudeBot", "ua": "Mozilla/5.0 (compatible; ClaudeBot/1.0; +https://anthropic.com)"},
    {"name": "PerplexityBot", "ua": "Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)"},
    {"name": "meta-webindexer/1.1", "ua": "meta-webindexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)"},
    {"name": "Googlebot", "ua": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"},
    {"name": "Yeti", "ua": "Mozilla/5.0 (compatible; Yeti/1.1; +https://naver.me/spd)"},
]

META_MUSE_EXTRA_BOTS: List[Dict[str, str]] = [
    {"name": "Meta-ExternalFetcher", "ua": "Meta-ExternalFetcher/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)"},
    {"name": "HatchFeed/1.0", "ua": "HatchFeed/1.0"},
    {"name": "facebookexternalhit", "ua": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"},
]

PROBE_PATHS: List[str] = [
    "/",
    "/llms.txt",
    "/llms-full.txt",
    "/sitemap-index.xml",
    "/estimate",
    "/guides",
]


def probe_ai_bots(
    *,
    base_url: str = DEFAULT_BASE_URL,
    paths: Optional[List[str]] = None,
    bots: Optional[List[Dict[str, str]]] = None,
    include_meta_muse: bool = False,
    timeout_s: float = 6.0,
    http_get: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Run live HTTP GET probes across 8 (or 11 with Meta Muse) AI/search bots x target paths."""
    root = base_url.rstrip("/")
    target_paths = paths or list(PROBE_PATHS)
    if bots is not None:
        target_bots = bots
    elif include_meta_muse:
        target_bots = list(AI_BOT_USER_AGENTS) + list(META_MUSE_EXTRA_BOTS)
    else:
        target_bots = list(AI_BOT_USER_AGENTS)

    def _check_one(bot: Dict[str, str], path: str) -> Dict[str, Any]:
        url = f"{root}{path}"
        headers = {"User-Agent": bot["ua"]}
        try:
            if http_get is not None:
                resp = http_get(url, headers=headers, timeout=timeout_s)
            else:
                with httpx.Client(http1=True, http2=False, follow_redirects=True, timeout=timeout_s) as client:
                    resp = client.get(url, headers=headers)
            status_code = int(getattr(resp, "status_code", 0) or 0)
            resp_headers = getattr(resp, "headers", {}) or {}
            cf_mitigated = str(resp_headers.get("cf-mitigated") or resp_headers.get("CF-Mitigated") or "").strip()
            ok = status_code == 200 and not cf_mitigated
            return {
                "bot": bot["name"],
                "path": path,
                "url": url,
                "statusCode": status_code,
                "cfMitigated": cf_mitigated,
                "ok": ok,
                "error": "" if ok else (f"cf-mitigated={cf_mitigated}" if cf_mitigated else f"HTTP {status_code}"),
            }
        except Exception as exc:
            return {
                "bot": bot["name"],
                "path": path,
                "url": url,
                "statusCode": 0,
                "cfMitigated": "",
                "ok": False,
                "error": str(exc)[:180],
            }

    tasks = [(b, p) for b in target_bots for p in target_paths]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda pair: _check_one(pair[0], pair[1]), tasks))

    by_bot: List[Dict[str, Any]] = []
    for bot in target_bots:
        b_rows = [r for r in results if r["bot"] == bot["name"]]
        passed = sum(1 for r in b_rows if r["ok"])
        mitigated = sum(1 for r in b_rows if r["cfMitigated"])
        by_bot.append({
            "bot": bot["name"],
            "passed": passed,
            "total": len(b_rows),
            "allOk": passed == len(b_rows),
            "cfMitigatedCount": mitigated,
            "paths": b_rows,
        })

    total_checks = len(results)
    total_passed = sum(1 for r in results if r["ok"])
    return {
        "ok": total_passed == total_checks,
        "checkedAt": datetime.now(KST).isoformat(),
        "baseUrl": root,
        "totalChecks": total_checks,
        "passedChecks": total_passed,
        "botCount": len(target_bots),
        "pathCount": len(target_paths),
        "bots": by_bot,
    }
