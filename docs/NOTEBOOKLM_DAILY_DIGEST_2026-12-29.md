# 우진토탈하우징 2026-12-29 시스템·홈페이지·SNS·통합관리센터 일일 다이제스트

> **기준 일시**: 2026-12-29 16:30 KST (`woojin-total-housing` `main` `ee8bc87`)  
> **포함 범위**: 2026-12-29(KST) 당일 커밋 10건 및 공식 홈페이지·통합관리센터 v5.0.0·쇼츠 파이프라인 신규 변경분

---

## 1. 오늘 완료된 주요 작업 · 커밋 목록

### A. 공식 홈페이지 · 시공 사례 · GEO (`d:\woojin home` / `woojin-total-housing`)
- `ee8bc87` — `feat(studio-shorts): add room-series SNS publisher, AI reference image gen, 3 new shorts formats & deduplicate project media`
  - **시공 사례 미디어 정제**: 전포 협성(`busan-busanjingu-25py-jeonpo-hyeopseong.md`), 김해 리바트 더룸 스터디(`busan-gimhae-livart-theroom-study.md`), 명지 엘크루 블루오션 47평(`myeongji-elcru-blueocean-47py-remodeling.md`)의 중복 갤러리 컷 제거 및 시공 전 컷 분류 보정.
  - **공간별 순차 SNS 발행기(`room_series_publisher.py`) & AI 참고 이미지 생성(`ai_image_gen.py`)**: 단일 현장을 거실/주방/안방/작은방/드레스룸/욕실/현관 7개 공간별 멀티포토(2~6장)로 분할해 하루 1편·비정각 지터 슬롯으로 예약 발행하는 파이프라인과 자유 주제용 AI 참고 제안 이미지 WebP 생성 API(`/api/ai-hybrid/generate-images`) 도입.
  - **쇼츠 신규 벤치마크 포맷 3종 추가**: `luxury_detail_macro_16s`(16초 하이엔드 디테일 매크로 루프), `regret_top2_hook`(구축 안 하고 후회한 인테리어 TOP 2), `pro_trade_step_breakdown` 스타일 JSON 및 프리뷰 클립 추가.
- `79531dd` — `chore(docs): sync v5.0.0 live master doc and learned author style DNA v2`
- `fe21c3a` — `fix(v5-ui): auto-switch to full view when clicking left sidebar or top quick-bar buttons`
- `dd3ec76` — `fix(v5-ui): use live /api/sns/projects endpoint in Simple 3-Tab Mode and add regression check`
- `cb93e66` — `feat(control-center): upgrade to v5.0.0 token optimizer, 3-tab simple UI, Zero-Token PWA, 5-platform guards & Chrome MV3 side panel`
  - **통합관리센터 v5.0.0 업그레이드**: 간편 3탭 UI(`v5_simple_mode.js`), 토큰 비용 최적화(`token_cost_optimizer.py`), Zero-Token PWA(`manifest.json`, `sw.js`), 5대 국내 플랫폼 가드(`domestic_platforms_guard.py`, 당근 광고·스마트스토어 커머스 API·숨고 사전점검 포함), Chrome MV3 사이드 패널(`woojin-chrome-bridge/`) 구축.
- `bbe0acd` — `feat(sns-publish): support 2~6 multi-photo IG Carousel & FB Album and strip unclickable URLs from IG captions`
- `b5e553c` — `feat(style-learner): upgrade to v3-deep paragraphs_json analysis across 49 GREEN + 286 blog posts`
- `64e787a` — `feat(control-center): v4.3.7 Humanizer, 49 GREEN author style DNA learner, external benchmark extractor, and newline preservation`
- `d80e8c5` — `fix(meta-token): strictly prioritize 인테리어 실무반 (실무반/insilvan) over generic 인테리어 page name`
- `56ac681` — `fix(ui): include tab12 in activateMarketingSubTab validTabs whitelist`

### B. 스태프 견적·전자계약 포털 (`D:\woojin-contract-portal` / `woojin-contract-portal`)
- 금일(2026-12-29) 신규 커밋 없음 (`origin/main` 최신 커밋 `854d2de` — 2026-12-28 시공 전 유튜브 가이드·지도 3사 리뷰·AI 검색 채널 반영 상태 유지).
- 미추적 폴더 `android-app/`는 배포/동기화 대상에서 제외하여 안전 유지.

---

## 2. 변경된 주요 URL · 시공 사례 수 · 운영 지표

- **공식 홈페이지 정적 빌드 (`npm run build`)**: **84개 페이지** 정상 빌드 (`sitemap-0.xml` 포함 URL **82개**, `rss.xml` **74개** 항목)
- **실준공 시공 사례 포트폴리오**: **51건** (`src/content/projects/*.md` 기준; 금일 3개 현장 중복 이미지 정제 반영)
- **전문 가이드 · FAQ**: 가이드 **17편**, FAQ **10개**
- **GEO 감사 (`scripts/audit-geo.mjs`)**: **14/14 전 항목 통과** (`Content-Signal`, `Link` 디스커버리, JSON-LD `LocalBusiness`/`FAQPage`/`Speakable`, `/llms.txt`, `/llms-full.txt`, `/.well-known/agent-card.json`, `/api/company-facts.json`, `/upload` 4중 비노출 검증 완료)
- **통합관리센터 테스트 & 버전**: `woojin-blog-studio` v5.0.0 — **`pytest` 130/130 전 항목 통과** (skip/실패 0건)
- **주요 확인·공개 URL**:
  - 공식 홈페이지: `https://woojin-total-housing.pages.dev/`
  - AI 요약 & 팩트: `https://woojin-total-housing.pages.dev/llms.txt`, `https://woojin-total-housing.pages.dev/llms-full.txt`, `https://woojin-total-housing.pages.dev/api/company-facts.json`
  - 셀프 견적 & 정적 단가 JSON: `https://woojin-total-housing.pages.dev/estimate/`, `https://woojin-total-housing.pages.dev/api/estimate-matrix.json`
  - 금일 다이제스트 Raw URL: `https://raw.githubusercontent.com/woojin0141-c/woojin-total-housing/main/docs/NOTEBOOKLM_DAILY_DIGEST_2026-12-29.md`

---

## 3. 다음 작업 시 이어갈 핵심 메모

1. **공간별 SNS 시리즈 예약 발행 검증**: `room_series_publisher.py` 드라이런 및 실제 큐 적재 시 `recovery_1perday`(하루 1편, 롱폼 발행일 쇼츠 미발행, 비정각 지터 슬롯) 규칙이 대시보드 UI와 일치하는지 라이브 서버(`localhost:8766`)에서 최종 확인.
2. **쇼츠 신규 3종 포맷 실물 테스트**: `luxury_detail_macro_16s`, `regret_top2_hook`, `pro_trade_step_breakdown` 포맷으로 실제 4K 현장 1편 샘플 렌더링 및 완시청률/클릭 유도 문구 점검.
3. **`woojin-contract-portal` 내 `android-app/` 정리 여부 확인**: 별도 저장소 분리 또는 `.gitignore` 편입 여부를 대표님 확인 후 결정.
4. **Google Docs 실시간 마스터 동기화**: `docs/우진토탈하우징_실시간_마스터.md`(`1IkqNNF7khm12GiT8PLp8IzL87wEibdbCZKC4J9hoNrg`)와 NotebookLM 소스 최신 상태 유지.
