# 비주얼 견적기 v2 (`/estimate`) 자재 사진 관리 & 구글 시트 연동 가이드

이 문서는 `/estimate` 비주얼 단계별 견적기에 표시되는 **자재 실물 사진 자동 전환 규칙**과, 기존 구글 시트 **`인테리어 견적서 표준단가표`**(`1KdYMNtnFDdRrXWt6Zr00gR-4TN9DrIFFtb31Aq6ZMvQ`)를 연동하기 위한 **`[홈페이지_공개견적_옵션]`** 탭 컬럼 규격을 정리합니다.

---

## 1. 자재 실물 사진 자동 전환 원리 (무중단)

- 모든 옵션의 사진 경로는 `src/data/estimator-catalog.json`의 `productImage` 필드에 정의되어 있습니다.
- 빌드 시점에 해당 경로(`public/images/materials/{공정명}/{파일명}.webp`)에 파일이 있으면 **실물 WebP 사진**이 자동 표시되고, 파일이 아직 없으면 **깨진 이미지 없이 0px 직각 건축 도식 SVG + "2층 쇼룸 실물 비치" 안내**가 표시됩니다.
- 스마트폰에서는 비공개 관리자 허브(`/upload` → **[견적기 자재 사진 등록]** 탭)에서 PIN 입력 후 공정·옵션만 골라 촬영 사진을 올리면 자동으로 가로 1000px WebP(quality 0.82, EXIF 제거)로 변환해 구글 드라이브 `woojin-materials/{공정}/`에 저장합니다.

---

## 2. 공정별 권장 자재 사진 체크리스트 (1:1 파일명 매핑표)

> 권장 규격: 가로형 `16:10` 또는 `4:3`, 최대 가로 `1000px`, WebP(`quality 82`), EXIF 삭제. (2층 쇼룸 샘플보드·자재 실물 촬영 권장)

### A. 욕실 리모델링 (`public/images/materials/bathroom/`)
| 옵션 ID | 항목명 | 파일 경로 (`public/` 기준) | 쇼룸 비치 |
| --- | --- | --- | --- |
| `bath-wall-300x600` | 300×600 국산 도기질 타일 | `/images/materials/bathroom/tile-300x600.webp` | O |
| `bath-wall-600x600` | 600×600 포세린 타일 | `/images/materials/bathroom/tile-600.webp` | O |
| `bath-wall-800x800` | 800×800 대형 포세린 | `/images/materials/bathroom/tile-800.webp` | O |
| `bath-wall-1200x600` | 1200×600 빅슬랩급 타일 | `/images/materials/bathroom/tile-1200x600.webp` | O |
| `bath-wall-italy` | 이태리 수입 포세린 타일 | `/images/materials/bathroom/tile-italy.webp` | O |
| `bath-wall-mosaic` | 모자이크 포인트 타일 | `/images/materials/bathroom/tile-mosaic.webp` | O |
| `bath-floor-300x300` | 300×300 논슬립 바닥타일 | `/images/materials/bathroom/floor-300.webp` | O |
| `bath-floor-600x600` | 600×600 포세린 바닥 | `/images/materials/bathroom/floor-600.webp` | O |
| `bath-floor-800x800` | 800×800 대형 포세린 (트렌치 유가) | `/images/materials/bathroom/floor-800.webp` | O |
| `bath-floor-italy` | 이태리 수입 논슬립 타일 | `/images/materials/bathroom/floor-italy.webp` | O |
| `bath-floor-mosaic` | 모자이크 바닥 타일 | `/images/materials/bathroom/floor-mosaic.webp` | O |
| `bath-corner-bead` | 코너비드 마감 | `/images/materials/bathroom/corner-bead.webp` | O |
| `bath-corner-jendai` | 인조대리석 젠다이 상판 | `/images/materials/bathroom/corner-jendai.webp` | O |
| `bath-corner-jollycut` | 45도 졸리컷 + 퍼플렉스 마감 | `/images/materials/bathroom/corner-jollycut.webp` | O |
| `bath-grout-color` | 컬러 탄성 줄눈 (아덱스급) | `/images/materials/bathroom/grout-color.webp` | O |
| `bath-grout-epoxy` | 에폭시 퍼플렉스 줄눈 | `/images/materials/bathroom/grout-epoxy.webp` | O |
| `bath-toilet-exposed` | 노출형 투피스 양변기 | `/images/materials/bathroom/toilet-exposed.webp` | O |
| `bath-toilet-skirt` | 치마형 투피스 양변기 | `/images/materials/bathroom/toilet-skirt.webp` | O |
| `bath-toilet-onepiece` | 대형 원피스 (아메리칸스탠다드) | `/images/materials/bathroom/toilet-onepiece.webp` | O |
| `bath-toilet-bidet` | 비데 일체형 · 자동개폐 도기 | `/images/materials/bathroom/toilet-bidet.webp` | O |
| `bath-sink-pedestal` | 긴다리 세면대 | `/images/materials/bathroom/sink-pedestal.webp` | O |
| `bath-sink-half` | 반다리 세면대 | `/images/materials/bathroom/sink-half.webp` | O |
| `bath-sink-cabinet` | 하부장 · 탑볼형 세면대 | `/images/materials/bathroom/sink-cabinet.webp` | O |
| `bath-sink-tile` | 동일 타일 제작 세면대 | `/images/materials/bathroom/sink-tile.webp` | O |
| `bath-faucet-chrome` | 크롬 기본 수전 · 악세사리 | `/images/materials/bathroom/faucet-chrome.webp` | O |
| `bath-faucet-sus` | 무광 니켈 · SUS 304 메탈 세트 | `/images/materials/bathroom/faucet-sus.webp` | O |
| `bath-faucet-color` | 블랙 · 건메탈 · 샴페인 컬러 세트 | `/images/materials/bathroom/faucet-color.webp` | O |
| `bath-faucet-recessed` | 벽체 매립수전 | `/images/materials/bathroom/faucet-recessed.webp` | O |
| `bath-shower-glass` | 투명 · 브론즈 유리 파티션 | `/images/materials/bathroom/shower-glass.webp` | O |
| `bath-shower-half-masonry` | 반조적 파티션 + 모루유리 | `/images/materials/bathroom/shower-half-masonry.webp` | O |
| `bath-shower-booth` | 브론즈 프레임 샤워부스 | `/images/materials/bathroom/shower-booth.webp` | O |
| `bath-shower-tub` | 일반 SMC · 아크릴 욕조 | `/images/materials/bathroom/shower-tub.webp` | O |
| `bath-shower-masonry-tub` | 600각 포세린 조적욕조 | `/images/materials/bathroom/shower-masonry-tub.webp` | O |
| `bath-ceiling-smc` | SMC 평천장 · 돔천장 | `/images/materials/bathroom/ceiling-smc.webp` | O |
| `bath-ceiling-barrisol` | 이노솔 · 바리솔 면조명 천장 | `/images/materials/bathroom/ceiling-barrisol.webp` | O |
| `bath-storage-sliding` | 대형 슬라이딩 거울장 | `/images/materials/bathroom/storage-sliding.webp` | O |
| `bath-storage-recessed` | 매립욕실장 | `/images/materials/bathroom/storage-recessed.webp` | O |
| `bath-storage-led-mirror` | 아치형 · 3색 터치 LED 거울 | `/images/materials/bathroom/storage-led.webp` | O |
| `bath-vent-himpel` | 힘펠 휴젠뜨 복합환풍기 | `/images/materials/bathroom/vent-himpel.webp` | O |
| `bath-light-cob` | COB 매립등 + 하부 간접 · 센서등 | `/images/materials/bathroom/light-cob.webp` | O |

### B. 도배 (`public/images/materials/wallpaper/`)
- `grade-hapji.webp` (합지), `grade-silk.webp` (일반 실크), `grade-besti.webp` (LX 베스띠), `grade-diamant.webp` (LX 디아망 회벽), `prep-putty.webp` (무몰딩 정밀 퍼티)

### C. 바닥재 (`public/images/materials/flooring/`)
- `mat-sheet.webp` (3.2T 장판), `mat-gangmaru.webp` (한솔·이건 강마루), `mat-wide.webp` (광폭 강마루), `mat-editone.webp` (LX 에디톤·스톤마루)

### D. 인테리어 필름 (`public/images/materials/film/`)
- `grade-solid.webp` (보닥필름 솔리드), `grade-wood.webp` (보닥필름 우드·스톤), `grade-flame.webp` (프리미엄·방염), `item-door.webp`, `item-entrance.webp`, `item-sash.webp`, `item-sink.webp`, `item-shoe.webp`, `item-molding.webp`

### E. 중문 (`public/images/materials/mid-door/`)
- `type-3slide.webp`, `type-1slide.webp`, `type-swing.webp`, `type-french.webp`, `glass-clear.webp`, `glass-moru.webp`, `glass-bronze.webp`, `brand-livart.webp`, `part-add.webp`

### F. 주방 · 싱크대 (`public/images/materials/kitchen/`)
- `layout-linear.webp`, `layout-l.webp`, `layout-u.webp`, `layout-island.webp`, `grade-pet.webp`, `grade-livart.webp` (리바트 M100), `top-mma.webp`, `top-stone.webp`, `top-ceramic.webp`, `ext-campoforte.webp` (깜포르테 싱크볼), `ext-tall.webp`

### G. 전체 올수리 (`public/images/materials/full-remodel/`)
- `finish-basic.webp`, `finish-9mm.webp`, `finish-highend.webp`, `trade-window.webp`, `trade-furniture.webp`, `trade-lighting.webp`

---

## 3. 구글 시트 `[홈페이지_공개견적_옵션]` 탭 컬럼 구조

대상 스프레드시트: **`인테리어 견적서 표준단가표`**  
Spreadsheet ID: `1KdYMNtnFDdRrXWt6Zr00gR-4TN9DrIFFtb31Aq6ZMvQ`  
추가할 시트(탭) 이름: **`홈페이지_공개견적_옵션`**

> **원가 비노출 원칙**: 내부 실행 원가·노무 단가 탭은 절대 홈페이지에 노출하지 않고, 아래 공개용 범위(`minAmount`, `maxAmount`, `priceBadge`)만 별도 탭으로 관리합니다.

| 열 | 헤더명 (영문 정확 일치 필수) | 타입 | 예시 값 | 설명 |
| --- | --- | --- | --- | --- |
| A | `id` | 문자열(고유) | `bath-wall-600x600` | 옵션 고유 ID (`estimator-catalog.json`과 1:1 매칭) |
| B | `processId` | enum | `bathroom` | `bathroom` \| `wallpaper` \| `flooring` \| `film` \| `mid-door` \| `kitchen` \| `full-remodel` |
| C | `stepId` | 문자열 | `wallTile` | 해당 공정 내 단계 ID |
| D | `label` | 문자열 | `600×600 포세린 타일` | 고객 화면 표시명 |
| E | `specSummary` | 문자열 | `호텔식 욕실의 표준 · 600각 저흡수 포세린` | 한 줄 규격 요약 |
| F | `brand` | 문자열 | `600각 포세린` | 취급 브랜드 / 구분명 |
| G | `priceMode` | enum | `delta` | `base` \| `delta` \| `unit` |
| H | `minAmount` | 정수(원) | `550000` | 예상 하한 (원 단위, 음수 가능) |
| I | `maxAmount` | 정수(원) | `750000` | 예상 상한 (원 단위, 음수 가능) |
| J | `priceBadge` | 문자열 | `+55~75만원대` | 카드에 표시할 안전 범위 배지 (원가 비노출) |
| K | `productImage` | 경로 | `/images/materials/bathroom/tile-600.webp` | 실물 WebP 경로 |
| L | `showroomAvailable` | boolean | `TRUE` | 2층 쇼룸 실물 샘플 비치 여부 (`TRUE`/`FALSE`) |
| M | `pros` | 문자열 | `줄눈 라인이 줄어 고급스럽고 관리가 쉬움` | 장점 설명 |
| N | `tip` | 문자열 | `600각 이상은 아덱스 접착·졸리컷 연동 권장` | 현장 실무 팁 |
| O | `autoUnlockStepIds` | 쉼표 구분 | `cornerFinish,grout` | 선택 시 자동 활성화할 단계 ID 목록 |
| P | `tags` | 쉼표 구분 | `600각 포세린,포세린,호텔식 욕실` | 실제 시공 사진 자동 매칭 키워드 |
| Q | `active` | boolean | `TRUE` | `FALSE` 입력 시 해당 옵션 제외 |

---

## 4. 구글 시트 → JSON 동기화 스크립트 실행 방법

```powershell
# 1) 드라이런 (환경변수 없이 현재 JSON 스키마 유효성만 검증)
node scripts/sync-estimator-sheet.mjs --dry-run

# 2) 실제 구글 시트에서 [홈페이지_공개견적_옵션] 탭 동기화
#    환경변수 GOOGLE_SERVICE_ACCOUNT_JSON (+ 선택 ESTIMATOR_SHEET_ID, ESTIMATOR_SHEET_TAB) 필요
node scripts/sync-estimator-sheet.mjs
```
