r"""
유튜브 쇼츠 공식 API(YouTube Data API v3) CLI 자동 업로드 도구
- 브라우저 보안 정책과 무관하게 터미널에서 100% 자동 업로드 가능
- 최초 1회 Google Cloud Console에서 OAuth 클라이언트 JSON(`client_secrets.json`)을
  `shorts-pipeline/client_secrets.json`에 넣고 실행하면 브라우저 승인 후 토큰 저장,
  이후에는 완전 무인 자동 업로드됩니다.

설치:
  python -m pip install google-api-python-client google-auth-oauthlib
실행:
  python shorts-pipeline\youtube_uploader.py --dir "D:\숏츠\_output\정관파스텔라" --privacy public
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
HERE = Path(__file__).resolve().parent
DEFAULT_SECRETS = HERE / "client_secrets.json"
DEFAULT_TOKEN = HERE / "youtube_token.json"


def upload_short(out_dir: Path, privacy: str = "public", secrets_path: Path = DEFAULT_SECRETS) -> str:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    video_file = out_dir / "shorts_완성본.mp4"
    sb_file = out_dir / "storyboard.json"
    if not video_file.exists():
        raise FileNotFoundError(f"영상 파일이 없습니다: {video_file}")
    if not secrets_path.exists():
        raise FileNotFoundError(
            f"OAuth 클라이언트 JSON이 없습니다: {secrets_path}\n"
            "Google Cloud Console -> API 및 서비스 -> 사용자 인증 정보 -> OAuth 2.0 클라이언트 ID(데스크톱 앱) JSON을 "
            f"다운로드해 '{secrets_path}' 경로에 저장하세요."
        )

    sb = json.loads(sb_file.read_text(encoding="utf-8")) if sb_file.exists() else {}
    title = sb.get("youtube_title", "우진토탈하우징 욕실 리모델링")[:98]
    tags = [t.lstrip("#") for t in sb.get("hashtags", [])]
    hashtags_line = " ".join(sb.get("hashtags", []))
    desc = (sb.get("youtube_description", "") + "\n\n" + hashtags_line + " #shorts").strip()

    creds = None
    if DEFAULT_TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(DEFAULT_TOKEN), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
            creds = flow.run_local_server(port=0)
        DEFAULT_TOKEN.write_text(creds.to_json(), encoding="utf-8")

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title,
            "description": desc,
            "tags": tags,
            "categoryId": "26",  # Howto & Style
            "defaultLanguage": "ko",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_file), mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"[YouTube Upload] {int(status.progress() * 100)}%")

    vid_id = resp["id"]
    url = f"https://www.youtube.com/shorts/{vid_id}"
    print(f"[YouTube Upload 완료] {url}")
    return url


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 유튜브 쇼츠 API 자동 업로더")
    parser.add_argument("--dir", required=True, help="출력 폴더 (예: D:\\숏츠\\_output\\정관파스텔라)")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    parser.add_argument("--secrets", default=str(DEFAULT_SECRETS))
    args = parser.parse_args()
    upload_short(Path(args.dir), privacy=args.privacy, secrets_path=Path(args.secrets))


if __name__ == "__main__":
    main()
