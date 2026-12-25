# 우진토탈하우징 야간 전사 정밀 보정 및 검증 완료 보고서 (2026-12-26)

- **작성 일시**: 2026-12-26 00:48 KST
- **대상 저장소**: `woojin-total-housing` (`main` 브랜치 — 공식 홈페이지 · 유튜브 쇼츠 업로더 · `woojin-blog-studio` 통합)
- **안전 규칙 준수**:
  - 유튜브(`@인실반`)·인스타그램(`@insil_van`) 기존 댓글 및 직원 댓글 삭제·필터링 0건 (현행 유지)
  - 실제 네이버 블로그(`woojin0141`) 자동 수정·삭제·발행 0건 / 보호 잠금(LOCKED) 49편 무손상
  - 이미 색인된 홈페이지 프로젝트 URL 슬러그(`myeongji-qeendem`, `myeongji-hobanjium` 등) 변경 0건
  - `.env`, `secrets/`, `studio.db`, `backups/` 미커밋 유지 및 테스트 `skip`/삭제 0건

---

## 1. Part 1~3 저장소별 커밋 해시 및 수정 상세

| 단계 | 커밋 해시 | 커밋 메시지 | 변경 파일 수 | 핵심 수정 내역 |
|---|---|---|---|---|
| **Part 1** (공식 홈페이지) | `896994d` | `fix(site): remove sample leftovers, normalize brand spelling, unify Pastella 46.4py and NAP links` | 16개 | 가짜 샘플 잔재 제거, 7대 오타·브랜드 표기 통일, 쇼룸 개발 문구 제거, 정관파스텔라 46.4평 통일, NAP·영업시간·유튜브 고유 ID URL 통일 |
| **Part 2** (유튜브 쇼츠 업로더) | `884db80` | `feat(shorts): enforce Woojin conversion link, phone and hours in YouTube descriptions` | 4개 | 신규 업로드 모든 영상 설명란에 무료견적 UTM 링크·대표전화·영업시간 블록 자동 고정 + `#reservation` URL 보존 정규식 보강 |
| **Part 3** (블로그·SNS 스튜디오) | `25bf2f6` | `docs(studio): add 1-page staff quick guide and verify Part 1 corpus sync` | 1개 | Part 1 최신 39건 코퍼스 재동기화 검증(정관파스텔라 46.4평 반영), 댓글 현행 유지 확인, 직원용 1페이지 실무 매뉴얼 신설 |

*(참고: 직전 선행 커밋 — `f5e8143` 현장↔블로그 1:1 중복 배정 차단·GREEN 우선, `6ee60f2` 연작 1·2·3편 점유 풀 가드, `0a4998c` 유튜브 `@인실반` 실데이터 최초 동기화)*

### 세부 수정 항목 요약
1. **가짜 샘플 잔재 전수 제거 (3개 파일, 0건 잔존 검증)**
   - `src/data/guides.ts`: `"공공기관 민원실"` → `"공공기관 회의실·강의실·문화시설·전시관"`, `"해운대 34평"` → `"좌동SK뷰 24평 · 안락SK뷰 74평"` 실준공 사례로 치환
   - `src/data/estimator-catalog.json`: `"해운대 34평"` → `"안락SK뷰 74평"` 치환
   - `docs/PROJECT-INFO.md`: 초기 샘플 3건 슬러그(`busan-minimal-apartment`, `gyeongnam-commercial-office`, `public-office-renovation`) 제거
2. **맞춤법·브랜드 표기 7종 일괄 통일 (7개 파일, URL 슬러그 100% 보존)**
   - `팬트리(장)` 교정: `src/content/projects/busanjingu-samhan-goldenview-35py-remodeling.md`, `src/content/projects/ulsan-daun2-umirin-34py-interior.md`
   - `힘펠 휴젠뜨` 교정: `src/content/projects/gijang-jeonggwan-pastella-bathroom-remodeling.md`, `src/content/projects/myeongji-hobanjium-34py-remodeling.md`, `src/pages/daangn.astro`
   - `깜포르테` 교정: `src/content/projects/myeongji-hobanjium-34py-remodeling.md`, `src/content/projects/busan-suyeong-gwang-an-beach-green-22py.md`
   - `실링팬` 교정: `src/content/projects/ulsan-daun2-umirin-34py-interior.md`
   - `아메리칸스탠다드` 교정: `src/content/projects/gijang-jeonggwan-pastella-bathroom-remodeling.md`
   - `LX하우시스` · `현대L&C` 교정: `src/content/projects/daedae-lotte-castle-33py-remodeling.md`
3. **쇼룸 플레이스홀더 개발 문구 제거 (`src/pages/index.astro`)**
   - `"실사 사진 등록 시 자동 표시"` 문구 및 개발 주석 삭제 → `"부산건축자재판매단지 직영 공간 · 사전 예약 1:1 맞춤 상담"`으로 교체
4. **정관파스텔라 평형 스펙 통일 (3개 파일)**
   - `src/content/projects/gijang-jeonggwan-pastella-bathroom-remodeling.md`, `src/data/guides.ts`, `src/data/synced-folders.json`에서 혼재된 `109㎡ (33평형)` 표기를 전수 정리해 **`153㎡ (46.4평형 타운하우스)` / `46.4평`**으로 통일
5. **NAP · 영업시간 · 유튜브 고유 채널 ID 링크 통일 (4개 파일)**
   - `src/data/company.json`, `src/pages/llms.txt.ts`, `src/pages/llms-full.txt.ts`, `docs/CHANNEL_UTM_LINKS.md`
   - 주소(`부산광역시 사상구 강변대로 570, D동 7호`), 전화(`051-311-0141`), 영업시간(`평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무`) 일치
   - 문자·외부 발송용 유튜브 링크에 한글 깨짐 방지 고유 채널 ID URL(`https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g`) 반영
6. **유튜브 쇼츠 자동 업로더 설명란 전환 블록 고정 (`shorts-pipeline/`)**
   - `sns_safety_guard.py`, `daily_shorts_autopilot.py`, `youtube_uploader.py`, `test_sns_safety_guard.py`
   - 신규 업로드 모든 영상 설명란에 아래 블록 자동 삽입(중복 삽입 방지 멱등 처리, `#reservation` URL 프래그먼트 보호):
     ```text
     ▶ 무료 견적 · 2층 쇼룸 상담 예약
     https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts#reservation
     ▶ 대표전화 (부산·경남·울산 시공 & 1층 건자재 도소매): 051-311-0141
     ▶ 위치: 부산 사상구 강변대로 570, D동 7호 (평일 08:30~18:00 / 토 08:30~16:00)
     ```
7. **직원용 1페이지 실무 매뉴얼 신설**
   - `woojin-blog-studio/docs/STAFF_QUICK_GUIDE.md` 생성 (보호 잠금 49편 규칙, 탭 3 블로그 진단, 탭 7 인스타 5태그 진단, 탭 8 미제작 현장 발굴, 공식 NAP 요약)

---

## 2. 전체 검증 결과표

| 검증 영역 | 실행 명령 / 엔드포인트 | 결과 | 핵심 수치 / 비고 |
|---|---|---|---|
| **홈페이지 프로덕션 빌드** | `npm run build` | ✅ PASS | **63페이지** 빌드 완료 (7.16s) |
| **홈페이지 단위 테스트** | `sync:test`, `report:test`, `estimator:test` | ✅ PASS | 전체 통과 (`estimator:test` **8/8**) |
| **`dist/` 전수 QA** | HTML · JSON-LD · 내부링크 · 금칙어 스캔 | ✅ PASS | HTML 63p, JSON-LD **343블록 오류 0건**, 깨진 링크 **0건**, 샘플 잔재 **0건**, `/upload` 3중 제외 유지 |
| **Cloudflare Pages 실배포** | `https://woojin-total-housing.pages.dev/` 외 3종 | ✅ HTTP 200 | 쇼룸 문구 교체, 정관파스텔라 `153㎡ (46.4평)`·`휴젠뜨`·`아메리칸스탠다드`, `/llms-full.txt` 채널 ID 실반영 확인 |
| **IndexNow 즉시 색인 핑** | `node scripts/ping-indexnow.mjs` | ✅ HTTP 200 | **64개 URL** — 키 검증 HTTP 200, IndexNow Global (Bing·ChatGPT·Yandex) **HTTP 200**, Naver Yeti **HTTP 200** |
| **쇼츠 업로더 안전 가드** | `test_sns_safety_guard.py` | ✅ PASS | **9/9 통과** (`test_09` 전환 링크·전화·영업시간·`#reservation` 보존 검증) |
| **스튜디오 전체 테스트** | `woojin-blog-studio` `pytest -q` | ✅ PASS | **27/27 통과** (0 failed, 0 skipped, 39.72s) |
| **스튜디오 실서버 헬스** | `GET http://127.0.0.1:8766/health` (`--workers 1`) | ✅ HTTP 200 | SQLite `WAL`, `defusedxml=True`, `kiwipiepy`, 블로그 **287편**, 보호 잠금 **49편** 무손상 |
| **홈페이지 코퍼스 재동기화** | `POST /api/sync/homepage` | ✅ HTTP 200 | 39개 프로젝트 + `llms-full.txt` = **40문서** 동적 로드, 정관파스텔라 `153㎡ (46.4평형 타운하우스)` 즉시 반영 |

---

## 3. 최신 39건 현장 3채널 ROI 요약 (중복 `logNo` 0건 검증)

- **총 홈페이지 시공 사례**: **39건** (`projectCount = 39`)
- **네이버 블로그 매핑**: **36건** 매핑 / 3건 미매핑 / **중복 `logNo` 0건** (`DUPLICATE_LOGNOS = []`) / 종합 `W-Index 78.1`
- **유튜브(`@인실반`) 매핑**: **13건** 매핑 / 26건 미매핑 / 종합 `W-YT Index 68.5 (B)` (전체 97편: 쇼츠 73 · 롱폼 24, 기존 댓글 100% 보존)
- **인스타그램(`@insil_van`) 매핑**: **0건** (Meta 토큰 또는 Business Suite CSV 연동 대기)
- **정관파스텔라 최신 반영 확인**:
  - `slug`: `gijang-jeonggwan-pastella-bathroom-remodeling`
  - `area`: **`153㎡ (46.4평형 타운하우스)`** / 제목 `...정관파스텔라 46.4평 타운하우스 욕실`
  - 블로그: `224401837010` (🟢 `GREEN`, 블로그 탭 1위, 보호 잠금) · 유튜브: 2편 (조회 1,183 · 문의댓글 1)

### 블로그 상위노출(🟢 GREEN)인데 유튜브 영상이 아직 없는 우선 제작 후보 (12건 중 1위 8건)

| 순위 | 현장명 | 블로그 순위 | 월 조회수 | 블로그 `logNo` |
|---:|---|---|---:|---|
| 1 | 다대롯데캐슬몰운대 33평 | **1위** | 124 | `224407229193` |
| 2 | 장림윌더하임 28평 | **1위** | 107 | `224390687341` |
| 3 | 부산 동래구 안락SK뷰 74평 대형평수 리모델링 | **1위** | 102 | `224387655973` |
| 4 | 김해 삼계구산아이파크 맞춤가구 | 6위 | 94 | `224433078347` |
| 5 | 명지 대방노블랜드 | 3위 | 66 | `224436257941` |
| 6 | 부산 하단 가락타운3단지 학생방 리바트 더룸 솔루션 | **1위** | 62 | `224279814907` |
| 7 | 명지 퀸덤 | 5위 | 35 | `224370941202` |
| 8 | 명지 호반베르디움 | 2위 | 26 | `224275216724` |
| 9 | 전포협성그린피아 | **1위** | 16 | `224328852574` |
| 10 | 해양수산부 국립수산물품질관리원 회의실 | **1위** | 15 | `224379255140` |
| 11 | 부산 사하구 신평 한성임호 44평 구축 올리모델링 | **1위** | 12 | `224217915488` |
| 12 | 명륜2차아이파크 | **1위** | 0 | `224518533988` |

---

## 4. 12/26 아침 대표님 직접 확인·진행 외부 수동 항목 (4줄 요약)

1. **인스타그램(`@insil_van`) 연동**: Meta 시스템 사용자 영구 토큰(`META_GRAPH_ACCESS_TOKEN`, `META_IG_BUSINESS_ID`)을 `woojin-blog-studio/.env`에 입력하거나, 탭 7에서 Meta Business Suite CSV를 1회 업로드해 주세요.
2. **사상구 1·2층 쇼룸 실사 사진 3장 등록**: 매장 외관·1층 건자재 도소매·2층 쇼룸 실사 사진 3장을 `public/images/showroom/`에 넣으면 메인 페이지 쇼룸 영역에 즉시 표시됩니다.
3. **구글 비즈니스 프로필 & 네이버 스마트플레이스**: 웹사이트 주소에 `docs/CHANNEL_UTM_LINKS.md`의 UTM 링크 반영 여부와 신년(2027) 상담 안내 게시물 1건 등록을 확인해 주세요.
4. **주간 네이버 블로그 저속 정비(선택)**: Week 1 작업 A 완료 후 48시간 경과 시점에 작업 B(`224416222885` 필름 매장 안내 핀셋 보정)를 승인제로 진행하시면 됩니다.
