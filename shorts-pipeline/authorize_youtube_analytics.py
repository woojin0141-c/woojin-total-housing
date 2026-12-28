r"""
우진토탈하우징(@인실반) YouTube Analytics + Reporting API OAuth 2.0 1클릭 개통 스크립트
=======================================================================================
- Google Cloud 프로젝트 `ai-news-497207`의 `youtube_client_secret.json`을 사용해
  채널 소유자 OAuth 2.0 인증을 1회 진행합니다.
- 요청 스코프 (비수익화 채널 403 방지: `yt-analytics-monetary.readonly` 절대 제외!):
  1) `https://www.googleapis.com/auth/youtube.upload`
  2) `https://www.googleapis.com/auth/youtube.force-ssl`
  3) `https://www.googleapis.com/auth/yt-analytics.readonly` (Analytics + Reporting API 공용)
- 인증 완료 시:
  1) `woojin-blog-studio/secrets/youtube_analytics_token.json` 및 `shorts-pipeline/youtube_token.json` 동시 저장
  2) YouTube Analytics API (`engagedViews`, `averageViewDuration`, `SHORTS_CONTENT_LINKS`) 즉시 테스트
  3) YouTube Reporting API (`channel_reach_basic_a1`, `channel_reach_combined_a1`) 잡 자동 생성 (첫 CSV 생성까지 최대 48시간)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = REPO_ROOT / "woojin-blog-studio"
SHORTS_DIR = REPO_ROOT / "shorts-pipeline"

SECRET_CANDIDATES = [
    STUDIO_DIR / "secrets" / "youtube_client_secret.json",
    SHORTS_DIR / "client_secrets.json",
    Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\client_secrets.json"),
]
ANALYTICS_TOKEN_PATH = STUDIO_DIR / "secrets" / "youtube_analytics_token.json"
UPLOADER_TOKEN_PATH = SHORTS_DIR / "youtube_token.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def find_client_secret() -> Path:
    for p in SECRET_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError(
        "youtube_client_secret.json을 찾을 수 없습니다. "
        f"확인 경로: {', '.join(str(p) for p in SECRET_CANDIDATES)}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="우진토탈하우징 YouTube Analytics & Reporting OAuth 개통")
    parser.add_argument("--no-browser", action="store_true", help="브라우저 자동 열기 없이 인증 URL만 콘솔 출력")
    parser.add_argument("--port", type=int, default=8799, help="로컬 OAuth 콜백 포트 (기본 8799)")
    args = parser.parse_args()

    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    secret_path = find_client_secret()
    print(f"[1/4] OAuth 클라이언트 확인: {secret_path}")
    print(f"      스코프: {', '.join(SCOPES)}")
    print("      (비수익화 채널 HTTP 403 방지를 위해 yt-analytics-monetary.readonly는 제외)")

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    creds = flow.run_local_server(
        port=args.port,
        open_browser=not args.no_browser,
        access_type="offline",
        prompt="consent",
    )

    token_json = creds.to_json()
    ANALYTICS_TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    ANALYTICS_TOKEN_PATH.write_text(token_json, encoding="utf-8")
    UPLOADER_TOKEN_PATH.write_text(token_json, encoding="utf-8")
    print(f"[2/4] 통합 OAuth 토큰 저장 완료:")
    print(f"      - {ANALYTICS_TOKEN_PATH}")
    print(f"      - {UPLOADER_TOKEN_PATH}")

    # 3) Verify YouTube Analytics API immediately
    today = dt.date.today().strftime("%Y-%m-%d")
    start_30d = (dt.date.today() - dt.timedelta(days=30)).strftime("%Y-%m-%d")
    try:
        yta = build("youtubeAnalytics", "v2", credentials=creds)
        res = yta.reports().query(
            ids="channel==MINE",
            startDate=start_30d,
            endDate=today,
            dimensions="video",
            metrics="engagedViews,views,averageViewDuration,averageViewPercentage,subscribersGained",
            maxResults=10,
            sort="-views",
        ).execute()
        rows = res.get("rows") or []
        print(f"[3/4] YouTube Analytics API 개통 성공! (최근 30일 영상 {len(rows)}건 실측 응답)")
        for r in rows[:5]:
            print(f"      video={r[0]} | engagedViews={r[1]} | views={r[2]} | avgDur={r[3]}s | avgPct={r[4]}%")

        res_sl = yta.reports().query(
            ids="channel==MINE",
            startDate=start_30d,
            endDate=today,
            dimensions="video",
            filters="insightTrafficSourceType==SHORTS_CONTENT_LINKS",
            metrics="views,estimatedMinutesWatched",
            maxResults=10,
            sort="-views",
        ).execute()
        print(f"      SHORTS_CONTENT_LINKS(쇼츠→롱폼 유입) 조회 성공: {len(res_sl.get('rows') or [])}건")
    except Exception as exc:
        print(f"[3/4 경고] YouTube Analytics API 조회 실패: {exc}")
        print("      -> Google Cloud Console(ai-news-497207)에서 'YouTube Analytics API' 사용 설정 여부를 확인하세요.")

    # 4) Ensure YouTube Reporting API jobs (channel_reach_basic_a1 & combined_a1)
    try:
        ytr = build("youtubereporting", "v1", credentials=creds)
        existing = {j.get("reportTypeId"): j.get("id") for j in (ytr.jobs().list().execute().get("jobs") or [])}
        for rtype in ("channel_reach_basic_a1", "channel_reach_combined_a1"):
            if rtype in existing:
                print(f"[4/4] YouTube Reporting 잡 기존 유지: {rtype} (jobId={existing[rtype]})")
            else:
                created = ytr.jobs().create(body={"reportTypeId": rtype, "name": f"woojin_{rtype}"}).execute()
                print(f"[4/4] YouTube Reporting 잡 신규 생성: {rtype} (jobId={created.get('id')}) -> 첫 CSV 생성까지 최대 48시간")
    except Exception as exc:
        print(f"[4/4 경고] YouTube Reporting API 잡 생성 실패: {exc}")
        print("      -> Google Cloud Console(ai-news-497207)에서 'YouTube Reporting API' 사용 설정 여부를 확인하세요.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
