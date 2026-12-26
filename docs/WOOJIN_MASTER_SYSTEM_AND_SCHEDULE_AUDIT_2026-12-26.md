# 우진토탈하우징 전사 시스템 · 자료 · 자동 스케줄 · 대화창 통합 감사 보고서 (2026-12-26)

> **감사 기준 (대원칙 SSOT)**
> 1. **제1 최우선 규칙**: `.agents/rules/sns-upload-safety.md` (**SNS Automation Safety Rules v2026.12** — 공식 API 전용·브라우저 RPA 영구 금지·비공개 6~24h 지터 예약·정각 `:00` 금지·새벽 01~05시 차단·인스타 +2~4h 교차 시차·해시태그 ≤5개·AI 고지·Circuit Breaker)
> 2. **우진토탈하우징 통합관리센터 v4.1 대원칙** (`AGENTS.md` + `config/woojin_quality_rules.json` — 공식 NAP SSOT·7대 오타/구 동래점 자동 차단·실제 네이버 블로그 비침습·보호 화이트리스트 49편 불변·유튜브/인스타 기존 댓글 100% 보존·SQLite WAL & `--workers 1`·테스트 우회 금지)
> 3. **광고 자율 최적화 절대 가드레일** (`docs/ad-ops/C2_OPTIMIZATION_RULES.md` — 월 20만 원 예산 고정·네이버 일 5,660원 상한·당근 월 3만 원 컷오프·자동결제 금지·금지어 `보닥월` 차단)

---

## 1. 우진토탈하우징 전체 저장소 · 서비스 · 자료 자산 현황

| 구분 | 경로 / 배포 URL | 역할 및 핵심 자산 | 현재 상태 |
|---|---|---|---|
| **① 공식 홈페이지 & GEO 2.0** | `woojin-total-housing` (`main`)<br>https://woojin-total-housing.pages.dev/ | Astro 63p, 실준공 **39건**, 가이드 8편, 권역 허브 6개, 당근 랜딩 `/daangn`, A2A `/.well-known/agent-card.json`, `/api/company-facts.json`, `/llms.txt`, `/llms-full.txt`, 7대 오타·정관파스텔라 46.4평 통일 | ✅ HTTP 200 · GEO 14/14 통과 · 듀얼 IndexNow 200 |
| **② 우진토탈하우징 통합관리센터 v4.1 (메인 관제)** | `woojin-total-housing/woojin-blog-studio/`<br>`우진통합관리센터.bat` → **`http://127.0.0.1:8766`** | FastAPI(`--workers 1`, SQLite WAL), 블로그 287편 진단(**보호 잠금 49편 무손상**), 유튜브 `@인실반` 97편·인스타 `@insil_van` 3채널 ROI, **탭 9 숏츠 스튜디오 통합**, Gemini 하이브리드 AI, 사내 표준 MCP 서버(`woojin-mcp-server` 5종 읽기 전용 도구) | ✅ v4.1.0 정상 가동 (포트 `8766` 단일 관제) |
| **③ AI 숏폼 파이프라인 (`shorts-pipeline`)** | `woojin-total-housing/shorts-pipeline/`<br>출력: `D:\숏츠\_daily_reports\` | 숏츠 제작 스튜디오 7대 자동 포맷 랜덤 3편(`studio_random`: 서로 다른 3현장 × 3포맷), 듀얼 원패스 음성(B안 Gemini 3.8 + C-1안 대표님 `ceo_main`), 3D+Omni 5대 무결함 법칙, 공식 YouTube Data API v3(`인테리어실무반` OAuth 연결 완료) + 공식 Instagram Graph API | ✅ 유튜브 OAuth 완료 (`client_secrets.json` · `youtube_token.json` 로컬+Drive 동기화) |
| **④ 비주얼 견적 · 전자계약 포털 V6.1** | `woojin-contract-portal` (`251d59c`)<br>https://woojin-contract-portal.a-boss89.workers.dev | Cloudflare Workers + Google Sheets 견적서 연동 + 모바일 전자서명·계약 포털 (통합관리센터 v4.1 허브에서 실시간 헬스 체크) | ✅ `origin/main` 최신 · 정상 배포 |
| **⑤ 당근·네이버 월 20만 원 광고 운영** | `woojin-daangn-growth/` + `docs/ad-ops/` | 수정 C-2안(네이버 플레이스 1,660원 + 파워링크 G1~G4 4,000원 + 당근 `#13/#14` 월 3만 원 컷오프), `C2_OPTIMIZATION_RULES.md`, `optimization_log.md` | ✅ 가동 중 *(12/27~28 당근 `#13/#14` 72h A/B 승자 판정 예정)* |
| **⑥ Google Drive 공용 핸드오프** | `G:\내 드라이브\woojinhome\_shorts_handoff\` | 노트북 ↔ 사무실 PC 공용 음성 프로필(`ceo_main`, `sister_songseokri`, `insil_van_sig`, `staff_main`), OAuth JSON, 안전 규칙·운영 매뉴얼, `_daily_reports` 미러링, `사무실PC_최신화_및_중복방지.bat` | ✅ 동기화 정상 |

---

## 2. 전체 자동 스케줄 마스터 타임라인 (충돌 0건 정렬 완료)

모든 자동화 스케줄의 실행 주체·주기·시각을 시간순으로 배치해 **중복 실행·정각 집중·API 할당량 충돌 0건**으로 정리했습니다.

| 실행 시각 (KST) | 주기 | 실행 주체 | 작업명 / 워크플로우 | 핵심 수행 내용 | 대원칙 준수 여부 |
|---|---|---|---|---|---|
| **매일 03:00** *(UTC 18:00)* | 일간 | GitHub Actions | `sync-portfolio.yml` | Google Drive 2026년 신규 현장 사진 + 네이버 블로그 자동 매칭 → `auto/sync-drive-*` PR 생성 (비분류는 단일 PR `#23` 갱신, `main` 직접 푸시 금지) | ✅ 통과 (`config/woojin_quality_rules.json` 연동, 최근 2회 연속 성공) |
| **매주 월 07:00** *(UTC 일 22:00)* | 주간 | GitHub Actions | `geo-freshness-audit.yml` | 실서버 `audit-geo.mjs` 14개 항목 점검 + 글로벌·네이버 듀얼 IndexNow 갱신 | ✅ 통과 |
| **매주 월 08:37** *(정각 회피 보정)* | 주간 | 통합관리센터 v4.1 (`APScheduler`) | `sns_weekly_channel_snapshot` | `@인실반`·`@insil_van` 주간 W-YT/W-IG 스냅샷 DB 기록 *(기존 월 09:00 정각 충돌 → **08:37로 보정 완료**)* | ✅ 보정 완료 |
| **매일 08:47** *(UTC 23:47 보정)* | 일간 | GitHub Actions | `daily-traffic-report.yml` | Cloudflare Web Analytics + GSC 일일 접속자·키워드 브리핑 이메일(`a.boss89@gmail.com`) 발송 *(기존 UTC 00:00 4시간 지연 → **08:47 KST로 보정 완료**)* | ✅ 보정 완료 |
| **매일 09:13** *(정각 회피)* | 일간 | 노트북 Windows 작업 스케줄러 | `\WoojinDailyShortsAutopilot` (`run_daily_autopilot.bat`) | **숏츠 스튜디오 랜덤 3편(서로 다른 3현장 × 3포맷)** 자동 생성 → 공식 YouTube API v3 비공개 6~24h 지터 예약 + 인스타 `+2~4h` 교차 큐 + Drive 미러링 *(절전 복귀 재시도 3회/5분 보강 완료)* | ✅ 보강 완료 *(사무실 PC는 비활성화 유지)* |
| **매 6시간** *(상시)* | 6시간 | 통합관리센터 v4.1 (`APScheduler`) | `ig_story_6h_snapshot` | 인스타 스토리 24시간 소멸 전 자동 스냅샷 (읽기 전용, 토큰 미설정 시 안전 스킵) | ✅ 통과 |
| **매 12시간** *(상시)* | 12시간 | 통합관리센터 v4.1 (`APScheduler`) | `sns_token_expiry_check` | SNS OAuth/Meta 토큰 만료 10일 전 자동 경고 플래그 (`EXPIRING_SOON` / `REAUTH_REQUIRED`) | ✅ 통과 |
| **3일 주기** | 3일 | Antigravity Automation | `우진토탈하우징 광고 3일 주기 최적화` | 네이버 플레이스·파워링크 G1~G4·당근 `#13/#14` 성과 점검 + `C2_OPTIMIZATION_RULES.md` 범위 내 자동 조정 + `optimization_log.md` 기록 | ✅ 통과 (단일 활성 유지) |
| **배포 시** *(push `src/**`,`public/**`)* | 이벤트 | GitHub Actions | `indexnow-ping.yml` | 배포 75초 대기 후 글로벌(Bing·ChatGPT) + 네이버 Yeti 듀얼 IndexNow 즉시 색인 핑 | ✅ 통과 (최근 8회 연속 성공) |

---

## 3. 금일 감사에서 적발 및 즉시 수정한 5대 오류·충돌

| 번호 | 심각도 | 발견된 오류 / 충돌 | 대원칙 위반 항목 | 조치 결과 |
|---|---|---|---|---|
| **1** | 🔴 치명 | `woojin-blog-studio/services/shorts_bridge.py`의 `_load_safety_state()`가 `sns_safety_state.json` 저장 시 `cross_platform_slugs`, `instagram.account_ready`, `recent_captions` 등 안전 가드 필드를 누락·덮어쓰기함 | SNS 안전 규칙 v2026.12 상태 보존 위반 | ✅ **수정 완료** (전체 스키마 보존 병합 + `D:\숏츠\_daily_reports\sns_safety_state.json` 복구 + 회귀 테스트 추가) |
| **2** | 🔴 높음 | `shorts_bridge.py`가 한국어 Windows `schtasks /query` CP949 출력을 UTF-8로 읽어, 활성 중인 `WoojinDailyShortsAutopilot`을 통합관리센터 UI에서 **`미등록 / 꺼짐(false)`**으로 오표시 | 통합관리센터 관제 정합성 오류 | ✅ **수정 완료** (`_decode_win_console` CP949/UTF-8 자동 판별 + 한국어 파서 회귀 테스트 추가) |
| **3** | 🔴 높음 | 통합관리센터 내부 `jobs/sns_scheduler.py` 주간 스냅샷이 **월요일 `09:00` 정각** 실행 (`minute=0`) → 09:00 브리핑·09:13 쇼츠 자동화와 집중 충돌 | 제1 최우선 안전 규칙(정각 `:00` 회피) | ✅ **수정 완료** (`sns_metrics_config.json` 및 `sns_scheduler.py` → **월요일 `08:37 KST`**로 변경 + 테스트 추가) |
| **4** | 🟡 중간 | `WoojinDailyShortsAutopilot`이 금일(`12/26 09:22:52`) 절전 해제 직후 `LastResult=2147946720 (0x800710E0)`로 실행 거부됨 + `daily-traffic-report.yml`이 UTC 00:00 정각 혼잡으로 13:10~13:30 KST로 4시간 지연 발송됨 | 스케줄 정시성·신뢰성 결함 | ✅ **수정 완료** (Windows 작업에 `RestartCount=3 / 5분 간격` + `RunOnlyIfNetworkAvailable` 적용, GitHub 브리핑 크론 **`47 23 * * *` (08:47 KST)**로 이전) |
| **5** | 🟡 구조 | 숏츠 스튜디오가 **통합관리센터 v4.1(`8766` 탭 9)**으로 공식 이관되었는데 구형 단독 `shorts_studio_app.py`(`8765`)가 중복 실행 중 + Antigravity Automations 구형 쇼츠/브리핑 스케줄 중복 위험 | 단일 관제(SSOT) & 중복 실행 0건 원칙 | ✅ **정리 원칙 확정** (아래 4장 대화창별 역할 분담 및 운영 체크리스트 참조) |

---

## 4. Antigravity 우진 관련 대화창별 역할 분담 & 활동 맵

현재 고정(Pinned)된 **4개 핵심 우진 대화창**과 **3개 자동화 스레드**가 서로 영역을 침범하지 않도록 역할을 명확히 분리합니다.

### A. 고정(Pinned) 핵심 4대 작업 대화창
| 대화창 이름 | Conversation ID | 전담 영역 (단일 책임) | 건드리지 않을 영역 (충돌 방지) |
|---|---|---|---|
| **1. `우진토탈하우징`** *(본 대화창)* | `3f12f9db-d4f0-4cc8-81f9-7bd410ac63ab` | **전사 총괄 아키텍처 · 공식 홈페이지(`src/`, GEO) · 견적/계약 포털(`woojin-contract-portal`) · 전사 안전 규칙(`sns-upload-safety.md`) · 스케줄/시스템 통합 감사** | 네이버 블로그 세부 진단 UI 수정(`우진블로그` 전담), 광고 입찰가 조정(`우진하우징광고` 전담) |
| **2. `우진블로그`** | `2f271dea-83fd-4d6c-8e2a-974152a7275a` | **우진토탈하우징 통합관리센터 v4.1(`woojin-blog-studio`, 포트 `8766`) · 네이버 블로그 진단(287편 / 보호 49편) · 3채널 ROI · Gemini 하이브리드 AI · 사내 MCP 서버** | `shorts-pipeline` 렌더링 엔진/음성 모델 직접 수정(`우진토탈하우징숏츠` 전담) |
| **3. `우진토탈하우징숏츠`** | `85540198-5c61-43a0-9712-d9c4f654c633` | **숏폼 제작 엔진(`shorts-pipeline/`) · 3D 시공 단면(Blender+Omni) · 히로움형 공감/듀얼 음성/자막 퀄리티 고도화 · 개별 수동 숏츠 제작** | 통합관리센터 DB 스키마 및 블로그 엔진(`우진블로그` 전담), 공식 API 외 RPA 복구 금지 |
| **4. `우진하우징광고`** | `342bdecf-312f-454f-93d2-6a618c5ace4d` | **네이버 검색광고(플레이스·파워링크 G1~G4) · 당근 검색광고(`#13/#14`) · `docs/ad-ops/` · `woojin-daangn-growth/` · 월 20만 원 예산 최적화** | 홈페이지 공통 디자인/GEO 규칙 및 쇼츠 업로드 스케줄 |

### B. 자동화 전용 대화창 3종 상태 정리 (중복 차단 필수!)
| 자동화 대화창 | Conversation ID | 권장 상태 | 사유 |
|---|---|---|---|
| **`우진토탈하우징 광고 3일 주기 최적화`** | `2ee41b6f-16e0-4260-a03d-1aa304dc57f0` | **✅ 활성 (ENABLED)** | 유일한 3일 주기 광고 최적화 주체 (중복 없음) |
| **`Automate Daily YouTube Shorts Pipeline`** | `8c427604-416f-423d-9b4e-66053af18795` | **⛔ 비활성화 유지 (DISABLED)** | 노트북 Windows 작업 스케줄러(`WoojinDailyShortsAutopilot` `09:13`)가 전담 — 둘 다 켜면 하루 6편 중복 생성·일 3편 상한 위반! |
| **`우진토탈하우징 홈페이지 유입자 리포트`** | `432fb5ed-a051-44ad-bee7-e77aef203e46` | **⛔ 비활성화 유지 (DISABLED)** | GitHub Actions `daily-traffic-report.yml`(`08:47 KST`)이 365일 클라우드 자동 발송 전담 |

---

## 5. 대표님 확인 · 잔여 정리 항목 (선택)
1. **단독 구형 스튜디오(`8765`) 종료 여부**: 앞으로 숏츠 제작·랜덤 3편 실행·안전 관제는 **통합관리센터 v4.1 (`http://127.0.0.1:8766` → 탭 9)** 한 곳으로 통합 사용하시면 됩니다.
2. **작업 트리 위생**: `docs/ad-ops/optimization_log.md` 로컬 수정분(12/25 광고 최적화 기록)은 `우진하우징광고` 대화창에서 커밋 권장, 실수로 생긴 빈 폴더 `shorts-pipeline/새 폴더`는 삭제해도 무방합니다.
3. **외부 연동 잔여 2건**: ① 인스타그램 공식 Graph API 토큰(`META_GRAPH_ACCESS_TOKEN` / `IG_USER_ID`) 등록, ② 사상구 1·2층 쇼룸 실사 사진 3장(`public/images/showroom/`) 등록.
