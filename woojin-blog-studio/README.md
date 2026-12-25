# 우진토탈하우징 통합관리센터 v4.1

우진토탈하우징의 **공식 홈페이지·AI 검색(GEO) · 네이버 블로그(`woojin0141`) · 유튜브(`@인실반`) · 인스타그램(`@insil_van`) · 비주얼 견적·전자계약 포털(V6.1)**을 하나의 5대 메뉴 관제 화면에서 관리하는 전사 통합 관리 웹 시스템입니다.

---

## 1. 5대 좌측 사이드바 메뉴 + 상단 원클릭 액션 바 (v4.0)

| 메뉴 | 화면명 | 핵심 기능 |
|---|---|---|
| **🏠** | **오늘의 관제실** | 상단 5대 신호등 카드(홈페이지 GEO·블로그·유튜브·인스타·견적 포털) + `오늘의 추천 작업 TOP 3` 원클릭 바로가기 |
| **🌐** | **홈페이지 · AI 검색(GEO) 센터** | `llms.txt` · `agent-card.json` · `company-facts.json` 실시간 상태, GEO 14항목 점검, IndexNow 즉시 색인, AI 검색 5종 10대 핵심 질의 노출 추적 보드(`geo_ai_citations`), 자동 업로드 품질 게이트 실행 이력 |
| **📣** | **마케팅 · 3채널 스튜디오** | 7개 세그먼트 서브탭: `[네이버 블로그(건강점수·전체 글 49편 보호)]` `[발행 전 1분 검사]` `[키워드 발굴]` `[유튜브 @인실반]` `[인스타 @insil_van]` `[3채널 현장 ROI]` `[🎬 숏츠 제작·오토파일럿]` |
| **📋** | **견적 · 계약 · 현장 포털 허브** | 비주얼 V6.1 견적·전자계약 포털(`woojin-contract-portal`) HTTP 200 연결 상태 배지 + 공식 홈페이지·모바일 업로드(`/upload`)·구글 드라이브·스마트플레이스·구글 비즈니스 프로필 바로가기 |
| **⚙️** | **자동화 · 시스템 · 가이드** | APScheduler 예약 작업 상태, 원클릭 SQLite 무중단 백업(최근 14개 보관), 네이버·유튜브 PT·메타·제미나이 API/쿼터 현황, 직원 PC 공유 주소, 내장 `직원 실무 퀵 가이드` 뷰어 |

---

## 2. 실행 방법 (`--workers 1` 단일 워커 · 포트 `8766` 고정)

SQLite WAL 및 APScheduler 중복 실행 방지를 위해 반드시 `--workers 1`로 실행합니다.

```powershell
cd woojin-total-housing\woojin-blog-studio
.\우진통합관리센터.bat
# 호환 실행: .\start_studio.bat
# 또는 직접 실행:
.\.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8766 --workers 1
```

- **API 키 미설정 시:** 탭 6·7·8 상단의 **[샘플 미리보기]** 토글 또는 **Studio CSV / Meta CSV 드래그&드롭**으로 에러 없이 즉시 사용할 수 있습니다.
- **테스트 검증:** `.\.venv\Scripts\python.exe -m pytest -q`

---

## 3. 환경변수 (`.env.example` → `.env`)

| 변수명 | 용도 |
|---|---|
| `NAVER_SEARCHAD_*`, `NAVER_APIHUB_*` | 네이버 검색량·연관키워드·블로그 문서수 API (24시간 SQLite 캐시 + QPS/일일 리미터 적용) |
| `YOUTUBE_API_KEY`, `YOUTUBE_OAUTH_CLIENT_SECRET_PATH` | YouTube Data/Analytics/Reporting API 연동 (`search.list` 영구 차단, `America/Los_Angeles` 쿼터 분리) |
| `META_GRAPH_ACCESS_TOKEN`, `META_IG_BUSINESS_ID` | Instagram Graph API `v26.0` 자사 인사이트 및 Business Discovery 경쟁사 조회 |
| `WOOJIN_HOMEPAGE_REPO_PATH` | 공식 홈페이지 로컬 경로 (미지정 시 상위 저장소 자동 탐색, 미발견 시 `llms-full.txt` 폴백) |
| `STUDIO_ACCESS_TOKEN`, `STUDIO_ENV` | 사내 LAN/Tailscale 상태 변경 요청 토큰 인증 및 `production` 모드 `/docs` 비활성화 |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini 하이브리드 AI 도우미 (`google-genai` SDK, 기본 `gemini-helium`, 미설정 시 로컬 자동 교정 폴백) |

---

## 4. 사내 표준 MCP 서버 (`woojin-mcp-server`)

Antigravity · Claude Desktop · Cursor 등 외부 AI 에이전트가 통합관리센터의 최신 데이터를 읽기 전용 MCP(`stdio`) 도구 5종(`get_company_status`, `check_content_quality`, `get_project_roi_matrix`, `list_geo_citation_targets`, `export_notebooklm_digest`)으로 조회할 수 있습니다. 10초 등록 JSON 설정은 [`mcp_server/README_MCP.md`](mcp_server/README_MCP.md)를 참고하세요.
