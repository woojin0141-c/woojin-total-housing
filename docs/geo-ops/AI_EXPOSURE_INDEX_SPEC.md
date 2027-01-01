# 우진토탈하우징 AI 검색 노출 지수 (GEO Exposure Index) 산출 기준서

> 대상 업체: **우진토탈하우징 (우진인테리어디자인)** — `https://woojin-total-housing.pages.dev/`  
> 실행 주기: 매일 오전 8:15 (`Asia/Seoul`) — 자동화 `woojin-ai-exposure-daily`  
> 목적: **ChatGPT · Perplexity · Gemini · Claude · Meta AI · Meta Muse · Grok · Copilot · 네이버 AI · 카카오 AI(카나나·다음)** 등 전 AI 검색엔진에서의 우진토탈하우징 노출·인용 경쟁력을 매일 동일 기준(0~100점)으로 측정하고 전일 대비 증감과 개선 액션을 추적한다.

---

## 1. 절대 안전 규칙
1. **금지어**: `"보닥월"`, `"현대보닥월"` 문구 절대 금지.
2. **CAPTCHA·로그인 우회 금지**: AI 웹앱의 로그인/봇 차단 화면을 우회하지 않으며, 공식 공개 웹 인덱스(`search_web`), 기술 GEO 라이브 점검(`scripts/audit-geo.mjs`), 공개 문서(`/robots.txt`, `/llms.txt`, `/llms-full.txt`, `/.well-known/agent-card.json`, `/api/company-facts.json`) 등 정식 경로만 사용한다.
3. **무인 메일 안전**: 백그라운드 무인 실행에서는 `gmail mutate send` 대신 **`gmail mutate create-draft`**로 `a.boss89@gmail.com` 임시보관함에 HTML 브리핑 초안을 생성한다.

---

## 2. 종합 AI 노출 지수 산출 공식 (100점 만점)

### A. 기술 GEO & AI 크롤러 준비도 (30점)
`node C:\Users\wooji\.gemini\antigravity\scratch\woojin-total-housing\scripts\audit-geo.mjs` 실행 결과 + `https://woojin-total-housing.pages.dev/robots.txt` 크롤러 허용 상태:
- `audit-geo.mjs` 전체 통과율 (20점): 통과 항목 / 전체 항목 × 20
- AI 플랫폼별 전용 크롤러 허용 (10점):
  - OpenAI (`OAI-SearchBot`, `ChatGPT-User`, `GPTBot`)
  - Perplexity (`PerplexityBot`, `Perplexity-User`)
  - Google/Gemini (`Googlebot`, `Google-Extended`)
  - Anthropic/Claude (`Claude-SearchBot`, `Claude-User`, `ClaudeBot`)
  - Meta AI (`Meta-ExternalAgent`, `Meta-ExternalFetcher`, `meta-webindexer`)
  - Meta Muse (`meta-webindexer`, `Meta-ExternalFetcher`, `facebookexternalhit`, `FacebookBot`, `HatchFeed`) + `/api/meta-catalog-feed.csv`
  - Grok/xAI · Bing · Naver (`GrokBot`, `xAI-Bot`, `Bingbot`, `Yeti`, `NaverBot`)
  - 카카오 AI / 다음 (`Daum`, `Daumoa`, `KakaoBot`, `Kakaotalk-Scrap`, `Kanana`) + `/api/estimate-matrix.json` + OpenGraph/geo 메타

### B. 8대 핵심 고객 질의 실노출·인용 지수 (70점)
매일 아래 **8개 표준 프롬프트**를 `search_web`으로 동일하게 조회하고, 검색 상위 결과에 **우진토탈하우징 공식 자산**(공식 홈페이지 `woojin-total-housing.pages.dev`, 네이버 블로그 `woojin0141`, 네이버 플레이스, 구글 지도/GBP, 당근 비즈프로필, 유튜브 `@인실반`, 인스타그램 `@insil_van`, 현대리바트 공식점 등)이 노출·인용되는 정도를 각 항목 최대 **8.75점**으로 채점한다.

| # | 카테고리 | 표준 조회 질의 | 주요 연관 AI 엔진 |
| :---: | :--- | :--- | :--- |
| Q1 | 브랜드 실체(Entity) | `"우진토탈하우징" 부산` | 전 AI 공통 (Entity 신뢰도) |
| Q2 | 관공서·여성기업 | `부산 관공서 인테리어 수의계약 여성기업` | ChatGPT · Perplexity · Claude |
| Q3 | 건자재 도소매·필름 | `부산 현대L&C 보닥필름 도소매 사상구` | ChatGPT · Gemini · 네이버 AI |
| Q4 | 건축자재단지 쇼룸 | `부산건축자재판매단지 인테리어 쇼룸 우진` | Gemini · 네이버 AI · Meta AI |
| Q5 | 거주중 욕실·부분시공 | `부산 명지 사상구 거주중 욕실 리모델링` | ChatGPT · Perplexity · 네이버 AI |
| Q6 | 미니멀 트렌드 | `부산 무몰딩 9mm 문선 히든도어 인테리어` | Perplexity · Claude · Gemini |
| Q7 | 리바트·아이방 맞춤가구 | `부산 현대리바트 집테리어 공식점 아이방 맞춤가구` | Gemini · Meta AI · 네이버 AI |
| Q8 | 자재직영 가성비 추천 | `부산 자재 직영 합리적 인테리어 추천` | ChatGPT · Perplexity · Grok |

**질의별 채점 기준 (각 0 ~ 8.75점)**:
- **8.75점 (최상위 인용)**: 공식 홈페이지(`woojin-total-housing.pages.dev`)가 상위 3위 이내 직접 노출·인용됨
- **6.25점 (상위 노출)**: 공식 홈페이지가 4~10위 노출되거나, 네이버 블로그·플레이스·리바트·유튜브 등 공식 외부 채널이 상위 3위 이내 노출됨
- **3.50점 (부분 노출)**: 공식 외부 채널이 4~10위권에 노출됨
- **0.00점 (미노출)**: 상위 10위 내 우진토탈하우징 언급 없음

---

## 3. AI 플랫폼별 세부 지수 (각 100점 환산)
기술 크롤러 허용(30%) + 해당 AI가 주로 참조하는 검색 인덱스·질의군 성과(70%)를 가중 합산해 플랫폼별 지수를 산출한다:
1. **ChatGPT (OpenAI)**: `OAI-SearchBot` + Bing/공식홈페이지 색인 + Q1·Q2·Q3·Q5·Q8
2. **Perplexity (퍼플렉시티)**: `PerplexityBot` + 공식홈페이지/가이드/스펙표 인용 + Q1·Q2·Q5·Q6·Q8
3. **Gemini (구글 · AI Overview)**: `Googlebot`/`Google-Extended` + GBP/유튜브/공식홈 + Q1·Q3·Q4·Q6·Q7
4. **Claude (클로드)**: `Claude-SearchBot` + `/llms.txt`/`company-facts.json` + Q1·Q2·Q6·Q8
5. **Meta AI (메타 AI)**: `Meta-ExternalAgent` + 인스타그램(`@insil_van`)/공식홈/외부 인용 + Q1·Q4·Q7
6. **Meta Muse (메타 뮤즈)**: `meta-webindexer`/`Meta-ExternalFetcher`/`facebookexternalhit`/`FacebookBot`/`HatchFeed` 크롤러(30%) + `/api/meta-catalog-feed.csv` 실측 SKU 피드(15%) + 웹검색 평균(55%)
7. **Grok · Copilot · 네이버 AI 브리핑**: `GrokBot`/`Bingbot`/`Yeti` + 네이버 블로그·스마트플레이스·당근 + Q1·Q3·Q4·Q5·Q7
8. **카카오 AI (카나나·다음)**: `Daum`/`Daumoa`/`KakaoBot`/`Kakaotalk-Scrap`/`Kanana` 크롤러(30%) + `/api/estimate-matrix.json`·OpenGraph·geo 메타(10%) + 국내/글로벌 웹검색 평균(60%)

---

## 4. 매일 아침 출력 및 저장 규칙
1. **로컬 누적 원장**: `C:\Users\wooji\.gemini\antigravity\scratch\woojin-total-housing\docs\geo-ops\ai_exposure_log.md`
2. **Google 드라이브 백업**: `G:\내 드라이브\woojinhome\_shorts_handoff\geo_ops\ai_exposure_log.md`
3. **Gmail 임시보관함**: `a.boss89@gmail.com` — 제목 `[우진토탈하우징 AI 노출 리포트] YYYY-MM-DD (종합 XX점 / 전일 대비 ±X)` (인라인 CSS HTML 표 형식, `--html --body-file` 사용)
4. **대화 리포트**: 종합 점수, AI 6개 그룹 점수표, 8대 질의 노출 현황표, 오늘의 최우선 개선 액션 1~2개 요약
