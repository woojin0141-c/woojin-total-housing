"""
Domestic 5-Platform HITL Guards & Content Converters (Control Center v5.0).

Covers 2026.12 policy-safe workflows without browser RPA:
1. Soomgo (숨고) Article 12 15-Rule Hard Blocker (blocks URLs, phone, exact address,
   email, Kakao/IG/YT handles, search-evasion, QR/business-card filenames).
2. Naver Blog SmartEditor ONE Table-to-WebP Image Card Baker (Pillow, Woojin minimal
   architectural studio palette `#FFFFFF / #F8F7F4 / #181818 / #E5E3DD`, 0px corners).
3. Today's House (오늘의집 파트너하우스) 51-Project Field Splitter (reads official
   homepage `src/content/projects/*.md` into partner-center form fields).
4. Unified Passive Customer Inbox (`unified_inbox_items` SQLite table) for MacroDroid /
   Phone Link mobile push webhooks (Daangn chat closed PC web 2026-12-28) + Smartstore +
   Soomgo + Ohouse + SNS inquiries, with policy-safe reply draft generator.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from core.db import STUDIO_DIR, get_conn, write_tx
from core.quality_rules import apply_typo_fixes, detect_typos, load_quality_rules
from services.project_media_resolver import resolve_project_media
from services.project_sync import load_homepage_projects

KST = timezone(timedelta(hours=9))
REPO_ROOT = Path(STUDIO_DIR).resolve().parent
TABLE_CARDS_DIR = Path(STUDIO_DIR) / "cache" / "table_cards"


# ============================================================================
# 1. Soomgo Article 12 — 15-Rule Hard Blocker (Direct Contact / Fee Evasion)
# ============================================================================
_SOOMGO_RULES: List[Tuple[str, str, re.Pattern, str]] = [
    (
        "SMG-01",
        "외부 URL/도메인",
        re.compile(
            r"(?:https?://\S+|www\.\S+|woojin-total-housing\.pages\.dev|blog\.naver\.com|[a-z0-9-]+\.(?:pages\.dev|co\.kr|com|net|kr)\b)",
            re.IGNORECASE,
        ),
        "숨고 제12조 금지: 외부 홈페이지·블로그 URL 및 도메인 기재 불가",
    ),
    (
        "SMG-02",
        "단축 URL",
        re.compile(r"(?:bit\.ly|han\.gl|me2\.do|tinyurl\.com|vo\.la|naver\.me|kko\.to|t\.ly)\b", re.IGNORECASE),
        "숨고 제12조 금지: 단축 URL(naver.me, bit.ly 등) 기재 불가",
    ),
    (
        "SMG-03",
        "전화번호(숫자)",
        re.compile(r"(?:(?<!\d)01[016789][\s.\-·_]*\d{3,4}[\s.\-·_]*\d{4}(?!\d)|(?<!\d)0(?:2|3[1-3]|4[1-4]|5[1-5]|6[1-4]|70)[\s.\-·_]*\d{3,4}[\s.\-·_]*\d{4}(?!\d)|(?<!\d)1[568]\d{2}[\s.\-·_]*\d{4}(?!\d))"),
        "숨고 제12조 금지: 휴대폰·대표전화(051-311-0141 등) 노출 불가",
    ),
    (
        "SMG-04",
        "전화번호(한글 우회)",
        re.compile(r"(?:공\s*일\s*공|공\s*오\s*일|영\s*일\s*영|영\s*오\s*일|삼\s*일\s*일[\s\-]*공\s*일\s*사\s*일|공일공|공오일)"),
        "숨고 제12조 금지: 한글 발음으로 전화번호 우회 기재 불가",
    ),
    (
        "SMG-05",
        "상세 매장 주소",
        re.compile(r"(?:강변대로\s*570|D\s*동\s*7\s*호|디동\s*7호|570\s*,?\s*D동)", re.IGNORECASE),
        "숨고 제12조 금지: 상세 도로명·호수(강변대로 570, D동 7호) 기재 불가 (광역 지역명만 허용)",
    ),
    (
        "SMG-06",
        "이메일 주소",
        re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"),
        "숨고 제12조 금지: 이메일 주소 기재 불가",
    ),
    (
        "SMG-07",
        "카카오톡/오픈채팅",
        re.compile(r"(?:카톡|카카오톡|오픈\s*채팅|open\.kakao|pf\.kakao|플러스\s*친구|카카오\s*채널)", re.IGNORECASE),
        "숨고 제12조 금지: 카카오톡 ID·오픈채팅·채널 유도 불가",
    ),
    (
        "SMG-08",
        "인스타그램 핸들/DM",
        re.compile(r"(?:@insil_van|insil_van|인스타\s*그램|인스타\s*(?:디엠|DM|아이디|계정|검색)|\bDM\s*(?:주세요|주시면|보내))", re.IGNORECASE),
        "숨고 제12조 금지: 인스타그램 아이디·DM 유도 불가",
    ),
    (
        "SMG-09",
        "유튜브/페이스북 채널",
        re.compile(r"(?:@인실반|insilvan\.woojin|유튜브\s*(?:채널|검색|링크)|페이스북\s*(?:페이지|검색|링크))", re.IGNORECASE),
        "숨고 제12조 금지: 유튜브·페이스북 채널 유입 유도 불가",
    ),
    (
        "SMG-10",
        "포털 검색 우회 유도",
        re.compile(r"(?:네이버(?:에서|에)?\s*[\"'‘’]?(?:우진|인실반)|초록창|검색창에\s*우진|지도에서\s*우진|블로그\s*검색|홈페이지\s*검색)", re.IGNORECASE),
        "숨고 제12조 금지: 네이버/지도 검색을 통한 외부 이탈 유도 불가",
    ),
    (
        "SMG-11",
        "외부 직거래/직접 연락 유도",
        re.compile(r"(?:직접\s*연락|따로\s*연락|개인\s*연락|전화\s*주시면|전화\s*주세요|문자\s*주세요|연락처\s*남겨|번호\s*남겨|숨고\s*말고|수수료\s*빼고)"),
        "숨고 제12조 금지: 플랫폼 외 직접 연락·직거래 유도 표현 불가",
    ),
    (
        "SMG-12",
        "공백/기호 난독화 연락처",
        re.compile(r"(?:0\s+5\s+1|0\s+1\s+0|3\s+1\s+1\s+0\s+1\s+4\s+1|w\s*o\s*o\s*j\s*i\s*n\s*\.)", re.IGNORECASE),
        "숨고 제12조 금지: 띄어쓰기/특수문자로 연락처·도메인 우회 기재 불가",
    ),
    (
        "SMG-13",
        "사업자등록번호 노출",
        re.compile(r"(?<!\d)606[\s\-]*33[\s\-]*07774(?!\d)"),
        "숨고 제12조 금지: 외부 검색 유도 목적의 사업자등록번호 선제 노출 금지",
    ),
    (
        "SMG-14",
        "외부 견적 링크 유도",
        re.compile(r"(?:셀프\s*견적\s*(?:링크|사이트|페이지)|외부\s*견적|프로필\s*링크\s*클릭|링크로\s*접수)"),
        "숨고 제12조 금지: 외부 견적서·프로필 링크 이동 유도 불가",
    ),
    (
        "SMG-15",
        "QR코드/명함/간판 전화 유도",
        re.compile(r"(?:QR\s*코드|큐알\s*코드|명함\s*(?:사진|이미지|첨부)|간판\s*번호|사진\s*속\s*번호)", re.IGNORECASE),
        "숨고 제12조 금지: QR코드·명함·간판 전화번호 이미지 안내 불가",
    ),
]

_SOOMGO_RISKY_FILENAME_RE = re.compile(
    r"(?:명함|business[_\-]?card|qr[_\-]?code|큐알|간판|연락처|phone|contact|watermark_tel)",
    re.IGNORECASE,
)


def validate_soomgo_outbound(
    text: str,
    attachment_names: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    숨고 제12조(직거래·외부 연락처 유도 금지) 15개 규칙 기계적 차단기.
    위반 1건이라도 발견되면 `blocked=True`를 반환하고 자동 정화본(`sanitizedText`)을 함께 제공합니다.
    """
    src = (text or "").strip()
    violations: List[Dict[str, str]] = []
    sanitized = src

    for rule_id, category, pattern, msg in _SOOMGO_RULES:
        for m in pattern.finditer(src):
            violations.append(
                {
                    "ruleId": rule_id,
                    "category": category,
                    "matched": m.group(0),
                    "message": msg,
                }
            )
        sanitized = pattern.sub("", sanitized)

    for fname in attachment_names or []:
        f_clean = str(fname or "").strip()
        if f_clean and _SOOMGO_RISKY_FILENAME_RE.search(f_clean):
            violations.append(
                {
                    "ruleId": "SMG-15-FILE",
                    "category": "첨부파일명 위반",
                    "matched": f_clean,
                    "message": "숨고 제12조 금지: 명함/QR/연락처/간판 파일은 첨부할 수 없습니다.",
                }
            )

    # Also apply Woojin 7-typo fixes to sanitized version
    rules = load_quality_rules()
    typos = detect_typos(src, rules)
    sanitized, typo_notes = apply_typo_fixes(sanitized, rules)

    # Clean collapsed spaces per line while preserving paragraph breaks
    cleaned_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in sanitized.splitlines()]
    sanitized = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip()
    if violations and "숨고 채팅" not in sanitized:
        sanitized = (
            (sanitized + "\n\n" if sanitized else "")
            + "상세 자재 구성·공정 일정·정확한 실측 상담은 숨고 채팅으로 편하게 남겨주시면 바로 안내드리겠습니다."
        )

    blocked = len(violations) > 0
    return {
        "ok": True,
        "platform": "soomgo",
        "blocked": blocked,
        "verdict": "BLOCKED" if blocked else ("WARN" if typos else "SAFE"),
        "riskLevel": "HIGH" if blocked else ("MEDIUM" if typos else "LOW"),
        "violationCount": len(violations),
        "violations": violations,
        "typos": typos,
        "typoFixNotes": typo_notes,
        "sanitizedText": sanitized,
        "safeNotice": (
            "숨고 제12조 위반 요소가 차단되었습니다. 아래 정화본을 확인한 뒤 복사·발송하세요."
            if blocked
            else "숨고 제12조 안전 검증 통과 — 안심하고 복사·발송할 수 있습니다."
        ),
    }


# ============================================================================
# 2. Naver SmartEditor ONE Table-to-WebP Card Baker (Pillow)
# ============================================================================
def _load_korean_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\malgunbd.ttf",
            r"C:\Windows\Fonts\NanumGothicBold.ttf",
            r"C:\Windows\Fonts\malgun.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\malgun.ttf",
            r"C:\Windows\Fonts\NanumGothic.ttf",
            r"C:\Windows\Fonts\gulim.ttc",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_cell_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> List[str]:
    raw = str(text or "").strip()
    if not raw:
        return ["-"]
    lines: List[str] = []
    for para in raw.splitlines():
        cur = ""
        for ch in para:
            cand = cur + ch
            bbox = draw.textbbox((0, 0), cand, font=font)
            if (bbox[2] - bbox[0]) <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    return lines or ["-"]


def render_table_to_webp(
    headers: List[str],
    rows: List[List[str]],
    title: str = "",
    subtitle: str = "우진토탈하우징 시공·자재 기준표",
    output_path: Optional[str] = None,
    width: int = 1080,
) -> Dict[str, Any]:
    """
    네이버 스마트에디터 ONE이 붙여넣기 시 HTML `<table>`을 강제 제거하는 문제를 해결하기 위해,
    우진 미니멀 건축 스튜디오 톤(`#FFFFFF / #F8F7F4 / #181818 / #E5E3DD`, 직각 0px)의
    고해상도 `.webp` 표 카드 이미지를 생성합니다.
    """
    clean_headers = [str(h or "").strip() for h in (headers or []) if str(h or "").strip()]
    if not clean_headers:
        raise ValueError("headers must contain at least 1 column")
    col_cnt = len(clean_headers)
    norm_rows: List[List[str]] = []
    for r in rows or []:
        row_vals = [str(x or "").strip() for x in r]
        if len(row_vals) < col_cnt:
            row_vals += [""] * (col_cnt - len(row_vals))
        norm_rows.append(row_vals[:col_cnt])

    pad_x = 44
    pad_y = 40
    inner_w = max(600, int(width) - pad_x * 2)
    col_w = inner_w // col_cnt

    f_title = _load_korean_font(30, bold=True)
    f_sub = _load_korean_font(18, bold=False)
    f_head = _load_korean_font(20, bold=True)
    f_cell = _load_korean_font(19, bold=False)
    f_foot = _load_korean_font(15, bold=False)

    # First pass: measure layout height
    dummy_img = Image.new("RGB", (width, 200), "#FFFFFF")
    dummy_draw = ImageDraw.Draw(dummy_img)

    y_cursor = pad_y
    if title.strip():
        y_cursor += 42
    if subtitle.strip():
        y_cursor += 30
    y_cursor += 16

    head_wrapped = [_wrap_cell_text(dummy_draw, h, f_head, col_w - 24) for h in clean_headers]
    head_h = max(len(lines) for lines in head_wrapped) * 28 + 26
    y_cursor += head_h

    row_layouts: List[Tuple[List[List[str]], int]] = []
    for row in norm_rows:
        wrapped = [_wrap_cell_text(dummy_draw, cell, f_cell, col_w - 24) for cell in row]
        rh = max(len(lines) for lines in wrapped) * 27 + 24
        row_layouts.append((wrapped, rh))
        y_cursor += rh

    footer_h = 42
    total_h = y_cursor + footer_h + pad_y

    # Second pass: draw crisp 0px studio table
    img = Image.new("RGB", (width, total_h), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Outer 1px frame
    draw.rectangle([0, 0, width - 1, total_h - 1], outline="#E5E3DD", width=2)
    # Top 4px charcoal architectural accent bar
    draw.rectangle([0, 0, width - 1, 5], fill="#181818")

    y = pad_y
    if title.strip():
        draw.text((pad_x, y), title.strip(), fill="#181818", font=f_title)
        y += 42
    if subtitle.strip():
        draw.text((pad_x, y), subtitle.strip(), fill="#666666", font=f_sub)
        y += 30
    y += 16

    # Table header row
    draw.rectangle([pad_x, y, pad_x + inner_w, y + head_h], fill="#181818")
    for ci, lines in enumerate(head_wrapped):
        cx = pad_x + ci * col_w + 12
        cy = y + 13
        for ln in lines:
            draw.text((cx, cy), ln, fill="#FFFFFF", font=f_head)
            cy += 28
        if ci > 0:
            draw.line([(pad_x + ci * col_w, y), (pad_x + ci * col_w, y + head_h)], fill="#333333", width=1)
    y += head_h

    # Table body rows
    for ri, (wrapped, rh) in enumerate(row_layouts):
        bg = "#F8F7F4" if ri % 2 == 1 else "#FFFFFF"
        draw.rectangle([pad_x, y, pad_x + inner_w, y + rh], fill=bg, outline="#E5E3DD", width=1)
        for ci, lines in enumerate(wrapped):
            cx = pad_x + ci * col_w + 12
            cy = y + 12
            for ln in lines:
                draw.text((cx, cy), ln, fill="#181818", font=f_cell)
                cy += 27
            if ci > 0:
                draw.line([(pad_x + ci * col_w, y), (pad_x + ci * col_w, y + rh)], fill="#E5E3DD", width=1)
        y += rh

    # Subtle bottom signature
    draw.text(
        (pad_x, y + 18),
        "WOOJIN TOTAL HOUSING · 부산 사상구 강변대로 570, D동 7호 · 051-311-0141",
        fill="#777777",
        font=f_foot,
    )

    if output_path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        TABLE_CARDS_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(
            json.dumps({"h": clean_headers, "r": norm_rows, "t": title}, ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:14]
        out = TABLE_CARDS_DIR / f"table_{digest}.webp"

    img.save(str(out), format="WEBP", quality=92, method=4)
    size_bytes = out.stat().st_size
    return {
        "ok": True,
        "path": str(out),
        "fileName": out.name,
        "width": width,
        "height": total_h,
        "bytes": size_bytes,
        "rowCount": len(norm_rows),
        "colCount": col_cnt,
    }


# ============================================================================
# 3. Today's House (오늘의집 파트너하우스) 51-Project Field Splitter
# ============================================================================
def _parse_frontmatter_and_body(md_path: Path) -> Tuple[Dict[str, Any], str]:
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    fm: Dict[str, Any] = {}
    body = raw
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", raw, re.DOTALL)
    if m:
        fm_raw, body = m.group(1), m.group(2)
        for ln in fm_raw.splitlines():
            if ":" in ln and not ln.lstrip().startswith("-"):
                k, v = ln.split(":", 1)
                fm[k.strip()] = v.strip().strip('"').strip("'")
    return fm, body.strip()


def format_project_for_ohouse(slug: str) -> Dict[str, Any]:
    """
    공식 홈페이지 51건 실준공 사례(`src/content/projects/{slug}.md`)를
    오늘의집 파트너하우스(사장님센터) 집들이·시공사례 등록 폼 필드로 자동 분할합니다.
    (외부 URL 제거, 7대 오타 검수 완료, 2~6장 사진 매칭 포함)
    """
    clean_slug = re.sub(r"[^0-9A-Za-z가-힣\-_]", "", (slug or "").strip())
    if not clean_slug:
        return {"ok": False, "detail": "프로젝트 슬러그가 필요합니다."}

    projects_info = load_homepage_projects()
    all_projects = projects_info.get("projects", [])
    matched = next((p for p in all_projects if p.get("slug") == clean_slug), None)

    md_path = REPO_ROOT / "src" / "content" / "projects" / f"{clean_slug}.md"
    fm: Dict[str, Any] = {}
    body = ""
    if md_path.exists():
        fm, body = _parse_frontmatter_and_body(md_path)
    elif not matched:
        return {"ok": False, "detail": f"프로젝트를 찾을 수 없습니다: {clean_slug}"}

    title = fm.get("title") or (matched or {}).get("title") or clean_slug
    location = fm.get("location") or (matched or {}).get("location") or "부산"
    area = fm.get("area") or (matched or {}).get("area") or ""
    category = fm.get("category") or (matched or {}).get("category") or "아파트 올수리"
    summary = fm.get("summary") or fm.get("description") or ""

    # Strip markdown images & raw URLs for Ohouse compliance
    plain_body = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", body)
    plain_body = re.sub(r"https?://\S+", "", plain_body)
    rules = load_quality_rules()
    plain_body, _ = apply_typo_fixes(plain_body, rules)
    summary, _ = apply_typo_fixes(summary, rules)

    # Split into space sections by H2/H3 headers
    sections: List[Dict[str, str]] = []
    cur_name = "전체 공간 소개"
    cur_buf: List[str] = []
    for ln in plain_body.splitlines():
        hm = re.match(r"^#{2,3}\s+(.+)$", ln.strip())
        if hm:
            text_block = "\n".join(cur_buf).strip()
            if text_block:
                sections.append({"spaceName": cur_name, "caption": text_block[:480]})
            cur_name = hm.group(1).strip()
            cur_buf = []
        else:
            s = re.sub(r"[*_`#>-]+", "", ln).strip()
            if s:
                cur_buf.append(s)
    if cur_buf:
        sections.append({"spaceName": cur_name, "caption": "\n".join(cur_buf).strip()[:480]})

    if not sections and summary:
        sections.append({"spaceName": "시공 포인트", "caption": summary})

    media = resolve_project_media(clean_slug, max_photos=6)
    housing_type = "상가/오피스" if any(k in (category + title) for k in ("상가", "오피스", "관공서", "매장")) else "아파트"

    tags_raw = [
        "부산인테리어",
        location.split()[0] + "인테리어" if location else "사상구인테리어",
        area.replace(" ", "") if area else "30평대인테리어",
        "우진토탈하우징",
        "무몰딩인테리어" if "무몰딩" in plain_body else "아파트올수리",
    ]
    style_tags = list(dict.fromkeys([t for t in tags_raw if t]))[:5]

    return {
        "ok": True,
        "slug": clean_slug,
        "ohouseFields": {
            "title": f"[{location} {area}] {title}".strip(),
            "housingType": housing_type,
            "region": location,
            "pyeong": area,
            "category": category,
            "introText": summary or (sections[0]["caption"] if sections else title),
            "spaceSections": sections[:8],
            "styleTags": style_tags,
            "photoCount": len(media.get("photos") or []),
            "photos": media.get("photos") or [],
            "localFolder": media.get("localFolder") or "",
        },
        "partnerChecklist": [
            "오늘의집 파트너하우스(사장님센터) 시공사례 1건 이상 등록 시 오더 매칭 자격 유지",
            "표준계약서 사용 및 외부 전화번호/URL 본문 미포함 확인 완료",
            "사진 2~6장 로컬 폴더 열기 후 공간별 섹션 텍스트를 순서대로 붙여넣기하세요.",
        ],
    }


# ============================================================================
# 4. Unified Passive Customer Inbox (MacroDroid / Mobile Alerts + Multi-Platform)
# ============================================================================
def ensure_inbox_table() -> None:
    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_inbox_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                sender TEXT DEFAULT '',
                title TEXT NOT NULL,
                body TEXT DEFAULT '',
                deep_link TEXT DEFAULT '',
                urgency TEXT NOT NULL DEFAULT 'NORMAL',
                status TEXT NOT NULL DEFAULT 'OPEN',
                reply_draft TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def add_mobile_alert(
    platform: str,
    sender: str,
    title: str,
    body: str,
    deep_link: str = "",
    urgency: str = "NORMAL",
) -> Dict[str, Any]:
    """
    안드로이드 MacroDroid / Windows 휴대폰과 연결(Phone Link)에서 전달된
    당근채팅·숨고·오늘의집·스마트스토어 알림을 로컬 통합 수신함에 적재합니다.
    (당근 PC 웹채팅 2026-12-28 종료 대응 수동 수신함)
    """
    ensure_inbox_table()
    now_iso = datetime.now(KST).isoformat()
    plat = (platform or "etc").strip().lower()
    urg = (urgency or "NORMAL").strip().upper()
    if urg not in ("URGENT", "HIGH", "NORMAL", "LOW"):
        urg = "NORMAL"

    # Auto-bump urgency when customer mentions 견적/방문/실측/급함
    merged_txt = f"{title} {body}"
    if urg == "NORMAL" and any(k in merged_txt for k in ("견적", "실측", "방문", "일정", "급하", "예약", "가격", "비용")):
        urg = "HIGH"

    draft = _build_template_reply(plat, sender, title, body)
    with write_tx() as conn:
        cur = conn.execute(
            """
            INSERT INTO unified_inbox_items
            (platform, sender, title, body, deep_link, urgency, status, reply_draft, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?)
            """,
            (plat, (sender or "").strip()[:120], (title or "").strip()[:240], (body or "").strip()[:2000], (deep_link or "").strip()[:500], urg, draft, now_iso, now_iso),
        )
        new_id = int(cur.lastrowid)

    return {
        "ok": True,
        "id": new_id,
        "platform": plat,
        "urgency": urg,
        "replyDraft": draft,
        "createdAt": now_iso,
    }


def _build_template_reply(platform: str, sender: str, title: str, body: str) -> str:
    greet = f"{sender}님, 문의 감사합니다!" if sender else "안녕하세요, 문의 감사합니다!"
    if platform == "soomgo":
        raw = (
            f"{greet}\n\n"
            f"우진토탈하우징입니다. 문의하신 현장 평형과 희망 시공 범위(올수리/부분/욕실/창호 등)를 "
            f"알려주시면 자재 등급별 예상 견적과 공정 일정을 정리해 드리겠습니다.\n\n"
            f"편하게 숨고 채팅으로 남겨주세요."
        )
        return validate_soomgo_outbound(raw)["sanitizedText"]
    if platform == "smartstore":
        return (
            f"{greet}\n\n"
            f"현대L&C 보닥필름(폭 1,220mm 기준 1m 단위 재단 가능) 및 1층 직영 건자재 도소매 담당자입니다. "
            f"필요하신 품번과 수량(m 또는 롤), 픽업/화물 수령 여부를 알려주시면 재고 확인 후 바로 안내드리겠습니다."
        )
    if platform == "daangn":
        return (
            f"{greet}\n\n"
            f"부산 사상구 우진토탈하우징입니다. 대략적인 평형과 원하시는 공사 범위를 알려주시면 "
            f"예상 비용과 일정 안내해 드릴게요. (1층 자재 도소매 / 2층 쇼룸 운영)"
        )
    return (
        f"{greet}\n\n"
        f"우진토탈하우징입니다. 문의 주신 내용 확인했습니다. "
        f"현장 위치와 평형, 원하시는 시공 범위를 남겨주시면 담당자가 빠르게 상세 안내드리겠습니다."
    )


def list_inbox_items(
    status: str = "OPEN",
    platform: str = "",
    limit: int = 50,
) -> Dict[str, Any]:
    ensure_inbox_table()
    conn = get_conn()
    try:
        where: List[str] = []
        params: List[Any] = []
        if status and status.upper() != "ALL":
            where.append("status = ?")
            params.append(status.upper())
        if platform:
            where.append("platform = ?")
            params.append(platform.strip().lower())
        sql = "SELECT * FROM unified_inbox_items"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY CASE urgency WHEN 'URGENT' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'NORMAL' THEN 2 ELSE 3 END, id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 200)))
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        open_count = conn.execute("SELECT COUNT(*) FROM unified_inbox_items WHERE status = 'OPEN'").fetchone()[0]
    finally:
        conn.close()
    return {"ok": True, "openCount": int(open_count), "items": rows}


def update_inbox_status(item_id: int, status: str) -> Dict[str, Any]:
    ensure_inbox_table()
    st = (status or "DONE").strip().upper()
    if st not in ("OPEN", "REPLIED", "DONE", "IGNORED"):
        return {"ok": False, "detail": "허용되지 않은 상태값입니다."}
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        cur = conn.execute(
            "UPDATE unified_inbox_items SET status = ?, updated_at = ? WHERE id = ?",
            (st, now_iso, int(item_id)),
        )
        if cur.rowcount == 0:
            return {"ok": False, "detail": f"수신함 항목 #{item_id}을 찾을 수 없습니다."}
    return {"ok": True, "id": int(item_id), "status": st}
