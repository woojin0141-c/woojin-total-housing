# 우진토탈하우징 (우진인테리어디자인) 공식 홈페이지

부산·경남 지역 인테리어 리모델링 및 건자재 도소매·전시장 전문 업체 **우진토탈하우징**의 공식 홍보 웹사이트입니다. Astro + Tailwind CSS 정적 빌드 구조와 GEO(AI 검색 최적화) 표준을 적용했습니다.

## 주요 구성

- `src/data/company.json`: 상호, 전화번호, 주소, 영업시간, 도메인, SNS, 취급 자재 표, FAQ 단일 관리 파일
- `src/content/projects/*.md`: 시공 사례 포트폴리오 Markdown 파일
- `src/layouts/BaseLayout.astro`: 공통 레이아웃 및 `LocalBusiness` / `FAQPage` JSON-LD
- `src/pages/llms.txt.ts`: AI 검색 엔진용 `/llms.txt` 자동 생성 엔드포인트
- `public/robots.txt`: Googlebot, Bingbot, OAI-SearchBot, PerplexityBot 허용 및 `sitemap-index.xml` 경로 지정
- `AGENTS.md`: 유지보수 및 GEO 규칙 가이드

## 로컬 실행 및 빌드

```bash
npm install
npm run dev
npm run build
```

## Cloudflare Pages 배포 설정

- **Framework preset**: `Astro`
- **Build command**: `npm run build`
- **Build output directory**: `dist`
