# 우진토탈하우징 통합관리센터 v4.0 구축 완료 보고서 (2026-12-26)

본 문서는 **우진토탈하우징(우진인테리어디자인)** 전사 디지털 마케팅·AI 검색(GEO 2.0)·자동 업로드 품질 게이트·통합 관제 UI/UX·Gemini 하이브리드 AI 엔진·사내 표준 MCP 서버(`woojin-mcp-server`)로 이어진 **v4.0 3단계 통합 고도화**의 최종 아키텍처, 검증 결과, MCP 등록법 및 실무 사용법을 정리한 완료 보고서입니다.

---

## 1. v4.0 전체 아키텍처 (1~3단계 완성)

| 단계 | 핵심 산출물 | 주요 구현 내용 | 커밋 |
|---|---|---|---|
| **1단계** | **AI 검색(GEO 2.0) + 공통 품질 게이트** | • 공식 홈페이지 `/.well-known/agent-card.json` (A2A 규격) 및 `/api/company-facts.json` 신설 (`audit-geo.mjs` 14/14 통과, 듀얼 IndexNow 66 URL HTTP 200)<br>• 단일 규칙 소스 `config/woojin_quality_rules.json` 신설 → 스튜디오(블로그·인스타·유튜브), 쇼츠 자동 업로더(`shorts-pipeline/sns_safety_guard.py`), 구글 드라이브 동기화(`scripts/sync-drive.mjs`) 강제 연동<br>• 공식 홈페이지 시각 디자인·레이아웃·CSS 100% 무변경 유지 | `98f2a2b` |
| **2단계** | **통합관리센터 명칭 승격 + 5대 메뉴 UI/UX** | • `woojin-blog-studio` → **`우진토탈하우징 통합관리센터 v4.0`** 승격 (`우진통합관리센터.bat`, 포트 `8766` 고정, `--workers 1`)<br>• 좌측 5대 고정 사이드바(`오늘의 관제실`, `홈페이지·AI 검색 센터`, `마케팅·3채널 스튜디오`, `견적·계약·현장 포털 허브`, `자동화·시스템·가이드`) + 상단 원클릭 퀵 바 4종<br>• SQLite `geo_ai_citations` 테이블 신설(10대 핵심 AI 검색 질의 추적), 비주얼 견적·전자계약 포털(V6.1) 실시간 HTTP 200 헬스 체크, 신호등 판정(`🟢 바로 발행 / 🟡 1~2곳 보완 / 🔴 발행 보류`) + 1줄 행동 처방 | `8f55c5b` |
| **3단계** | **Gemini 하이브리드 AI + 사내 MCP 서버** | • `services/gemini_hybrid.py` + `routers/ai_hybrid_router.py`: 공식 `google-genai` SDK(`v3.12.0`, Interactions API, 기본 모델 `gemini-helium`, 구조화 JSON 출력) 기반 2단 하이브리드 엔진<br>• 3대 실무 AI 기능(`POST /api/ai/polish`, `/api/ai/hooks`, `/api/ai/geo-brief`) 및 UI `[✨ Gemini 하이브리드 제안]` 버튼 배치(블로그 검사·인스타 검사·3채널 현장 ROI)<br>• `mcp_server/woojin_mcp.py`: 공식 `mcp` SDK(`v2.4.1`, `stdio` 전송) 기반 읽기 전용·사전 검증 전용 5종 도구 서버(`woojin-mcp-server`) 구축 | 본 커밋 |

---

## 2. 핵심 모듈 구성

### A. 2단 하이브리드 AI 엔진 (`woojin-blog-studio/services/gemini_hybrid.py`)
1. **1단 (무료·즉시 로컬 엔진):** `kiwipiepy` 싱글톤(우진 자재 16어 사전) + `config/woojin_quality_rules.json`(7대 오타·구 동래점 금지어·상업어·공식 NAP·5태그 상한) + `data/style_dna.json`(담당자 문체 DNA) + `services/project_sync.py`(39건+ 실준공 사례)로 먼저 즉시 진단합니다.
2. **2단 (온디맨드 Gemini API):** 사용자가 `[✨ Gemini 하이브리드 제안]` 버튼을 클릭하고 `.env`에 `GEMINI_API_KEY`가 설정된 경우에만 `google-genai` Interactions API(`model="gemini-helium"`, `store=False`, Pydantic JSON 스키마)를 호출합니다.
3. **안전 후처리 & 무중단 폴백:**
   - Gemini 응답에도 7대 오타·구 `동래점 쇼룸` 후처리 가드를 한 번 더 적용해 오타 0건을 보장합니다.
   - `GEMINI_API_KEY`가 미설정이어도 에러 없이 로컬 자동 교정본·현장 템플릿 3안·공식 NAP 기반 Answer-First 팩트 블록을 반환합니다(`mode="local_fallback"`).

### B. 사내 표준 MCP 서버 (`woojin-blog-studio/mcp_server/woojin_mcp.py`)
모든 도구는 `readOnlyHint=True`, `destructiveHint=False`로 등록되며 실제 외부 발행·수정·삭제나 보호 화이트리스트 49편 잠금 해제를 절대 수행하지 않습니다.

1. `get_company_status()` — 블로그 W-Index · 49편 보호 수 · 유튜브 W-YT · 인스타 W-IG · 홈페이지 GEO 14/14 및 39건+ 사례 · 공식 NAP 요약
2. `check_content_quality(text, channel="blog")` — 공통 품질 게이트(7대 오타·구 동래점·상업어·인스타 5태그·블로그 유사도·NAP) 즉시 검증
3. `get_project_roi_matrix(only_missing_youtube=False)` — 39건+ 시공 사례 3채널 ROI 및 쇼츠 미제작(블로그 🟢 우선 정렬) 현장 추출
4. `list_geo_citation_targets()` — AI 검색 5종(퍼플렉시티·ChatGPT·제미나이·클로드·네이버 AI) 10대 질의 노출 현황 조회
5. `export_notebooklm_digest()` — 💼 우진토탈하우징 Gemini Notebook 최신화용 통합 Markdown 생성

---

## 3. 전수 검증 결과 (2026-12-26)

| 검증 항목 | 결과 | 세부 근거 |
|---|---|---|
| **자동 테스트 (`pytest -q`)** | **40 / 40 통과 (100%)** | `test_hardening.py`, `test_sns_engines.py`, `test_project_sync.py`, `test_stage3_roi_ui.py`, `test_quality_gate.py`, `test_control_center_v4.py`, `test_v4_hybrid_mcp.py` (실패 0 · 스킵 0) |
| **MCP 실전 `stdio` JSON-RPC 통신** | **통과** | `mcp.client.stdio`로 `python -m mcp_server.woojin_mcp` 실행 → `initialize` · `list_tools`(5종 확인) · `call_tool('get_company_status')` 정상 응답 (`051-311-0141` 포함 1,087B, stdout 오염 0건) |
| **실서버 헬스 & DB 보호 상태** | **HTTP 200 정상** | `http://127.0.0.1:8766/health` — `v4.0.0`, SQLite `WAL`, `defusedxml: true`, `kiwipiepy`, 전체 글 `287편`, 영구 보호 화이트리스트 **`49편` 무손상** |
| **실브라우저 E2E (PC 1440×900 · 모바일 390×844)** | **통과** | 블로그·인스타 하이브리드 다듬기, 3채널 ROI 쇼츠 3안·GEO 3줄 요약 & FAQ, 시스템 메뉴 전수 점검 — **JS 콘솔 오류 0건, 실패 요청 0건, 가로 넘침 0px** |
| **공식 홈페이지 무변경 원칙** | **준수** | 공식 홈페이지 `src/` · `public/` 시각 디자인·레이아웃·CSS 변경 0건, 기존 유튜브/인스타 댓글 100% 보존, 실제 네이버 블로그 무수정 |

---

## 4. Antigravity · Claude · Cursor MCP 10초 등록 방법

상세 가이드는 `woojin-blog-studio/mcp_server/README_MCP.md`에 수록되어 있습니다.

```json
{
  "mcpServers": {
    "woojin-mcp-server": {
      "command": "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio\\.venv\\Scripts\\python.exe",
      "args": ["-m", "mcp_server.woojin_mcp"],
      "cwd": "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio",
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

---

## 5. 직원 · 대표님 실무 사용법 요약

1. **프로그램 실행:** `woojin-blog-studio\우진통합관리센터.bat` 더블클릭 → 자동으로 포트 `8766` 실행 및 브라우저 오픈.
2. **블로그·인스타 발행 전 1분 검사 + AI 다듬기:**
   - 글을 붙여넣고 **[검사하기 (1초)]**로 무료 로컬 신호등을 확인한 뒤, 문장 다듬기가 필요할 때만 **[✨ Gemini 하이브리드 제안]** 클릭 → **[에디터에 적용]**.
3. **블로그 1위 현장 쇼츠·릴스 기획 & AI 검색 팩트 생성:**
   - **[마케팅 · 3채널 스튜디오 → 3채널 현장 ROI]**에서 현장을 고르거나 표 우측 **[✨ 제안]** 클릭 → 쇼츠·릴스 3안 또는 AI 검색(GEO) 3줄 요약·FAQ 즉시 복사.
4. **Gemini API 키 활성화(선택):**
   - `woojin-blog-studio\.env`에 `GEMINI_API_KEY=발급받은키`를 추가하고 배치 파일을 재실행하면 즉시 `gemini-helium` 모드로 승격됩니다(미설정 시 로컬 자동 교정 모드로 100% 정상 작동).

---

*공식 NAP (SSOT): 우진토탈하우징 (우진인테리어디자인) · 부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지 1층 매장 · 2층 쇼룸) · 051-311-0141 · 평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무*
