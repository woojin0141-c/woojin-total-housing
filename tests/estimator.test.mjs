import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  getDefaultProcessState,
  calculateProcessEstimate,
  calculateCartTotal,
  applyVatToRange,
  matchSettingPhotos,
  buildInquiryHandoff,
  formatWonRange,
  createSavedQuoteRecord,
  sanitizeQuoteForLocalStorage,
  buildContractDraft,
} from '../src/lib/estimatorEngine.mjs';
import { validateCatalog, mapSheetRowsToOptions } from '../scripts/sync-estimator-sheet.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '..');
const catalog = JSON.parse(
  fs.readFileSync(path.join(ROOT_DIR, 'src', 'data', 'estimator-catalog.json'), 'utf8')
);

test('카탈로그 스키마 유효성 검증 및 7개 공정 필수 존재 확인', () => {
  const errors = validateCatalog(catalog);
  assert.deepEqual(errors, []);
  const ids = catalog.processes.map((p) => p.id);
  assert.deepEqual(ids, [
    'bathroom',
    'wallpaper',
    'flooring',
    'film',
    'mid-door',
    'kitchen',
    'full-remodel',
  ]);
  assert.equal(catalog.processes[0].presets.length, 4);
});

test('욕실 600각 이상 대형·수입 타일 선택 시 자동 언락 + 대형타일 시공 품수 자동 가산 검증', () => {
  const baseState = getDefaultProcessState(catalog, 'bathroom');
  // 기본 300x600 상태에서는 코너/줄눈 미언락
  const baseEst = calculateProcessEstimate(catalog, 'bathroom', {
    ...baseState,
    wallTile: 'bath-wall-300x600',
    floorTile: 'bath-floor-300x300',
    faucet: 'bath-faucet-chrome',
  });
  assert.equal(baseEst.unlockedSteps.includes('cornerFinish'), false);
  assert.equal(baseEst.unlockedSteps.includes('grout'), false);

  // 600x600 포세린 선택 시 cornerFinish + grout 자동 언락 및 대형타일 품수 가산
  const largeEst = calculateProcessEstimate(catalog, 'bathroom', {
    ...baseState,
    wallTile: 'bath-wall-600x600',
    floorTile: 'bath-floor-600x600',
    cornerFinish: 'bath-corner-jollycut',
    grout: 'bath-grout-epoxy',
    faucet: 'bath-faucet-recessed',
  });
  assert.equal(largeEst.unlockedSteps.includes('cornerFinish'), true);
  assert.equal(largeEst.unlockedSteps.includes('grout'), true);
  assert.ok(largeEst.autoNotices.some((n) => n.includes('600×600 이상 대형·수입 타일')));
  assert.ok(largeEst.autoNotices.some((n) => n.includes('벽체 매립수전')));
  assert.ok(largeEst.minAmount > baseEst.maxAmount);
});

test('견적 금액은 항상 단일 확정가가 아닌 ±10~15% 안전 범위로 표기', () => {
  const text = formatWonRange(4000000, 4000000);
  assert.match(text, /^예상 약 .+만 ~ .+만 원$/);
  const parts = text.match(/([\d,]+)만 ~ ([\d,]+)만/);
  assert.ok(parts);
  const low = Number(parts[1].replace(/,/g, ''));
  const high = Number(parts[2].replace(/,/g, ''));
  assert.ok(high >= low * 1.1);
});

test('타 공정(도배·바닥·보닥필름 수량·중문·주방·전체 올수리 20년 구축 예비비) 계산 검증', () => {
  const wpEst = calculateProcessEstimate(
    catalog,
    'wallpaper',
    getDefaultProcessState(catalog, 'wallpaper')
  );
  assert.equal(wpEst.isEmpty, false);

  const flEst = calculateProcessEstimate(
    catalog,
    'flooring',
    getDefaultProcessState(catalog, 'flooring')
  );
  assert.equal(flEst.isEmpty, false);

  const filmEst = calculateProcessEstimate(catalog, 'film', {
    grade: 'film-grade-flame',
    items: { 'film-item-door': 4, 'film-item-entrance': 1, 'film-item-sash': 2 },
  });
  assert.equal(filmEst.isEmpty, false);
  assert.ok(filmEst.minAmount > 1000000);

  const doorEst = calculateProcessEstimate(
    catalog,
    'mid-door',
    getDefaultProcessState(catalog, 'mid-door')
  );
  assert.equal(doorEst.isEmpty, false);

  const kitchenEst = calculateProcessEstimate(catalog, 'kitchen', {
    ...getDefaultProcessState(catalog, 'kitchen'),
    grade: 'kt-grade-livart',
    extras: ['kt-ext-campoforte', 'kt-ext-tall'],
  });
  assert.ok(kitchenEst.metaNotes.some((n) => n.includes('표준 주방 길이')));

  const fullNew = calculateProcessEstimate(catalog, 'full-remodel', {
    ...getDefaultProcessState(catalog, 'full-remodel'),
    age: 'fr-age-under10',
  });
  const fullOld = calculateProcessEstimate(catalog, 'full-remodel', {
    ...getDefaultProcessState(catalog, 'full-remodel'),
    age: 'fr-age-over20',
  });
  assert.ok(fullOld.minAmount > fullNew.minAmount);
  assert.ok(fullOld.autoNotices.some((n) => n.includes('20년 이상 구축')));
});

test('다중 공정 장바구니 합산 및 상담 폼 자동 전달 요약 생성 검증', () => {
  const bath = calculateProcessEstimate(
    catalog,
    'bathroom',
    getDefaultProcessState(catalog, 'bathroom')
  );
  const wp = calculateProcessEstimate(
    catalog,
    'wallpaper',
    getDefaultProcessState(catalog, 'wallpaper')
  );
  const film = calculateProcessEstimate(catalog, 'film', {
    grade: 'film-grade-solid',
    items: { 'film-item-door': 3 },
  });

  const cartTotal = calculateCartTotal([bath, wp, film]);
  assert.equal(cartTotal.count, 3);
  assert.equal(cartTotal.combinedScope, '전체 리모델링');
  assert.ok(cartTotal.minAmount > bath.minAmount + wp.minAmount);

  const handoff = buildInquiryHandoff({
    activeEstimate: bath,
    cartEntries: [bath, wp],
    catalogDisclaimer: catalog.disclaimer,
  });
  assert.equal(handoff.scope, '부분 시공');
  assert.ok(handoff.budget.includes('~'));
  assert.ok(handoff.summary.includes('욕실 리모델링'));
  assert.ok(handoff.summary.includes('도배'));
  assert.ok(handoff.summary.includes(catalog.disclaimer));
});

test('실제 시공 완료 현장 사진(settingGallery) 태그 매칭 순위 검증', () => {
  const mockGallery = [
    {
      slug: 'myeongji-daebang',
      title: '이태리 포세린 & 브론즈 글라스 명지대방 욕실',
      category: '주거 리모델링',
      location: '부산 강서구',
      area: '34평',
      coverImage: '/images/projects/a/cover.webp',
      coverAlt: '욕실',
      order: 1,
      searchText: '이태리 포세린 브론즈 부스 브론즈 글라스 호텔식 욕실 600각 포세린 졸리컷',
    },
    {
      slug: 'jeonggwan-pastella',
      title: '블랙 조적욕조와 모자이크 정관파스텔라 욕실',
      category: '주거 리모델링',
      location: '부산 기장군',
      area: '33평',
      coverImage: '/images/projects/b/cover.webp',
      coverAlt: '조적욕조',
      order: 2,
      searchText: '조적욕조 모자이크 매립수전 블랙 정관파스텔라 욕실',
    },
    {
      slug: 'ulsan-umirin',
      title: 'LX 디아망 회벽 도배 울산 다운2우미린',
      category: '주거 리모델링',
      location: '울산',
      area: '34평',
      coverImage: '/images/projects/c/cover.webp',
      coverAlt: '디아망',
      order: 3,
      searchText: 'LX 디아망 회벽 도배 리바트 맞춤가구',
    },
  ];

  const matchedBath = matchSettingPhotos(
    mockGallery,
    ['조적욕조', '모자이크', '매립수전'],
    'bathroom',
    3
  );
  assert.equal(matchedBath[0].slug, 'jeonggwan-pastella');

  const matchedWp = matchSettingPhotos(mockGallery, ['디아망', '회벽'], 'wallpaper', 2);
  assert.equal(matchedWp[0].slug, 'ulsan-umirin');
});

test('구글 시트 행 파싱(mapSheetRowsToOptions) 유효성 검증', () => {
  const sampleRows = [
    [
      'id',
      'processId',
      'stepId',
      'label',
      'specSummary',
      'brand',
      'priceMode',
      'minAmount',
      'maxAmount',
      'priceBadge',
      'productImage',
      'showroomAvailable',
      'pros',
      'tip',
      'autoUnlockStepIds',
      'tags',
      'active',
    ],
    [
      'bath-wall-600x600',
      'bathroom',
      'wallTile',
      '600×600 포세린 타일',
      '저흡수 포세린',
      '600각 포세린',
      'delta',
      '550000',
      '750000',
      '+55~75만원대',
      '/images/materials/bathroom/tile-600.webp',
      'TRUE',
      '줄눈 최소화',
      '졸리컷 추천',
      'cornerFinish,grout',
      '600각 포세린,포세린',
      'TRUE',
    ],
  ];
  const mapped = mapSheetRowsToOptions(sampleRows, catalog.options);
  assert.equal(mapped.length, 1);
  assert.deepEqual(mapped[0].autoUnlockStepIds, ['cornerFinish', 'grout']);
  assert.equal(mapped[0].showroomAvailable, true);
  assert.equal(mapped[0].triggersLargeTileLabor, true);
});

test('고객별 상담 견적서 다중 저장 레코드 및 최종 확정 계약서(10%/60%/30%) 초안 생성 검증', () => {
  const bathState = getDefaultProcessState(catalog, 'bathroom');
  const bathEst = calculateProcessEstimate(catalog, 'bathroom', bathState);
  const wpState = getDefaultProcessState(catalog, 'wallpaper');
  const wpEst = calculateProcessEstimate(catalog, 'wallpaper', wpState);

  const saved = createSavedQuoteRecord({
    name: '김OO 고객님 · 명지 34평',
    date: '2026-12-23',
    phone: '010-1234-5678',
    memo: '2차 수정안',
    activeProcessId: 'bathroom',
    stateByProcess: { bathroom: bathState, wallpaper: wpState },
    cartEntries: [bathEst, wpEst],
    activeEstimate: bathEst,
  });

  assert.equal(saved.date, '2026-12-23');
  assert.equal(saved.name, '김OO 고객님 · 명지 34평');
  assert.equal(saved.processCount, 2);
  assert.equal(saved.itemsSnapshot.length, 2);
  assert.ok(saved.minAmount > 0);

  const contract = buildContractDraft({
    quote: saved,
    finalAmountWon: 10000000,
    vatIncluded: true,
    siteAddress: '부산 강서구 명지국제신도시',
  });
  assert.equal(contract.pricing.supplyAmount, 10000000);
  assert.equal(contract.pricing.vatAmount, 1000000);
  assert.equal(contract.pricing.totalContractAmount, 11000000);
  assert.equal(contract.pricing.deposit10, 1100000);
  assert.equal(contract.pricing.progress60, 6600000);
  assert.equal(contract.pricing.balance30, 3300000);
  assert.equal(contract.specialNotes.length, 6);
  assert.equal(contract.itemsSnapshot.length, 2);
});

test('v2.1 VAT 토글 · 공정위 제10079호 계약(10/30/40/20) · 실내건축공사업 면허 · PII 분리 검증', () => {
  const excl = applyVatToRange(43000000, 53000000, false);
  const incl = applyVatToRange(43000000, 53000000, true);
  assert.match(excl.formattedRange, /VAT 별도/);
  assert.match(incl.formattedRange, /VAT 포함/);
  assert.equal(incl.minAmount, 47300000);
  assert.equal(incl.maxAmount, 58300000);

  const sanitized = sanitizeQuoteForLocalStorage(
    {
      id: 'quote-abc1234',
      name: '홍OO · 명지 34평',
      date: '2026-12-31',
      phone: '010-9999-8888',
      memo: '1안',
    },
    30
  );
  assert.equal(sanitized.phone, '');
  assert.match(sanitized.code, /^WJ-20261231-/);
  assert.ok(Date.parse(sanitized.expiresAt) > Date.now());

  const ftcDraft = buildContractDraft({
    quote: { id: 'q1', name: '34평 올수리', minAmount: 43000000, maxAmount: 53000000, itemsSnapshot: [] },
    finalAmountWon: 50000000,
    vatIncluded: false,
    paymentPreset: 'standard_4step',
  });
  assert.equal(ftcDraft.contractor.constructionLicense, '실내건축공사업 면허 보유');
  assert.equal(ftcDraft.delayPenaltyRate, 0.001);
  assert.equal(ftcDraft.pricing.schedule.length, 4);
  assert.deepEqual(
    ftcDraft.pricing.schedule.map((r) => r.amount),
    [5000000, 15000000, 20000000, 10000000]
  );
  assert.equal(ftcDraft.warrantySchedule.length, 4);
});

