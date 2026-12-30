# AGENTS.md — 우진토탈하우징 공식 홈페이지 유지보수 및 GEO 규칙

이 문서는 **우진토탈하우징 (우진인테리어디자인)** 공식 홍보 홈페이지 저장소에서 향후 시공 사례 추가, 업체 정보 수정, 디자인 및 기능 개선 작업을 수행하는 AI 에이전트와 개발자가 반드시 준수해야 할 아키텍처 및 GEO(AI 검색 최적화) 규칙을 정의합니다.

---

## 1. 기술 스택 및 배포 환경

- **프레임워크**: Astro (정적 출력 `output: 'static'`)
- **스타일링**: Tailwind CSS v4 (`@tailwindcss/vite`)
- **사이트맵**: `@astrojs/sitemap` (`dist/sitemap-index.xml` 및 `dist/sitemap-0.xml` 자동 생성)
- **호스팅**: Cloudflare Pages (`npm run build` → 출력 폴더 `dist`)

---

## 2. 데이터 분리 원칙 (필수 준수)

업체 기본 정보와 시공 사례 콘텐츠는 페이지 코드(`.astro`)에 하드코딩하지 않고 아래 단일 소스 파일로 분리해 관리합니다.

### A. 업체 기본 정보 (`src/data/company.json`)
- **관리 항목**: 상호명, 대표전화, 주소(1층 도소매 / 2층 쇼룸 안내), 영업시간, 도메인(`siteUrl`), 시공 가능 지역, 핵심 자격/강점, SNS 링크(네이버 블로그, 유튜브, 인스타그램), 취급 브랜드·자재 표 데이터(`materials`), 자주 묻는 질문(`faqs`).
- **연동 범위**: `src/data/company.json`을 수정하면 다음 항목이 빌드 시 자동 반영됩니다.
  - `astro.config.mjs`의 `site` 설정 및 `@astrojs/sitemap` URL
  - `src/layouts/BaseLayout.astro`의 `LocalBusiness`(`HomeAndConstructionBusiness`) 및 `FAQPage` JSON-LD
  - 메인 페이지(`src/pages/index.astro`)의 헤더·푸터·자재 표·FAQ·연락처·SNS 링크
  - AI 요약 파일 `src/pages/llms.txt.ts` (`/llms.txt`)
- **도메인 변경 시 주의사항**: 추후 정식 도메인 연결 시 아래 두 곳을 함께 수정합니다.
  1. `src/data/company.json`의 `"siteUrl"`
  2. `public/robots.txt`의 `Sitemap:` URL (`https://새도메인/sitemap-index.xml`)

### B. 시공 사례 포트폴리오 (`src/content/projects/*.md`)
- 새로운 시공 사례는 페이지 코드를 직접 편집하지 말고 `src/content/projects/` 폴더에 영문 슬러그 기반 `.md` 파일을 추가합니다. (예: `busan-sasang-office.md`)
- 스키마는 `src/content.config.ts`에서 검증됩니다. 필수 Frontmatter 필드:
  ```yaml
  ---
  title: "시공 사례 제목"
  category: "주거 리모델링" # 허용값: "주거 리모델링" | "상업 공간" | "관공서·공공기관"
  location: "부산광역시 사상구"
  area: "112㎡ (34평형)"
  duration: "4주"
  completedDate: "2026-11"
  summary: "한두 문장 핵심 요약 (메타 description 및 llms.txt에 사용됨)"
  highlights:
    - "핵심 시공 포인트 1"
    - "핵심 시공 포인트 2"
  materials:
    - "적용 브랜드 및 자재 1"
  featured: true
  order: 4
  # 이하 필드는 선택 항목 (주로 Google Drive 자동화 파이프라인에서 채움)
  # coverImage: "/images/projects/busan-sasang-office/cover.webp"
  # coverAlt: "시공 완료 거실 전경"
  # gallery:
  #   - src: "/images/projects/busan-sasang-office/after-01.webp"
  #     alt: "주방 시공 완료 컷"
  # beforeImages:
  #   - src: "/images/projects/busan-sasang-office/before-01.webp"
  #     alt: "시공 전 거실 상태"
  # blogUrl: "https://blog.naver.com/woojin0141/..."
  # driveFolderId: "구글드라이브폴더ID"
  # needsReview: true
  ---
  ```
- 이미지 저장 경로 규칙: 시공 사례별 이미지는 `public/images/projects/<slug>/` 아래에 WebP(최대 가로 1600px, quality 80, EXIF 삭제)로 저장하고, Frontmatter에는 `/images/projects/<slug>/...` 경로를 기록합니다.
- 자동화 파이프라인(`scripts/sync-drive.mjs` + `.github/workflows/sync-portfolio.yml`) 규칙:
  - 기존 수동 작성 `.md` 파일과 `src/data/company.json`은 절대 덮어쓰지 않습니다.
  - **명확한 2026년 자료만 업로드**: 네이버 블로그 작성일이 `TARGET_YEAR`(기본 `2026`)로 명확히 매칭되고, 완성 사진·오분류 검수를 통과한 현장만 `src/content/projects/`에 업로드합니다.
  - **비분류·오분류·미매칭 보류 보고서**: 블로그 미매칭, 이전 연도(2025년 이전), 간판 불일치/오분류 의심, 완성 사진 부족 현장은 홈페이지에 올리지 않고 `reports/unclassified-sites.md` 및 `reports/unclassified-sites.json`에 기록해 나중에 수동 처리합니다.
  - 이미 동기화된 폴더는 `src/data/synced-folders.json`, Frontmatter의 `driveFolderId`, 그리고 검수 대기 중인 Open PR 목록(`PENDING_PR_FOLDER_IDS`)으로 중복 PR 생성을 방지합니다.
  - 폴더명·블로그 본문·생성 결과의 아파트 동·호수 및 개인 연락처는 반드시 정규식으로 마스킹해 제목·슬러그·본문에 노출되지 않게 유지합니다.
  - `main` 브랜치에 직접 푸시하지 않고 `auto/sync-drive-YYYYMMDD-HHmm` 브랜치로 PR을 생성해 검수 후 병합합니다.
- Markdown 파일을 추가하고 빌드하면 다음이 자동 업데이트됩니다:
  - 메인 페이지 시공 사례 섹션 (`/#projects`)
  - 포트폴리오 아카이브 (`/projects`)
  - 개별 상세 페이지 (`/projects/[slug]`) + `Article` / `BreadcrumbList` JSON-LD
  - `sitemap-index.xml` 및 `/llms.txt`

---

## 3. GEO (AI 검색 최적화) 필수 유지 규칙

디자인이나 문구를 수정할 때 아래 GEO 규칙을 절대 훼손하지 않습니다.

1. **시맨틱 HTML 텍스트 및 표 유지**
   - 핵심 정보(상호, 주소, 전화번호, 취급 브랜드, 시공 스펙, FAQ)는 절대 텍스트가 포함된 이미지(JPG/PNG 배너)로 대체하지 않습니다.
   - 취급 브랜드 및 자재 안내는 반드시 `<table>`, `<caption>`, `<thead>`, `<tbody>`, `<th scope="col|row">`를 갖춘 시맨틱 HTML 표로 유지합니다.
   - FAQ 답변은 검색 및 AI 크롤러가 즉시 읽을 수 있도록 DOM에 평문 텍스트로 렌더링합니다.
2. **구조화 데이터 (JSON-LD) 유지**
   - 공통 레이아웃(`src/layouts/BaseLayout.astro`)의 `LocalBusiness` (`HomeAndConstructionBusiness`) 및 `FAQPage` JSON-LD를 유지합니다.
   - 화면에 표시되는 정보와 JSON-LD 값이 어긋나지 않도록 항상 `src/data/company.json`에서 읽어 생성합니다.
3. **크롤러 정책 (`public/robots.txt`) 유지**
   - `Googlebot`, `Bingbot`, `OAI-SearchBot`, `PerplexityBot`의 `Allow: /` 정책을 유지합니다.
   - `Sitemap:` 경로는 반드시 `@astrojs/sitemap`이 생성하는 `sitemap-index.xml`을 가리켜야 합니다.
4. **AI 요약 파일 (`src/pages/llms.txt.ts` → `/llms.txt`) 유지**
   - 업체 개요, 자격·강점, 취급 자재, 주요 페이지 경로, 시공 사례, FAQ가 마크다운 평문 형태로 `/llms.txt`에서 정상 응답되도록 유지합니다.

---

## 4. 디자인, 커뮤니케이션 및 작업 검증 규칙

- **브랜드 톤앤매너 (미니멀 건축·인테리어 스튜디오 톤)**:
  - 순백(`#FFFFFF`)과 웜 아이보리(`#F8F7F4`) 배경 + 딥 차콜(`#181818`) 텍스트, 직각 프레임(`0px`)과 `1px` 얇은 구분선(`#E5E3DD`), Pretendard 폰트를 유지합니다.
  - 딥 네이비 배경, 그라데이션, 둥근 카드(`rounded-xl`), 그림자(`shadow`), 알약 배지, 불필요한 아이콘은 사용하지 않습니다.
- **응답 규칙 (PC·모바일 공통)**:
  - 사용자가 짧게 지시해도 위 `AGENTS.md` 규칙과 GEO 설정은 항상 유지해서 작업합니다.
  - 작업 완료 후에는 **결과**와 **사용자가 클릭해야 할 항목**만 쉬운 한국어로 **3줄 이내**로 간결하게 안내합니다.
- **작업 후 필수 검증**:
  1. `npm run build` 실행 시 오류 없이 정적 파일이 `dist/`에 생성되는지 확인합니다.
  2. `dist/robots.txt`, `dist/sitemap-index.xml`, `dist/llms.txt`, `dist/index.html` 내 JSON-LD 포함 여부를 확인합니다.

---

## 5. 최신 AI 검색(GEO)·웹 환경 상시 최신화 및 최상위 노출 원칙 (영구 규칙)

이 홈페이지는 **네이버(Yeti · AI 브리핑), 구글(Googlebot · AI Overviews), ChatGPT Search(OAI-SearchBot), Perplexity(PerplexityBot/User), Claude(Claude-SearchBot/User)** 등 국내·글로벌 검색엔진 및 최신 AI 답변 엔진에서 **최상위 노출·인용**을 유지하는 것을 최우선 목표로 합니다.

향후 홈페이지 유지보수·점검·기능 개선 작업을 수행하는 모든 AI 에이전트와 개발자는 다음 최신화 기준을 상시 점검하고 반영합니다.

1. **최신 AI 크롤러 및 웹 표준 헤더 상시 최신화**
   - `public/robots.txt`: 신규 주요 AI 검색·에이전트 크롤러(`OAI-SearchBot`, `ChatGPT-User`, `GPTBot`, `PerplexityBot`, `Perplexity-User`, `Claude-SearchBot`, `Claude-User`, `claude-web`, `Google-Extended`, `Applebot-Extended`, `DuckAssistBot`, `MistralAI-User`, `Yeti`, `NaverBot` 등)의 `Allow: /` 정책을 최신 상태로 유지합니다. (`/upload` 관리자 경로는 항상 `Disallow: /upload` 유지)
   - `public/_headers`: `Content-Signal: search=yes, ai-input=yes, ai-train=yes`, `Link` 디스커버리 헤더(`/llms.txt`, `/sitemap-index.xml`, `/rss.xml`), `/upload`의 HTTP `X-Robots-Tag: noindex, nofollow`를 유지합니다.
2. **구조화 데이터(Schema.org) 및 최신성(Freshness) 신호 유지**
   - `BaseLayout.astro`의 `LocalBusiness`(`HomeAndConstructionBusiness`), `WebSite`, `WebPage`(`dateModified` 자동 갱신 + `SpeakableSpecification`), `FAQPage`, `HowTo` 및 상세 페이지의 `Article`·`BreadcrumbList`·`VideoObject` JSON-LD를 최신 Schema.org 표준에 맞춰 유지합니다.
   - `sameAs`(네이버 블로그, 유튜브, 인스타그램), 정확한 NAP(상호·주소·전화번호) 일치성을 절대 훼손하지 않습니다.
3. **AI 인용 친화적 콘텐츠 구조 (Answer-First & Passage Citability)**
   - 가이드(`/guides`), 지역 허브(`/areas`), 시공 사례(`/projects`)는 AI가 그대로 인용할 수 있도록 **핵심 요약(Answer-First) → 비교/스펙 HTML 표 → 구체적 수치·자재·실적 근거 → FAQ** 순서를 유지합니다.
   - `/llms.txt`, `/llms-full.txt`, `/rss.xml`에 최신 갱신일과 신규 실사례가 빌드 시 자동 반영되도록 유지합니다.
4. **즉시 색인(IndexNow) 및 정기 자동 점검**
   - 배포 시 `scripts/ping-indexnow.mjs`가 글로벌 IndexNow(`api.indexnow.org`)와 네이버 서치어드바이저(`searchadvisor.naver.com/indexnow`)에 최신 URL을 자동 제출합니다.
   - 매주 자동 실행되는 `.github/workflows/geo-freshness-audit.yml`과 `scripts/audit-geo.mjs`로 최상위 노출 기술 요소(크롤러·헤더·JSON-LD·비노출 보안·색인 핑)를 상시 검증합니다.
   - 사용자가 "최신화", "점검", "노출 강화"를 요청하면 최신 AI 검색 알고리즘·크롤러·웹 성능(Core Web Vitals) 동향을 웹 검색으로 먼저 확인한 뒤, 검증된 최신 표준을 이 저장소에 반영합니다.

---

## 6. `woojin-blog-studio` v2.0 영구 개발·보안·운영 규칙

`woojin-blog-studio/`는 우진토탈하우징 네이버 블로그(`woojin0141`) 전용 로컬 진단·사전검사·키워드 분석 웹 애플리케이션입니다.

### A. 기술 스택
- **백엔드:** Python 3.13 + FastAPI + Starlette(`>=1.0.1`) + Uvicorn(`--workers 1` 단일 워커 필수)
- **데이터베이스:** SQLite (`data/studio.db`, WAL 모드)
- **형태소/문서:** `kiwipiepy` 싱글톤(`num_workers=4` + 우진 자재·공법 사용자 사전 16어) + `openpyxl` + `defusedxml>=0.7.1`
- **네트워크/스케줄/테스트:** `httpx`(HTTP/1.1+ 명시), `apscheduler`, `pytest`

### B. 절대 금지 규칙 (위반 시 즉시 중단)
1. **실제 네이버 블로그(`woojin0141`) 비침습 원칙 (단, 사람 최종 확인 확장 보조 예외):** 어떤 스크립트·API·에이전트도 사용자 개입 없이 네이버 블로그 게시글을 무인 자동 수정·삭제·자동 발행하지 않습니다.
   - **2026-12-26 대표님 승인 예외 (`Woojin Editor Bridge`):** 사용자가 직접 로그인한 크롬 브라우저에서 전용 확장 프로그램으로 **비잠금(`is_locked = 0`) 글**에 한해 제목·오타·하단 CTA·3+3+2 태그 수정 패치를 **기존 사진 100% 보존** 상태로 입력 보조하는 것은 허용합니다. 단, 서버·확장 양단에서 **🔒 보호 49편+ 차단**, **주 3편·14일 쿨다운 강제**, **최종 `[발행]` 버튼 자동 클릭 금지(반드시 사람이 직접 확인 후 클릭)**, **비밀번호/쿠키 수집 금지**를 영구 강제합니다.
2. **보호 화이트리스트(`LOCKED` 49편+) 불변 원칙:** SQLite `posts.is_locked = 1` 보호 레코드를 자동 해제하거나 변조하지 않습니다.
3. **테스트 우회 금지:** 테스트 삭제, 주석 처리, `pytest.mark.skip`으로 검증 게이트를 통과하는 행위를 절대 금지합니다.
4. **비밀정보 노출 금지:** API 키·토큰(`NAVER_*`, `STUDIO_ACCESS_TOKEN`)·비밀번호를 코드에 하드코딩하거나 Git에 커밋하지 않습니다(`.env`는 `.gitignore` 영구 유지).

### C. SQLite 동시성 · FastAPI 비블로킹 · 보안 표준
- **SQLite 연결 표준:** 모든 연결은 `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;`을 적용합니다.
- **쓰기 트랜잭션 표준:** 다단계 쓰기·쿼터 차감·백업 메타 갱신은 반드시 `BEGIN IMMEDIATE` 컨텍스트 매니저(`write_tx`)를 사용합니다.
- **무중단 백업:** `sqlite3.Connection.backup()` API만 사용하며 `backups/db/`에 날짜별 보관(최근 14개 자동 로테이션)합니다.
- **FastAPI 비블로킹:** `Kiwi(num_workers=4)`는 `lifespan`에서 1회만 초기화합니다. `async def` 라우트에서 동기 블로킹 호출(`sqlite3`, `openpyxl`, `kiwipiepy`, `httpx` 동기)은 금지하며 `def` 라우트 또는 `anyio.to_thread.run_sync()`로 분리합니다.
- **LAN/Tailscale 보안:** `TrustedHostMiddleware` + 화이트리스트 `CORSMiddleware`(와일드카드 `*` 금지), `STUDIO_ACCESS_TOKEN` 상태변경 검증, `STUDIO_ENV=production` 문서 엔드포인트 비활성화, 엑셀 ZIP Bomb/매직바이트 검증, 내보내기 수식 인젝션 방어(`'`), 프론트엔드 `textContent`/`escapeHtml` 표준을 준수합니다.
- **도메인 세부 스킬:** 보안 규칙은 `.agents/skills/security-hardening/SKILL.md`, 네이버 API/RSS 수집·쿼터 규칙은 `.agents/skills/sns-api-collectors/SKILL.md`를 따릅니다.
- **현장↔블로그 매핑 규칙:** 현장↔블로그 매핑 시 1:1 중복 `logNo` 배정 금지 및 마크다운 원문 URL·GREEN 원본 우선 원칙을 준수합니다.

### D. 필수 검증 게이트 (커밋 전 100% 통과 필수)
1. `cd woojin-blog-studio && .\.venv\Scripts\python.exe -m pytest -q` 전체 통과 (skip/실패 0건)
2. 로컬 서버 `GET /health` 및 `GET /api/health` HTTP 200 응답 확인
3. `git status`에서 `.env`, `studio.db`, `backups/` 미포함 확인

---

## 7. 우진토탈하우징 롱폼 영상 제작 영구 표준 (v5.1 Golden Standard)

향후 모든 유튜브 롱폼(16:9) 제작·개선 작업은 아래 6대 영구 기준을 예외 없이 준수합니다. (기준 엔진: `shorts-pipeline/ae_vfx_renderer.mjs` + `shorts-pipeline/build_longform_v5_ebs.py`)

1. **방송 교양 스타일 고정 (`styleMode: "ebs"`) — AI 느낌 전면 금지**
   - **글씨체·자막:** `Gmarket Sans Bold/Medium`(본문 + 얇은 조사 + `#F0553C` 강조), `나눔손글씨 펜`(감성 필기체), `배민 도현체`(대형 주황 `#FFA41B` 강조)를 사용하며, **배경 박스 없는 방송용 외곽선 자막**, `[Q]` 질문 박스, 주황/화이트 프로그램 뱃지, 주황 테두리 PIP 액자를 적용합니다.
   - **금지:** 어두운 반투명 AI 글래스 자막 박스, 네온 사이언 HUD, 가짜 AI 생성 쇼룸/회사소개 이미지는 절대 사용하지 않습니다.
   - **실제 브랜드 자산:** 우상단 로고와 엔드카드(웜 아이보리 `#F8F7F4`)는 반드시 2026-12-28 확정 공식 로고(`shorts-pipeline/brand_assets/logo_white_transparent.png` 어두운/실사 배경용 · `logo_black_transparent.png` 밝은 아이보리/견적표/엔드카드 배경용, 기존 대비 **+50% 확대 배치**: 우상단 높이 `104px` · 엔드카드 중앙 높이 `290px`)와 실제 4K 현장·대표님·직원 촬영본을 사용합니다.
2. **소비자 고민 공감 → 맞춤 해결 서사 고정**
   - 업체 강점·시공 사례를 먼저 자랑하지 않고, **초반(CH 01)에 소비자의 현실 고민·불편함·시공 후회 포인트를 먼저 공감**한 뒤 우진토탈하우징의 정밀 실측·실물 매칭·사전 3D 검증·전담팀 마감으로 해결하는 흐름을 유지합니다.
3. **오해 소지 절대 수치 표현 영구 금지**
   - 대사·자막·뱃지·범퍼·썸네일·`upload_info.txt` 전 구간에서 **`1mm`, `0mm`, `1밀리미터`, `0밀리미터`, `오차 ZERO`** 같은 절대 수치 표현을 금지하며, **`정밀한 실측`**, **`디테일한 마감`**, **`빈틈없는 밀착 마감`**으로 통일합니다. (파이프라인 내 `misleading_pat` 가드 영구 유지)
4. **실물 4K 품질 및 화면 정합성 게이트 (v5.4 영구 재발 방지)**
   - 실제 영상 비중 **`≥ 40%`**, 정지 컷 최대 **`≤ 5.5초`**, 연속 정지(`parallax`) 컷 **`≤ 3컷`**, 중복 사진 **`0건`**.
   - **사전 하드 게이트 강제:** 렌더링 전 코드에서 (1) `vid_ratio >= 0.40`, (2) `max_consec_parallax <= 3`, (3) `overlay_video` 소스 잔여 길이 `>= scene_dur` (concat 드리프트 원천 차단), (4) `slider_wipe`(`leftImagePath`/`rightImagePath`)·`ebsCallout`(`target`/`labelPos`/`title`, `ae_vfx_renderer.mjs` try/catch 폴백으로 자막 억제 차단), (5) 컴포지트 이미지 **Safe Zone(`y=156..860`)** 준수로 EBS 상단 뱃지·하단 자막 겹침 0건을 강제합니다.
   - **화면 오류 금지:** 보호비닐(`LIVART` 필름/자재 박스 등) 미제거 도어, 욕실 등 주제 외 공간, 인물 뒷모습 컷, 빈 벽·어두운 바닥 클로즈업, 기존 블로그 워터마크 중복 노출을 사전 검수에서 100% 차단합니다.
5. **사용량·API 85% 절감 영구 워크플로우**
   - **10초 프리뷰 선행 필수:** 본 30fps 렌더링 전에 반드시 `--preview-only`로 전 컷 1프레임 검수 시트(`preview_sheet_01/02.jpg`)를 먼저 육안 확인한 뒤, 오류가 0건일 때만 본 렌더링을 1회 실행합니다.
   - **영구 해시 캐시 유지:** `OUT_DIR/_cache/`(음성 `tts_cache/` + 영상 `clips_cache/`)를 삭제하지 않고 변경된 컷만 부분 합성·부분 렌더링하며, 생성 완료된 나노바나나 FX 매트·썸네일 키비주얼은 영구 재사용합니다.
6. **방송급 인코딩 & 공통 품질 게이트 (v5.6 무잘림 오디오·BGM·AE 파트타이틀 표준)**
   - `1920×1080 30fps`, `bt709` 색공간(`-pix_fmt yuv420p -color_range tv -colorspace bt709`), **`≥ 7.0 Mbps` / `≥ 150 MB`**, `AAC 192k 48kHz`.
   - **음성 강제 트림(`max_dur`) 영구 금지:** 모든 문장은 **`0.97x` (10% 느린 차분한 방송 톤) + 문장 끝 `0.45초` 호흡 패딩**으로 끝까지 100% 완창되도록 컷 길이를 음성에 맞추며, 렌더링 전 `pad_dur >= slow_dur + 0.40` 및 **말 끝 `0.25초` 구간 무음(`tail_rms < 0.005`) 하드 게이트**로 말 잘림 0건을 강제합니다.
   - **방송용 BGM & AE 파트 타이틀 표준:** BGM은 피크 정규화(`0.88`) + 자동 덕킹(`0.36/0.78 × 0.52`, 대사 중 `-13~-14 dB`)으로 은은하게 깔고, 각 파트 시작 컷에는 화면 중앙 **AE 마스크 리빌 타이틀 + 디졸브 소멸(`ebsPartTitle`, 자막 `delay: 1.85`)**을 적용합니다.
   - **화면-음성 공간 일치성 & 자가복구 렌더링:** 대사가 말하는 공간과 영상 공간이 100% 일치해야 하며(세로 실물 영상은 `_prepare_portrait_to_16x9` 블러 확장 프레임 활용, NG 컷 전면 금지), 렌더링은 **6컷 소배치 + 150초 타임아웃 자동 복구(`[AUTO-RECOVER]`)**를 영구 적용합니다.
   - 공식 상호 `우진토탈하우징 (우진인테리어디자인)`, 롱폼 전용 UTM(`utm_medium=longform`), 해시태그 정확히 5개, `config/woojin_quality_rules.json` PASS를 강제합니다.
   - **사전 검토·승인 없는 업로드 영구 금지 (2026-12-29 확정):** 롱폼·숏츠·릴스 모든 영상은 완성 파일과 QA 검수 시트를 대표님께 먼저 보고하고 **해당 영상에 대한 명시적 승인**을 받은 뒤에만 유튜브/인스타그램 공식 API 업로드 또는 예약 큐 등록을 실행합니다. 또한 FFmpeg `zoompan`(정수 픽셀 떨림 유발)은 영구 금지하며, 3D 하이브리드는 반드시 **Blender 실제 강체 3D 렌더링 → Omni V2V → 동일 공법·동일 현장 실물 매칭** 표준을 따릅니다.


