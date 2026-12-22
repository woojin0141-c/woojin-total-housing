r"""
인스타그램 릴스(@insil_van) 감성·편집 스타일 멀티모달 자동 학습기
- @insil_van 에 이미 업로드된 릴스 영상 URL들과 메타데이터를 입력받아
  yt-dlp(또는 브라우저 수집 메타데이터) + Gemini 멀티모달 영상 분석으로
  우리 채널만의 인스타 감성 DNA(색감, 컷 템포, 자막 폰트·여백, 음악/내레이션 비중, 캡션·해시태그 톤)를 추출합니다.
- 결과물:
  1) shorts-pipeline/instagram_playbook.json (인스타 릴스 제작 파이프라인 자동 주입용)
  2) D:\숏츠\인스타그램_감성분석리포트.md (사람이 바로 보는 리포트)
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
import imageio_ffmpeg
import yt_dlp

HERE = Path(__file__).resolve().parent
PLAYBOOK_OUT = HERE / "instagram_playbook.json"
REPORT_OUT = Path(r"D:\숏츠\인스타그램_감성분석리포트.md")


def load_env() -> None:
    for p in [HERE / ".env", HERE.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def _parse_json(txt: str) -> dict[str, Any]:
    s = txt.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, flags=re.DOTALL)
    if m:
        s = m.group(1)
    else:
        i, j = s.find("{"), s.rfind("}")
        if i != -1 and j != -1:
            s = s[i : j + 1]
    return json.loads(s)


def download_reel(url: str, out_dir: Path, slug: str) -> Path | None:
    """Download an Instagram Reel (public or via local Chrome cookies if needed)."""
    base_opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "b[ext=mp4]/bv*[ext=mp4]+ba[ext=m4a]/b",
        "merge_output_format": "mp4",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "outtmpl": str(out_dir / f"{slug}.%(ext)s"),
        "max_filesize": 30 * 1024 * 1024,
    }
    # Try public download first (no cookies needed for public business Reels)
    for extra in [{}, {"cookiesfrombrowser": ("chrome",)}]:
        opts = {**base_opts, **extra}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            for p in out_dir.glob(f"{slug}.*"):
                if p.suffix.lower() in {".mp4", ".webm", ".mkv"} and p.stat().st_size > 15_000:
                    return p
        except Exception as e:
            print(f"[Reel DL] {slug} attempt failed: {str(e)[:120]}")
    return None


def analyze_reel_video(client: genai.Client, video_path: Path, meta: dict[str, Any]) -> dict[str, Any] | None:
    prompt = f"""당신은 한국 하이엔드 인테리어 인스타그램 릴스 디렉터입니다.
이 영상은 우진토탈하우징 공식 인스타그램(@insil_van)에 실제로 올라간 릴스입니다.
메타데이터: {json.dumps(meta, ensure_ascii=False)}

영상을 직접 보고 아래 항목을 정밀 분석해 순수 JSON으로만 반환하세요:
{{
  "aesthetic_mood": "전체 감성 무드 (예: 미니멀 웜톤, 감성 브이로그, 매거진 룩북, 시네마틱 쇼룸 등)",
  "opening_0_3s": "첫 3초 화면 연출 및 시선 고정 방식",
  "avg_cut_sec": 2.2,
  "camera_motion": "카메라 무빙 패턴 (슬로우 팬, 줌인, 손떨림 없는 짐벌 워크스루, 비포애프터 전환 등)",
  "subtitle_design": "자막 유무, 폰트 톤(얇은 감성 고딕/명조/미니멀 영문 병기 등), 크기, 위치, 색상 특징",
  "audio_style": "음성(내레이션/무음/ASMR) vs 배경음악(재즈/팝/로파이/감성 피아노) 비중과 분위기",
  "color_grade": "색감 톤 (따뜻한 아이보리, 저채도 필름, 하이컨트라스트 등)",
  "what_worked": "인스타 유저들이 저장/좋아요를 누를 만한 매력 포인트",
  "improve_for_next": "유튜브 쇼츠와 차별화하면서 릴스 조회수를 더 높일 보완 포인트"
}}"""

    video_bytes = video_path.read_bytes()
    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=[types.Part.from_bytes(data=video_bytes, mime_type="video/mp4"), prompt],
                config=types.GenerateContentConfig(temperature=0.3, response_mime_type="application/json"),
            )
            return {**meta, "video_analysis": _parse_json(resp.text)}
        except Exception as e:
            print(f"[Reel Gemini] {meta.get('code')} ({mdl}) err: {str(e)[:120]}")
    return None


def synthesize_instagram_playbook(
    client: genai.Client,
    profile_info: dict[str, Any],
    analyzed_reels: list[dict[str, Any]],
) -> dict[str, Any]:
    prompt = f"""아래는 우진토탈하우징 공식 인스타그램(@insil_van)의 프로필과 기존 업로드된 릴스 영상들을 멀티모달 분석한 결과입니다.
유튜브 쇼츠(정보·어그로·큰 자막·빠른 설명 중심)와는 확실히 차별화된, **@insil_van만의 인스타그램 릴스 전용 감성 제작 플레이북 JSON**을 도출하세요. 순수 JSON만 반환하세요.

[프로필 정보]
{json.dumps(profile_info, ensure_ascii=False, indent=2)}

[분석된 기존 릴스]
{json.dumps(analyzed_reels, ensure_ascii=False, indent=2)}

[반환 JSON 스키마]
{{
  "updated_at": "{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
  "account": "@insil_van",
  "analyzed_count": {len(analyzed_reels)},
  "brand_aesthetic_dna": "기존 @insil_van 영상들에서 도출된 핵심 감성 DNA 요약 (2~3문장)",
  "youtube_vs_instagram_diff": [
    "유튜브 쇼츠 vs 인스타 릴스 핵심 차이 1 (자막 크기·여백)",
    "차이 2 (음성/음악 비중)",
    "차이 3 (카메라 호흡·색감·훅)"
  ],
  "recommended_reels_specs": {{
    "target_duration_sec": "20~35초",
    "avg_cut_sec": 2.0,
    "subtitle_style": "얇고 세련된 소형 중앙/하단 미니멀 자막 (큰 어그로 헤더·캐릭터 스티커 제거)",
    "font_recommendation": "Pretendard Regular/SemiBold 또는 감성 명조 + 영문 서브타이틀",
    "audio_direction": "음악 중심(감성 BGM 80%) 또는 아주 담백한 짧은 보이스오버/무나레이션 감성 자막",
    "color_mood": "따뜻한 필름/매거진 톤"
  }},
  "caption_formula": "인스타그램 본문 캡션 작성 공식 (감성 한 줄 훅 + 공간 포인트 불릿 + 저장/DM 문의 유도 + 해시태그 8~12개)",
  "recommended_hashtags": ["#부산인테리어", "#기장인테리어", "... 10~14개"],
  "top_performing_patterns": ["기존 영상 중 반응이 좋은 패턴 1", "패턴 2", "패턴 3"],
  "reels_prompt_injection": "인스타 릴스 자동 생성 파이프라인에 바로 주입할 5~7줄 핵심 감성 지침"
}}"""

    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.35, response_mime_type="application/json"),
            )
            pb = _parse_json(resp.text)
            pb["profile"] = profile_info
            pb["analyzed_reels"] = analyzed_reels
            return pb
        except Exception as e:
            print(f"[IG Playbook] {mdl} err: {e}")
    raise RuntimeError("인스타그램 감성 플레이북 생성 실패")


def write_report(pb: dict[str, Any], out_md: Path) -> None:
    specs = pb.get("recommended_reels_specs", {})
    lines = [
        "# 우진토탈하우징 인스타그램(@insil_van) 기존 영상 감성 분석 리포트",
        f"- **업데이트 일시**: {pb.get('updated_at', '')}",
        f"- **분석 대상**: {pb.get('account', '@insil_van')} ({pb.get('analyzed_count', 0)}편 정밀 분석)",
        "",
        "## 1. @insil_van 기존 영상 감성 DNA",
        pb.get("brand_aesthetic_dna", ""),
        "",
        "## 2. 유튜브 쇼츠 vs 인스타 릴스 차별화 기준",
    ]
    for d in pb.get("youtube_vs_instagram_diff", []):
        lines.append(f"- {d}")
    lines += [
        "",
        "## 3. 권장 인스타 릴스 제작 스펙",
        f"- **권장 길이**: {specs.get('target_duration_sec', '')}",
        f"- **평균 컷 간격**: {specs.get('avg_cut_sec', '')}초",
        f"- **자막 스타일**: {specs.get('subtitle_style', '')}",
        f"- **추천 폰트**: {specs.get('font_recommendation', '')}",
        f"- **오디오 방향**: {specs.get('audio_direction', '')}",
        f"- **색감 무드**: {specs.get('color_mood', '')}",
        "",
        "## 4. 기존 영상 분석 상세",
    ]
    for r in pb.get("analyzed_reels", []):
        va = r.get("video_analysis", {})
        lines.append(
            f"- **[{r.get('code', r.get('url', ''))}]({r.get('url', '')})** (조회수: {r.get('views', 'N/A')} · 좋아요: {r.get('likes', 'N/A')})\n"
            f"  - 무드: {va.get('aesthetic_mood', r.get('visual_notes', ''))}\n"
            f"  - 오디오: {va.get('audio_style', r.get('audio', ''))}\n"
            f"  - 자막: {va.get('subtitle_design', '')}\n"
            f"  - 강점: {va.get('what_worked', '')}"
        )
    lines += [
        "",
        "## 5. 인스타 캡션 & 해시태그 공식",
        pb.get("caption_formula", ""),
        "",
        " ".join(pb.get("recommended_hashtags", [])),
        "",
        "## 6. 릴스 파이프라인 자동 주입 지침",
        "```text",
        pb.get("reels_prompt_injection", ""),
        "```",
    ]
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(description="@insil_van 인스타그램 릴스 멀티모달 감성 학습기")
    parser.add_argument("--input-json", required=True, help="수집된 @insil_van 프로필 및 릴스 메타데이터 JSON")
    parser.add_argument("--max-videos", type=int, default=6, help="실제 영상 다운로드·멀티모달 분석할 최대 릴스 수")
    args = parser.parse_args()

    raw = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    profile = raw.get("profile", {})
    reels = raw.get("reels", [])

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=60_000))
    tmp_dir = Path(tempfile.mkdtemp(prefix="woojin_ig_"))
    analyzed: list[dict[str, Any]] = []
    try:
        for idx, r in enumerate(reels[: args.max_videos]):
            url = r.get("url", "")
            code = r.get("code") or f"reel_{idx:02d}"
            print(f"[{idx+1}/{min(len(reels), args.max_videos)}] 다운로드 및 Gemini 멀티모달 분석: {url}")
            vp = download_reel(url, tmp_dir, code) if url else None
            if vp:
                res = analyze_reel_video(client, vp, r)
                if res:
                    analyzed.append(res)
                    print(f"      -> 무드: {res['video_analysis'].get('aesthetic_mood', '')[:60]}")
                    continue
            # If video couldn't be downloaded, preserve metadata/visual notes from browser inspection
            analyzed.append(r)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    pb = synthesize_instagram_playbook(client, profile, analyzed)
    PLAYBOOK_OUT.write_text(json.dumps(pb, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(pb, REPORT_OUT)
    print(f"\n[완료] 인스타그램 감성 플레이북 저장됨: {PLAYBOOK_OUT}")
    print(f"       감성 분석 리포트 저장됨: {REPORT_OUT}")


if __name__ == "__main__":
    main()
