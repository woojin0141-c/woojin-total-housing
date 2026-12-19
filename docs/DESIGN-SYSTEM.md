# 우진토탈하우징 공식 홈페이지 — 디자인 시스템 명세서

> 스타일 레퍼런스: 인디언즈 · 인쇼스토어 · 예가컴퍼니 계열의 **미니멀 건축·인테리어 스튜디오 톤**  
> 구현 파일: `src/styles/global.css`, `src/layouts/BaseLayout.astro`, `src/pages/index.astro`, `src/pages/projects/index.astro`, `src/pages/projects/[slug].astro`, `src/pages/404.astro`  
> 토큰 파일: `docs/design-tokens.json`

---

## 1. 디자인 철학 및 금지 규칙

우진토탈하우징의 핵심 강점인 **무몰딩 · 무걸레받이 · 9mm 문선 · 히든도어**의 직선적 건축미를 웹사이트 화면 언어에 그대로 옮겼습니다. 장식 요소를 모두 덜어내고 **대형 사진 · 넓은 여백 · 1px 직각 그리드 · 정돈된 타이포그래피**만으로 신뢰감을 전달합니다.

### 절대 금지 규칙 (Strict Non-Goals)
- 딥 네이비/다크 블루 배경 금지 (순백 `#FFFFFF`과 웜 아이보리 `#F8F7F4` 교차만 사용)
- 배경 그라데이션(`bg-gradient-*`) 금지
- 둥근 카드/버튼(`rounded-lg`, `rounded-xl`, `rounded-full` 등) 금지 → **모든 프레임은 `0px` 직각**
- 드롭 섀도우(`shadow-md`, `shadow-lg`, `shadow-xl`) 기반 카드 입체감 금지 → **`1px` 실선 구분선(`#E5E3DD`)으로만 경계 표현**
- 알약형 배지(pill badge) 및 장식용 불필요한 아이콘 금지
- 텍스트가 박힌 이미지 배너 금지 (모든 핵심 정보는 시맨틱 HTML 텍스트·표로 렌더링)

---

## 2. 컬러 시스템 (Color Palette)

| 토큰명 | CSS 변수 | Tailwind 유틸리티 | HEX | 용도 |
| --- | --- | --- | --- | --- |
| **Studio White** | `--color-studio-white` | `bg-studio-white` / `text-studio-white` | `#FFFFFF` | 메인 배경, 카드 표면, 다크 버튼 텍스트 |
| **Studio Ivory** | `--color-studio-ivory` | `bg-studio-ivory` | `#F8F7F4` | 교차 섹션 배경, 표 헤더, 상담 폼 컨테이너, 푸터 |
| **Studio Stone** | `--color-studio-stone` | `bg-studio-stone` | `#EFEDE8` | 호버 보조 배경, 이미지 플레이스홀더 |
| **Studio Line** | `--color-studio-line` | `border-studio-line` | `#E5E3DD` | 모든 1px 구분선, 직각 프레임 테두리, 밑줄 입력 기본선 |
| **Studio Muted** | `--color-studio-muted` | `text-studio-muted` | `#6B6A66` | 영문 레이블, 부제, 설명 문구, 메타 정보 |
| **Studio Charcoal** | `--color-studio-charcoal` | `text-studio-charcoal` / `bg-studio-charcoal` | `#181818` | 메인 텍스트, CTA 버튼 배경, 표 상단 강조선, 포커스 밑줄 |
| **Prose Body** | *(인라인)* | `.project-prose p, li, td` | `#3A3A38` | 상세 페이지 장문 본문 가독성 최적화 차콜 |

---

## 3. 타이포그래피 (Typography)

- **기본 서체**: `Pretendard Variable`, `Pretendard`, `-apple-system`, `BlinkMacSystemFont`, `"Apple SD Gothic Neo"`, `"Noto Sans KR"`, `"Malgun Gothic"`, `sans-serif`
- **CDN**: `pretendardvariable-dynamic-subset.min.css` (v1.3.9)
- **한글 줄바꿈 규칙**: `word-break: keep-all; overflow-wrap: break-word;` (단어 중간 깨짐 방지)

| 역할 | 크기 (Mobile / Desktop) | 굵기 | 행간 | 자간 | 비고 |
| --- | --- | --- | --- | --- | --- |
| **Hero H1** | `30px` / `48px` / `56px` (`3.5rem`) | `600` (Semibold) | `1.2` | `-0.03em` | `자재를 아는 시공, 25년 현장의 기준.` |
| **Section H2** | `24px` / `30px` | `600` | `1.3` | `-0.025em` | 섹션 제목 |
| **Card / Block H3** | `18px` ~ `20px` | `600` | `1.35` | `-0.02em` | 사례 제목, 프로세스, 사업 영역 |
| **Eyebrow Label** | `11px` | `500` (Medium) | `1.4` | `0.16em` ~ `0.18em` | 영문 대문자(`uppercase`), `#6B6A66` |
| **Body** | `14px` ~ `15px` | `400` | `1.8` ~ `1.9` | `0` | 여유 있는 건축 잡지 스타일 행간 |
| **Caption / Meta** | `11px` ~ `12px` | `400` ~ `500` | `1.6` | `0.04em` ~ `0.12em` | 분류·지역·평형·캡션 |

---

## 4. 레이아웃 및 섹션 리듬 (Layout & Grid)

### 컨테이너 폭
- **메인 / 포트폴리오 목록 / 헤더 / 푸터**: `max-w-[1320px]`, 좌우 패딩 `24px` (모바일) / `40px` (`sm:` 이상)
- **시공 사례 상세 (`/projects/[slug]`)**: `max-w-[1040px]`
- **404 페이지**: `max-w-[820px]`

### 메인 페이지 섹션 교차 리듬 (White ↔ Warm Ivory)
1. **Header** (`#FFFFFF`, `sticky top-0`, 하단 `1px #E5E3DD`): 좌측 상호 / 중앙 6개 메뉴(`Works`, `Expertise`, `Process`, `Materials`, `FAQ`, `Contact`) / 우측 대표전화 + 직각 CTA(`상담 예약`)
2. **Hero** (`#FFFFFF`, `pt-16 pb-20` → `sm:pt-24 sm:pb-28`): 12컬럼 비대칭 헤더(좌 8컬럼 헤드라인 / 우 4컬럼 서브 카피 + CTA) → 16:9 대형 건축 사진(`/images/hero-minimal.webp`) → 4컬럼 핵심 강점 1px 인덱스
3. **Selected Works (`#projects`)** (`#F8F7F4`, `py-24 sm:py-32`): 직각 카테고리 필터 탭(`전체` / `주거 리모델링` / `상업 공간` / `관공서·공공기관`) + 3컬럼 `4:3` 대형 프레임 그리드
4. **Core Expertise (`#services`)** (`#FFFFFF`, `py-24 sm:py-32`): `1px` 수평 구분선 3행 × 12컬럼(번호·제목 4 / 요약 4 / 불릿 4)
5. **Work Process (`#process`)** (`#F8F7F4`, `py-24 sm:py-32`): `gap-px bg-studio-line` 1px 헤어라인 3×2 그리드 (6단계 프로세스)
6. **Materials Specification (`#materials`)** (`#FFFFFF`, `py-24 sm:py-32`): 상·하단 `1px #181818`, 내부 `1px #E5E3DD` 시맨틱 HTML `<table>`
7. **FAQ (`#faq`)** (`#F8F7F4`, `py-24 sm:py-32`): 12컬럼 분할(좌 4컬럼 안내 / 우 8컬럼 `<details class="studio-faq">` 1px 아코디언, `+` → `45deg` 회전)
8. **Location & Inquiry (`#contact`)** (`#FFFFFF`, `py-24 sm:py-32`): 좌 5컬럼 쇼룸·전화·주소·네이버/카카오 지도·채널 리스트 / 우 7컬럼 `#F8F7F4` 박스 내 **밑줄 입력 상담 폼**
9. **Footer** (`#F8F7F4`, `border-t #E5E3DD`): 12컬럼 정보·인덱스·채널·`llms.txt`·`Sitemap`
10. **Mobile Sticky Bar** (`md:hidden`, `fixed bottom-0`): 좌측 전화 상담(`#FFFFFF`) / 우측 무료 견적·쇼룸 예약(`#181818`) 2분할 고정 바

---

## 5. 핵심 UI 컴포넌트 스펙

### 버튼 (Buttons)
- **Primary CTA**: `border border-[#181818] bg-[#181818] text-[#FFFFFF] px-7 py-3.5 text-sm font-medium` → Hover 시 색상 반전(`bg-[#FFFFFF] text-[#181818]`), 모서리 `0px`
- **Secondary / Outline**: `border border-[#E5E3DD] text-[#181818] px-6 py-3 text-xs font-medium` → Hover 시 `border-[#181818]`
- **Text Link**: `border-b border-[#181818] pb-0.5 text-sm font-medium` → Hover 시 `opacity-60`

### 예가컴퍼니 스타일 밑줄 상담 폼 (`#inquiry-form`)
- **입력 필드**: 지역·단지명*, 평형*, 공사 범위*(3분할 직각 라디오: 전체 리모델링 / 부분 시공 / 건자재·쇼룸), 예산, 희망 시기, 성함/기관명*, 연락처*, 문의 내용
- **스타일**: `border-0 border-b border-[#E5E3DD] bg-transparent px-0 py-2.5 focus:border-[#181818] focus:outline-none`
- **제출 인터랙션**: 필수 항목 검증 → 구조화된 상담 요약문 자동 생성 → 원클릭 내용 복사 / 문자 발송(`sms:`) / 전화 연결(`tel:`) 지원 (`company.json`의 `formEndpoint` 입력 시 자동 POST 전송 전환)

### 상세 페이지 사진 라이트박스 (`#photo-lightbox`)
- 대표 사진·시공 전(`Before`)·시공 완료(`After Gallery`) 클릭 시 전체 화면 확대 모달(`bg-[#181818]/92`)
- 카운터(`1 / N`), 태그별 캡션(`[대표 사진]` / `[시공 전]` / `[시공 완료]`), 이전/다음 버튼 및 키보드(`ESC`, `←`, `→`) 지원

---

## 6. 이미지 · 파비콘 · 접근성 기준

### 이미지 규격
| 위치 | 비율 | 최대 가로 | 포맷 / 품질 | 메타데이터 |
| --- | --- | --- | --- | --- |
| 메인 히어로 (`/images/hero-minimal.webp`) | `16:9` | `1600px` | WebP / `82` | EXIF 삭제 |
| 포트폴리오 목록 카드 | `4:3` (`object-cover`) | `1600px` | WebP / `80` | EXIF 삭제 |
| 상세 페이지 대표 커버 (`cover.webp`) | `16:10` | `1600px` | WebP / `80` | EXIF 삭제 |
| 상세 갤러리 (`after-01..08.webp`, `before-01..02.webp`) | `4:3` | `1600px` | WebP / `80` | EXIF 삭제 |

### 파비콘 (`public/favicon.svg`)
- `64×64` 직각 `#181818` 배경 위에 직선형 `#FFFFFF` `W` 모노그램 (`stroke-linecap="square"`)

### 접근성 (a11y)
- 본문 바로가기 스킵 링크(`#main-content`), 포커스 링(`1px solid #181818`, `offset 2px`)
- 모바일 메뉴 및 FAQ 아코디언 `aria-expanded` 상태 동기화, `Escape` 키 닫기 지원
- 카테고리 필터 `role="tablist"` / `role="tab"` / `aria-selected`, 라이트박스 `role="dialog"` / `aria-modal="true"`
- 모든 이미지 의미 있는 한국어 `alt` 텍스트 필수 (동·호수 및 개인정보 금지)
