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

## Cloudflare Pages 배포 설정

- **Framework preset**: `Astro`
- **Build command**: `npm run build`
- **Build output directory**: `dist`
