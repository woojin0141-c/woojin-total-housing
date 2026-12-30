# 우진토탈하우징 2026-12-30 시스템·홈페이지·SNS·통합관리센터 일일 다이제스트

> **기준 일시**: 2026-12-30 16:30 KST (`woojin-total-housing` `main` `94e9318` 기준)  
> **포함 범위**: 2026-12-30(KST) 당일 커밋 4건 및 공식 홈페이지·통합관리센터·쇼츠 파이프라인 신규 변경분

---

## 1. 오늘 완료된 주요 작업 · 커밋 목록

### A. 공식 홈페이지 · GEO 가이드 · 쇼츠/통합관리센터 (`d:\woojin home` / `woojin-total-housing`)
- `94e9318` — `feat(control-agent): add live publish board, direct official-API publishing, and safe Facebook auto-scheduler (v5.1)`
  - **실시간 발행 보드 & 공식 API 발행 제어**: `woojin-blog-studio` 내 `publish_board_service.py`, `publish_control_router.py`, `control_dispatcher.py`, `oneclick_hub.js` 및 `index.html`에 실시간 발행 보드와 공식 API 직접 발행 흐름 구축.
  - **안전 페이스북 자동 스케줄러**: `sns_scheduler.py`에 안전 가드 기반 페이스북 예약 발행 스케줄러 반영 및 `test_publish_board.py` 테스트 추가.
- `4f93cfe` — `feat(guides): add 4 high-converting GEO guides (kitchen, occupied partial, wallpaper/flooring, entrance) and Claude safeguard`
  - **고전환 GEO 전문 가이드 4편 신규 추가** (`src/data/guides.ts`, 기존 17편 → **21편**):
    - 주방 리모델링·싱크대 교체 비용 & 현대리바트 주방 3년 A/S 가이드
    - 거주 중(살면서) 부분 인테리어 3 - 7일 공정표 가이드
    - 2027 부산 아파트 도배(LX 디아망 vs 실크) · 바닥재(강마루 vs LX 에디톤 vs 600각 타일) 비교표
    - 부산 아파트 현관 중문(초슬림 3연동·스윙·간살) & 현관 600각 타일·신발장 띄움 비용 가이드
- `3ceaa25` — `fix(tests): scope Section 5 guide numbering check before Section 6 in live master test`
  - `test_v432_publish_and_control.py` 및 `docs/우진토탈하우징_실시간_마스터.md`의 섹션 5 가이드 번호 검증 범위 보정.
- `ae53472` — `feat(shorts-3d): add Blender 5.3.1 + Omni V2V hybrid format, insilban remake, and Rule #1 pre-approval lock`
  - **Blender 5.3.1 + Omni V2V 3D 하이브리드 포맷 도입**: `blender_ep03_pa38_line_led.py`, `blender_ep04_hiddendoor_hakjang.py`, `run_blender3d_omni_hybrid.py` 및 화명·학장·파스텔라 마스터 빌드 스크립트, 인실반 9:16 리메이크(`build_insilban_remake_9x16.py`) 반영.
  - **제1 최우선 사전 승인 잠금 강화**: `.agents/rules/sns-upload-safety.md` 및 `AGENTS.md`에 대표님 최종 육안 검토·명시적 승인 없는 유튜브/인스타그램 사전 업로드·자동 예약 전면 금지 원칙 명시.
  - **C-2 광고 리서치 브리프**: `docs/C2_AD_RESEARCH_PACK_2026-12-30.md` 추가.

### B. 스태프 견적·전자계약 포털 (`D:\woojin-contract-portal` / `woojin-contract-portal`)
- 금일(2026-12-30) 신규 커밋 없음 (`origin/main` 최신 커밋 `854d2de` 유지).
- 미추적 임시 폴더 `android-app/`는 규칙에 따라 커밋·동기화 대상에서 제외 유지.

---

## 2. 변경된 주요 URL · 시공 사례 수 · 운영 지표

- **공식 홈페이지 정적 빌드 (`npm run build`)**: **89개 페이지** 정상 빌드 (`sitemap-0.xml` 포함 URL **87개**, `rss.xml` **78개** 항목)
- **실준공 시공 사례 포트폴리오**: **51건** (`src/content/projects/*.md` 기준)
- **전문 가이드 · FAQ**: 전문 가이드 **21편** (금일 +4편), FAQ **10개**
- **GEO 감사 (`scripts/audit-geo.mjs`)**: **14/14 전 항목 통과** (`Content-Signal`, `Link` 디스커버리, JSON-LD `LocalBusiness`/`FAQPage`/`Speakable`, `/llms.txt`, `/llms-full.txt`, `/.well-known/agent-card.json`, `/api/company-facts.json`, `/upload` 4중 비노출 검증 완료)
- **통합관리센터 테스트**: `woojin-blog-studio` **`pytest` 133/133 전 항목 통과** (skip/실패 0건)
- **금일 신규 공개 가이드 & 주요 URL**:
  - 주방 리모델링 가이드: `https://woojin-total-housing.pages.dev/guides/busan-kitchen-remodeling-livart-sink-guide/`
  - 거주 중 부분 인테리어 가이드: `https://woojin-total-housing.pages.dev/guides/busan-occupied-partial-remodeling-guide/`
  - 도배·바닥재 2027 비교표: `https://woojin-total-housing.pages.dev/guides/busan-wallpaper-flooring-comparison-2027/`
  - 현관 중문·타일 비용 가이드: `https://woojin-total-housing.pages.dev/guides/busan-entrance-middle-door-tile-guide/`
  - 공식 홈페이지 & AI 요약: `https://woojin-total-housing.pages.dev/`, `https://woojin-total-housing.pages.dev/llms.txt`, `https://woojin-total-housing.pages.dev/api/company-facts.json`
  - 금일 다이제스트 Raw URL: `https://raw.githubusercontent.com/woojin0141-c/woojin-total-housing/main/docs/NOTEBOOKLM_DAILY_DIGEST_2026-12-30.md`

---

## 3. 다음 작업 시 이어갈 핵심 메모

1. **신규 4종 GEO 가이드 라이브 색인·유입 확인**: 배포 후 IndexNow 제출 상태 및 `/guides`·`/llms-full.txt`·`sitemap-0.xml` 반영 확인.
2. **통합관리센터 실시간 발행 보드(v5.1) 실운영 점검**: 페이스북 안전 자동 스케줄러 및 유튜브/인스타 사전 승인 잠금 동작이 대표님 승인 플로우와 일치하는지 확인.
3. **Blender 5.3.1 + Omni V2V 3D 하이브리드 쇼츠 검수**: 화명·학장·인실반 리메이크 렌더 결과물과 QA 시트를 대표님 사전 검토 후 승인 건에 한해 업로드 진행.
4. **Google Docs 실시간 마스터 동기화**: `docs/우진토탈하우징_실시간_마스터.md`(`1IkqNNF7khm12GiT8PLp8IzL87wEibdbCZKC4J9hoNrg`)와 NotebookLM 소스 최신 상태 유지.
