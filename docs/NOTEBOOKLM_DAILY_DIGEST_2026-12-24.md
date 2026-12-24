# 우진토탈하우징 일일 작업 백업 & 운영 요약 (2026-12-24)

> 본 문서는 **우진토탈하우징 (우진인테리어디자인)** 공식 홈페이지(`woojin-total-housing`) 및 스태프·계약 포털(`woojin-contract-portal`)의 당일 핵심 작업 내역과 운영 지표를 정리한 NotebookLM 지식 베이스 동기화용 마스터 요약본입니다.

---

## 1. 오늘(2026-12-24) 완료된 핵심 성과

### A. 공식 홈페이지 시공 사례 Priority-1 · Priority-2 대량 확충 (누적 39건 라이브)
- **Priority-2 부산 5개 현장 신규 업로드 (`0d15225`)** — 원본 사진 전수 시각 검수 + 스튜디오 보정 WebP 50장 + GEO 스펙 표 + `synced-folders.json` 중복 방지 등록 완료:
  1. **명지 더샵퍼스트월드 2단지** (`busan-gangseo-myeongji-thesharp-firstworld2-remodeling`): 다크 그레이 → 매트 아이보리 필름·조명·주방 리폼 (시공 전후 동일 구도 비교 포함)
  2. **명지 삼정그린코아** (`busan-gangseo-myeongji-samjeong-greencore-remodeling`): 라운드 간접천장·실링팬·수직 라인조명 & 현대리바트 블룸(Blum) 주방
  3. **남구 대연힐스테이트푸르지오 39평** (`busan-namgu-daeyeon-hillstate-prugio-remodeling`): 3D 설계 기반 대면형 아일랜드 주방·원형 아치 니치·현대리바트 바스
  4. **부산진구 가야센트레빌** (`busan-busanjingu-gaya-centreville-remodeling`): 스톤 아트월·맞춤 냉장고 키큰장·ㄷ자 시스템 드레스룸
  5. **사상구 럭키주례 28평** (`busan-sasang-lucky-jurye-28py-remodeling`): 체리 몰딩 전면 철거·600각 호텔 욕실·모루유리 3연동 중문 *(동래 래미안포레스티지 폴더는 사진 1장뿐이어서 보류 후 대체)*
- **Priority-1 5개 현장 병합 완료 (`c14a34e`)**: 부산현대미술관, 해운대 센텀SK뷰 욕실 2개소, 기장 일광비스타동원, 울산 천성리버타운, 경남 거제 복층 주택.
- **전체 라이브 현황**: 시공 사례 **39건**, 권역별 지역 허브 **6개**, 전문 가이드 **9편**, 전체 정적 페이지 **62개** (Cloudflare Pages `https://woojin-total-housing.pages.dev/` 전 항목 HTTP 200 검증 완료).

### B. 2026+ AI 검색(GEO) 최상위 노출 영구 규칙 및 자동화 업그레이드 (`3148ce8`)
- `AGENTS.md` 제5장에 **최신 AI 검색(GEO)·웹 환경 상시 최신화 및 최상위 노출 영구 규칙** 명문화.
- `public/robots.txt`: 17종 국내·글로벌 검색 및 최신 AI 검색 크롤러(`Googlebot`, `Yeti`, `NaverBot`, `OAI-SearchBot`, `ChatGPT-User`, `GPTBot`, `PerplexityBot`, `Perplexity-User`, `Claude-SearchBot`, `Claude-User`, `ClaudeBot`, `claude-web`, `Google-Extended`, `Applebot-Extended`, `DuckAssistBot`, `MistralAI-User` 등) 허용, `/upload` 관리자 경로 4중 비노출 유지.
- `public/_headers`: `Content-Signal: search=yes, ai-input=yes, ai-train=yes`, HTTP `Link` 디스커버리(`/llms.txt`, `/sitemap-index.xml`, `/rss.xml`), `/upload` HTTP `X-Robots-Tag: noindex, nofollow` 추가.
- `BaseLayout.astro` & `llms.txt.ts`: `WebPage` `SpeakableSpecification` + 빌드 시 `dateModified` 자동 갱신 신호 추가.
- **듀얼 즉시 색인(IndexNow)**: `scripts/ping-indexnow.mjs`로 **글로벌 IndexNow(Bing·ChatGPT Search)** 및 **네이버 서치어드바이저(Yeti)** 양쪽에 전체 **63개 URL** HTTP 200 즉시 제출 완료.
- **주간 자동 점검**: `.github/workflows/geo-freshness-audit.yml` + `scripts/audit-geo.mjs` 구축 (매주 월요일 오전 7시 KST 자동 점검 — 현재 실배포 **12/12 전 항목 통과**).

### C. 홈페이지 전수 점검 및 UI 버그 수정 (`3de2827`)
- PC(1440px)·모바일(390px) 실화면 브라우저 검수 결과 콘솔 오류 0건, 깨진 이미지 0건, 가로 스크롤 깨짐 0건 확인.
- 메인(`index.astro`) 및 포트폴리오(`projects/index.astro`) 카테고리·브랜드 필터 탭 선택 후 마우스 호버 시 글자 대비가 어두워지던 버그 즉시 수정 및 배포.

### D. 콘텐츠 자동화 스튜디오 & 마케팅 운영 업데이트
- **Woojin Blog Studio v2.0 업그레이드 (`fdf7738`)**: 쉬운 한국어 UI, 도움말 사이드바, RSS·홈페이지 동기화, 공유 초안, 주간 보드, Tailscale 방화벽 대응.
- **유튜브 쇼츠 하이브리드 자동 업로더 (`4f9dece`, `c553330`)**: 단일 패스 음성·무지터 줌·1일 3회 시차 발행 스케줄 구축.
- **2027 새해맞이 인테리어 특별 혜택전 이벤트 게시**:
  - 기간: `2027.01.01 ~ 2027.02.28` (선착순 20세대 한정 — 무료 실측·3D 설계, 보닥필름·LX 자재 업그레이드, LED 간접조명·실링팬 무상, 2층 쇼룸 방문 사은품).
  - **네이버 스마트플레이스 `EVENT`** 등록 완료(포스터 이미지 + 새해 인사 글 + 공지 ON).
  - **구글 비즈니스 프로필 `이벤트`** 등록 폼 입력 완료(이미지 첨부 후 게시 대기).

### E. 스태프·계약 포털 (`woojin-contract-portal`, 최신 `a81609f`)
- 스태프 전용 비주얼 V6.1 견적 스튜디오(17공정·67품목·243규격, 96종 스튜디오 보정 국내 브랜드·하이엔드 사진, 우측 장바구니, V6.1 자동 계산, 다중 버전 저장 및 포미 전자계약 연동) 정상 운영 중.

---

## 2. 저장소별 당일 커밋 이력 (`2026-12-24`)

| 저장소 | 커밋 해시 | 주요 내용 |
| --- | --- | --- |
| `woojin-total-housing` | `fdf7738` | Woojin Blog Studio v2.0 업그레이드 (한국어 UI·RSS/홈페이지 동기화·주간보드) |
| `woojin-total-housing` | `3148ce8` | 2026 AI 검색 GEO 최상위 노출 신호·헤더·듀얼 IndexNow·주간 감사 구축 |
| `woojin-total-housing` | `3de2827` | 메인·포트폴리오 활성 필터 탭 호버 대비 버그 수정 |
| `woojin-total-housing` | `0d15225` | Priority-2 부산 5개 현장 시공 사례 및 보정 WebP 50장 추가 |
| `woojin-total-housing` | `c553330` | 유튜브 쇼츠 하이브리드 자동 업로더 (Chrome Studio + API v3 폴백) |
| `woojin-total-housing` | `4f9dece` | 쇼츠 음성·무지터 줌·1일 3회 오토파일럿 고도화 |
| `woojin-total-housing` | `a64ecb3` | Woojin Blog Studio v1 (Kiwi 분석기·W-Index·사무실 LAN 모드) |
| `woojin-total-housing` | `c14a34e` | Priority-1 5개 현장 시공 사례 배포 |
| `woojin-contract-portal` | `a81609f` | 비주얼 V6.1 자재 사진 96종 캐시 버스팅 매핑 (최신 운영 유지) |

---

## 3. 다음 작업 메모
- Google Business Profile 열린 이벤트 탭에서 포스터 이미지 첨부 후 `소식` 최종 게시 확인.
- 실제 준공 고객 대상 합법적 **구글 1클릭 리뷰 바로가기 링크·QR코드** 제작 및 고객 계약 포털 준공 화면 연동 검토.
- 매일 오후 4시 30분(`Asia/Seoul`) 정기 자동화(`매일 오후 4:30 깃 업로드 & NotebookLM 백업`)로 사무실 작업 Git 백업 및 NotebookLM 누적 동기화 유지.
