"""
우진토탈하우징 통합관리센터 v4.2 — `.env` 자동 감지 멀티 AI 엔진 어댑터 (Gemini · Claude · GPT).

핵심 원칙:
1. `.env` 파일에서 유효한 키가 들어 있는 엔진만 자동 활성화(`enabled=True`).
   빈 값·공백·플레이스홀더(`your_key_here`, `replace_me` 등)는 자동 비활성화.
2. API 키 원문·접두어·마스킹 문자열은 어떤 응답·로그에도 절대 노출하지 않음.
3. Gemini는 공식 `google-genai` SDK, Claude(Anthropic Messages API)와 GPT(OpenAI Chat Completions API)는
   추가 패키지 의존성 없이 `httpx` 공식 REST 호출로 구현해 패키지 미설치 시에도 서버 기동 100% 보장.
4. `engine="auto"` 작업별 최적 우선순위 + 장애/할당량 초과 시 무중단 연쇄 폴백 → 최종 `local_fallback`.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

import httpx
from dotenv import dotenv_values
from pydantic import BaseModel

from core.db import STUDIO_DIR

DEFAULT_GEMINI_MODEL = "gemini-helium"
DEFAULT_CLAUDE_MODEL = "claude-sonnet-5-6"
DEFAULT_OPENAI_MODEL = "gpt-4o"
DEPRECATED_GEMINI_PREFIXES = ("gemini-1.5", "gemini-2.0", "gemini-2.5", "gemini-4-argon")
DEPRECATED_CLAUDE_PREFIXES = ("claude-3", "claude-sonnet-4", "claude-opus-4", "claude-haiku-4")

PLACEHOLDER_PATTERNS = (
    "your_key",
    "your-key",
    "your_api_key",
    "replace_me",
    "changeme",
    "placeholder",
    "example",
    "sk-xxx",
    "insert_key",
    "<",
)

TASK_AUTO_PRIORITIES: Dict[str, List[str]] = {
    "blog_draft": ["claude", "gemini", "openai"],
    "polish_long": ["claude", "gemini", "openai"],
    "hooks": ["gemini", "openai", "claude"],
    "facebook_draft": ["gemini", "openai", "claude"],
    "instagram": ["gemini", "openai", "claude"],
    "youtube_shorts": ["gemini", "openai", "claude"],
    "youtube_longform": ["gemini", "openai", "claude"],
    "gbp": ["gemini", "openai", "claude"],
    "geo_brief": ["gemini", "claude", "openai"],
    "multi_channel": ["gemini", "claude", "openai"],
}

RECOMMENDED_FOR_MAP: Dict[str, List[str]] = {
    "gemini": ["유튜브·인스타·페이스북 후킹", "AI 검색(GEO)", "멀티채널 일괄 생성"],
    "claude": ["네이버 블로그 풀 초안 (장문)", "자연스러운 한국어 문체 다듬기"],
    "openai": ["숏폼 제목·카피 변주", "구조화 JSON 요약"],
}

try:
    from google import genai as _google_genai  # type: ignore
except Exception:  # pragma: no cover
    _google_genai = None


def _is_valid_api_key(val: Optional[str]) -> bool:
    s = (val or "").strip()
    if len(s) < 8:
        return False
    low = s.lower()
    if any(pat in low for pat in PLACEHOLDER_PATTERNS):
        return False
    return True


def _read_env_value(key: str, *, reload_dotenv: bool = False) -> str:
    """Read env var from process environment (respecting pytest monkeypatch.delenv).
    Only checks .env on disk when reload_dotenv=True outside pytest.
    """
    env_val = os.getenv(key)
    if env_val is not None:
        return env_val.strip()
    if reload_dotenv and not os.getenv("PYTEST_CURRENT_TEST"):
        env_path = os.path.join(STUDIO_DIR, ".env")
        if os.path.exists(env_path):
            try:
                vals = dotenv_values(env_path)
                v = vals.get(key)
                if v is not None:
                    return str(v).strip()
            except Exception:
                pass
    return ""


def reload_dotenv_if_runtime() -> None:
    """Refresh .env keys into os.environ during live server runtime (never during pytest)."""
    if os.getenv("PYTEST_CURRENT_TEST"):
        return
    env_path = os.path.join(STUDIO_DIR, ".env")
    if os.path.exists(env_path):
        try:
            for k, v in (dotenv_values(env_path) or {}).items():
                if k in ("GEMINI_API_KEY", "GEMINI_MODEL", "ANTHROPIC_API_KEY", "CLAUDE_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL") and v is not None:
                    os.environ[k] = str(v).strip()
        except Exception:
            pass


def resolve_engine_model(engine: str) -> str:
    eng = (engine or "gemini").strip().lower()
    if eng == "gemini":
        raw = _read_env_value("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        if any(raw.lower().startswith(p) for p in DEPRECATED_GEMINI_PREFIXES):
            return DEFAULT_GEMINI_MODEL
        return raw
    if eng == "claude":
        raw = _read_env_value("CLAUDE_MODEL") or DEFAULT_CLAUDE_MODEL
        if any(raw.lower().startswith(p) for p in DEPRECATED_CLAUDE_PREFIXES):
            return DEFAULT_CLAUDE_MODEL
        return raw
    if eng == "openai":
        return _read_env_value("OPENAI_MODEL") or DEFAULT_OPENAI_MODEL
    return "local_fallback"


def _get_engine_key(engine: str) -> str:
    eng = (engine or "").strip().lower()
    if eng == "gemini":
        return _read_env_value("GEMINI_API_KEY") or _read_env_value("GOOGLE_API_KEY")
    if eng == "claude":
        return _read_env_value("ANTHROPIC_API_KEY")
    if eng == "openai":
        return _read_env_value("OPENAI_API_KEY")
    return ""


# Runtime Circuit Breaker for degraded/expired API keys (401/403 -> 30m, 429 -> 5m)
_ENGINE_CIRCUIT: Dict[str, Dict[str, Any]] = {}


def reset_engine_circuit(engine: Optional[str] = None) -> None:
    if engine:
        _ENGINE_CIRCUIT.pop(engine.strip().lower(), None)
    else:
        _ENGINE_CIRCUIT.clear()


def _record_engine_failure(engine: str, err_msg: str) -> None:
    if os.getenv("PYTEST_CURRENT_TEST"):
        return
    eng = engine.strip().lower()
    low = (err_msg or "").lower()
    now = time.time()
    if any(code in low for code in ("401", "403", "invalid_api_key", "unauthorized", "authentication")):
        _ENGINE_CIRCUIT[eng] = {"status": "cooldown_auth", "until": now + 1800, "lastError": err_msg[:140]}
    elif any(code in low for code in ("429", "quota", "rate_limit", "resource_exhausted")):
        _ENGINE_CIRCUIT[eng] = {"status": "cooldown_quota", "until": now + 300, "lastError": err_msg[:140]}


def _record_engine_success(engine: str) -> None:
    _ENGINE_CIRCUIT.pop(engine.strip().lower(), None)


def _get_engine_circuit_status(engine: str) -> Dict[str, Any]:
    if os.getenv("PYTEST_CURRENT_TEST"):
        return {"circuitStatus": "healthy", "cooldownRemainingSec": 0, "lastError": ""}
    st = _ENGINE_CIRCUIT.get(engine.strip().lower())
    if not st:
        return {"circuitStatus": "healthy", "cooldownRemainingSec": 0, "lastError": ""}
    rem = int(st.get("until", 0) - time.time())
    if rem <= 0:
        _ENGINE_CIRCUIT.pop(engine.strip().lower(), None)
        return {"circuitStatus": "healthy", "cooldownRemainingSec": 0, "lastError": ""}
    return {"circuitStatus": st["status"], "cooldownRemainingSec": rem, "lastError": st.get("lastError", "")}


def get_engines_snapshot() -> Dict[str, Dict[str, Any]]:
    """Return safe, secret-free configuration & enablement status for all 3 AI engines."""
    reload_dotenv_if_runtime()
    g_key = _get_engine_key("gemini")
    c_key = _get_engine_key("claude")
    o_key = _get_engine_key("openai")

    g_conf = _is_valid_api_key(g_key)
    c_conf = _is_valid_api_key(c_key)
    o_conf = _is_valid_api_key(o_key)

    return {
        "gemini": {
            "engine": "gemini",
            "label": "Gemini",
            "envVar": "GEMINI_API_KEY",
            "configured": g_conf,
            "enabled": bool(g_conf and _google_genai is not None),
            "sdkAvailable": _google_genai is not None,
            "model": resolve_engine_model("gemini"),
            "recommended_for": RECOMMENDED_FOR_MAP["gemini"],
            **_get_engine_circuit_status("gemini"),
        },
        "claude": {
            "engine": "claude",
            "label": "Claude",
            "envVar": "ANTHROPIC_API_KEY",
            "configured": c_conf,
            "enabled": c_conf,
            "sdkAvailable": True,  # Direct official Anthropic REST via httpx
            "model": resolve_engine_model("claude"),
            "recommended_for": RECOMMENDED_FOR_MAP["claude"],
            **_get_engine_circuit_status("claude"),
        },
        "openai": {
            "engine": "openai",
            "label": "GPT",
            "envVar": "OPENAI_API_KEY",
            "configured": o_conf,
            "enabled": o_conf,
            "sdkAvailable": True,  # Direct official OpenAI REST via httpx
            "model": resolve_engine_model("openai"),
            "recommended_for": RECOMMENDED_FOR_MAP["openai"],
            **_get_engine_circuit_status("openai"),
        },
    }


def get_default_active_engine(task: str = "multi_channel") -> str:
    snap = get_engines_snapshot()
    order = TASK_AUTO_PRIORITIES.get(task, ["gemini", "claude", "openai"])
    for eng in order:
        if snap[eng]["enabled"] and snap[eng].get("circuitStatus", "healthy") == "healthy":
            return eng
    for eng in order:
        if snap[eng]["enabled"]:
            return eng
    return "local_fallback"


def build_engine_chain(requested_engine: str = "auto", task: str = "multi_channel") -> List[str]:
    """Build ordered list of enabled live engines (prioritizing healthy non-cooldown engines)."""
    req = (requested_engine or "auto").strip().lower()
    if req == "local_fallback":
        return []
    snap = get_engines_snapshot()
    base_order = list(TASK_AUTO_PRIORITIES.get(task, ["gemini", "claude", "openai"]))
    if req in ("gemini", "claude", "openai"):
        ordered = [req] + [e for e in base_order if e != req]
    else:
        ordered = base_order
    enabled = [e for e in ordered if snap[e]["enabled"]]
    healthy = [e for e in enabled if snap[e].get("circuitStatus", "healthy") == "healthy"]
    # If explicitly requested, still allow explicit retry; otherwise skip tripped 401/429 engines!
    if req in ("gemini", "claude", "openai"):
        return [req] + [e for e in healthy if e != req]
    return healthy or enabled


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.DOTALL).strip()
    # Extract outermost JSON object if surrounded by prose
    if not txt.startswith("{"):
        m = re.search(r"\{[\s\S]*\}", txt)
        if m:
            txt = m.group(0)
    return txt


def _invoke_gemini(
    *,
    api_key: str,
    model_name: str,
    system_instruction: str,
    prompt_text: str,
    schema_cls: Type[BaseModel],
    client_factory: Optional[Callable[[str], Any]] = None,
) -> BaseModel:
    if client_factory is not None:
        client = client_factory(api_key)
    else:
        if _google_genai is None:
            raise RuntimeError("google-genai SDK 미설치")
        client = _google_genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model=model_name,
        system_instruction=system_instruction,
        input=prompt_text,
        store=False,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": schema_cls.model_json_schema(),
        },
    )
    raw = _strip_json_fences(getattr(interaction, "output_text", None) or "")
    if not raw:
        raise RuntimeError("Gemini 응답이 비어 있습니다.")
    return schema_cls.model_validate_json(raw)


def _invoke_claude(
    *,
    api_key: str,
    model_name: str,
    system_instruction: str,
    prompt_text: str,
    schema_cls: Type[BaseModel],
    http_post: Optional[Callable[..., Any]] = None,
) -> BaseModel:
    schema_hint = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
    full_sys = (
        f"{system_instruction}\n\n"
        f"반드시 아래 JSON 스키마를 정확히 만족하는 순수 JSON 객체만 출력하세요(설명·코드펜스 금지):\n{schema_hint}"
    )
    payload = {
        "model": model_name,
        "max_tokens": 4096,
        "system": full_sys,
        "messages": [{"role": "user", "content": prompt_text}],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    if http_post is not None:
        res = http_post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=45.0)
    else:
        with httpx.Client(http2=False, timeout=45.0) as client:
            res = client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
    if res.status_code != 200:
        raise RuntimeError(f"Claude API HTTP {res.status_code}")
    data = res.json()
    blocks = data.get("content") or []
    raw_text = "".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict))
    raw = _strip_json_fences(raw_text)
    if not raw:
        raise RuntimeError("Claude 응답 텍스트가 비어 있습니다.")
    return schema_cls.model_validate_json(raw)


def _invoke_openai(
    *,
    api_key: str,
    model_name: str,
    system_instruction: str,
    prompt_text: str,
    schema_cls: Type[BaseModel],
    http_post: Optional[Callable[..., Any]] = None,
) -> BaseModel:
    schema_hint = json.dumps(schema_cls.model_json_schema(), ensure_ascii=False)
    full_sys = (
        f"{system_instruction}\n\n"
        f"반드시 아래 JSON 스키마를 정확히 만족하는 순수 JSON 객체만 출력하세요:\n{schema_hint}"
    )
    payload = {
        "model": model_name,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": full_sys},
            {"role": "user", "content": prompt_text},
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if http_post is not None:
        res = http_post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=45.0)
    else:
        with httpx.Client(http2=False, timeout=45.0) as client:
            res = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
    if res.status_code != 200:
        raise RuntimeError(f"OpenAI API HTTP {res.status_code}")
    data = res.json()
    choices = data.get("choices") or []
    raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "") if choices else ""
    raw = _strip_json_fences(raw_text)
    if not raw:
        raise RuntimeError("OpenAI 응답 텍스트가 비어 있습니다.")
    return schema_cls.model_validate_json(raw)


def call_multi_ai_structured(
    *,
    task: str,
    system_instruction: str,
    prompt_text: str,
    schema_cls: Type[BaseModel],
    requested_engine: str = "auto",
    gemini_client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Tuple[Optional[BaseModel], Dict[str, str]]:
    """
    Execute structured JSON generation with automatic routing and seamless chained fallback.
    Returns: (parsed_model_or_None, routing_meta)
    routing_meta = {requested_engine, used_engine, used_model, fallback_reason}
    """
    req = (requested_engine or "auto").strip().lower()
    if req not in ("auto", "gemini", "claude", "openai", "local_fallback"):
        req = "auto"

    chain = build_engine_chain(requested_engine=req, task=task)
    if not chain:
        reason = "사용자 지정 로컬 폴백" if req == "local_fallback" else "활성화된 외부 AI API 키 없음 (.env 확인)"
        return None, {
            "requested_engine": req,
            "used_engine": "local_fallback",
            "used_model": "local_fallback",
            "fallback_reason": reason,
        }

    errors: List[str] = []
    for eng in chain:
        key = _get_engine_key(eng)
        model_name = resolve_engine_model(eng)
        try:
            if eng == "gemini":
                parsed = _invoke_gemini(
                    api_key=key,
                    model_name=model_name,
                    system_instruction=system_instruction,
                    prompt_text=prompt_text,
                    schema_cls=schema_cls,
                    client_factory=gemini_client_factory,
                )
            elif eng == "claude":
                parsed = _invoke_claude(
                    api_key=key,
                    model_name=model_name,
                    system_instruction=system_instruction,
                    prompt_text=prompt_text,
                    schema_cls=schema_cls,
                    http_post=http_post,
                )
            else:
                parsed = _invoke_openai(
                    api_key=key,
                    model_name=model_name,
                    system_instruction=system_instruction,
                    prompt_text=prompt_text,
                    schema_cls=schema_cls,
                    http_post=http_post,
                )
            _record_engine_success(eng)
            fallback_reason = "; ".join(errors) if errors else ""
            return parsed, {
                "requested_engine": req,
                "used_engine": eng,
                "used_model": model_name,
                "fallback_reason": fallback_reason,
            }
        except Exception as exc:
            # Never include raw API keys in error messages
            msg = str(exc)[:180]
            if key:
                msg = msg.replace(key, "[REDACTED]")
            _record_engine_failure(eng, msg)
            errors.append(f"{eng}: {msg}")

    return None, {
        "requested_engine": req,
        "used_engine": "local_fallback",
        "used_model": "local_fallback",
        "fallback_reason": "; ".join(errors)[:300],
    }


def ping_ai_engines(
    engine: str = "all",
    *,
    gemini_client_factory: Optional[Callable[[str], Any]] = None,
    http_post: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Minimal-token live ping for a specific engine or all enabled engines."""
    snap = get_engines_snapshot()
    req = (engine or "all").strip().lower()
    targets = [req] if req in ("gemini", "claude", "openai") else ["gemini", "claude", "openai"]
    results: Dict[str, Dict[str, Any]] = {}

    for eng in targets:
        info = snap[eng]
        if not info["enabled"]:
            results[eng] = {
                "ok": False,
                "enabled": False,
                "model": info["model"],
                "latency_ms": 0,
                "reply": "",
                "error": f"{info['envVar']} 미설정",
            }
            continue
        key = _get_engine_key(eng)
        model_name = info["model"]
        t0 = time.perf_counter()
        try:
            if eng == "gemini":
                client = gemini_client_factory(key) if gemini_client_factory else _google_genai.Client(api_key=key)
                r = client.interactions.create(model=model_name, input="Reply with OK only.", store=False)
                reply = (getattr(r, "output_text", None) or "").strip()[:40] or "OK"
            elif eng == "claude":
                headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
                payload = {"model": model_name, "max_tokens": 16, "messages": [{"role": "user", "content": "Reply OK"}]}
                res = http_post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=15.0) if http_post else httpx.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=15.0)
                if res.status_code != 200:
                    raise RuntimeError(f"HTTP {res.status_code}")
                blocks = (res.json() or {}).get("content") or []
                reply = "".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict)).strip()[:40] or "OK"
            else:
                headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
                payload = {"model": model_name, "max_tokens": 16, "messages": [{"role": "user", "content": "Reply OK"}]}
                res = http_post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=15.0) if http_post else httpx.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=15.0)
                if res.status_code != 200:
                    raise RuntimeError(f"HTTP {res.status_code}")
                choices = (res.json() or {}).get("choices") or []
                reply = str(((choices[0] or {}).get("message") or {}).get("content") or "").strip()[:40] or "OK"
            _record_engine_success(eng)
            results[eng] = {
                "ok": True,
                "enabled": True,
                "model": model_name,
                "latency_ms": int(round((time.perf_counter() - t0) * 1000)),
                "reply": reply,
                "error": "",
            }
        except Exception as exc:
            err = str(exc)[:180]
            if key:
                err = err.replace(key, "[REDACTED]")
            _record_engine_failure(eng, err)
            results[eng] = {
                "ok": False,
                "enabled": True,
                "model": model_name,
                "latency_ms": int(round((time.perf_counter() - t0) * 1000)),
                "reply": "",
                "error": err,
            }

    any_ok = any(v["ok"] for v in results.values())
    primary = next((v for v in results.values() if v["ok"]), next(iter(results.values())))
    return {
        "ok": any_ok,
        "mode": "gemini_live" if any_ok else "local_fallback",
        "model": primary.get("model", ""),
        "latency_ms": primary.get("latency_ms", 0),
        "reply": primary.get("reply", ""),
        "error": "" if any_ok else primary.get("error", ""),
        "results": results,
    }
