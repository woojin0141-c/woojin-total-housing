# 우진토탈하우징 24시간 클라우드 서버(AWS Lightsail 서울) · 메타 뮤즈 · 네이버/당근 통합 구축 명세서

> **작성 일시**: 2026-12-31 01:15 KST  
> **기준 저장소**: `woojin-total-housing` (`origin/main` `a93bb66`+)  
> **보안 원칙**: 본 문서에는 API 키·토큰·비밀번호 등 민감 정보를 포함하지 않습니다.

---

## 1. 24시간 무중단 클라우드 서버 (AWS Lightsail 서울) 구축 현황

노트북 및 사무실 PC 전원이 꺼져도 통합관리센터(`v5.0.0`), 20초 Google Drive 원격 명령 큐, SNS 자동 스케줄러, 매일 새벽 Google Drive DB 자동 백업이 **365일 24시간 무중단**으로 가동됩니다.

| 항목 | 구성 및 실측 값 |
| :--- | :--- |
| **클라우드 / 리전** | AWS Lightsail · **서울 (`ap-northeast-2a`)** (`Account: 2102-1679-2117` / `New Project`) |
| **인스턴스명 / OS** | `woojin-control-center` · **Ubuntu 24.04 LTS** (`x86_64`) |
| **사양 / 요금제** | **월 \$12 USD** (`2 GB RAM` · `2 vCPU` · `60 GB SSD` · `1.5 TB 전송` · Dual-stack) |
| **영구 고정 IPv4** | **`54.116.68.227`** (`woojin-static-ip` 연결 완료 · 네이버 커머스 API 허용 IPv4 등록용) |
| **메모리 / 스왑** | 2GB RAM (여유 900MB+) + **2GB 자동 스왑(`/swapfile`)** (`kiwipiepy`·`Pillow` OOM 방지) |
| **서비스 관리 (`systemd`)** | `woojin-control-center.service` (`active (running)`, `enabled`, `--workers 1`, `Restart=always`, `RestartSec=5`) |
| **바인딩 보안** | `127.0.0.1:8766` 내부 전용 바인딩 (외부 8766 포트 미개방 · `cloudflared 2026.12.2` 사전 설치 완료) |
| **SQLite DB 상태** | `PRAGMA integrity_check: ok` · `WAL` 모드 · 전체 **290편** / 영구 보호 잠금 **49편** 무손상 |
| **자동 백업 (Cron)** | 매일 새벽 **03:30 KST** (`30 18 * * * UTC`) 온라인 백업 → Google Drive `우진_DB_자동백업` 폴더 (최근 7개 롤링) |
| **Drive 20초 폴러** | `driveBridgeActive: true` · `authMode: oauth_token` · `lastError: null` |
| **원격 자가진단** | `GET /api/center/self-check` → **`5/5 ALL GREEN`** |
| **SSH 키 보관 위치** | `woojin-blog-studio/secrets/LightsailDefaultKey-ap-northeast-2.pem` (`.gitignore` 영구 보호) |

### 주요 운영 명령어 (PowerShell / SSH)
- **코드 업데이트 후 무중단 반영 (서버 SSH 내부)**:
  ```bash
  bash ~/woojin-total-housing/deploy/oracle-arm/sync_and_restart.sh
  ```
- **서비스 상태·로그 확인**:
  ```bash
  sudo systemctl status woojin-control-center
  sudo journalctl -u woojin-control-center -n 50 --no-pager
  curl -fsS http://127.0.0.1:8766/health
  ```
- **관련 배포 스크립트**:
  - `deploy/oracle-arm/install_woojin_oracle.sh` (Ubuntu ARM64/x86_64 공용 1줄 설치 + 2GB 스왑 + `systemd` + `cloudflared` + Drive 백업 cron)
  - `deploy/oracle-arm/sync_and_restart.sh` (자동 `git pull` → 핵심 `pytest` → 무중단 재기동)
  - `deploy/lightsail-seoul/deploy_from_windows.ps1` (Windows → Lightsail 원클릭 SSH/SCP 이관기)
  - `woojin-blog-studio/services/r2_media_uploader.py` (Cloudflare R2 무의존성 S3 SigV4 JPEG 업로더)
  - `woojin-blog-studio/services/drive_media_and_backup.py` (Google Drive 온라인 SQLite 백업기)

---

## 2. 메타 뮤즈(Meta Muse) 노출 최적화 구현 현황 (`138fd68`)

우진토탈하우징만의 **「1층 건자재 실물 도소매 + 2층 시공 쇼룸」** 이중 구조를 살려 메타 뮤즈(WAU 172.7만 명) 노출 경로를 구축했습니다.

1. **메타 커머스 카탈로그 자동 CSV 피드 실배포 (HTTP 200)**
   - **URL**: `https://woojin-total-housing.pages.dev/api/meta-catalog-feed.csv`
   - **파일**: `src/pages/api/meta-catalog-feed.csv.ts` + `public/images/ig-covers/showroom-materials.jpg`, `woojin-studio-og.jpg`
   - **구성**: 1층 건자재 8종(현대L&C 보닥필름 비방염·무광·방염 1m 컷팅, 영림·코인텍 필름, 준불연 현대보닥월, 힘펠 휴젠뜨, 독일 아덱스) — 4계층 AI 서술형 상품명 + 정품 JPEG 이미지 + 실시간 기준가(`KRW`).
2. **Bing · Meta Pixel · Facebook 도메인 인증 슬롯 탑재 (디자인·URL 무변경)**
   - `src/data/company.json` + `src/layouts/BaseLayout.astro`: `msvalidate.01`(Bing), `facebook-domain-verification`, 조건부 **Meta Pixel**(`PageView`, `ViewContent`, `Lead` 훅) 반영.
   - **Bing 웹마스터 실측 확인**: `woojin-total-housing.pages.dev` 이미 Google Search Console 연동으로 인증 완료 + `sitemap-index.xml` 제출 완료 + IndexNow **93개 URL HTTP 200** 전송 완료.
3. **크롤러 개방 및 11종 AI 봇 실측**
   - `public/robots.txt`: `meta-webindexer`, `Meta-ExternalFetcher`, `facebookexternalhit`, `HatchFeed`, `Bingbot`, `Bravebot` 등 **21종 허용**.
   - `woojin-blog-studio/services/ai_bot_probe.py`: 11종 AI 봇 × 6개 실서버 URL = **66/66 HTTP 200** (`cf-mitigated` 0건).
4. **접근성 트리(Accessibility Tree) 정밀 보강**
   - `src/pages/estimate.astro`: `role="group"`, `aria-pressed` 실시간 동기화, `aria-live="polite"` 결과 영역.
   - `src/pages/index.astro`: 예약 폼 라디오 그룹 `<fieldset>`/`<legend>` 시맨틱 보강.
5. **통합관리센터 원클릭 마법사 [카드 8. 🟣 메타 뮤즈 개통 패키지]**
   - `woojin-blog-studio/services/launch_wizard.py`, `routers/wizard_router.py`, `static/wizard_panel.js`:
     - **11번가·G마켓 공식 커넥터 등록용 엑셀 다운로드** (`/api/wizard/export-connector-xlsx`, 수식 인젝션 방어)
     - 카탈로그 CSV 피드 URL 복사, Bing·Meta Pixel·도메인 인증 바로가기, `muse.ai` 월간 실측 프롬프트 5선, 릴스 5초 음성 대본 훅, 언론 보도자료 3주제 원클릭 복사.
   - `woojin-blog-studio/services/ai_writing_studio.py`: 인스타/쇼츠 AI 작성 규칙에 메타 뮤즈 **제1원천(저장) 유도 · 1인칭 실무 경험 · 릴스 5초 음성 키워드 · 제품 태그 품목명** 반영.

---

## 3. 전 계층 시스템 감사 수정 (`b5280e1`) & 네이버·당근 개통 준비 (`dc09c31`)

1. **전 계층 연결성 · 보안 감사 수정 (`b5280e1`)**
   - `woojin-blog-studio/core/security.py`: Chrome MV3 사이드패널 확장(`chrome-extension://[a-z]{32}`) CORS 허용 (임의 외부 사이트 `HTTP 400` 차단 유지).
   - `woojin-blog-studio/static/wizard_panel.js`: 모든 변경 요청에 `X-Studio-Token` 헤더 자동 첨부 (`wizardAuthHeaders`).
   - `woojin-blog-studio/app.py`, `static/index.html`, `static/sw.js`: 이중 `vv` 배너 수정, 캐시버스터(`?v=5.1.5`) 및 PWA 캐시(`woojin-control-v515`) 갱신.
   - 영구 회귀 감시 테스트 추가 (`tests/test_system_connectivity_audit.py`): **FastAPI 176개 라우트 ↔ 프론트/확장 164/164 호출 100% 일치**, HTML 핸들러 **138/138 정상**.
2. **네이버 커머스 · 당근 원클릭 개통 (`dc09c31`)**
   - `bcrypt 5.1.0` 설치 (`requirements.txt` 반영, 실서버 `bcryptReady: true`).
   - 통합관리센터 **3번 탭(`💬 통합 고객 문의·견적`)**에 원클릭 키 저장·즉시 연결 테스트 UI 신설:
     - `POST /api/v5/smartstore/configure` (네이버 커머스 OAuth 2.0 `bcrypt` 즉시 검증 + 180일 재인증 알림 자동 등록)
     - `POST /api/v5/daangn/configure` (당근 광고 OpenAPI 60회/분 리미터 연동)
     - `GET /api/v5/network-info` (공인 IPv4 · MacroDroid 웹훅 URL/JSON 1클릭 복사)
   - 당근 채팅 모바일 웹훅(`POST /api/inbox/mobile-alert`) 종단 간 수신·답변 초안 생성·정리 실측 완료.
3. **최종 전체 검증 결과**
   - 공식 홈페이지 GEO 감사 (`node scripts/audit-geo.mjs`): **`15/15` 통과**
   - 통합관리센터 전체 회귀 테스트 (`pytest`): **`146 passed, 0 failed, 0 skipped`**

---

## 4. 내일 마무리할 4가지 (약 10분 클릭)

1. **Cloudflare Tunnel 연결 (스마트폰·외부 PC HTTPS 24시간 접속 개통)**
   - Cloudflare Zero Trust → Tunnels → 새 터널 생성 → 발급 토큰으로 서울 서버에서 1줄 실행:
     ```bash
     sudo cloudflared service install <CLOUDFLARE_TUNNEL_TOKEN>
     ```
   - Public Hostname(`studio.자사도메인` → `http://127.0.0.1:8766`) + Cloudflare Access(대표님 구글 계정 로그인 제한) + `.env` `STUDIO_ACCESS_TOKEN` 설정.
2. **Meta 비즈니스 관리자 (`인테리어 실무반`) 마무리**
   - 크롬의 Meta 본인 확인(`a************3@gmail.com`) 완료 후:
     - 도메인 인증(`woojin-total-housing.pages.dev`) + Meta Pixel 발급 → `src/data/company.json` 반영·배포
     - 커머스 관리자 카탈로그에 `https://woojin-total-housing.pages.dev/api/meta-catalog-feed.csv` 피드 등록 → 인스타 `@insil_van` 제품 태그 활성화.
3. **네이버 스마트스토어 커머스 API 등록**
   - `https://apicenter.commerce.naver.com/` → 허용 IPv4에 서울 서버 영구 고정 IP **`54.116.68.227`** 등록 → Client ID/Secret을 통합관리센터 3번 탭에서 **`[💾 저장·테스트]`**.
4. **당근 전문가모드 & 모바일 MacroDroid 웹훅 연결**
   - 당근 전문가모드(`ads-pro.business.daangn.com`) 광고계정 생성 완료 후 `[고객센터] → [온라인 문의] → [OpenAPI 키 발급]` 신청 → 3번 탭 저장.
   - 스마트폰 MacroDroid의 HTTP POST 주소를 Cloudflare Tunnel HTTPS 주소(`https://studio.자사도메인/api/inbox/mobile-alert`)로 연결하면 외출 중에도 24시간 당근 채팅 문의가 자동 수집됩니다.
