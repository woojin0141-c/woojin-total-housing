"""
최근 유튜브 고조회수 인테리어 숏츠 자동 수집·분석·학습 엔진 (yt-dlp + Gemini 멀티모달)

작동 방식:
1. D:\숏츠\트렌드_레퍼런스.txt 의 유튜브 URL 또는 검색 키워드 기반으로 고조회수 쇼츠(<=75초) 탐색
2. 저용량 MP4(<=480p) 임시 다운로드 후 Gemini 멀티모달 영상 이해로 정밀 분석:
   - 첫 3초 훅(Hook) 공식 (시각/대사/자막)
   - 평균 컷 전환 주기(초) 및 리듬
   - 자막 폰트 톤·줄 수·키워드 컬러 강조·캐릭터/리액션 활용법
   - 음성 텐션·BGM·SFX 패턴 및 저장/구독 유도(CTA)
3. 분석 결과를 `shorts-pipeline/trend_playbook.json` 및 `D:\숏츠\트렌드_분석리포트.md`로 저장
4. `pipeline.py` 실행 시 최신 `trend_playbook.json`을 대본·자막·편집 규칙에 자동 반영!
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
import yt_dlp

HERE = Path(__file__).resolve().parent
PLAYBOOK_PATH = HERE / "trend_playbook.json"
DEFAULT_REF_LIST = Path(r"D:\숏츠\트렌드_레퍼런스.txt")
DEFAULT_REPORT_MD = Path(r"D:\숏츠\트렌드_분석리포트.md")

DEFAULT_QUERIES = [
    "욕실 리모델링 인테리어 #shorts",
    "조적욕조 호텔 욕실 #shorts",
    "인테리어실무반 욕실 #shorts",
    "아파트 욕실 인테리어 반전 #shorts",
]


def load_env() -> None:
    for p in [HERE / ".env", HERE.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)


def ensure_reference_file(path: Path) -> list[str]:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# 유튜브 트렌드 학습 대상 (URL 또는 검색 키워드를 한 줄씩 입력)\n"
            "# 예: https://www.youtube.com/shorts/XXXXXXXXXXX\n"
            + "\n".join(DEFAULT_QUERIES)
            + "\n",
            encoding="utf-8",
        )
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            items.append(s)
    return items or DEFAULT_QUERIES


def discover_top_shorts(entries: list[str], max_videos: int = 5) -> list[dict[str, Any]]:
    """Collect metadata of top-viewed Korean interior Shorts (<=75s) from URLs or ytsearch queries."""
    found: dict[str, dict[str, Any]] = {}
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ignoreerrors": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for item in entries:
            target = item if item.startswith("http") else f"ytsearch15:{item}"
            try:
                info = ydl.extract_info(target, download=False)
            except Exception as e:
                print(f"[Trend Search] skip '{item}': {e}")
                continue
            if not info:
                continue
            candidates = info.get("entries", [info]) if "entries" in info else [info]
            for c in candidates:
                if not c or not c.get("id"):
                    continue
                dur = c.get("duration") or 0
                if dur <= 8 or dur > 80:
                    continue
                vid_id = c["id"]
                views = int(c.get("view_count") or 0)
                if vid_id not in found or views > found[vid_id]["view_count"]:
                    found[vid_id] = {
                        "id": vid_id,
                        "url": f"https://www.youtube.com/watch?v={vid_id}",
                        "title": c.get("title", ""),
                        "channel": c.get("channel") or c.get("uploader") or "",
                        "duration": dur,
                        "view_count": views,
                        "upload_date": c.get("upload_date", ""),
                    }

    ranked = sorted(found.values(), key=lambda x: x["view_count"], reverse=True)
    return ranked[:max_videos]


def download_lowres_short(url: str, out_dir: Path, vid_id: str) -> Path | None:
    import imageio_ffmpeg

    out_tpl = str(out_dir / f"{vid_id}.%(ext)s")
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "bv*[height<=480][ext=mp4]+ba[ext=m4a]/bv*[height<=480]+ba/b[height<=480]/b",
        "merge_output_format": "mp4",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "outtmpl": out_tpl,
        "max_filesize": 24 * 1024 * 1024,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        for p in out_dir.glob(f"{vid_id}.*"):
            if p.suffix.lower() in {".mp4", ".webm", ".mkv"} and p.stat().st_size > 20_000:
                return p
    except Exception as e:
        print(f"[Trend Download] failed {vid_id}: {e}")
    return None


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


def analyze_short_with_gemini(client: genai.Client, video_path: Path | None, meta: dict[str, Any]) -> dict[str, Any] | None:
    prompt = f"""당신은 한국 유튜브 인테리어 쇼츠 분석 전문가입니다.
이 쇼츠 영상(제목: {meta['title']} / 조회수: {meta['view_count']:,}회 / 길이: {meta['duration']}초)을 시청하고,
조회수가 높은 이유를 정량화하여 순수 JSON으로만 반환하세요.

{{
  "hook_formula": "첫 3초 훅 공식 요약 (대사 패턴 + 시각 기법)",
  "hook_visual_type": "split_screen | fast_before_after | dramatic_reveal | question_closeup 중 택1",
  "avg_cut_sec": 2.4,
  "subtitle_style": "자막 폰트 인상, 1줄 글자 수, 강조 색상, 위치 특징",
  "voice_style": "내레이션 말투(존댓말/반말), 속도감, 억양 에너지 특징",
  "sfx_bgm_style": "효과음 및 BGM 활용 특징",
  "cta_pattern": "마무리 저장/구독/문의 유도 방식",
  "reusable_rules": ["우리 인테리어 쇼츠에 바로 적용할 구체적 규칙 1", "규칙 2", "규칙 3"]
}}"""

    # Try direct YouTube URI multimodal understanding first, then local downloaded MP4 bytes
    parts_options = [types.Part.from_uri(file_uri=meta["url"], mime_type="video/mp4")]
    if video_path and video_path.exists():
        mime = "video/mp4" if video_path.suffix.lower() == ".mp4" else "video/webm"
        parts_options.append(types.Part.from_bytes(data=video_path.read_bytes(), mime_type=mime))

    for part in parts_options:
        for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
            try:
                resp = client.models.generate_content(
                    model=mdl,
                    contents=[part, prompt],
                    config=types.GenerateContentConfig(temperature=0.3, response_mime_type="application/json"),
                )
                data = _parse_json(resp.text)
                return {**meta, "analysis": data}
            except Exception as e:
                print(f"[Trend Analyze] {meta['id']} ({mdl}) err: {str(e)[:120]}")
    return None


def synthesize_playbook(client: genai.Client, analyzed: list[dict[str, Any]]) -> dict[str, Any]:
    prompt = f"""아래는 최근 조회수가 높은 한국 인테리어·욕실 유튜브 쇼츠 {len(analyzed)}편을 멀티모달 분석한 결과입니다.
이 데이터를 종합해 우진토탈하우징 숏츠 자동 제작 파이프라인(`pipeline.py`)에 바로 주입할 수 있는
'최신 트렌드 플레이북 JSON'을 작성하세요. 순수 JSON만 반환하세요.

[분석 데이터]
{json.dumps(analyzed, ensure_ascii=False, indent=2)}

[반환 JSON 스키마]
{{
  "updated_at": "{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
  "sample_count": {len(analyzed)},
  "recommended_avg_cut_sec": 2.6,
  "recommended_max_chars_per_subtitle_line": 13,
  "top_hook_patterns": ["고조회수 훅 공식 1", "공식 2", "공식 3"],
  "script_tone_guidelines": ["말투·리듬 가이드 1", "가이드 2", "가이드 3"],
  "visual_editing_guidelines": ["컷편집·자막·캐릭터 리액션 가이드 1", "가이드 2", "가이드 3"],
  "cta_templates": ["마무리 CTA 문구 1", "문구 2"],
  "prompt_injection_summary": "Gemini 대본 생성 프롬프트에 그대로 붙일 4~6줄 핵심 트렌드 지침"
}}"""

    for mdl in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
        try:
            resp = client.models.generate_content(
                model=mdl,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.35, response_mime_type="application/json"),
            )
            pb = _parse_json(resp.text)
            pb["sources"] = [
                {
                    "id": a["id"],
                    "title": a["title"],
                    "channel": a["channel"],
                    "view_count": a["view_count"],
                    "duration": a["duration"],
                    "url": a["url"],
                    "hook_formula": a["analysis"].get("hook_formula", ""),
                    "avg_cut_sec": a["analysis"].get("avg_cut_sec", 2.5),
                }
                for a in analyzed
            ]
            return pb
        except Exception as e:
            print(f"[Playbook Synth] {mdl} err: {e}")
    raise RuntimeError("트렌드 플레이북 요약 생성 실패")


def write_markdown_report(pb: dict[str, Any], out_md: Path) -> None:
    lines = [
        "# 우진토탈하우징 최근 유튜브 인테리어 쇼츠 트렌드 분석 리포트",
        f"- **업데이트 일시**: {pb.get('updated_at', '')}",
        f"- **분석 영상 수**: {pb.get('sample_count', 0)}편",
        f"- **권장 평균 컷 길이**: {pb.get('recommended_avg_cut_sec', 2.6)}초",
        f"- **권장 자막 1줄 최대 글자 수**: {pb.get('recommended_max_chars_per_subtitle_line', 13)}자",
        "",
        "## 1. 분석된 고조회수 레퍼런스 쇼츠",
    ]
    for s in pb.get("sources", []):
        lines.append(
            f"- **[{s['title']}]({s['url']})** ({s['channel']} · 조회수 **{s['view_count']:,}회** · {s['duration']}초)\n"
            f"  - 훅 공식: {s['hook_formula']} (평균 컷 {s['avg_cut_sec']}초)"
        )
    lines += ["", "## 2. 도출된 고조회수 훅 공식"]
    for h in pb.get("top_hook_patterns", []):
        lines.append(f"- {h}")
    lines += ["", "## 3. 대본·음성 톤 가이드"]
    for g in pb.get("script_tone_guidelines", []):
        lines.append(f"- {g}")
    lines += ["", "## 4. 편집·자막·리액션 가이드"]
    for v in pb.get("visual_editing_guidelines", []):
        lines.append(f"- {v}")
    lines += ["", "## 5. 파이프라인 자동 주입 요약", "```text", pb.get("prompt_injection_summary", ""), "```"]
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(description="최신 고조회수 유튜브 인테리어 쇼츠 자동 학습기")
    parser.add_argument("--refs", default=str(DEFAULT_REF_LIST), help="URL/키워드 목록 파일 경로")
    parser.add_argument("--max-videos", type=int, default=4, help="분석할 상위 쇼츠 개수 (기본 4편)")
    parser.add_argument("--out-playbook", default=str(PLAYBOOK_PATH), help="저장할 trend_playbook.json 경로")
    parser.add_argument("--out-report", default=str(DEFAULT_REPORT_MD), help="저장할 마크다운 리포트 경로")
    args = parser.parse_args()

    entries = ensure_reference_file(Path(args.refs))
    print(f"[1/4] yt-dlp로 고조회수 인테리어 쇼츠 탐색 중 ({len(entries)}개 항목)...")
    top_shorts = discover_top_shorts(entries, max_videos=args.max_videos)
    if not top_shorts:
        raise SystemExit("조건에 맞는 쇼츠를 찾지 못했습니다.")
    for idx, s in enumerate(top_shorts, 1):
        print(f"      #{idx} [{s['view_count']:,}회 | {s['duration']}s] {s['title']} ({s['channel']})")

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options=types.HttpOptions(timeout=60_000))
    tmp_dir = Path(tempfile.mkdtemp(prefix="woojin_trend_"))
    analyzed: list[dict[str, Any]] = []
    try:
        print("[2/4] Gemini 멀티모달 영상 정밀 분석 중 (YouTube 직분석 + 저용량 다운로드 폴백)...")
        for s in top_shorts:
            res = analyze_short_with_gemini(client, None, s)
            if not res:
                vp = download_lowres_short(s["url"], tmp_dir, s["id"])
                if vp:
                    res = analyze_short_with_gemini(client, vp, s)
            if res:
                analyzed.append(res)
                print(f"      분석 완료: {s['id']} ({s['view_count']:,}회) -> 훅: {res['analysis'].get('hook_formula', '')[:65]}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if not analyzed:
        raise SystemExit("영상 멀티모달 분석에 성공한 항목이 없습니다.")

    print("[3/4] 최신 트렌드 플레이북(trend_playbook.json) 컴파일 중...")
    pb = synthesize_playbook(client, analyzed)
    Path(args.out_playbook).write_text(json.dumps(pb, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown_report(pb, Path(args.out_report))
    print(f"[4/4] 트렌드 학습 완료!")
    print(f"      플레이북: {args.out_playbook}")
    print(f"      리포트:   {args.out_report}")


if __name__ == "__main__":
    main()
