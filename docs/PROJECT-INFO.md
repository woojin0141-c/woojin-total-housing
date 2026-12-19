# 우진토탈하우징 공식 홈페이지 — 구현 정보 및 자료 총정리

> 기준일: 2026-12-19 / 기준 브랜치: `main` (`https://github.com/woojin0141-c/woojin-total-housing`)

이 문서는 **우진토탈하우징 (우진인테리어디자인)** 공식 홍보 홈페이지에 현재 구현된 업체 정보, 취급 자재, 프로세스, FAQ, 시공 사례, GEO(AI 검색 최적화) 설정, Google Drive 자동화 파이프라인, 파일 구조를 한눈에 볼 수 있도록 정리한 마스터 문서입니다.

---

## 1. 업체 기본 정보 (`src/data/company.json`)

| 항목 | 현재 반영 값 |
| --- | --- |
| **상호명** | 우진토탈하우징 (우진인테리어디자인) |
| **슬로건** | 부산·경남 주거·상업·관공서 인테리어 리모델링 및 건자재 도소매·전시장 |
| **대표전화** | `051-311-0141` (`+82-51-311-0141`) |
| **주소** | 부산광역시 사상구 강변대로 570 (엄궁동, 부산건축자재판매단지), 우편번호 `47031` |
| **매장·쇼룸 구성** | 부산건축자재판매단지 내 **1층 건자재 도소매 매장 / 2층 인테리어 상담 쇼룸** |
| **지도 링크** | 네이버 지도 길찾기 · 카카오맵 길찾기 연동 완료 |
| **영업시간** | 평일 09:00 ~ 18:00 / 토요일 09:00 ~ 15:00 / 일요일 휴무 *(2층 쇼룸 사전 예약 시 1:1 상담)* |
| **시공·공급 지역** | 부산광역시 전 지역 / 경상남도 창원·김해·양산·진주·거제·통영·밀양 등 경남 전 지역 |
| **현재 도메인** | `https://woojin-total-housing.pages.dev` *(임시 Cloudflare Pages 도메인)* |
| **네이버 블로그** | https://blog.naver.com/woojin0141 |
| **유튜브** | https://www.youtube.com/@인실반 *(인테리어실무반)* |
| **인스타그램** | *(미입력 — `company.json`에 URL 추가 시 헤더/푸터/연락처·JSON-LD 자동 노출)* |
| **대표자명 / 사업자번호** | `ceoName`, `businessNumber` 필드 구조화 완료 *(확정 시 입력하면 푸터·개인정보 처리방침에 자동 반영)* |
| **검색엔진 소유확인 코드** | `verification.naver`, `verification.google`, `verification.bing` 필드 구조화 완료 |
| **온라인 폼 연동** | `formEndpoint: "/api/inquiry"` (Cloudflare Pages Functions `POST /api/inquiry` — Google Apps Script/Resend 알림, 미설정 시 요약문 복사·문자·전화 폴백) |
| **쇼룸 실사 사진** | `showroomImages` 3종 구조화 완료 (`public/images/showroom/` 업로드 시 메인 자재 섹션 4:3 직각 프레임 자동 노출) |

---

## 2. 핵심 자격 및 경쟁력 (4대 강점)

1. **여성기업확인서 보유 (공공·관공서 수의계약)**
   - 중소벤처기업부 발급 여성기업확인서 보유 → 관공서·공공기관·학교 시설 수의계약 및 행정 서류 대응 가능
2. **현대L&C · 현대리바트 · 삼성 공식 파트너십**
   - 현대L&C 보닥필름 경남 총판/대리점, 현대리바트·삼성 파트너십 기반 정품 자재 직공급 및 시공 품질 보장
3. **미니멀 마감 특화 시공 (하이엔드 디테일)**
   - 무몰딩, 무걸레받이, 9mm 슬림 문선, 히든도어 등 목공·도배·필름 공정 연계 마감 특화
4. **1층 건자재 도소매 · 2층 인테리어 상담 쇼룸**
   - 부산건축자재판매단지 내 1층 도소매 신속 출고 + 2층 쇼룸 실물 자재 비교·1:1 상담 원스톱 인프라

---

## 3. 주요 사업 영역 & 6단계 시공 프로세스

### 주요 사업 영역 (3대 축)
- **01. 아파트 · 주택 · 상가 리모델링**: 미니멀 마감(무몰딩·무걸레받이·9mm 문선·히든도어), 현대리바트 주방·바스·맞춤가구, 삼성 파트너십 연계, 1층 직영 자재 기반 투명 견적
- **02. 관공서 · 공공기관 수의계약 시공**: 여성기업확인서 기반 수의계약, 준불연 현대보닥월 등 시험성적서 구비 자재, 견적·착공·준공 행정 서류 및 주말·야간 공정 운영
- **03. 1층 건자재 도소매 · 2층 자재 쇼룸**: 현대L&C 보닥필름 경남 총판/대리점 재고 운영, 1층 자재 도소매 출고, 2층 실물 샘플 비교·전담 상담

### 투명한 6단계 시공 프로세스 (`company.json > process`)
| 단계 | 영문명 | 제목 | 핵심 내용 |
| --- | --- | --- | --- |
| Step 01 | Inquiry | 1차 상담 및 예산 파악 | 전화(`051-311-0141`) 또는 온라인 예약으로 위치·평형·일정·예산 확인 |
| Step 02 | Showroom | 2층 쇼룸 실물 자재 미팅 | 보닥필름, 현대리바트, LX 디아망·에디톤 등 실물 샘플 비교 |
| Step 03 | Measurement | 현장 실측 및 상세 견적 | 설비·단열·바탕 상태 점검 및 1층 직영 기준 투명 공정별 견적서 제출 |
| Step 04 | Contract | 도면 · 자재 확정 및 계약 | 3D/도면·공정표 확정 및 계약 체결(관공서는 수의계약 서류 포함) |
| Step 05 | Construction | 공정별 전담팀 책임 시공 | 철거·설비·전기·목공·필름·도배·바닥·가구 공정별 체계적 관리 |
| Step 06 | Handover & A/S | 최종 검수 및 사후 관리 | 입주 전 마감 디테일 합동 검수 및 정품 자재 기준 책임 A/S 지원 |

---

## 4. 취급 브랜드 및 건자재 스펙 표

| 자재 분류 | 주요 취급 브랜드 및 제품군 | 특징 및 적용 분야 |
| --- | --- | --- |
| **인테리어 필름 / 벽면재** | 현대L&C 보닥필름 (경남 총판/대리점), 준불연 현대보닥월 | 다양한 컬러·우드·스톤 패턴 재고 운영, 상업·공공시설 소방법 대응 준불연 벽면재 공급 및 시공 |
| **주방 / 욕실 / 가구** | 현대리바트 (주방, 바스, 깜포르테 싱크볼, 더 룸 솔루션 맞춤가구) | 주거 동선에 맞춘 시스템 주방·욕실 설계, 사각 스텐 싱크볼 및 붙박이·드레스룸 맞춤 제작 |
| **벽지** | LX하우시스 디아망, 베스띠 | 회벽·페인트 질감의 프리미엄 실크벽지, 무몰딩·무걸레받이 마감에 최적화된 평활도 구현 |
| **바닥재** | LX 에디톤, 한솔마루, 데코타일, 카펫타일, 인조잔디 | 주거용 프리미엄 마루·스톤 바닥재부터 상가·오피스·관공서용 고내구성 타일·인조잔디까지 폭넓은 라인업 |
| **기타 / 설비** | 블라인드, 탄성코트, 휴젠뜨, 융스위치 | 욕실 복합환풍기(휴젠뜨), 미니멀 배선기구(융스위치), 베란다 결로 방지 탄성코트 및 맞춤 창호 블라인드 |

---

## 5. 자주 묻는 질문 (FAQ 6건)

1. **우진토탈하우징의 시공 가능 지역은 어디인가요?** — 부산광역시 전 지역 및 경상남도 주요 지역(창원·김해·양산·진주·거제·통영·밀양 등) 시공 및 1층 건자재 공급 대응.
2. **인테리어 상담 및 시공 절차는 어떻게 진행되나요?** — 1차 상담 → 2층 쇼룸 미팅·실측 → 상세 견적 → 계약·공정표 → 전담팀 책임 시공 → 최종 검수·A/S 6단계.
3. **견적은 어떤 기준으로 산출되나요?** — 평형·노후도·철거/설비 범위·마감 난이도·자재 등급별 투명 산출, 건자재 직영 도소매로 중간 유통비 절감.
4. **관공서 및 공공기관 수의계약 시공도 가능한가요?** — 중소벤처기업부 여성기업확인서 보유, 준불연 자재 시험성적서 및 착공·준공 행정 서류 지원.
5. **1층 건자재 도소매 매장과 2층 자재 쇼룸은 어떻게 이용할 수 있나요?** — 부산건축자재판매단지 내 1층 도소매 구매, 2층 실물 샘플 1:1 상담(사전 전화 예약 권장).
6. **무몰딩, 무걸레받이, 9mm 문선, 히든도어 같은 미니멀 마감 시공이 가능한가요?** — 석고보드 평탄화 목공부터 9mm 문선·히든도어·필름·도배까지 특화 시공.

---

## 6. 시공 사례 포트폴리오 현황 (`src/content/projects/`)

### A. 현재 웹사이트에 등록된 시공 사례 (총 5건)

| 순번 | 구분 | 제목 | 카테고리 | 지역 · 규모 | 사진 구성 | 파일 경로 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **2026 실사례 (자동 동기화)** | 부산 강서구 명지대방노블랜드 34평 욕실 리모델링 | 주거 리모델링 | 부산광역시 강서구 · 112㎡ (34평형) | 커버 1 + 상세 8 (WebP) | `src/content/projects/busan-gangseo-myeongji-daebang-34py-bathroom.md` |
| 2 | **2026 실사례 (자동 동기화)** | 명지 호반베르디움 34평 거실·주방·욕실 인테리어 | 주거 리모델링 | 부산광역시 강서구 명지동 · 112㎡ (34평형) | 커버 1 + 상세 8 + 시공전 1 (WebP) | `src/content/projects/myeongji-hobanjium-34py-remodeling.md` |
| 3 | 초기 샘플 | 부산 해운대구 34평 아파트 미니멀 전체 리모델링 | 주거 리모델링 | 부산광역시 해운대구 · 112㎡ (34평형) | 텍스트 샘플 | `src/content/projects/busan-minimal-apartment.md` |
| 4 | 초기 샘플 | 경남 김해 신축 상가·브랜드 오피스 인테리어 | 상업 공간 | 경상남도 김해시 · 148㎡ (45평형) | 텍스트 샘플 | `src/content/projects/gyeongnam-commercial-office.md` |
| 5 | 초기 샘플 | 부산·경남 공공기관 민원실 및 사무공간 환경개선 시공 | 관공서·공공기관 | 부산광역시 사상구 · 215㎡ (65평형) | 텍스트 샘플 | `src/content/projects/public-office-renovation.md` |

### B. 비분류 · 보류 현장 보고서 (`reports/unclassified-sites.md`, 총 8건)
- **정책**: 네이버 블로그 작성일이 **2026년**으로 명확히 매칭되고 완성 사진·오분류 검수를 통과한 현장만 자동 업로드.
- **보류 목록 (8건)**: `울산_천성리버타운`, `시립미술관`(실제 간판 부산현대미술관 확인), `화명동대림쌍용24평`, `안락매장`(이미지 없음), `명지중흥에듀오션`, `학장무학32평`, `동래동일스위트`, `동래 래미안포레스티지`.
- **후속 처리 방법**: 2026년 블로그 글이 있는 현장은 해당 Google Drive 폴더 안에 블로그 URL이 적힌 `link.txt`를 추가하면 다음 새벽 3시 자동 실행에서 반영됩니다.

---

## 7. 사이트 아키텍처 · GEO · 자동화 파이프라인

### 기술 스택 및 배포
- **프레임워크**: Astro v7 (`output: 'static'`), Tailwind CSS v4 (`@tailwindcss/vite`), `@astrojs/sitemap`
- **호스팅**: Cloudflare Pages (`npm run build` → 출력 폴더 `dist`)

### 페이지 라우트 및 핵심 기능
| 경로 | 파일 | 주요 기능 |
| --- | --- | --- |
| `/` | `src/pages/index.astro` | 히어로(A안) · 핵심 강점 4종 · 카테고리 필터 탭 포트폴리오 · 3대 사업 영역 · 6단계 프로세스 · 1px 자재 스펙 표 · FAQ 아코디언 · 지도 링크 & 밑줄 상담 폼 |
| `/projects` | `src/pages/projects/index.astro` | 전체 시공 사례 아카이브 및 카테고리 필터 |
| `/projects/[slug]` | `src/pages/projects/[slug].astro` | 상세 스펙 · Markdown 본문 · Before/After 갤러리 · 확대 라이트박스 · 이전/다음 사례 · `이 현장과 비슷한 조건으로 상담 신청` 프리필 버튼 · 블로그 원문 링크 |
| `/privacy` | `src/pages/privacy.astro` | 개인정보보호법 대응 개인정보 처리방침 (`company.json` 보호책임자·연락처 연동) |
| `/upload` | `src/pages/upload.astro` | 관리자 전용 모바일 현장 사진 업로드 (3중 비노출: `noindex`, `robots.txt` 차단, `sitemap`/`llms.txt`/`rss.xml` 제외) |
| `/404` | `src/pages/404.astro` | 미니멀 404 안내 페이지 |
| `/api/inquiry` | `functions/api/inquiry.ts` | Cloudflare Pages Functions 상담 폼 서버리스 접수 (Honeypot, Apps Script 302 호환, Resend 지원, 폴백 응답) |
| `/api/upload` | `functions/api/upload.ts` | Cloudflare Pages Functions 모바일 업로드 API (PIN 인증, Google Drive 폴더·`info.txt`·WebP 업로드, GitHub Actions 자동 트리거) |
| `/rss.xml` | `src/pages/rss.xml.ts` | 네이버 서치어드바이저 제출용 시공 사례 최신 글 RSS 2.0 피드 (`@astrojs/rss`) |
| `/llms.txt` | `src/pages/llms.txt.ts` | AI 검색엔진용 업체·자재·시공사례·FAQ 마크다운 평문 요약 자동 생성 |
| `/robots.txt` | `public/robots.txt` | `Googlebot`, `Bingbot`, `Yeti`, `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User` 허용 + `/upload` 차단 |
| `/sitemap-index.xml` | `@astrojs/sitemap` | 정적 빌드 시 전체 URL 사이트맵 자동 생성 (`/upload` 제외) |

### GEO(AI 검색 최적화) 구현 내역
- **JSON-LD (`src/layouts/BaseLayout.astro`)**: `LocalBusiness`(`HomeAndConstructionBusiness`) + `FAQPage` (모든 값이 `src/data/company.json`과 단일 연동)
- **상세 페이지 JSON-LD (`src/pages/projects/[slug].astro`)**: `Article` + `BreadcrumbList`
- **Open Graph & Twitter Card**: 페이지별 대표 이미지(`ogImage`) 및 메타 태그 자동 구성
- **시맨틱 HTML**: 텍스트 이미지 배너 금지, `<table>`/`<caption>`/`<th scope="col|row">` 자재 표, DOM 평문 노출 `<details>` FAQ 아코디언

### Google Drive · 네이버 블로그 자동화 파이프라인
- **스크립트**: `scripts/sync-drive.mjs`, `scripts/build-pr-body.mjs`
- **워크플로우**: `.github/workflows/sync-portfolio.yml` (매일 KST 새벽 3시 `cron: '0 18 * * *'` + `workflow_dispatch` 수동 실행)
- **핵심 규칙**:
  1. `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_DRIVE_FOLDER_ID`, `GEMINI_API_KEY`, `GEMINI_MODEL`(기본 `gemini-4-hydrogen`, 503 혼잡 시 재시도 및 폴백) 모두 환경변수/Secrets로 주입
  2. 아파트 동·호수 및 개인 연락처 정규식 자동 마스킹
  3. `sharp` 512px 썸네일 → Gemini Vision 분류(`after_best`/`before`/`exclude`) → 원본 WebP 변환(가로 최대 1600px, quality 80, EXIF 삭제)
  4. `TARGET_YEAR`(2026) 명확 매칭 현장만 업로드, 미매칭·오분류는 `reports/unclassified-sites.md`로 보류
  5. `src/data/synced-folders.json` + Frontmatter `driveFolderId` + Open PR 목록(`PENDING_PR_FOLDER_IDS`) 3중 중복 방지
  6. `main` 직접 푸시 금지 → `auto/sync-drive-YYYYMMDD-HHmm` 브랜치 PR 생성 및 `npm run build` 검증

---

## 8. 추후 선택 보완 체크리스트

- [ ] 부산건축자재판매단지 내 상세 동·호수 확정 시 `src/data/company.json > address` 수정
- [ ] 인스타그램 공식 계정 개설 시 `src/data/company.json > social.instagram.url` 입력
- [ ] 정식 도메인 구매·연결 시 `src/data/company.json > siteUrl` 및 `public/robots.txt > Sitemap` 동시 수정
- [ ] 온라인 상담 폼 자동 이메일/시트 접수 연동 시 `src/data/company.json > formEndpoint` 입력
- [ ] `reports/unclassified-sites.md` 보류 8건 중 2026년 블로그 글이 있는 폴더에 `link.txt` 추가
