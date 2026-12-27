# 우진토탈하우징 2026-12-27 시스템·콘텐츠·SNS 업데이트 종합 다이제스트 (중복 제외 신규분)

> **기준 일시**: 2026-12-27 16:30 KST (오후 정기 백업 기준 · `woojin-total-housing` `main` `2dfe517` 기준 당일 8개 커밋 반영 / `woojin-contract-portal` `251d59c` 금일 신규 커밋 없음)  
> **포함 범위**: 2026-12-26 다이제스트 이후 2026-12-27 당일 새롭게 구현·배포·검증된 항목만 수록 (기존 업로드 자료 중복 제외)

---

## 0. 당일 Git 커밋 목록 & 저장소 현황 (2026-12-27 KST)

### A. 공식 홈페이지 · 스튜디오 · SNS (`d:\woojin home`, `woojin-total-housing`, 금일 8건)
- `2dfe517` — 구글 1클릭 리뷰 QR 카드(`public/images/woojin-google-review-qr.png`) 생성, `src/data/company.json` `googleReviewUrl` 추가, `docs/WOOJIN_MASTER_BACKUP_SSOT_2026-12-27.md` 발행
- `ded66aa` — 인스타그램 공식 Graph API `upload_type=resumable` 업로드 내장, 롱폼 v5.6 EBS 표준 · `woojin-blog-studio` 숏츠 브리지 개선
- `7d78964` — 신축 아파트 입주 가이드 2편에 최근 5년 이내(2024~2026) 검증 실적 및 2026.11 초신축 실사 4컷 추가
- `c2fd491` — 엄궁동 신축아파트(더샵 리오몬트) 전용 단독 가이드(사진 9컷 · 가격 선제시) 및 블로그/카페 원고 게시
- `aa24c1e` — 사상구·사하구·엄궁 신축 아파트 입주 가이드 및 배포용 원고 추가
- `f4b8090` — 고검색량 비용·비교 가이드 3편 추가, `/estimate` 공식 공개, 부산 시공 사례 6건 확장(45건 → 51건), 아침 리포트 채널별 유입 분석 추가
- `0675d44` — 내부 접속(`?woojin_exclude=1`) 및 자동화 브라우저(`navigator.webdriver`) 분석 집계 자동 제외 스위치 추가
- `a312df8` — `/daangn` 당근 단골 혜택 랜딩 사례·혜택 갱신(`textContent` XSS 보완), `daangn_upload_ledger.json` 갱신 및 `daily_shorts_autopilot.py` 보이스 폴백 수정

### B. 스태프·전자계약 포털 (`D:\woojin-contract-portal`, `woojin-contract-portal`)
- 최신 커밋: `251d59c` (2026-12-24, V6.1 제로스크롤 3컬럼 스튜디오 워크스페이스 및 6평형×3등급 프리셋) — 금일 신규 커밋 없음
- 미추적 폴더 `android-app/`는 업로드 대상에서 영구 제외 유지, `/api/health`·`/staff` HTTP 200 정상 운영 중

---

## 1. 홈페이지 방문자 정밀 분석 & 유입 극대화 업그레이드

1. **내부 접속 · 자동화 브라우저 자동 제외 스위치 (`src/layouts/BaseLayout.astro`)**
   - `?woojin_exclude=1` 1회 방문 시 해당 PC/스마트폰을 `localStorage`에 영구 등록해 Cloudflare Web Analytics 방문자 집계에서 자동 제외 (`?woojin_exclude=0`으로 해제).
   - `navigator.webdriver` 및 `localhost` 접속도 자동 제외해 실제 외부 고객 유입만 정밀 집계.
2. **아침 9시 리포트 채널별 유입 분석 고도화 (`scripts/daily-traffic-report.mjs`)**
   - 최근 7일 방문자를 **네이버 블로그 / 네이버 검색 / 네이버 스마트플레이스 / 구글 검색·지도 / 당근 비즈프로필 / 유튜브(@인실반) / 인스타그램(@insil_van) / AI 검색·Bing / 직접 접속**으로 자동 분류.
   - 핵심 랜딩별 방문수(`/projects`, `/guides`, `/estimate`, `/daangn`) 분리 집계.
3. **1분 비주얼 셀프 견적기 (`/estimate`) 공식 공개 전환 (`src/data/company.json`)**
   - `featureFlags.visualEstimatorEnabled: true` 활성화 → `index, follow` 검색 색인 허용, `WebApplication` + `FAQPage` + `BreadcrumbList` JSON-LD 노출, 헤더·CTA 연결 완료.

---

## 2. 신규 GEO 고검색량 가이드 5편 추가 (총 14편 · 전체 80페이지)

1. **2027 부산 20·30·40평대 아파트 올수리 평당 비용 현실표** (`/guides/busan-apartment-remodeling-cost-2027/`)
   - 20평대 2,400~4,200만 / 30평대 3,400~5,800만 / 40평대 4,800~8,500만 원 등급별·창호별 예산표.
2. **부산 욕실 리모델링 150만~450만 등급별 자재·공법 비교** (`/guides/busan-bathroom-remodeling-grade-comparison/`)
   - 부분 교체 150만~ / 300×600 덧방 220~290만 / 현대리바트 바스 320~410만 / 600각 포세린 호텔형 360~480만 / 전체 철거·조적 480만+.
3. **부산 구축 아파트 샷시(이건·LX·KCC) 교체 비용 & 단열 비교** (`/guides/busan-apartment-window-sash-comparison/`)
   - 20평대 750~1,100만 / 30평대 1,000~1,550만 / 40평대 1,450~2,100만 원 + 해안가 강풍·결로 시공 기준.
4. **사상구·사하구·엄궁 신축 아파트 입주 인테리어 가이드** (`/guides/busan-sasang-saha-eomgung-new-apartment-interior/`)
   - 엄궁 더샵 리오몬트(2027.06, 1,305세대) · 더샵 당리센트리체(2027.07) · 사하 경남아너스빌(2027.12) · 두산위브더제니스 센트럴 사하 타깃 + 2026.11 초신축 실사 6컷 + 엄궁 2층 쇼룸 1컷.
5. **엄궁동 신축아파트(더샵 리오몬트) 전용 단독 가이드 — 사진 9컷 · 가격 선제시** (`/guides/eomgung-thesharp-riomont-new-apartment-interior/`)
   - **최근 5년 이내 준공(2024~2026) 우진 신축 실적 4곳 명시**: 울산 다운2 우미린 더시그니처(2026.11), 명지 에코델타 푸르지오 센터파크(2025.06), 에코델타시티 e편한세상 센터포인트(2025.04), 동래 래미안포레스티지(2024.09).
   - **2026.11 초신축 실사 8컷 + 엄궁 3연동 중문 참고 1컷** 첨부.
   - **개별 공정 선제시 가격표(9종)** + **전용 59/72/84㎡ 인기 패키지 3단계 선제시표**:
     - A. 실속 필수 패키지: 59㎡ 290~370만 / 72·84㎡ 330~420만 원
     - B. 베스트 인기 패키지: 59㎡ 460~590만 / 72·84㎡ 530~680만 원
     - C. 하이엔드 풀업그레이드: 59㎡ 780~1,050만 / 72·84㎡ 890~1,220만 원
   - 네이버 블로그·입주민 카페·당근 복붙용 원고 2종 저장 (`docs/POST_EOMGUNG_THESHARP_RIOMONT_2027.md`, `docs/POST_SASANG_SAHA_EOMGUNG_NEW_APT_2027.md`).

---

## 3. 부산 아파트 신규 시공 사례 6건 추가 (45건 → 총 51건)

1. `busan-bukgu-hwamyeong-daelim-ssangyong-24py` — 부산 북구 화명동 대림쌍용강변타운 24평 리모델링
2. `busan-saha-jangrim-wilderheim-24py-reform` — 부산 사하구 장림동 윌더하임 24평 보닥필름·도배·2.2T 장판 실속 리뉴얼
3. `busan-geumjeong-guseo-lotte-castle-remodeling` — 부산 금정구 구서롯데캐슬1단지 스톤 텍스처 무몰딩·실링팬 리모델링
4. `busan-saha-hadan-skview-remodeling` — 부산 사하구 하단 SK뷰 화이트&우드 대면형 아일랜드·우드 실링팬 리모델링
5. `busan-donggu-choryang-dongwon-remodeling` — 부산 동구 초량동원로얄듀크 라운드 우물 간접조명·블랙 실링팬 리모델링
6. `busan-sasang-hakjang-muhak-32py-remodeling` — 부산 사상구 학장동 무학아파트 32평 무몰딩·히든도어·프레임리스 유리 중문 리모델링

---

## 4. 외부 채널 연동 · SNS 공식 API 운영 및 Resumable Upload 내장

1. **유튜브 (`@인실반` 인테리어실무반)**:
   - 채널 프로필 외부 링크 4종 추가·게시 완료 (공식 홈페이지, 1분 셀프 견적기, 네이버 블로그, 인스타그램).
   - 미답변 시청자 댓글 **9/9건** 공식 YouTube Data API v3로 맞춤 답글 완료.
2. **인스타그램 (`@insil_van`)**:
   - 공식 Instagram Graph API `upload_type=resumable` 방식으로 **해운대 반여아시아선수촌 48평 홈투어 릴스** 업로드 완료 (`https://www.instagram.com/reel/DhcFr82KMTk/`).
   - 기존 미답변 고객 댓글 **17/17건** + 신규 릴스 첫 유도 댓글 **1건** (총 18건) 공식 API로 답글 완료.
   - `shorts-pipeline/instagram_graph_uploader.py`에 외부 URL 없이 로컬 MP4를 직접 전송하는 **Meta 공식 Resumable Upload** 정식 내장 및 단위 테스트(`test_13`) 통과.
3. **검색엔진 · AI 색인**:
   - Bing Webmaster Tools GSC 연동·사이트맵 제출 완료 확인.
   - Global IndexNow (Bing · ChatGPT Search) 및 Naver SearchAdvisor (Yeti) **83개 URL 동시 HTTP 200 제출 완료**.

- **구글 1클릭 리뷰 QR 자산**: `public/images/woojin-google-review-qr.png` 생성 및 `src/data/company.json` 내 `googleReviewUrl`(`https://g.page/r/CfxRvw_3jsYyEBM/review`) 연동 완료.
- **통합 마스터 백업 SSOT 갱신**: `docs/WOOJIN_MASTER_BACKUP_SSOT_2026-12-27.md` 발행으로 공식 채널·시공 실적·시스템 검증 결과 단일 진실 공급원 최신화.
- **당근마켓 단골 랜딩(`/daangn`) & 원장 갱신**: 엄궁 롯데캐슬리버 46평·명지 중흥테라스·엄궁 대림 32평·구평 자유 23평 등 추천 사례 교체, `textContent` 기반 에러 메시지 안전 렌더링 적용 및 `docs/ad-ops/daangn_upload_ledger.json` 갱신.

---

## 5. 변경된 주요 URL · 시공 사례 수 · 운영 지표 요약

- **주요 신규/갱신 URL**:
  - `https://woojin-total-housing.pages.dev/estimate/` (1분 비주얼 셀프 견적기 공식 공개)
  - `https://woojin-total-housing.pages.dev/daangn/` (당근 단골 혜택 랜딩 갱신)
  - `https://woojin-total-housing.pages.dev/guides/busan-apartment-remodeling-cost-2027/`
  - `https://woojin-total-housing.pages.dev/guides/busan-bathroom-remodeling-grade-comparison/`
  - `https://woojin-total-housing.pages.dev/guides/busan-apartment-window-sash-comparison/`
  - `https://woojin-total-housing.pages.dev/guides/busan-sasang-saha-eomgung-new-apartment-interior/`
  - `https://woojin-total-housing.pages.dev/guides/eomgung-thesharp-riomont-new-apartment-interior/`
  - `https://g.page/r/CfxRvw_3jsYyEBM/review` (구글 1클릭 리뷰 공식 링크)
- **운영 지표 (2026-12-27 기준)**:
  - 홈페이지 시공 사례 **51건** (+6건, 전일 45건 대비) · 실무 가이드 **14편** (+5편) · 권역 허브 **6개** · 정적 빌드 **80페이지** · IndexNow 제출 **83 URL**
  - 통합관리센터(`8766`) 보호글(`LOCKED`) **49편** 유지 · 유튜브(`@인실반`) 미답변 댓글 **9/9건** 답글 · 인스타(`@insil_van`) 신규 릴스(`DhcFr82KMTk`) 발행 및 댓글 **18건** 답글

---

## 6. 전 구간 시스템 로직 점검 결과 (2026-12-27 KST)

- **홈페이지 & GEO**: `audit-geo.mjs` **14/14 PASS**, 참조 이미지 **583/583 정상(누락 0건)**, `sync:test` **15/15 PASS**, `daily-traffic-report` **PASS**
- **통합관리센터 v4.1 (`8766`)**: `pytest` **68/68 PASS**, SQLite WAL 무결성 `ok`, 보호글(`LOCKED`) **49편** 보존, `/health`·`/api/health` **200/200**
- **SNS 안전 가드 (`shorts-pipeline`)**: `unittest` **13/13 PASS**, 공식 API 정상 (`YouTube valid=True`, `Instagram quota 1/100`), 사무실 PC 중복 스케줄 미등록 유지
- **전자계약 포털 (`251d59c`)**: `/api/health`·`/staff` **200/200**
- **보안 · Git**: `.env`·`studio.db`·토큰·백업·`android-app/` Git 추적 **0건**, 비밀정보 스캔 **0건**, `origin/main` 클린 동기화 완료

---

## 7. 다음 작업 시 이어갈 핵심 메모 (TODO)

1. **구글 비즈니스 프로필(GBP) 2027 새해 이벤트 최종 게시**: `public/images/events/woojin-2027-newyear-event.png` 포스터 첨부 후 게시 상태 확인.
2. **네이버 스마트플레이스 홈페이지 주소 확인**: 스마트폰 스마트플레이스 앱 → 업체정보 → 홈페이지에 `https://woojin-total-housing.pages.dev` 연결 상태 점검.
3. **정식 커스텀 도메인 연결 여부 결정 (선택)**: 도메인 확정 시 `src/data/company.json` · `public/robots.txt` · Cloudflare Pages 301 리다이렉트 일괄 적용.
4. **내부 접속 제외 스위치 적용**: 대표님 PC·스마트폰 브라우저에서 `https://woojin-total-housing.pages.dev/?woojin_exclude=1` 1회 방문으로 내부 트래픽 제외 등록 유지.
