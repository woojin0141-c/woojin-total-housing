r"""
우진토탈하우징 인스타그램 릴스 공식 Instagram Graph API (`media_publish`) 안전 업로더
=====================================================================================
SNS Automation Safety Rules v2026.12 (`.agents/rules/sns-upload-safety.md`) 100% 준수:
  1) 공식 Meta `Instagram Graph API` (`GET /{ig-user-id}/content_publishing_limit`,
     `POST /{ig-user-id}/media`, `GET /{creation_id}`, `POST /{ig-user-id}/media_publish`) 전용
     — 브라우저 RPA(Playwright/Selenium/CDP), 비공식 프라이빗 API, 비밀번호 로그인 영구 금지
  2) 발행 전 `content_publishing_limit?fields=quota_usage,config` 동적 조회 필수 (하드코딩 금지)
  3) 일일 안전 상한 1~2회 (절대 <5회), 연속 4~5시간 간격, 동일 소재 유튜브와 2~4시간 교차 시차,
     새벽 01:00~05:00 KST 차단, 14~21일 워밍업 + 프로페셔널 + 2FA 준비 게이트
  4) 사전 미디어·캡션 검수: 60초 이하, 음소거 차단, 검은 레터박스 차단, 타사 워터마크 차단,
     해시태그 3~5개(5개 초과 금지), 초반 125자 핵심 키워드, 중복 캡션/해시태그 차단, AI 고지 플래그
  5) API 에러 Circuit Breaker:
     - `9 / 2207042` -> 가장 오래된 24h 발행 만료 시까지 정지
     - `4 / 2207051` -> 60시간(48~72h) 하드 정지 + 10일간 25% 점진 복구
     - `25 / 2207050` -> 영구 Kill Switch (앱 직접 로그인 해결 필요)
     - `9007 / 2207027` -> 중단 사유 아님, 최대 5분간 `FINISHED` 폴링
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import requests
from dotenv import dotenv_values, load_dotenv

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sns_safety_guard import (
    DEFAULT_SITE_COOLDOWN_DAYS,
    DEFAULT_STATE_PATH,
    KST,
    REPORTS_ROOT,
    SafetyBlockError,
    assert_not_duplicate_upload,
    check_caption_variation_and_ymyl,
    check_duplicate_upload,
    compute_file_sha256,
    compute_safe_instagram_cross_time,
    enforce_hashtag_hygiene,
    handle_instagram_api_error,
    infer_project_slug,
    inspect_video_media_safety,
    load_safety_state,
    precheck_instagram_publish,
    record_instagram_publish_success,
    save_safety_state,
)

GRAPH_API_BASE = os.getenv("IG_GRAPH_API_BASE", "https://graph.facebook.com/v22.0").rstrip("/")
IG_QUEUE_PATH = REPORTS_ROOT / "ig_publish_queue.json"


def _load_ig_env(account: str = "insil_van") -> tuple[str, str, str]:
    """
    Load official Instagram Graph API credentials routed strictly by account name:
      - `woojin` / `woojin_totalhousing` / `우진토탈하우징` -> @dddd.toon (17841401941291738)
      - `insil_van` / `인실반` (default) -> @insil_van (17841473356926648)
    """
    shorts_vals = dotenv_values(HERE / ".env") if (HERE / ".env").exists() else {}
    studio_p = HERE.parent / "woojin-blog-studio" / ".env"
    studio_vals = dotenv_values(studio_p) if studio_p.exists() else {}
    for env_p in (HERE / ".env", HERE.parent / ".env", studio_p):
        if env_p.exists():
            load_dotenv(env_p, override=False)

    acct_norm = (account or "insil_van").strip().lower()
    if any(k in acct_norm for k in ("woojin", "우진", "total", "dddd", "툰")):
        raise SafetyBlockError(
            "[계정 분리 가드] 기존 @woojin_totalhousing 계정은 'DDDD 툰'으로 명칭 변경되어 "
            "별도 제어 대상입니다. 우진토탈하우징 자동 업로드는 @insil_van 전용으로만 실행합니다."
        )
    ig_user_id = str(
        shorts_vals.get("IG_USER_ID")
        or studio_vals.get("META_IG_BUSINESS_ID_INSILVAN")
        or os.getenv("IG_USER_ID")
        or ""
    ).strip()
    ig_token = str(
        shorts_vals.get("IG_ACCESS_TOKEN")
        or os.getenv("IG_ACCESS_TOKEN")
        or ""
    ).strip()
    public_base = (os.getenv("IG_PUBLIC_VIDEO_BASE_URL") or "").strip().rstrip("/")
    return ig_user_id, ig_token, public_base


def _extract_graph_error(resp_json: dict[str, Any], http_status: int) -> tuple[int, int | None, str]:
    err = resp_json.get("error") if isinstance(resp_json, dict) else None
    if isinstance(err, dict):
        code = int(err.get("code") or http_status or 0)
        sub = err.get("error_subcode")
        subcode = int(sub) if sub is not None else None
        msg = str(err.get("message") or "")
        return code, subcode, msg
    return http_status, None, str(resp_json)[:200]


def fetch_content_publishing_limit(
    ig_user_id: str,
    access_token: str,
    *,
    session: Any = None,
    timeout_sec: int = 20,
) -> dict[str, int]:
    """
    Dynamically query `GET /{ig-user-id}/content_publishing_limit?fields=quota_usage,config`
    before EVERY Instagram publish (never hardcode rolling 24h limits).
    """
    http = session or requests
    url = f"{GRAPH_API_BASE}/{ig_user_id}/content_publishing_limit"
    r = http.get(
        url,
        params={"fields": "quota_usage,config", "access_token": access_token},
        timeout=timeout_sec,
    )
    data = r.json()
    if r.status_code >= 400 or "error" in data:
        code, sub, msg = _extract_graph_error(data, r.status_code)
        raise SafetyBlockError(f"[Instagram 한도 조회 실패] code={code}/subcode={sub}: {msg}")

    entry = (data.get("data") or [{}])[0] if isinstance(data.get("data"), list) else data
    quota_usage = int(entry.get("quota_usage", 0))
    cfg = entry.get("config") or {}
    quota_total = int(cfg.get("quota_total", 50))
    return {"quota_usage": quota_usage, "quota_total": quota_total}


def publish_reel_via_graph_api(
    video_file: Path,
    caption_text: str,
    *,
    video_public_url: str | None = None,
    slug: str = "",
    account: str = "insil_van",
    is_ai_generated: bool = True,
    allow_duplicate: bool = False,
    cooldown_days: int = DEFAULT_SITE_COOLDOWN_DAYS,
    exclude_queue_id: str = "",
    state_path: Path = DEFAULT_STATE_PATH,
    ig_user_id: str | None = None,
    access_token: str | None = None,
    session: Any = None,
    poll_interval_sec: int = 60,
    max_wait_sec: int = 300,
) -> dict[str, Any]:
    """
    Publish an Instagram Reel strictly via official `Instagram Graph API` (`media_publish`)
    with full pre-checks, dynamic rolling quota lookup, container FINISHED polling, and Circuit Breaker.
    """
    env_uid, env_tok, env_pub_base = _load_ig_env(account=account)
    uid = (ig_user_id or env_uid).strip()
    tok = (access_token or env_tok).strip()
    if not uid or not tok:
        raise SafetyBlockError(
            "[Instagram Graph API 설정 필요] `IG_USER_ID` 및 `IG_ACCESS_TOKEN` 환경변수(.env)가 없습니다. "
            "(브라우저 RPA 폴백은 안전 규칙 제1조로 영구 금지됨)"
        )

    pub_url = (video_public_url or "").strip()
    if not pub_url and env_pub_base:
        pub_url = f"{env_pub_base}/{video_file.name}"
    if pub_url and not pub_url.startswith("https://"):
        raise SafetyBlockError(
            "[Instagram Graph API 공개 HTTPS URL 오류] `video_url`은 반드시 `https://`로 시작해야 합니다."
        )
    use_resumable = not bool(pub_url)

    # 1) Pre-upload media gate (<=60s, non-muted, NO black letterbox bars, NO third-party watermark)
    media_audit = inspect_video_media_safety(video_file, platform="instagram")

    # 2) Caption & hashtag hygiene (3~5 hashtags strict <=5, 125-char hook, no duplicate, no YMYL AI)
    state = load_safety_state(state_path)
    clean_caption, kept_tags = enforce_hashtag_hygiene(
        caption_text,
        platform="instagram",
        max_tags=5,
        require_shorts_tag=False,
    )
    check_caption_variation_and_ymyl(
        clean_caption,
        kept_tags,
        state["instagram"].get("recent_captions", []),
        state["instagram"].get("recent_hashtag_sets", []),
        platform="instagram",
        is_ai_persona=is_ai_generated,
    )

    # 2.5) Unified duplicate upload gate (Instagram Studio DB + Queues + Registry + SHA-256)
    eff_slug = infer_project_slug(slug=slug, video_path=video_file, title="", description=clean_caption)
    video_sha256 = compute_file_sha256(video_file)
    if not allow_duplicate:
        assert_not_duplicate_upload(
            platform="instagram",
            slug=eff_slug,
            video_path=video_file,
            title=clean_caption.splitlines()[0] if clean_caption else "",
            description=clean_caption,
            cooldown_days=cooldown_days,
            state=state,
            state_path=state_path,
            exclude_queue_id=exclude_queue_id,
            save_audit_on_block=True,
        )

    # 3) Dynamic rolling 24h limit API query + precheck gate
    http = session or requests
    limit_info = fetch_content_publishing_limit(uid, tok, session=http)
    precheck_instagram_publish(
        state,
        slug=slug or video_file.stem,
        live_quota_usage=limit_info["quota_usage"],
        live_quota_total=limit_info["quota_total"],
    )

    # 4) Step A: Create Reels Media Container (`POST /{ig-user-id}/media`)
    #    - If public HTTPS `video_url` is supplied -> standard URL pull
    #    - Otherwise -> official Meta Resumable Upload (`upload_type=resumable` -> `rupload.facebook.com`)
    create_payload: dict[str, Any] = {
        "media_type": "REELS",
        "caption": clean_caption,
        "share_to_feed": "true",
        "access_token": tok,
    }
    if use_resumable:
        create_payload["upload_type"] = "resumable"
    else:
        create_payload["video_url"] = pub_url
    if is_ai_generated:
        # Transparent AI disclosure flag (Rule Section 3 — never strip or hide)
        create_payload["is_ai_generated"] = "true"

    r_create = http.post(f"{GRAPH_API_BASE}/{uid}/media", data=create_payload, timeout=30)
    d_create = r_create.json()
    if r_create.status_code >= 400 or "error" in d_create:
        code, sub, msg = _extract_graph_error(d_create, r_create.status_code)
        decision = handle_instagram_api_error(state, code=code, subcode=sub, message=msg)
        save_safety_state(state, state_path)
        raise SafetyBlockError(
            f"[Instagram Container 생성 차단] action={decision['action']} | code={code}/subcode={sub}: {msg[:180]}"
        )

    creation_id = str(d_create.get("id") or "")
    if not creation_id:
        raise SafetyBlockError(f"[Instagram Container ID 누락] 응답: {str(d_create)[:160]}")

    # 4.5) Step A-2 (Resumable only): Stream raw MP4 bytes to Meta rupload endpoint
    if use_resumable:
        upload_uri = f"https://rupload.facebook.com/ig-api-upload/v22.0/{creation_id}"
        video_bytes = video_file.read_bytes()
        r_up = http.post(
            upload_uri,
            headers={
                "Authorization": f"OAuth {tok}",
                "offset": "0",
                "file_size": str(len(video_bytes)),
            },
            data=video_bytes,
            timeout=180,
        )
        d_up = r_up.json() if hasattr(r_up, "json") else {}
        if r_up.status_code >= 400 or (isinstance(d_up, dict) and "error" in d_up):
            code, sub, msg = _extract_graph_error(d_up if isinstance(d_up, dict) else {}, r_up.status_code)
            decision = handle_instagram_api_error(state, code=code, subcode=sub, message=msg)
            save_safety_state(state, state_path)
            raise SafetyBlockError(
                f"[Instagram Resumable 업로드 실패] action={decision['action']} | code={code}/subcode={sub}: {msg[:180]}"
            )

    # 5) Step B: Poll container status until `FINISHED` (max 5 min; 9007/2207027 is NOT a pause!)
    deadline = time.monotonic() + max_wait_sec
    while True:
        r_st = http.get(
            f"{GRAPH_API_BASE}/{creation_id}",
            params={"fields": "status_code,status", "access_token": tok},
            timeout=20,
        )
        d_st = r_st.json()
        if r_st.status_code >= 400 or "error" in d_st:
            code, sub, msg = _extract_graph_error(d_st, r_st.status_code)
            decision = handle_instagram_api_error(state, code=code, subcode=sub, message=msg)
            if decision["action"] == "poll_container_finished" and time.monotonic() < deadline:
                time.sleep(min(poll_interval_sec, max(1, int(deadline - time.monotonic()))))
                continue
            save_safety_state(state, state_path)
            raise SafetyBlockError(
                f"[Instagram Container 상태 오류] action={decision['action']} | code={code}/subcode={sub}: {msg[:180]}"
            )
        st_code = str(d_st.get("status_code") or "").upper()
        if st_code == "FINISHED":
            break
        if st_code in ("ERROR", "EXPIRED"):
            raise SafetyBlockError(f"[Instagram Container 처리 실패] status_code={st_code} | {d_st.get('status')}")
        if time.monotonic() >= deadline:
            raise SafetyBlockError(f"[Instagram Container 처리 타임아웃] {max_wait_sec}초 경과 (마지막 상태: {st_code})")
        time.sleep(min(poll_interval_sec, max(1, int(deadline - time.monotonic()))))

    # 6) Step C: Publish (`POST /{ig-user-id}/media_publish`) — retry poll on 9007/2207027 only
    pub_id = ""
    while True:
        r_pub = http.post(
            f"{GRAPH_API_BASE}/{uid}/media_publish",
            data={"creation_id": creation_id, "access_token": tok},
            timeout=30,
        )
        d_pub = r_pub.json()
        if r_pub.status_code >= 400 or "error" in d_pub:
            code, sub, msg = _extract_graph_error(d_pub, r_pub.status_code)
            decision = handle_instagram_api_error(state, code=code, subcode=sub, message=msg)
            if decision["action"] == "poll_container_finished" and time.monotonic() < deadline:
                time.sleep(min(poll_interval_sec, max(1, int(deadline - time.monotonic()))))
                continue
            save_safety_state(state, state_path)
            raise SafetyBlockError(
                f"[Instagram 발행 Circuit Breaker 중단] action={decision['action']} | code={code}/subcode={sub}: {msg[:180]}"
            )
        pub_id = str(d_pub.get("id") or "")
        break

    record_instagram_publish_success(
        state,
        slug=eff_slug or slug or video_file.stem,
        caption=clean_caption,
        hashtags=kept_tags,
        video_id=pub_id,
        video_sha256=video_sha256,
        file_name=video_file.name,
    )
    save_safety_state(state, state_path)

    return {
        "engine": "instagram_graph_api",
        "upload_mode": "resumable" if use_resumable else "video_url",
        "media_id": pub_id,
        "creation_id": creation_id,
        "url": f"https://www.instagram.com/insil_van/ (media_id={pub_id})",
        "is_ai_generated": bool(is_ai_generated),
        "hashtags": kept_tags,
        "quota_before": limit_info,
        "media_audit": media_audit,
    }


def enqueue_instagram_reel(
    *,
    video_file: Path,
    caption_text: str,
    slug: str,
    fmt: str,
    youtube_publish_kst: dt.datetime,
    is_ai_generated: bool = True,
    queue_path: Path = IG_QUEUE_PATH,
) -> dict[str, Any]:
    """
    Queue an Instagram Reel for deferred cross-platform publishing (+2~4h after YouTube,
    never simultaneous, never :00, never 01:00~05:00 KST).
    """
    target_kst = compute_safe_instagram_cross_time(youtube_publish_kst)
    clean_caption, kept_tags = enforce_hashtag_hygiene(caption_text, platform="instagram", max_tags=5)
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = json.loads(queue_path.read_text(encoding="utf-8")) if queue_path.exists() else []
    dup_chk = check_duplicate_upload(
        platform="instagram",
        slug=slug,
        video_path=video_file,
        title=clean_caption.splitlines()[0] if clean_caption else "",
        description=clean_caption,
        ig_queue_path=queue_path,
    )
    entry_id = f"igq_{dt.datetime.now().strftime('%Y%m%d%H%M%S')}_{slug[:18]}"
    entry = {
        "id": entry_id,
        "slug": slug,
        "format": fmt,
        "video_file": str(video_file),
        "caption": clean_caption,
        "hashtags": kept_tags,
        "is_ai_generated": bool(is_ai_generated),
        "youtube_publish_kst": youtube_publish_kst.isoformat(),
        "scheduled_ig_kst": target_kst.isoformat(),
        "scheduled_ig_utc": target_kst.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "blocked_duplicate" if dup_chk["blocked"] else "queued",
        "block_reason": dup_chk["reason"] if dup_chk["blocked"] else "",
    }
    items.append(entry)
    queue_path.write_text(json.dumps(items[-60:], ensure_ascii=False, indent=2), encoding="utf-8")
    if dup_chk["blocked"]:
        raise SafetyBlockError(f"[Instagram 중복 예약 차단] {dup_chk['reason']}")
    return entry


def process_instagram_queue(
    *,
    queue_path: Path = IG_QUEUE_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    now_utc: dt.datetime | None = None,
) -> list[dict[str, Any]]:
    """Publish queued Instagram Reels whose scheduled cross-platform time has arrived."""
    if not queue_path.exists():
        return []
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    items: list[dict[str, Any]] = json.loads(queue_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    for item in items:
        if item.get("status") not in ("queued", "pending"):
            continue
        due_raw = item.get("scheduled_ig_utc") or item.get("scheduled_ig_kst")
        if not due_raw:
            continue
        due = dt.datetime.fromisoformat(str(due_raw).replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        if now < due:
            continue
        vf_raw = item.get("video_file") or item.get("video") or ""
        if not vf_raw:
            continue
        try:
            res = publish_reel_via_graph_api(
                video_file=Path(vf_raw),
                caption_text=item["caption"],
                video_public_url=item.get("video_url") or None,
                slug=item["slug"],
                is_ai_generated=bool(item.get("is_ai_generated", True)),
                state_path=state_path,
                exclude_queue_id=str(item.get("id") or ""),
            )
            item["status"] = "published"
            item["published_at_utc"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            item["result"] = res
            results.append({"slug": item["slug"], "status": "published", "result": res})
        except Exception as e:
            err_s = str(e)[:220]
            item["last_error"] = err_s
            if "중복" in err_s:
                item["status"] = "blocked_duplicate"
                item["block_reason"] = err_s
                results.append({"slug": item["slug"], "status": "blocked_duplicate", "error": err_s})
                continue
            results.append({"slug": item["slug"], "status": "deferred", "error": err_s})
            break  # Stop immediately on circuit breaker / gap block — never hammer API
    queue_path.write_text(json.dumps(items[-60:], ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 인스타그램 공식 Graph API 릴스 업로더 (v2026.12)")
    parser.add_argument("--check-limit", action="store_true", help="현재 롤링 24h 발행 한도 동적 조회")
    parser.add_argument("--process-queue", action="store_true", help="예약 대기 중인 인스타 교차 발행 큐 처리")
    parser.add_argument("--confirm-account-ready", action="store_true", help="프로페셔널 계정·2FA·14일 이상 수동 워밍업 완료 등록")
    parser.add_argument("--warmup-days", type=int, default=21, help="수동 워밍업 일수 (14 이상 필요)")
    parser.add_argument("--video", default=None, help="로컬 MP4 경로 (사전 미디어 검수용)")
    parser.add_argument("--video-url", default=None, help="공개 HTTPS MP4 URL")
    parser.add_argument("--caption", default=None, help="릴스 캡션")
    parser.add_argument("--slug", default="", help="교차 시차 검수용 현장 slug")
    parser.add_argument("--no-ai-generated", action="store_true", help="AI 생성/변형 미포함 시 지정")
    args = parser.parse_args()

    if args.confirm_account_ready:
        st = load_safety_state()
        st["instagram"]["account_ready"] = {
            "professional_account": True,
            "two_fa_enabled": True,
            "manual_warmup_days": max(0, args.warmup_days),
        }
        save_safety_state(st)
        print(f"[완료] Instagram 계정 준비 상태 저장: {st['instagram']['account_ready']}")
        return

    if args.check_limit:
        uid, tok, _ = _load_ig_env()
        if not uid or not tok:
            raise SystemExit("IG_USER_ID / IG_ACCESS_TOKEN 환경변수를 먼저 설정하세요.")
        print(json.dumps(fetch_content_publishing_limit(uid, tok), ensure_ascii=False, indent=2))
        return

    if args.process_queue:
        res = process_instagram_queue()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.video and args.caption:
        res = publish_reel_via_graph_api(
            video_file=Path(args.video),
            caption_text=args.caption,
            video_public_url=args.video_url,
            slug=args.slug,
            is_ai_generated=not args.no_ai_generated,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
