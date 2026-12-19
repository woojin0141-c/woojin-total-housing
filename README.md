# 우진토탈하우징 (우진인테리어디자인) 공식 홈페이지

부산·경남 지역 인테리어 리모델링 및 건자재 도소매·전시장 전문 업체 **우진토탈하우징**의 공식 홍보 웹사이트입니다. Astro + Tailwind CSS 정적 빌드 구조와 GEO(AI 검색 최적화) 표준, 그리고 **Google Drive + 네이버 블로그 기반 포트폴리오 자동화 파이프라인**을 적용했습니다.

## 주요 구성

- `src/data/company.json`: 상호, 전화번호, 주소, 영업시간, 도메인, SNS, 취급 자재 표, FAQ 단일 관리 파일
- `src/data/synced-folders.json`: Google Drive에서 이미 동기화된 현장 폴더 이력 (중복 처리 방지)
- `src/content/projects/*.md`: 시공 사례 포트폴리오 Markdown 파일
- `public/images/projects/<slug>/`: WebP 변환(최대 1600px, quality 80, EXIF 삭제) 시공 사진 저장 경로
- `src/layouts/BaseLayout.astro`: 공통 레이아웃 및 `LocalBusiness` / `FAQPage` JSON-LD
- `src/pages/llms.txt.ts`: AI 검색 엔진용 `/llms.txt` 자동 생성 엔드포인트
- `public/robots.txt`: Googlebot, Bingbot, OAI-SearchBot, PerplexityBot 허용 및 `sitemap-index.xml` 경로 지정
- `scripts/sync-drive.mjs`: Google Drive 사진 분류(Gemini Vision + sharp) 및 네이버 블로그 요약 자동화 스크립트
- `.github/workflows/sync-portfolio.yml`: 매일 한국시간 새벽 3시 자동 실행 및 수동 테스트 실행 PR 생성 워크플로우
- `AGENTS.md`: 유지보수 및 GEO 규칙 가이드

## 로컬 실행 및 빌드

```bash
npm install
npm run dev
npm run build
npm run sync:test   # 자격증명 없이 마스킹·매칭·WebP·Markdown 자체 검증 실행
```

## 포트폴리오 자동화 설정 가이드 (GitHub Secrets 3종)

GitHub 저장소 상단 메뉴 **Settings → Secrets and variables → Actions → Repository secrets → New repository secret**에서 아래 **3개 Secret**을 등록하세요.

| Secret 이름 | 입력 값 및 발급 방법 |
| --- | --- |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Google Cloud Console에서 생성한 **Google Drive 읽기 전용** 서비스 계정 키 JSON 파일의 **전체 내용**을 그대로 붙여넣기 (해당 서비스 계정 이메일을 구글 드라이브 `woojinhome` 폴더에 **뷰어(읽기 전용)**로 공유 필수) |
| `GOOGLE_DRIVE_FOLDER_ID` | 구글 드라이브 `woojinhome` 최상위 폴더 URL의 마지막 ID 값 (`https://drive.google.com/drive/folders/여기가_폴더_ID`) |
| `GEMINI_API_KEY` | Google AI Studio([aistudio.google.com](https://aistudio.google.com/))에서 발급한 Gemini API 키 |

> **선택 설정 (Repository variables)**: 기본값 외에 모델을 바꾸거나 블로그 ID를 변경하려면 **Settings → Secrets and variables → Actions → Variables** 탭에 `GEMINI_MODEL` (기본 `gemini-2.5-flash`), `NAVER_BLOG_ID` (기본 `woojin0141`), `MAX_PROJECTS_PER_RUN` (기본 `2`)을 추가할 수 있습니다.

> **권한 확인**: 저장소 **Settings → Actions → General → Workflow permissions**에서 **Read and write permissions** 및 **Allow GitHub Actions to create and approve pull requests**가 체크되어 있어야 자동 PR이 생성됩니다.

## 1개 현장 폴더만 먼저 테스트 실행하는 방법

1. Google Drive의 `woojinhome` 폴더 안에 테스트할 시공 현장 폴더 1개가 들어있는지 확인합니다. (해당 폴더 안에 네이버 블로그 글 주소를 적은 `link.txt`를 넣어두면 해당 글을 최우선으로 매칭합니다.)
2. GitHub 저장소 상단 **Actions** 탭 → 좌측에서 **Google Drive 포트폴리오 자동 동기화** 워크플로우를 클릭합니다.
3. 우측 **Run workflow** 버튼을 누르고 아래처럼 입력한 뒤 실행합니다:
   - `target_folder_name`: 테스트할 드라이브 폴더명 그대로 입력 (예: `해운대 34평 리모델링`)
   - `max_projects`: `1`
4. 실행이 완료되면 **Pull requests** 탭에 `auto/sync-drive-YYYYMMDD-HHmm` 브랜치로 PR이 자동 생성됩니다.
5. PR 본문 요약 표에서 **선별 사진 수, 블로그 매칭 여부, 동·호수 마스킹 내역**을 검수한 뒤 **Merge pull request**를 누르면 Cloudflare Pages에 자동 배포됩니다.

## Cloudflare Pages 배포 및 환경변수 설정

- **Framework preset**: `Astro`
- **Build command**: `npm run build`
- **Build output directory**: `dist`

Cloudflare Pages 대시보드 **Settings → Environment variables (Production / Preview)**에 아래 환경변수를 등록하면 서버리스 상담 접수(`/api/inquiry`)와 모바일 현장 사진 업로드(`/upload` → `/api/upload`)가 즉시 활성화됩니다.

| 환경변수 이름 | 필수 여부 | 용도 및 설정 안내 |
| --- | --- | --- |
| `INQUIRY_WEBHOOK_URL` | 선택 (권장) | 상담 예약 폼(`POST /api/inquiry`) 접수 알림 웹훅 URL (Google Apps Script 웹 앱, Slack, Discord, Make 등 지원 — 미설정 시 요약문 복사/문자/전화 폴백 자동 동작) |
| `RESEND_API_KEY` | 선택 | Resend 이메일 알림 발송용 API 키 (`INQUIRY_TO_EMAIL`과 함께 설정) |
| `INQUIRY_TO_EMAIL` | 선택 | Resend 사용 시 상담 알림을 수신할 이메일 주소 (쉼표로 복수 지정 가능) |
| `UPLOAD_ADMIN_PIN` | `/upload` 필수 | 모바일 관리자 전용 업로드 페이지(`/upload`) 접근·인증 PIN 번호 |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | `/upload` 필수 | Google Drive 서비스 계정 키 JSON 전체 문자열 (**참고**: `/upload`에서 새 폴더·사진을 올리려면 해당 서비스 계정 이메일에 `woojinhome` 폴더 **편집자(Editor)** 권한 부여 필요) |
| `GOOGLE_DRIVE_FOLDER_ID` | `/upload` 필수 | 구글 드라이브 `woojinhome` 최상위 폴더 ID |
| `GITHUB_TOKEN` | `/upload` 권장 | 업로드 직후 `.github/workflows/sync-portfolio.yml` (`workflow_dispatch`)을 자동 실행할 GitHub Personal Access Token (`Actions: Read and write` 권한) |
| `GITHUB_REPO` | 선택 | 기본값 `woojin0141-c/woojin-total-housing` (저장소 변경 시에만 지정) |

## 보류 현장 해소 및 수동 등록용 `info.txt` 작성 형식

Google Drive 현장 폴더 안에 `info.txt`를 넣거나 모바일 `/upload` 페이지에서 업로드하면, 네이버 블로그 RSS 매칭·`TARGET_YEAR` 조건과 무관하게 `scripts/sync-drive.mjs`가 아래 메타데이터와 선별 사진으로 PR 초안을 자동 생성합니다. (아파트 동·호수는 자동 마스킹됩니다.)

```txt
현장명: 부산 강서구 명지 OO아파트 34평 리모델링
카테고리: 주거 리모델링
지역: 부산광역시 강서구 명지동
평형: 112㎡ (34평형)
시공범위: 전체 리모델링 (주방·욕실·목공·필름·도배·바닥)
주요자재: 현대리바트 주방, 현대L&C 보닥필름, LX 디아망 벽지
준공일: 2026-12
블로그URL: https://blog.naver.com/woojin0141/224000000001
```

- **카테고리 허용값**: `주거 리모델링`, `상업 공간`, `관공서·공공기관` (예: `아파트`, `상가`, `공공기관` 등 유사 표현도 자동 정규화)
- **블로그URL**: 선택 항목 (비워두거나 생략해도 `info.txt` 메타데이터와 선별 사진으로 정상 생성)
- **쇼룸 실사 사진 반영**: `public/images/showroom/` 아래에 `floor1-materials.webp`, `floor2-showroom.webp`, `floor2-samples.webp`를 추가하면 메인 페이지 자재 섹션에 4:3 직각 프레임으로 자동 표시됩니다.

