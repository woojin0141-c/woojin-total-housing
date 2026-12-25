# 우진 블로그·SNS 스튜디오 v3.0 (WOOJIN 3-CHANNEL STUDIO)

우진토탈하우징의 **네이버 블로그(`woojin0141`) · 유튜브(`@인실반`) · 인스타그램(`@insil_van`)** 3채널을 하나로 진단하고, 공식 홈페이지(`woojin-total-housing`)의 전체 시공 사례(39건+, 신규 추가 자동 반영)와 연동해 현장별 ROI를 추적하는 로컬 웹 스튜디오입니다.

---

## 1. 8개 화면 구성 (v3.0)

| 탭 | 화면명 | 핵심 기능 |
|---|---|---|
| **01** | **건강점수** | 네이버 블로그 `W-Index`, 월간·일간 조회수 그래프, 유입 검색어 TOP 15, 통계 엑셀 드래그&드롭(TOP 30 인기글 자동 보호) |
| **02** | **전체 글 관리** | 287편+ 게시글 검색·등급 필터, 🔒 수정금지 화이트리스트(49편+), 주 3편 저속 수정 & 14일 쿨다운·순위 추적, 비로그인 안전 실노출 확인 |
| **03** | **글쓰기 검사** | `kiwipiepy` 싱글톤 기반 1초 사전검사(분량·형태소·우진 말투·내부/홈페이지 겹침·5대 감점·A/B/C CTA & 3+3+2 태그), 공유 임시저장, A4 인쇄 |
| **04** | **키워드·일정표** | 대표님↔담당자 실시간 글쓰기 일정표, 네이버 API 월간 검색량·포화도 조회(24h 캐시·리미터), 1~5등 상위글 핵심 단어 비교 |
| **05** | **공유·업데이트** | 직원 PC 공유 주소(Tailscale/LAN), 네이버 RSS 새 글·공식 홈페이지 동기화, 안전 운영 5가지 약속 |
| **06** | **📺 유튜브 지수** | `W-YT Index v2.0`, PT 기준 3버킷 쿼터 배지, `2026-08-24` 코호트·3분 쇼츠 2중 판별, 5대 영역 레이더(경쟁 채널 비교)·주간 추세선, 최근 30편 진단·현장 매핑, `kiwipiepy` 문의 댓글 모아보기, Studio CSV 업로드 |
| **07** | **📸 인스타 지수** | `W-IG Index v2.0`(Graph `v26.0`, 폐지 메트릭 11종 차단), 릴스 3초 스킵률 신호등(`45%`/`65%`), 반복시청계수, `profile_links_taps` 전환 분해, 좋아요 `숨김`·100명 미만 `N/A(표본 부족)` 구분, **발행 전 5태그·오타 캡션 진단기**, Meta CSV 업로드 |
| **08** | **📊 3채널·현장ROI** | 홈페이지 전체 시공 사례 동적 로드(하드코딩 없음) × 블로그·유튜브·인스타 통합 매트릭스, 수식 인젝션 방어 **주간 통합 Excel** 및 **NotebookLM 백업용 Markdown** 원클릭 내보내기 |

---

## 2. 실행 방법 (`--workers 1` 단일 워커 필수)

SQLite WAL 및 APScheduler 중복 실행 방지를 위해 반드시 `--workers 1`로 실행합니다.

```powershell
cd woojin-total-housing\woojin-blog-studio
.\start_studio.bat
# 또는 직접 실행:
.\.venv\Scripts\python.exe -m uvicorn app:app --host 0.0.0.0 --port 8765 --workers 1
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
