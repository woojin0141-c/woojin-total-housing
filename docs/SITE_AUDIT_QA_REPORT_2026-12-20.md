# 우진토탈하우징 홈페이지 전수 점검 및 QA 보고서

- **점검 일시**: 2026-12-20 (KST)
- **대상 사이트**: https://woojin-total-housing.pages.dev
- **대상 저장소**: `woojin0141-c/woojin-total-housing` (`main` 브랜치 기준 커밋 `aaa1441`)
- **개선 PR**: [PR #20 — fix(qa): 상세 페이지 상담 프리필 범위 보정, 예약 앵커 통일 및 AI 크롤러 확장](https://github.com/woojin0141-c/woojin-total-housing/pull/20)

---

## 1. AI 크롤러 접근 제한 및 SEO/GEO 엔드포인트 점검 결과

> **핵심 결론**: 현재 실배포 사이트(`woojin-total-housing.pages.dev`)에는 **AI 크롤러 차단(`403`/`429`/JS 챌린지), `X-Robots-Tag` 제한, Cloudflare 관리 `robots.txt` (`Content-signal`) 자동 주입이 전혀 없습니다.**

### 1-1. 주요 엔드포인트 실측 응답

| 경로 | HTTP 상태 | Content-Type | 크기 | `X-Robots-Tag` | 비고 |
| --- | :---: | --- | ---: | --- | --- |
| `/robots.txt` | **200** | `text/plain; charset=utf-8` | 1,361 B | 없음 | 저장소 `public/robots.txt`와 바이트 단위 100% 일치 |
| `/llms.txt` | **200** | `text/plain; charset=utf-8` | 21,684 B | `all` | AI 검색·비서 요약 문서 정상 응답 |
| `/llms-full.txt` | **200** | `text/plain; charset=utf-8` | 92,115 B | `all` | AI 전체 상세 문서 정상 응답 |
| `/rss.xml` | **200** | `application/xml` | 18,384 B | 없음 | 네이버 서치어드바이저·RSS 리더용 피드 정상 |
| `/sitemap-index.xml` | **200** | `application/xml` | 201 B | 없음 | 사이트맵 인덱스 정상 |
| `/` (메인) | **200** | `text/html; charset=utf-8` | 114,795 B | 없음 | `Link: </llms.txt>; rel="describedby"; type="text/markdown"` 포함 |

### 1-2. `/robots.txt` 세부 검증

- **Cloudflare 자동 주입 여부**: **없음**
  - 상단에 `BEGIN Cloudflare Managed content` 또는 `Content-signal` 지시문이 자동으로 붙어 있지 않습니다.
  - `Cache-Control: public, max-age=0, must-revalidate` 헤더로 최신 정책이 즉시 반영됩니다.
- **저장소 `public/robots.txt` 허용 규칙 확인**
  - 요청된 8종 크롤러 모두 이미 `Allow: /` 및 `Disallow: /upload`로 명시 허용되어 있었습니다:
    - `Googlebot`, `Yeti`, `Google-Extended`, `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User`
  - 추가 허용 크롤러: `Bingbot`, `Daum`, `Applebot`, `GPTBot`, `Perplexity-User`, `ClaudeBot`, `Applebot-Extended`, `*`
- **실제 크롤러 User-Agent 실측 테스트**
  - `Googlebot/2.1`, `Google-Extended`, `OAI-SearchBot/1.0`, `GPTBot/1.0`, `PerplexityBot/1.0`, `ClaudeBot/1.0`, `Yeti/1.1` 7종으로 `/` 및 `/robots.txt` 직접 요청
  - **전원 `HTTP 200` 정상 응답**, `X-Robots-Tag` 차단 없음

---

## 2. 실제 화면·기능 점검 결과 (브라우저 QA)

### 2-1. 반응형 화면 및 자산 무결성

| 점검 항목 | PC (`1440×900`) | 모바일 (`375×812`) | 판정 |
| --- | :---: | :---: | :---: |
| 페이지 로드 (`HTTP 200`) | 정상 | 정상 | PASS |
| 브라우저 콘솔 오류 | 0건 | 0건 | PASS |
| 네트워크 요청 실패 | 0건 | 0건 | PASS |
| 깨진 이미지 (표시된 23개) | 0건 | 0건 | PASS |
| 가로 스크롤/레이아웃 깨짐 | 없음 | 없음 | PASS |

### 2-2. 주요 인터랙션 및 링크 점검

- **상담 폼 필수 개인정보 동의 체크박스 (`#inquiry-form`)**: **PASS**
  - `#inquiry-privacy` 미체크 상태로 제출 시 `POST /api/inquiry` 요청이 전송되지 않고 `"개인정보 수집·이용 동의(필수)에 체크해 주세요."` 안내 문구가 정상 표시됩니다.
- **푸터 `/privacy` 링크 및 사업자 정보**: **PASS (일부 실데이터 미입력)**
  - `/privacy` 페이지 `HTTP 200`, 콘솔 오류 0건, 수집 항목 표·개인정보 보호책임자 안내 모두 정상 렌더링됩니다.
  - `src/data/company.json`에 `ceoName`(대표자명), `businessNumber`(사업자등록번호), `social.instagram.url`, `verification.bing`이 빈 값(`""`)이어서 푸터와 채널 영역에 해당 항목이 미노출 상태입니다.
- **SNS 채널 링크**: **PASS (운영 채널 기준)**
  - 네이버 블로그(`https://blog.naver.com/woojin0141`) 정상 연결
  - 유튜브(`https://www.youtube.com/@인실반`) 정상 연결
  - 인스타그램은 `company.json` URL 미입력으로 조건부 숨김 상태
- **상세 페이지 라이트박스 및 상담 자동 채우기 (`/projects/busan-gangseo-myeongji-daebang-34py-bathroom`)**: **PASS + 버그 1건 발견 및 수정**
  - 이미지 클릭 시 라이트박스(`role="dialog"`) 정상 오픈, `Escape` 키로 정상 닫힘
  - 유사 시공 상담 버튼 클릭 시 지역·평형·문의 내용 자동 입력 정상 동작
  - **발견 버그**: 요약문에 포함된 `"욕실 2개소 전체 철거 리모델링"` 문구의 `"전체"` 키워드가 먼저 매칭되어, 욕실 단독 시공임에도 공사 범위가 `"전체 리모델링"`으로 잘못 선택되는 문제 확인 → **PR #20에서 수정 완료**

---

## 3. 코드로 해결한 항목 (PR #20)

- **브랜치**: `fix/audit-qa-improvements` → `main`
- **PR URL**: https://github.com/woojin0141-c/woojin-total-housing/pull/20

1. **상세 페이지 → 상담 폼 공사 범위(`scope`) 자동 추론 버그 수정** (`src/pages/projects/[slug].astro`)
   - `전체 철거`와 같은 부분 공정 표현 때문에 욕실 단독 사례가 `전체 리모델링`으로 오분류되던 `inferScope()` 로직을 정교화했습니다.
   - 21개 전체 포트폴리오 기준 검증 완료:
     - **`부분 시공` 자동 선택**: 명지대방노블랜드 34평 욕실, 명지 퀸덤 욕실, 정관파스텔라 타운하우스 욕실, 낙동아트센터 방염필름·타일카펫, 엄궁대림 32평 부분 인테리어, 동래 명륜2차아이파크 25평 부분 인테리어, 울산 다운2우미린 34평 신축 입주 도배·맞춤가구
     - **`전체 리모델링` 자동 선택**: 전포협성그린피아, 금림빌라, 장림윌더하임 올수리, 엄궁롯데캐슬리버 올수리, 삼한골든뷰, 다대롯데캐슬, 좌동 SK뷰, 엘크루블루오션, 호반베르디움, 해운대 미니멀, 김해 오피스, 국립수산물품질관리원, 한국선급(KR), 사상구 공공 민원·오피스
2. **예약 CTA 앵커 통일 (`#contact` → `#reservation`)** (`src/pages/index.astro`, `src/pages/privacy.astro`)
   - 메인 히어로 `"무료 견적 및 쇼룸 방문 예약"` 버튼과 `/privacy` 하단 `"상담 예약으로 돌아가기"` 버튼이 모바일·PC 모두에서 상담 폼 카드(`#reservation`)로 곧바로 이동하도록 통일했습니다.
3. **AI 크롤러 명시 허용 확장** (`public/robots.txt`)
   - 기존 8종(`Google-Extended` 포함) 허용에 더해 `Meta-ExternalAgent`, `Amazonbot` 명시 허용(`Allow: /`, `Disallow: /upload`)을 추가했습니다.
4. **빌드 및 테스트 검증**
   - `npm run build`: 26개 정적 페이지 및 `sitemap-index.xml`, `llms.txt`, `llms-full.txt`, `rss.xml` 정상 빌드 통과
   - `npm run sync:test`: 자체 검증 전 항목 통과

---

## 4. Cloudflare 대시보드 및 대표님 직접 확인 항목

아래 항목은 코드만으로 처리할 수 없으므로 대시보드 설정 또는 실제 사업자 정보 입력이 필요합니다.

### 4-1. 상담 예약 실시간 접수 알림 환경변수 설정 (필수)

- **현재 상태**: `POST /api/inquiry` 호출 시 알림 채널 미설정으로 `503 NO_NOTIFICATION_CHANNEL_CONFIGURED`를 반환하며, 프론트엔드에서 문의 내용 복사/문자 발송 안내로 폴백 동작 중
- **조치 경로**:
  1. **Cloudflare Dashboard → Workers & Pages → `woojin-total-housing` → Settings → Variables and Secrets (Production)**
  2. `INQUIRY_WEBHOOK_URL` (Google Apps Script `/exec` URL 또는 Slack/Discord Webhook) **또는** `RESEND_API_KEY` + `INQUIRY_TO_EMAIL` 등록
  3. **Deployments → 최신 배포 `Retry deployment`** 1회 실행 후 홈페이지에서 테스트 접수 확인

### 4-2. 추후 커스텀 도메인 연결 시 AI Crawl Control / Managed `robots.txt` 확인

- 현재 `woojin-total-housing.pages.dev`에서는 Cloudflare가 `robots.txt`를 덮어쓰거나 AI 봇을 차단하지 않고 있습니다.
- 향후 자체 도메인(예: `woojin-total-housing.co.kr`)을 Cloudflare DNS 존에 연결하실 경우, 아래 옵션을 반드시 **OFF**로 확인하세요.
  - **Cloudflare Dashboard → 해당 도메인 → AI Crawl Control (또는 Security → Bots)**
    - `Block AI Bots` / `AI Scrapers and Crawlers`: **OFF**
    - `Cloudflare Managed robots.txt` (`Content-signal` 자동 삽입): **OFF**

### 4-3. 중복 연결된 `Workers Builds: woojin-total-housing` 정리 (선택)

- GitHub 커밋 체크에서 실제 배포인 `Cloudflare Pages`는 매번 성공하지만, 별도로 연결된 `Workers Builds: woojin-total-housing` 체크가 실패로 표시되고 있습니다.
- **Cloudflare Dashboard → Workers & Pages**에서 사용하지 않는 Worker 프로젝트의 Git 연동을 해제하면 PR/커밋 상태가 깔끔하게 유지됩니다.

### 4-4. 사업자 정보 및 채널 실데이터 보완 (`src/data/company.json`)

아래 항목은 대표님 확인 후 `src/data/company.json`에 입력하면 푸터·개인정보처리방침·채널 영역에 자동 반영됩니다.

- `ceoName`: 대표자명
- `businessNumber`: 사업자등록번호
- `social.instagram.url`: 인스타그램 공식 계정 URL (운영 시)
- `verification.bing`: Bing 웹마스터 도구 인증 코드 (Google Search Console 연동으로 대체 가능)
