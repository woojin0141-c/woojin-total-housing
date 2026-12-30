"""
System-wide Connectivity, Route Parity & Logic Integrity Guard Tests:
1. Every `/api/...` call across static/*.js, static/index.html, and woojin-chrome-bridge/*.js
   must match a registered FastAPI route (zero dead frontend links / 404s).
2. Every inline event handler in static/index.html must resolve to a defined JS function.
3. Chrome MV3 extension origin (`chrome-extension://[a-z]{32}`) is allowed by CORS while
   arbitrary public origins (`https://evil.example`) remain strictly blocked.
4. `wizard_panel.js` attaches `X-Studio-Token` header on mutation calls.
5. `app.py` startup banner does not print double `vv` version prefix.
6. `woojin-chrome-bridge/manifest.json` stays Chrome 2026 LNA compliant (no `<all_urls>` or `*://*/*`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent


def _collect_all_fastapi_routes():
    import app as studio_app

    routers = [
        studio_app.sns_router,
        studio_app.control_center_router,
        studio_app.ai_hybrid_router,
        studio_app.shorts_router,
        studio_app.editor_bridge_router,
        studio_app.wizard_router,
        studio_app.publish_control_router,
        studio_app.v5_platform_router,
    ]
    routes = []
    for r in studio_app.app.routes:
        p = getattr(r, "path", None)
        if p:
            routes.append(p)
    for rt in routers:
        for r in rt.routes:
            p = getattr(r, "path", None)
            if p:
                routes.append(p)
    return routes


def test_zero_broken_frontend_or_extension_api_routes():
    routes = _collect_all_fastapi_routes()
    assert len(routes) >= 170

    def match_route(call_path: str) -> bool:
        clean = call_path.split("?")[0].rstrip("/") or "/"
        for rpath in routes:
            rp = rpath.rstrip("/") or "/"
            pattern = "^" + re.sub(r"\{[^}]+\}", "[^/]+", rp) + "$"
            if re.match(pattern, clean):
                return True
        return False

    scan_targets = (
        sorted((STUDIO_DIR / "static").glob("*.js"))
        + [STUDIO_DIR / "static" / "index.html"]
        + sorted((REPO_ROOT / "woojin-chrome-bridge").glob("*.js"))
    )
    unmatched = []
    for f in scan_targets:
        text = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"""['"`](/api/[^'"`\s]+)['"`]""", text):
            raw = m.group(1)
            clean_raw = raw.split("?")[0]
            if clean_raw.endswith("/") and len(clean_raw) > 5:
                if match_route(clean_raw + "X") or match_route(clean_raw):
                    continue
            norm = re.sub(r"\$\{[^}]+\}", "X", clean_raw)
            if not match_route(norm):
                unmatched.append(f"{f.name} -> {clean_raw}")

    assert unmatched == [], f"Broken frontend/extension API calls found: {unmatched}"


def test_zero_undefined_inline_handlers_in_index_html():
    index_html = (STUDIO_DIR / "static" / "index.html").read_text(encoding="utf-8")
    all_js = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (STUDIO_DIR / "static").glob("*.js"))
    defined = set(re.findall(r"(?:async\s+)?function\s+([a-zA-Z0-9_$]+)\s*\(", all_js))
    defined |= set(re.findall(r"window\.([a-zA-Z0-9_$]+)\s*=", all_js))
    defined |= set(re.findall(r"(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?\(", all_js))

    builtins = {"if", "return", "event", "confirm", "alert", "window", "document", "console", "click", "getElementById", "stopPropagation"}
    missing = set()
    for m in re.finditer(r'on(?:click|change|submit)\s*=\s*"([^"]+)"', index_html):
        for fm in re.finditer(r"\b([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\(", m.group(1)):
            fn = fm.group(1)
            if fn not in builtins and fn not in defined:
                missing.add(fn)
    assert missing == set(), f"Undefined inline HTML handlers: {sorted(missing)}"


def test_chrome_extension_cors_and_manifest_lna_compliance():
    from core.security import build_allowed_origins

    origins, regex = build_allowed_origins("192.168.0.10", "100.64.0.5", 8766)
    assert "*" not in origins
    assert re.match(regex, "chrome-extension://abcdefghijklmnopqrstuvwxyzabcdef") is not None
    assert re.match(regex, "http://127.0.0.1:8766") is not None
    assert re.match(regex, "https://evil.example") is None
    assert re.match(regex, "chrome-extension://SHORT") is None

    manifest = json.loads((REPO_ROOT / "woojin-chrome-bridge" / "manifest.json").read_text(encoding="utf-8"))
    host_perms = manifest.get("host_permissions") or []
    assert "<all_urls>" not in host_perms
    assert "*://*/*" not in host_perms
    assert "http://127.0.0.1:8766/*" in host_perms


def test_wizard_panel_auth_header_and_no_double_v_banner():
    wiz_js = (STUDIO_DIR / "static" / "wizard_panel.js").read_text(encoding="utf-8")
    assert "X-Studio-Token" in wiz_js
    assert "wizardAuthHeaders" in wiz_js

    app_py = (STUDIO_DIR / "app.py").read_text(encoding="utf-8")
    assert "통합관리센터 v{APP_VERSION}" not in app_py


def test_naver_smartstore_bcrypt_and_network_info_ready(tmp_path):
    from collectors.smartstore_commerce_api import compute_commerce_signature, get_smartstore_status
    from routers.v5_platform_router import _upsert_env_keys
    import bcrypt

    st = get_smartstore_status()
    assert st["bcryptReady"] is True

    salt = bcrypt.gensalt(rounds=4).decode("utf-8")
    sig = compute_commerce_signature("test_client_id", salt, timestamp_ms=1798640000000)
    assert sig["timestamp"] == 1798640000000
    assert len(sig["client_secret_sign"]) > 20

    # Verify _upsert_env_keys writes cleanly into isolated temp .env
    env_file = tmp_path / ".env"
    env_file.write_text("EXISTING=1\n", encoding="utf-8")
    _upsert_env_keys({"TEST_TMP_NAVER_KEY": "abc123"}, env_path=env_file)
    txt = env_file.read_text(encoding="utf-8")
    assert "EXISTING=1" in txt and "TEST_TMP_NAVER_KEY=abc123" in txt


def test_business_ssot_price_queue_youtube_and_ig_covers_parity():
    from services.launch_wizard import TOP4_SNS_QUEUE_SEED

    # 1. TOP4 SNS queue must use deployed JPEG covers (never .webp) for Instagram Graph API compatibility
    for item in TOP4_SNS_QUEUE_SEED:
        assert item["image_url"].endswith(".jpg") and "/images/ig-covers/" in item["image_url"]

    # 2. Control Center self-check must not check nonexistent `apiKeyConfigured` key on YouTubeCollector
    cc_src = (STUDIO_DIR / "routers" / "control_center_router.py").read_text(encoding="utf-8")
    assert 'yt_cfg.get("apiKeyConfigured")' not in cc_src
    assert "yt_cfg.get('apiKeyConfigured')" not in cc_src
    assert "dataApiConfigured" in cc_src

    # 3. estimate.astro 30s quick estimator MATRIX matches SSR table & estimate-matrix.json.ts
    est_astro = (REPO_ROOT / "src" / "pages" / "estimate.astro").read_text(encoding="utf-8")
    assert "약 4,300만 ~ 5,300만 원" in est_astro
    assert "약 3,650만 ~ 4,500만 원" not in est_astro
    assert "약 1,850만 ~ 2,550만 원" not in est_astro

    # 4. Every homepage project has a corresponding public/images/ig-covers/{slug}.jpg
    proj_dir = REPO_ROOT / "src" / "content" / "projects"
    ig_dir = REPO_ROOT / "public" / "images" / "ig-covers"
    missing_jpgs = [p.stem for p in proj_dir.glob("*.md") if not (ig_dir / f"{p.stem}.jpg").is_file()]
    assert missing_jpgs == [], f"Missing IG JPEG covers for projects: {missing_jpgs}"


