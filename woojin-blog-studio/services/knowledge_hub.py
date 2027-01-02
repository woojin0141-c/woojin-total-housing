"""
우진토탈하우징 통합관리센터 — 전사 MD 심층지식 통합 허브 (Unified Knowledge Hub & 2026–2027 GEO Playbook)
- 저장소 전체의 모든 심층 .md 문서(운영원칙 · GEO/SEO · 숏츠/3D · 견적/자재 · 광고 · 시스템 · 51개+ 시공사례)를
  단일 SSOT 인덱스로 자동 취합·검색·열람
- 2026–2027 최신 GEO(Generative Engine Optimization) & 멀티에이전트 콘텐츠 운영 기준 내장
- AI 글쓰기 스튜디오(Gemini/Claude) 및 숏츠 디렉터 v6에 주제 맞춤형 팩트·규칙 스니펫 자동 주입(RAG)
"""
from __future__ import annotations

import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.db import REPO_DIR, STUDIO_DIR

KST = timezone(timedelta(hours=9))

_INDEX_CACHE: Dict[str, Any] = {"ts": 0.0, "data": None}
_INDEX_TTL_SEC = 120

GEO_2027_BEST_PRACTICES: List[Dict[str, str]] = [
    {
        "id": "citation_extractive",
        "title": "인용 우선 추출형 구조 (Citation-First Extractive Layout)",
        "rule": "AI 검색(ChatGPT·Perplexity·Gemini·네이버 AI)은 서사형 미사여구보다 명확한 정의·불릿 목록·수치 비교표에서 2~3배 높게 인용합니다.",
    },
    {
        "id": "hard_spec_anchors",
        "title": "구체적 수치·자재 스펙 앵커 (Hard Data Anchors)",
        "rule": "평형(예: 34평), 자재 모델명(현대리바트 M100, LX하우시스 디아망, 현대L&C 보닥필름, 백조씽크 깜포르테), 시공 기간·A/S(3년) 등 검증된 실측 숫자를 본문 상단에 배치합니다.",
    },
    {
        "id": "schema_text_parity",
        "title": "구조화 데이터(JSON-LD)·본문 100% 일치 (Schema-Text Parity)",
        "rule": "홈페이지 JSON-LD, llms.txt, 블로그·SNS 본문의 상호·주소(사상구 강변대로 570, D동 7호)·전화(051-311-0141)·영업시간이 글자 하나 틀리지 않게 일치해야 AI 신뢰도가 상승합니다.",
    },
    {
        "id": "gist_anti_redundancy",
        "title": "중복 회피·고유 실무 인사이트 (GIST Anti-Redundancy)",
        "rule": "인터넷에 흔한 일반론은 AI 검색 필터(GIST)에서 제외됩니다. 우진 30년 현장 실측 노하우·실제 하자 예방 치수·전후 비교 팩트를 반드시 1개 이상 포함합니다.",
    },
    {
        "id": "hitl_governance",
        "title": "인간 검수 게이트 · 멀티채널 계정 격리 (HITL & Account Isolation)",
        "rule": "자동 생성·분석은 자율 실행하되 외부 발행(유튜브·인스타·페이스북·블로그)은 사전 검수·중복 차단·계정 격리(@insil_van 전용, DDDD 툰 영구 제외)를 100% 준수합니다.",
    },
]


def _classify_md_category(rel_path: str, title: str) -> str:
    if rel_path.startswith("src/content/projects/"):
        return "시공 사례"
    s = f"{rel_path} {title}".lower()
    if any(k in s for k in ("safety", "agents.md", "rule", "security", "hardening", "launch-checklist")):
        return "브랜드·운영원칙"
    if any(k in s for k in ("geo", "seo", "ai_exposure", "citation", "gbp", "pickle", "muse", "utm")):
        return "SEO·GEO·AI노출"
    if any(k in s for k in ("short", "video", "reels", "3d", "youtube", "instagram")):
        return "숏츠·영상 제작"
    if any(k in s for k in ("estimator", "material", "quote", "견적", "자재")):
        return "견적·자재 스펙"
    if any(k in s for k in ("ad_research", "c2_ad", "smartstore", "soomgo", "post_")):
        return "광고·채널 전략"
    return "시스템·자동화"


def _extract_md_meta(path: Path, rel_path: str) -> Dict[str, Any]:
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    # Strip frontmatter for excerpt/headings
    body = re.sub(r"^---\s*\n[\s\S]*?\n---\s*\n?", "", raw)
    headings = [re.sub(r"^#+\s*", "", ln).strip() for ln in body.splitlines() if re.match(r"^#{1,3}\s+\S", ln)]
    title = headings[0] if headings else path.stem
    m_fm_title = re.search(r'^title:\s*["\']?(.+?)["\']?\s*$', raw[:1200], re.MULTILINE)
    if m_fm_title:
        title = m_fm_title.group(1).strip()

    clean_lines = [
        ln.strip()
        for ln in body.splitlines()
        if ln.strip() and not ln.strip().startswith(("#", "|", "---", "```", ">"))
    ]
    excerpt = " ".join(clean_lines)[:220]
    st = path.stat()
    cat = _classify_md_category(rel_path, title)
    return {
        "relPath": rel_path,
        "fileName": path.name,
        "title": title[:110],
        "category": cat,
        "headings": headings[:8],
        "excerpt": excerpt,
        "sizeKb": round(st.st_size / 1024, 1),
        "charCount": len(raw),
        "modifiedAt": datetime.fromtimestamp(st.st_mtime, tz=KST).strftime("%Y-%m-%d %H:%M"),
        "_textLower": f"{title}\n{' '.join(headings)}\n{body[:6000]}".lower(),
        "_bodySnippetSource": body[:5000],
    }


def _collect_all_md_paths() -> List[tuple[Path, str]]:
    root = Path(REPO_DIR)
    targets: List[tuple[Path, str]] = []
    skip_dirs = {"node_modules", ".git", ".venv", "__pycache__", "dist", ".astro", "output", "backups"}

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs and not d.startswith(".pytest")]
        for fn in filenames:
            if not fn.lower().endswith(".md"):
                continue
            full = Path(dirpath) / fn
            try:
                rel = full.relative_to(root).as_posix()
            except ValueError:
                continue
            targets.append((full, rel))

    targets.sort(key=lambda x: (0 if not x[1].startswith("src/content/projects/") else 1, x[1]))
    return targets


def build_knowledge_index(force: bool = False) -> Dict[str, Any]:
    now = time.time()
    if not force and _INDEX_CACHE["data"] is not None and (now - _INDEX_CACHE["ts"]) < _INDEX_TTL_SEC:
        return _INDEX_CACHE["data"]

    docs: List[Dict[str, Any]] = []
    for full, rel in _collect_all_md_paths():
        try:
            docs.append(_extract_md_meta(full, rel))
        except Exception:
            continue

    cat_counts: Dict[str, int] = {}
    total_kb = 0.0
    for d in docs:
        cat_counts[d["category"]] = cat_counts.get(d["category"], 0) + 1
        total_kb += float(d["sizeKb"])

    # Check SSOT core artifacts
    ssot_files = {
        "qualityRules": (Path(REPO_DIR) / "config" / "woojin_quality_rules.json").is_file(),
        "snsSafetyRules": (Path(REPO_DIR) / ".agents" / "rules" / "sns-upload-safety.md").is_file(),
        "agentsGuide": (Path(REPO_DIR) / "AGENTS.md").is_file(),
        "staffQuickGuide": (Path(STUDIO_DIR) / "docs" / "STAFF_QUICK_GUIDE.md").is_file(),
        "llmsTxt": (Path(REPO_DIR) / "public" / "llms.txt").is_file() or (Path(REPO_DIR) / "src" / "pages" / "llms.txt.ts").is_file(),
        "llmsFullTxt": (Path(REPO_DIR) / "src" / "pages" / "llms-full.txt.ts").is_file(),
        "robotsTxt": (Path(REPO_DIR) / "public" / "robots.txt").is_file() or (Path(REPO_DIR) / "src" / "pages" / "robots.txt.ts").is_file(),
    }

    idx = {
        "ok": True,
        "indexedAt": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "totalDocs": len(docs),
        "coreKnowledgeDocs": sum(1 for d in docs if d["category"] != "시공 사례"),
        "projectCaseDocs": sum(1 for d in docs if d["category"] == "시공 사례"),
        "totalSizeKb": round(total_kb, 1),
        "categories": cat_counts,
        "ssotStatus": ssot_files,
        "geoBestPractices": GEO_2027_BEST_PRACTICES,
        "_docs": docs,
    }
    _INDEX_CACHE["ts"] = now
    _INDEX_CACHE["data"] = idx
    return idx


def get_knowledge_hub_summary(force: bool = False) -> Dict[str, Any]:
    idx = build_knowledge_index(force=force)
    core_docs = [
        {k: v for k, v in d.items() if not k.startswith("_")}
        for d in idx["_docs"]
        if d["category"] != "시공 사례"
    ]
    core_docs.sort(key=lambda x: x["modifiedAt"], reverse=True)
    return {
        "ok": True,
        "indexedAt": idx["indexedAt"],
        "totalDocs": idx["totalDocs"],
        "coreKnowledgeDocs": idx["coreKnowledgeDocs"],
        "projectCaseDocs": idx["projectCaseDocs"],
        "totalSizeKb": idx["totalSizeKb"],
        "categories": idx["categories"],
        "ssotStatus": idx["ssotStatus"],
        "geoBestPractices": idx["geoBestPractices"],
        "recentCoreDocs": core_docs[:25],
    }


def search_knowledge_hub(query: str = "", category: str = "all", limit: int = 12) -> Dict[str, Any]:
    idx = build_knowledge_index()
    q = (query or "").strip().lower()
    tokens = [t for t in re.split(r"[\s,·/!?]+", q) if len(t) >= 2]
    scored: List[tuple[int, Dict[str, Any]]] = []

    for d in idx["_docs"]:
        if category and category != "all" and d["category"] != category:
            continue
        if not tokens:
            score = 10 if d["category"] != "시공 사례" else 1
            scored.append((score, d))
            continue
        score = 0
        t_low = d["title"].lower()
        h_low = " ".join(d["headings"]).lower()
        body_low = d["_textLower"]
        for tk in tokens:
            if tk in t_low:
                score += 25
            if tk in h_low:
                score += 15
            if tk in body_low:
                score += 6
        if score > 0:
            if d["category"] != "시공 사례":
                score += 4
            scored.append((score, d))

    scored.sort(key=lambda x: (x[0], x[1]["modifiedAt"]), reverse=True)
    items = []
    for sc, d in scored[: max(1, min(40, limit))]:
        clean = {k: v for k, v in d.items() if not k.startswith("_")}
        clean["relevanceScore"] = sc
        items.append(clean)
    return {
        "ok": True,
        "query": query,
        "category": category,
        "totalMatches": len(scored),
        "items": items,
    }


def read_knowledge_doc(rel_path: str) -> Optional[Dict[str, Any]]:
    rp = (rel_path or "").strip().replace("\\", "/")
    if not rp or not rp.lower().endswith(".md") or ".." in rp or rp.startswith("/"):
        return None
    root = Path(REPO_DIR).resolve()
    target = (root / rp).resolve()
    if not str(target).startswith(str(root) + os.sep) or not target.is_file():
        return None
    raw = target.read_text(encoding="utf-8-sig", errors="replace")
    return {
        "ok": True,
        "relPath": rp,
        "fileName": target.name,
        "sizeKb": round(target.stat().st_size / 1024, 1),
        "content": raw[:28000],
        "truncated": len(raw) > 28000,
    }


def build_ai_context_injection(topic: str, channel: str = "blog", max_chars: int = 850) -> str:
    """Retrieve grounded factual snippets from Woojin's MD Knowledge Hub + 2026–2027 GEO rules."""
    res = search_knowledge_hub(query=topic, category="all", limit=4)
    lines: List[str] = [
        "[우진토탈하우징 전사 지식 허브 · 2026–2027 GEO 인용 기준]",
        "- AI 검색 인용 최적화: 핵심 수치·자재 모델명(현대리바트·LX하우시스·현대L&C·백조씽크 깜포르테)·시공 기준을 상단에 구조화해 배치할 것.",
        "- 공식 SNS 분리: 인스타 @insil_van 단독(DDDD 툰 제외), 구 '동래점' 금지, 사상구 강변대로 570 D동 7호 / 051-311-0141 통일.",
    ]
    for it in res.get("items", [])[:3]:
        ex = (it.get("excerpt") or "").strip()[:150]
        if ex:
            lines.append(f"- 참고({it['category']} · {it['title'][:36]}): {ex}")
    out = "\n".join(lines)
    return out[:max_chars]
