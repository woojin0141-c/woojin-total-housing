# 우진토탈하우징 2026-12-27 시스템·콘텐츠·SNS 업데이트 종합 다이제스트 (중복 제외 신규분)

> **기준 일시**: 2026-12-27 KST (`main` 최신 커밋 `ded66aa`)  
> **포함 범위**: 2026-12-26 다이제스트 이후 새롭게 구현·배포·검증된 항목만 수록 (기존 업로드 자료 중복 제외)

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

---

## 5. 전 구간 시스템 로직 점검 결과 (2026-12-27 15:10 KST)

- **홈페이지 & GEO**: `audit-geo.mjs` **14/14 PASS**, 참조 이미지 **583/583 정상(누락 0건)**, `sync:test` **15/15 PASS**, `daily-traffic-report` **PASS**
- **통합관리센터 v4.1 (`8766`)**: `pytest` **68/68 PASS**, SQLite WAL 무결성 `ok`, 보호글(`LOCKED`) **49편** 보존, `/health`·`/api/health` **200/200**
- **SNS 안전 가드 (`shorts-pipeline`)**: `unittest` **13/13 PASS**, 공식 API 정상 (`YouTube valid=True`, `Instagram quota 1/100`), 사무실 PC 중복 스케줄 미등록 유지
- **전자계약 포털 (`251d59c`)**: `/api/health`·`/staff` **200/200**
- **보안 · Git**: `.env`·`studio.db`·토큰·백업 Git 추적 **0건**, 비밀정보 스캔 **0건**, `origin/main` (`ded66aa`) 클린 동기화 완료
