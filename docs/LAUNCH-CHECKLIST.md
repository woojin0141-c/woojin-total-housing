# 우진토탈하우징 공식 홈페이지 — 검색엔진·지도 등록 실행 가이드

> 배포 주소(현재): `https://woojin-total-housing.pages.dev`  
> 정식 도메인 연결 후에는 아래 주소의 도메인 부분만 새 도메인으로 바꿔 제출하세요.

---

## 0. Cloudflare Pages 최초 1회 Git 연결 (자동 배포 활성화)

> Cloudflare 계정(`A.boss89@gamil.com's Account`)에 Pages 프로젝트가 아직 연결되지 않은 상태입니다. 아래 1회 연결만 완료하면 이후 모든 GitHub `main` 푸시·PR 병합 시 자동 빌드 및 배포됩니다.

1. 접속: https://dash.cloudflare.com/ → 좌측 메뉴 **Workers & Pages** → **Create** → **Pages** 탭 → **Connect to Git**
2. GitHub 계정(`woojin0141-c`) 연결 후 **`woojin-total-housing`** 저장소 선택 → **Begin setup**
3. 설정 확인:
   - **Project name**: `woojin-total-housing` (`https://woojin-total-housing.pages.dev` 자동 발급)
   - **Production branch**: `main`
   - **Framework preset**: `Astro` (`npm run build`, 출력 폴더 `dist` 자동 입력)
4. **Save and Deploy** 클릭 (1~2분 뒤 `https://woojin-total-housing.pages.dev` 오픈 완료)

### 정식 도메인 연결 여부
- **임시 주소(`.pages.dev`)로 먼저 등록**: 배포 완료 직후 바로 아래 1~4단계를 진행할 수 있습니다.
- **정식 도메인(`.co.kr` / `.com`)을 곧 연결할 예정이라면**: Cloudflare Pages **Custom domains**에 도메인을 먼저 연결한 뒤 아래 **2곳만 수정**해 `main`에 반영하고 검색엔진에 등록하는 것이 가장 깔끔합니다.
  1. `src/data/company.json` → `"siteUrl": "https://새도메인"`
  2. `public/robots.txt` → `Sitemap: https://새도메인/sitemap-index.xml`

---

## 1. 네이버 서치어드바이저 등록 (국내 검색 핵심)

1. 접속: https://searchadvisor.naver.com/ → 네이버 계정 로그인 → **웹마스터 도구**
2. **사이트 등록**: `https://woojin-total-housing.pages.dev` 입력
3. **소유 확인 (HTML 태그 방식)**:
   - 발급된 `content="여기의_코드"` 값만 복사
   - `src/data/company.json`의 `"verification": { "naver": "여기의_코드" }`에 붙여넣고 저장·푸시(배포 1~2분 후 **소유확인** 클릭)
4. **사이트맵 제출** (`요청 → 사이트맵 제출`):
   - `https://woojin-total-housing.pages.dev/sitemap-index.xml`
5. **RSS 제출** (`요청 → RSS 제출`):
   - `https://woojin-total-housing.pages.dev/rss.xml`
6. **검증** (`검증 → robots.txt`): `Yeti` 허용 및 `/upload` 차단 확인

---

## 2. 구글 서치콘솔 등록 (구글 검색 · AI 오버뷰)

1. 접속: https://search.google.com/search-console → 구글 계정 로그인 → **속성 추가**
2. **URL 접두어** 선택 → `https://woojin-total-housing.pages.dev` 입력
3. **소유권 확인 (HTML 태그 방식)**:
   - 발급된 `content="여기의_코드"` 값을 `src/data/company.json`의 `"verification": { "google": "여기의_코드" }`에 붙여넣고 배포 후 **확인** 클릭
4. **Sitemaps 메뉴**에 아래 주소 제출:
   - `sitemap-index.xml`

---

## 3. Bing 웹마스터 도구 등록 (ChatGPT · Perplexity AI 검색 색인 가속)

1. 접속: https://www.bing.com/webmasters → 로그인
2. 구글 서치콘솔 연동을 쓰면 1클릭 가져오기 가능 (또는 HTML 태그 코드를 `src/data/company.json`의 `"verification": { "bing": "여기의_코드" }`에 입력)
3. 사이트맵 제출: `https://woojin-total-housing.pages.dev/sitemap-index.xml`

---

## 4. 네이버 스마트플레이스 · 카카오맵 · 블로그 · 유튜브 연결

- **네이버 스마트플레이스** (https://new.smartplace.naver.com/): 업체 정보 → 홈페이지 URL에 `https://woojin-total-housing.pages.dev` 등록
- **카카오맵 매장관리** (https://store.kakao.com/): 홈페이지 URL 등록
- **네이버 블로그** (`blog.naver.com/woojin0141`) 프로필 및 **유튜브(`@인실반`)** 채널 정보에 공식 홈페이지 링크 추가

---

## 5. Cloudflare Pages 선택 환경변수 (상담 자동 알림 · 모바일 `/upload`)

Cloudflare Pages **Settings → Environment variables**에 아래 값을 등록하면 즉시 작동합니다.

- 상담 자동 알림: `INQUIRY_WEBHOOK_URL` (Google Apps Script 웹 앱 URL) 또는 `RESEND_API_KEY` + `INQUIRY_TO_EMAIL`
- 모바일 현장 업로드(`/upload`): `UPLOAD_ADMIN_PIN`, `GOOGLE_SERVICE_ACCOUNT_JSON` (드라이브 편집자 권한), `GOOGLE_DRIVE_FOLDER_ID`, `GITHUB_TOKEN`
