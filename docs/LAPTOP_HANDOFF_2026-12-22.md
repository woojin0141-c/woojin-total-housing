# 우진토탈하우징 노트북 이어서 작업 핸드오프 (2026-12-22)

## 1. 두 개 GitHub 저장소 최신 동기화 명령 (노트북에서 실행)

```bash
# 1) 공식 홈페이지 + 쇼츠 파이프라인
git pull origin main
# (최초 클론 시: git clone https://github.com/woojin0141-c/woojin-total-housing.git)

# 2) 직원 견적·전자계약·현장 포털
cd woojin-contract-portal && git pull origin main
# (최초 클론 시: git clone https://github.com/woojin0141-c/woojin-contract-portal.git)
```

---

## 2. 오늘(2026-12-22) 완료 및 실서버 반영 내역

### A. 공식 홈페이지 (`woojin-total-housing` → https://woojin-total-housing.pages.dev/)
- **절제된 건축 스튜디오 모션 적용**: 1px 상단 스크롤 진행 바, 스크롤 페이드업 리빌, 히어로 차분한 등장·미세 줌, 핵심 지표(`25년+`, `22건+`) 카운트업, 메뉴 밑줄·화살표·FAQ 모션 (`AGENTS.md` 미니멀 톤 & GEO 100% 유지).
- **4종 순환 헤드라인**: 넉넉한 행간·자간(`leading-[1.48]`, `tracking-[0.025em]`) + 3.8초 자동 페이드 전환 + `01 / 04` 클릭 전환 (로고 및 우측 1F·2F 박스 제거해 여백 정리).
- **18개 취급 브랜드 SVG 로고 & GEO 연동**: 현대L&C, 현대리바트, LX하우시스, 삼성전자, KCC, 이건창호, 이건마루, 한솔홈데코, 노바마루, 영림, 예림, 아메리칸스탠다드, 대림바스, 힘펠, 아덱스(ARDEX), 밀워키, 디월트, 3M — 모노톤 마퀴 + 카테고리 필터 1px 브랜드 월 + `company.json` / JSON-LD `brand` / `/llms.txt` / `/llms-full.txt` 자동 연동.
- **정관파스텔라 욕실 현장 사진 10장 정밀 보정**: 분진·보호비닐·공장 스티커·욕조 은박지·거울 반사·세면대 얼룩 제거 후 호텔 화보 톤으로 보정 (`?v=20261222v3`).
- **업로드 자동 고급 보정 내장**: `scripts/sync-drive.mjs` (`sharp` 완성 사진 자동 톤업) 및 `/upload` (`고급 건축 사진 자동 보정` 체크박스 기본 ON).
- **관리자 허브 브리지 & 고객 사진 확대 차단**: `/upload` 상단에 `/staff`·V6.1 구글시트 바로가기 연결, 모든 시공 사례 상세 페이지(`/projects/*`) 클릭 확대(라이트박스)·드래그 차단.
- **오전 9시 모닝 리포트 가동**: Cloudflare Analytics + Google Search Console + Zapier → Slack `#woojinth-전체` & Gmail (`a.boss89@gmail.com`) 자동 발송.

### B. 직원 견적·전자계약·현장 포털 (`woojin-contract-portal` → https://woojin-contract-portal.a-boss89.workers.dev/staff)
- **3단계 계단식 직접 견적서 작성기 (17개 공종 · 67개 세부 품목 · 243개 규격·자재)**:
  - `STEP 1 공사 선택 → STEP 2 품목 선택 → STEP 3 규격·자재 선택` + 상단 빠른 키워드 검색창 + `32평 표준 올수리 일괄 담기`.
  - **철거공사(10개 품목 · 39개 규격)**, **목공사(10개 품목 · 44개 규격)**, 단열·결로, 유리·거울·파티션까지 현장 단위 세분화 완료.
  - **원가계산기 (% 자유 조정)**: 가설공사(기본 6% · 공사항목×%), 공과잡비(기본 10% · (가설+공사비용)×%), 기업이윤(기본 10% · (공사비용+공과잡비)×%), 부가세(10% 선택 체크박스).
  - **1클릭 전자계약 연동 & 구글 시트 양방향 연동** (V6.1 시트 URL: `https://docs.google.com/spreadsheets/d/1fbhz5yhTH6Hj8pmAoNz4S_E36mQ_8PNCMWtffep2Log/edit`).
- **전자계약서 시공사 유리 전면 개편**:
  - 지불조건 **계약금 10%(계약 시) · 중도금 60%(공사 착공 당일) · 잔금 30%(공사 후 7일 이내)**.
  - 불필요 문구 제거, 미입금 공정 보류·A/S 유보, 자재 수급 대체, 지체상금 면책, **기본 6대 특약** 자동 내장.
- **고객 포털 보안 강화**:
  - 견적서·계약서 **캡처·인쇄 방지**(인쇄 차단, PrintScreen·단축키·창 이탈 시 즉시 블러 가림막, 우클릭·복사 차단, 고객 식별 대각선 워터마크).
  - 고객 현장 사진 확대(라이트박스) 전면 차단.
- **시공 일지 · 사진 사후 수정 & 자동 보정**:
  - 업로드 완료된 시공 일지 수정/삭제, `+ 사진 추가`, 개별 사진 공간명·설명 수정 / 새 이미지 교체 / 삭제 + 업로드 시 `고급 건축 사진 자동 보정` 토글(기본 ON).
- **실서버 검증**: 유닛 4/4 + E2E 19/19 통과, 테스트 데이터 정리 완료 (실제 등록 현장 1건 안전 유지).

---

## 3. 참고 사항 (로컬 전용 미추적 항목)
- `woojin-contract-portal/android-app/`: 로컬 Android APK 빌드 산출물 (`.gitignore` 처리됨 — 필요 시 노트북에서 별도 빌드 가능).
- `shorts-pipeline/.env`, `client_secrets.json`, `youtube_token.json`: 보안상 Git 제외 (노트북에서 쇼츠 업로드 시 별도 복사 필요 — 상세 내용은 `shorts-pipeline/LAPTOP_HANDOFF.md` 참조).
