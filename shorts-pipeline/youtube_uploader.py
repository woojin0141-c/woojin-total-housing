r"""
유튜브 쇼츠 공식 API(YouTube Data API v3) CLI 자동 업로드 도구 (v2 확장판)
- 브라우저 원격 디버깅/보안 정책과 무관하게 터미널에서 100% 무인 자동 업로드 가능
- 지원 모드:
  1) v2 릴스/쇼츠 직접 업로드 (메타 텍스트 자동 파싱 + 첫 댓글 자동 등록):
     python shorts-pipeline\youtube_uploader.py --video "shorts-pipeline\output\insil_van_pastella_33py_v2\insil_van_pastella_33py_v2_bgm.mp4" --meta-file "shorts-pipeline\output\insil_van_pastella_33py_v2\youtube_shorts_v2_meta.txt" --privacy public
  2) 기존 pipeline.py 폴더 업로드:
     python shorts-pipeline\youtube_uploader.py --dir "D:\숏츠\_output\정관파스텔라" --privacy public
- OAuth 인증 파일 탐색 순서:
  1) --secrets 인자
  2) shorts-pipeline/client_secrets.json
  3) G:\내 드라이브\woojinhome\_shorts_handoff\client_secrets.json (사무실 PC·노트북 공용)
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
HERE = Path(__file__).resolve().parent
DEFAULT_SECRETS = HERE / "client_secrets.json"
DRIVE_SECRETS = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\client_secrets.json")
DEFAULT_TOKEN = HERE / "youtube_token.json"
DRIVE_TOKEN = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff\youtube_token.json")


def find_secrets_path(explicit: str | None = None) -> Path:
    candidates = [Path(explicit)] if explicit else []
    candidates += [DEFAULT_SECRETS, DRIVE_SECRETS]
    for p in candidates:
        if p and p.exists():
            return p
    raise FileNotFoundError(
        "YouTube OAuth 클라이언트 JSON(client_secrets.json)이 없습니다.\n"
        "1) Google Cloud Console -> API 및 서비스 -> 사용자 인증 정보 -> OAuth 2.0 클라이언트 ID(데스크톱 앱) JSON 다운로드\n"
        f"2) '{DEFAULT_SECRETS}' 또는 구글 드라이브 공용 폴더 '{DRIVE_SECRETS}'에 저장 후 다시 실행하세요."
    )


def parse_meta_txt(meta_path: Path) -> dict:
    raw = meta_path.read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    cur_key = None
    buf: list[str] = []
    for line in raw.splitlines():
        m = re.match(r"^\[(.+?)\]\s*$", line.strip())
        if m:
            if cur_key is not None:
                sections[cur_key] = "\n".join(buf).strip()
            cur_key = m.group(1)
            buf = []
        else:
            buf.append(line)
    if cur_key is not None:
        sections[cur_key] = "\n".join(buf).strip()

    def get_by_prefix(prefix: str) -> str:
        for k, v in sections.items():
            if prefix in k:
                return v
        return ""

    title = get_by_prefix("제목").splitlines()[0].strip() if get_by_prefix("제목") else "우진토탈하우징 욕실 리모델링 #shorts"
    desc = get_by_prefix("설명란")
    tags_raw = get_by_prefix("태그")
    tags = [t.strip().lstrip("#") for t in re.split(r"[,\n]+", tags_raw) if t.strip()]
    if not tags and desc:
        tags = [m.group(1) for m in re.finditer(r"#([가-힣a-zA-Z0-9_]+)", desc)]
    comment = get_by_prefix("고정 댓글")
    return {"title": title[:98], "description": desc, "tags": tags, "comment": comment}


def get_credentials(secrets_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_path = DEFAULT_TOKEN if DEFAULT_TOKEN.exists() else (DRIVE_TOKEN if DRIVE_TOKEN.exists() else DEFAULT_TOKEN)
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
            creds = flow.run_local_server(port=0)
        DEFAULT_TOKEN.write_text(creds.to_json(), encoding="utf-8")
        if DRIVE_TOKEN.parent.exists():
            DRIVE_TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def upload_video(
    video_file: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str = "public",
    comment_text: str = "",
    secrets_path: Path | None = None,
    publish_at: str | None = None,
) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    if not video_file.exists():
        raise FileNotFoundError(f"영상 파일이 없습니다: {video_file}")
    sec = find_secrets_path(str(secrets_path) if secrets_path else None)
    creds = get_credentials(sec)

    youtube = build("youtube", "v3", credentials=creds)
    status_obj: dict = {
        "privacyStatus": "private" if publish_at else privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at:
        status_obj["publishAt"] = publish_at
    body = {
        "snippet": {
            "title": title[:98],
            "description": description,
            "tags": tags[:30],
            "categoryId": "26",  # Howto & Style
            "defaultLanguage": "ko",
        },
        "status": status_obj,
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

    if comment_text.strip():
        try:
            youtube.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": vid_id,
                        "topLevelComment": {"snippet": {"textOriginal": comment_text.strip()}},
                    }
                },
            ).execute()
            print("[YouTube Comment 등록 완료] 스튜디오에서 '고정(Pin)'만 한 번 눌러주세요!")
        except Exception as e:
            print(f"[YouTube Comment 경고] 댓글 자동 등록 건너뜀: {e}")

    return url


def upload_short(out_dir: Path, privacy: str = "public", secrets_path: Path | None = None) -> str:
    video_file = out_dir / "shorts_완성본.mp4"
    sb_file = out_dir / "storyboard.json"
    sb = json.loads(sb_file.read_text(encoding="utf-8")) if sb_file.exists() else {}
    title = sb.get("youtube_title", "우진토탈하우징 욕실 리모델링")[:98]
    tags = [t.lstrip("#") for t in sb.get("hashtags", [])]
    hashtags_line = " ".join(sb.get("hashtags", []))
    desc = (sb.get("youtube_description", "") + "\n\n" + hashtags_line + " #shorts").strip()
    return upload_video(video_file, title, desc, tags, privacy=privacy, secrets_path=secrets_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="우진토탈하우징 유튜브 쇼츠 공식 API 자동 업로더 (v2)")
    parser.add_argument("--dir", default=None, help="기존 pipeline.py 출력 폴더")
    parser.add_argument("--video", default=None, help="직접 업로드할 MP4 경로")
    parser.add_argument("--meta-file", default=None, help="제목/설명/태그/고정댓글 텍스트 파일 경로")
    parser.add_argument("--title", default=None)
    parser.add_argument("--description", default=None)
    parser.add_argument("--tags", default=None, help="쉼표 구분 태그")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    parser.add_argument("--secrets", default=None)
    args = parser.parse_args()

    sec = Path(args.secrets) if args.secrets else None
    if args.video:
        meta = parse_meta_txt(Path(args.meta_file)) if args.meta_file else {"title": "", "description": "", "tags": [], "comment": ""}
        title = args.title or meta["title"] or "우진토탈하우징 욕실 리모델링 #shorts"
        desc = args.description or meta["description"]
        tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else meta["tags"]
        upload_video(Path(args.video), title, desc, tags, privacy=args.privacy, comment_text=meta.get("comment", ""), secrets_path=sec)
    elif args.dir:
        upload_short(Path(args.dir), privacy=args.privacy, secrets_path=sec)
    else:
        raise SystemExit("--video 또는 --dir 중 하나를 지정해 주세요.")


if __name__ == "__main__":
    main()
