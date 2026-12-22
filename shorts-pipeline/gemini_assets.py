"""
Gemini API (google-genai) helpers for:
1. Shorts script, scene-by-scene storyboard, and YouTube upload metadata generation
2. Nano Banana image generation (thumbnail background & bridge mood cuts) with quota-safe fallback
3. Veo video clip generation hook with automatic fallback to FFmpeg Ken Burns motion
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

TEXT_MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
]

IMAGE_MODEL_CANDIDATES = [
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-2.5-flash-image",
]

VEO_MODEL_CANDIDATES = [
    "veo-3.0-generate-preview",
    "veo-2.0-generate-001",
]


def get_client(api_key: str | None = None) -> genai.Client:
    key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY가 설정되지 않았습니다. .env 파일에 Google AI Studio API 키를 입력해 주세요."
        )
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=35_000))


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        cleaned = m.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _load_trend_playbook_injection() -> str:
    pb_path = Path(__file__).resolve().parent / "trend_playbook.json"
    if not pb_path.exists():
        return ""
    try:
        pb = json.loads(pb_path.read_text(encoding="utf-8"))
        summary = pb.get("prompt_injection_summary", "")
        hooks = pb.get("top_hook_patterns", [])
        if not summary and not hooks:
            return ""
        return (
            "\n[최근 유튜브 고조회수 인테리어 쇼츠 실측 분석 플레이북 (반드시 반영)]\n"
            f"- 업데이트: {pb.get('updated_at', '')} (분석 {pb.get('sample_count', 0)}편)\n"
            f"- 핵심 지침:\n{summary}\n"
            + "".join(f"- 인기 훅 공식: {h}\n" for h in hooks[:3])
        )
    except Exception:
        return ""


def generate_script_and_metadata(
    project: dict[str, Any],
    api_key: str | None = None,
) -> dict[str, Any]:
    """
    Use Gemini API to generate an '인테리어실무반' tone 45~55s Shorts script,
    incorporating live learned patterns from trend_playbook.json if available.
    """
    client = get_client(api_key)
    trend_block = _load_trend_playbook_injection()
    scene_specs = [
        {
            "id": s["id"],
            "section": s.get("section", ""),
            "visual_summary": s.get("visual_summary", ""),
            "target_sec": s.get("target_sec", 4.0),
            "must_mention": s.get("must_mention", ""),
        }
        for s in project["scenes"]
    ]

    prompt = f"""당신은 구독자 30만 명의 실전 인테리어 전문 유튜브 채널 '인테리어실무반' 스타일의 숏츠 PD 겸 시니어 현장소장입니다.
아래 실제 시공 프로젝트 정보와 씬 구성을 바탕으로 **총 45~54초(아웃트로 2.8초 별도)** 분량의 한국어 유튜브 숏츠 내레이션 대본, 씬별 핵심 자막, 그리고 유튜브 복붙용 업로드 정보를 JSON으로 작성하세요.
{trend_block}

[프로젝트 시공 정보]
- 현장명: {project['site_name']}
- 추천 숏츠 제목: {project['recommended_title']}
- 핵심 훅(첫 3~6초 필수 반영): {project['hook']}
- 3층 자녀 욕실 포인트: {project['points_3f']}
- 2층 블랙 호텔욕실 포인트: {project['points_2f']}
- 핵심 마감 기술: {project['craft_tech']}
- 브랜드 정보: {project['brand_outro_line']}

[씬 구성안 (각 씬 ID 순서와 target_sec에 맞춰 자연스럽고 리듬감 있는 대본 작성)]
{json.dumps(scene_specs, ensure_ascii=False, indent=2)}

[작성 규칙]
1. 톤앤매너: '인테리어실무반' 스타일 — 군더더기 없이 직관적이고, 현장을 직접 시공한 전문가의 자신감과 실무 디테일이 살아있는 깔끔한 존댓말 ("~했습니다", "~보이시죠?", "~이게 진짜 기술입니다").
2. 오프닝(s01~s02, 0~6초): 반드시 3층 상큼한 노랑 욕실 -> 2층 5성급 올블랙 호텔 조적욕조로 이어지는 강렬한 반전 대비 훅으로 시작하세요.
3. 길이 엄수 (매우 중요!): 전체 12개 씬의 narration 글자 수(공백 제외) 합계가 반드시 **215~250자 이내**가 되도록 간결하고 임팩트 있게 작성하세요. 각 씬은 평균 16~22자(1~2문장 이내)로 짧고 리듬감 있게 끊어 쳐야 전체 영상이 정확히 46~53초가 됩니다.
4. subtitle_lines: 각 씬 자막은 화면 가독성을 위해 1줄당 최대 14~16자 이내, 1~2줄 배열로 핵심 키워드가 눈에 확 띄게 작성하세요.
5. 과장·허위 스펙 금지: 제공된 시공 정보의 브랜드명·자재명(600각 포세린, 노랑 모자이크, 45도 졸리컷, 퍼플렉스, 라우체, 아메리칸스탠다드, 힘펠 휴젠트, 조적욕조, 매립수전, 삼각형 맞춤 수납장 등)만 정확히 사용하세요.
6. 출력은 반드시 순수 JSON 객체 하나만 반환하세요.

[반환 JSON 스키마]
{{
  "youtube_title": "유튜브 숏츠 업로드용 제목 (60자 이내, 클릭률 높은 훅)",
  "youtube_description": "유튜브 숏츠 설명란 복붙용 텍스트 (현장 스펙 요약 + 3층/2층 포인트 + 우진토탈하우징 주소/전화번호 포함)",
  "hashtags": ["#부산인테리어", "#욕실리모델링", "... 총 10~14개"],
  "thumbnail_top_text": "썸네일 상단 짧은 훅 (예: 같은 집 욕실 맞나요?)",
  "thumbnail_main_text": "썸네일 중앙 핵심 대비 문구 (예: 3층 옐로우 VS 2층 올블랙)",
  "thumbnail_sub_text": "썸네일 하단 포인트 (예: 정관파스텔라 46평 · 45° 졸리컷 조적욕조)",
  "scenes": [
    {{
      "id": "s01",
      "badge": "화면 상단 짧은 섹션 배지 (예: 3F 옐로우 자녀 욕실)",
      "narration": "TTS로 읽을 자연스러운 한국어 내레이션",
      "subtitle_lines": ["첫 줄 핵심 자막", "둘째 줄 자막"]
    }}
  ]
}}
"""

    last_err: Exception | None = None
    for model_name in TEXT_MODEL_CANDIDATES:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.55,
                    response_mime_type="application/json",
                ),
            )
            data = _extract_json_block(resp.text)
            data["_model_used"] = model_name
            return data
        except Exception as e:
            last_err = e
            print(f"[Gemini Text] {model_name} failed ({type(e).__name__}: {str(e)[:140]}), trying next...")
            time.sleep(0.8)

    raise RuntimeError(f"모든 Gemini 텍스트 모델 호출에 실패했습니다: {last_err}")


def generate_nano_banana_image(
    prompt: str,
    output_path: Path,
    api_key: str | None = None,
    aspect_ratio: str = "9:16",
) -> tuple[bool, str]:
    """
    Attempt to generate an image using Gemini Nano Banana image models.
    If output_path already exists (e.g., pre-generated asset), keep it.
    Returns (success, info_message).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists() and output_path.stat().st_size > 10_000:
        return True, f"reused existing asset: {output_path.name}"

    client = get_client(api_key)
    last_err = ""
    for model_name in IMAGE_MODEL_CANDIDATES:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=f"{prompt}\nAspect ratio: {aspect_ratio}.",
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            for cand in getattr(resp, "candidates", []) or []:
                for part in getattr(cand.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        output_path.write_bytes(inline.data)
                        return True, f"generated via {model_name}"
        except Exception as e:
            last_err = f"{model_name}: {type(e).__name__} ({str(e)[:120]})"
            print(f"[Gemini Image] {last_err}")

    return False, f"Nano Banana API unavailable/quota-limited ({last_err}); fallback required"


def try_generate_veo_clip(
    prompt: str,
    output_mp4: Path,
    api_key: str | None = None,
    duration_sec: int = 5,
) -> tuple[bool, str]:
    """
    Try generating a 9:16 video clip via Gemini Veo API.
    Always fails gracefully so the pipeline automatically falls back to FFmpeg Ken Burns motion.
    """
    if output_mp4.exists() and output_mp4.stat().st_size > 50_000:
        return True, f"reused existing Veo clip: {output_mp4.name}"

    try:
        client = get_client(api_key)
        if not hasattr(client.models, "generate_videos"):
            return False, "google-genai client has no generate_videos method; falling back to FFmpeg Ken Burns"

        for model_name in VEO_MODEL_CANDIDATES:
            try:
                op = client.models.generate_videos(
                    model=model_name,
                    prompt=prompt,
                    config=types.GenerateVideosConfig(
                        aspect_ratio="9:16",
                        duration_seconds=duration_sec,
                    ),
                )
                # Poll briefly (max 90s)
                deadline = time.time() + 90
                while not getattr(op, "done", False) and time.time() < deadline:
                    time.sleep(5)
                    op = client.operations.get(op)
                if getattr(op, "done", False) and getattr(op, "response", None):
                    vids = getattr(op.response, "generated_videos", None) or []
                    if vids:
                        video_file = vids[0].video
                        client.files.download(file=video_file)
                        video_file.save(str(output_mp4))
                        return True, f"generated via {model_name}"
            except Exception as e:
                print(f"[Veo] {model_name} unavailable ({type(e).__name__}: {str(e)[:120]}), falling back...")
        return False, "Veo API unavailable or restricted; using FFmpeg Ken Burns fallback"
    except Exception as e:
        return False, f"Veo error ({e}); using FFmpeg Ken Burns fallback"
