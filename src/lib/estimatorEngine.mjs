/**
 * 우진토탈하우징 비주얼 단계별 견적 시스템 v2 — 순수 계산 · 연동 · 세팅 사진 매칭 엔진
 *
 * - 세부 원가를 노출하지 않고 항상 ±10~15% 범위(만 원 단위 반올림)로만 산출합니다.
 * - 욕실 600×600 이상 대형·수입 타일 선택 시 대형 타일 전용 시공 품수 자동 가산 + 코너·줄눈 단계 자동 언락.
 * - 벽체 매립수전 선택 시 설비 배관 공사 자동 가산.
 * - 다중 공정 장바구니 합산, 실제 우진 시공 완료 현장 사진 자동 매칭, 상담 폼 전달 요약 생성 지원.
 */

const LARGE_TILE_LABOR_PER_BATH = { min: 350000, max: 520000 };
const RECESSED_FAUCET_PLUMBING_PER_BATH = { min: 220000, max: 300000 };

/**
 * 만 원 단위로 깔끔하게 반올림 (10만 원 이상은 10만 원 단위 근사, 소액은 5만 원 단위)
 */
export function roundDisplayWon(amount) {
  const safe = Math.max(0, Number(amount) || 0);
  if (safe === 0) return 0;
  if (safe >= 1000000) {
    return Math.round(safe / 100000) * 100000;
  }
  return Math.round(safe / 50000) * 50000;
}

/**
 * 원 단위 숫자를 한국어 읽기 쉬운 표기("430만", "1,250만")로 변환
 */
export function formatManWon(amount) {
  const man = Math.round(roundDisplayWon(amount) / 10000);
  return `${man.toLocaleString('ko-KR')}만`;
}

/**
 * 항상 안전한 ±10~15% 범위 문자열로 포맷 ("예상 약 430만 ~ 490만 원")
 */
export function formatWonRange(minAmount, maxAmount) {
  const safeMin = roundDisplayWon(minAmount);
  const safeMax = roundDisplayWon(maxAmount);
  if (safeMin <= 0 && safeMax <= 0) {
    return '옵션을 선택해 주세요';
  }
  const low = Math.min(safeMin, safeMax);
  let high = Math.max(safeMin, safeMax);
  // 단일 숫자처럼 보이지 않도록 최소 10% 이상 폭 보장
  if (high < low * 1.1) {
    high = roundDisplayWon(low * 1.14);
  }
  return `예상 약 ${formatManWon(low)} ~ ${formatManWon(high)} 원`;
}

/**
 * 카탈로그에서 공정/옵션 조회 헬퍼
 */
export function indexCatalog(catalog) {
  const optionById = new Map();
  const optionsByProcessStep = new Map();
  const processById = new Map();

  for (const proc of catalog.processes || []) {
    processById.set(proc.id, proc);
  }
  for (const opt of catalog.options || []) {
    optionById.set(opt.id, opt);
    const key = `${opt.processId}:${opt.stepId}`;
    if (!optionsByProcessStep.has(key)) {
      optionsByProcessStep.set(key, []);
    }
    optionsByProcessStep.get(key).push(opt);
  }

  return { optionById, optionsByProcessStep, processById };
}

/**
 * 공정별 기본 선택 상태 생성
 */
export function getDefaultProcessState(catalog, processId) {
  const { processById, optionsByProcessStep } = indexCatalog(catalog);
  const proc = processById.get(processId);
  if (!proc) return {};

  // 욕실은 기본 프리셋(실속 기본형) + 공용 1개소 + 공실 기준
  if (processId === 'bathroom') {
    const firstPreset = proc.presets?.[0]?.selections || {};
    return {
      bathCount: 'bath-count-main',
      workMethod: 'bath-method-overlay',
      occupancy: 'bath-occ-empty',
      ...firstPreset,
    };
  }

  const state = {};
  for (const step of proc.steps || []) {
    const opts = optionsByProcessStep.get(`${processId}:${step.id}`) || [];
    if (step.mode === 'single') {
      // 평형은 34평 또는 첫 항목 중 현실적인 기본값
      const preferred =
        step.id === 'pyeong'
          ? opts.find((o) => o.id.endsWith('-34')) || opts[0]
          : opts[0];
      if (preferred) state[step.id] = preferred.id;
    } else if (step.mode === 'multi') {
      state[step.id] = opts
        .filter((o) => o.defaultChecked === true)
        .map((o) => o.id);
    } else if (step.mode === 'quantity') {
      const qtyMap = {};
      for (const o of opts) {
        qtyMap[o.id] = typeof o.defaultQty === 'number' ? o.defaultQty : 0;
      }
      state[step.id] = qtyMap;
    }
  }
  return state;
}

/**
 * 단일 공정 견적 계산 + 자동 언락 단계 + 자동 가산 안내 + 태그 수집
 */
export function calculateProcessEstimate(catalog, processId, state = {}) {
  const { optionById, optionsByProcessStep, processById } = indexCatalog(catalog);
  const proc = processById.get(processId);
  if (!proc) {
    return {
      processId,
      processLabel: processId,
      minAmount: 0,
      maxAmount: 0,
      formattedRange: '옵션을 선택해 주세요',
      unlockedSteps: [],
      autoNotices: [],
      selectedOptions: [],
      tags: [],
      metaNotes: [],
      isEmpty: true,
    };
  }

  const selectedOptions = [];
  const unlockedStepSet = new Set();
  const autoNotices = [];
  const metaNotes = [];
  const tagSet = new Set();

  let minTotal = 0;
  let maxTotal = 0;

  // 1) 욕실 리모델링 전용 계산 (600각 이상 자동 연동, 매립수전 설비 가산, 2개소 동시 효율 반영)
  if (processId === 'bathroom') {
    const countId = state.bathCount || 'bath-count-main';
    const isTwoBaths = countId === 'bath-count-two';
    const bathFactor = isTwoBaths ? 1.82 : 1;

    const wallOpt = optionById.get(state.wallTile);
    const floorOpt = optionById.get(state.floorTile);
    const faucetOpt = optionById.get(state.faucet);

    // 자동 언락 단계 판정
    for (const srcOpt of [wallOpt, floorOpt]) {
      if (srcOpt && Array.isArray(srcOpt.autoUnlockStepIds)) {
        for (const stepId of srcOpt.autoUnlockStepIds) {
          unlockedStepSet.add(stepId);
        }
      }
    }

    const triggersLargeTile = Boolean(
      wallOpt?.triggersLargeTileLabor || floorOpt?.triggersLargeTileLabor
    );
    const triggersPlumbing = Boolean(faucetOpt?.triggersPlumbingWork);

    for (const step of proc.steps) {
      if (step.conditional && !unlockedStepSet.has(step.id)) {
        continue;
      }
      const optId = state[step.id];
      const opt = optionById.get(optId);
      if (!opt) continue;

      selectedOptions.push({ stepId: step.id, stepTitle: step.title, option: opt });
      for (const t of opt.tags || []) tagSet.add(t);

      if (step.id === 'bathCount') {
        minTotal += opt.minAmount;
        maxTotal += opt.maxAmount;
      } else if (step.id === 'occupancy') {
        // 거주 중 보양은 세대당 1회
        minTotal += opt.minAmount;
        maxTotal += opt.maxAmount;
      } else {
        minTotal += opt.minAmount * bathFactor;
        maxTotal += opt.maxAmount * bathFactor;
      }
    }

    if (triggersLargeTile) {
      minTotal += LARGE_TILE_LABOR_PER_BATH.min * bathFactor;
      maxTotal += LARGE_TILE_LABOR_PER_BATH.max * bathFactor;
      autoNotices.push(
        '600×600 이상 대형·수입 타일 선택으로 대형 타일 전용 시공 품수(아덱스 접착·2인 양중)가 자동 반영되었으며, 코너 마감(졸리컷·젠다이) 및 줄눈 단계가 활성화되었습니다.'
      );
      tagSet.add('600각 포세린');
    }

    if (triggersPlumbing) {
      minTotal += RECESSED_FAUCET_PLUMBING_PER_BATH.min * bathFactor;
      maxTotal += RECESSED_FAUCET_PLUMBING_PER_BATH.max * bathFactor;
      autoNotices.push(
        '벽체 매립수전 선택으로 벽체 까대기·배관 이설 및 방수 보강 설비 공정이 자동 가산되었습니다.'
      );
      tagSet.add('매립수전');
    }

    if (isTwoBaths) {
      metaNotes.push('욕실 2개소 동시 진행 효율(인력·폐기물 절감) 반영');
    }
  } else if (processId === 'wallpaper' || processId === 'flooring') {
    const pyOpt = optionById.get(state.pyeong);
    const mult = Number(pyOpt?.multiplier) || 1.0;

    for (const step of proc.steps) {
      const opt = optionById.get(state[step.id]);
      if (!opt) continue;
      selectedOptions.push({ stepId: step.id, stepTitle: step.title, option: opt });
      for (const t of opt.tags || []) tagSet.add(t);

      if (step.id === 'pyeong') {
        minTotal += opt.minAmount;
        maxTotal += opt.maxAmount;
      } else if (step.id === 'occupancy' || step.id === 'expansion') {
        minTotal += opt.minAmount;
        maxTotal += opt.maxAmount;
      } else {
        minTotal += opt.minAmount * mult;
        maxTotal += opt.maxAmount * mult;
      }
    }
    minTotal = Math.max(520000, minTotal);
    maxTotal = Math.max(700000, maxTotal);
  } else if (processId === 'film') {
    const gradeOpt = optionById.get(state.grade);
    const gradeMult = Number(gradeOpt?.multiplier) || 1.0;
    if (gradeOpt) {
      selectedOptions.push({ stepId: 'grade', stepTitle: '필름 등급', option: gradeOpt });
      for (const t of gradeOpt.tags || []) tagSet.add(t);
    }

    const qtyMap = state.items && typeof state.items === 'object' ? state.items : {};
    const itemOpts = optionsByProcessStep.get('film:items') || [];
    let totalUnits = 0;

    for (const opt of itemOpts) {
      const qty = Math.max(0, Math.min(opt.maxQty || 20, Number(qtyMap[opt.id]) || 0));
      if (qty <= 0) continue;
      totalUnits += qty;
      selectedOptions.push({
        stepId: 'items',
        stepTitle: '시공 부위',
        option: opt,
        qty,
      });
      for (const t of opt.tags || []) tagSet.add(t);
      minTotal += opt.minAmount * qty * gradeMult;
      maxTotal += opt.maxAmount * qty * gradeMult;
    }

    if (totalUnits > 0 && minTotal < 400000) {
      // 소량 출장 최소 시공비 보정
      minTotal = Math.max(minTotal, 400000);
      maxTotal = Math.max(maxTotal, 520000);
      autoNotices.push('필름 소량 시공은 1일 최소 출장·시공비 기준이 적용됩니다.');
    }
  } else if (processId === 'mid-door') {
    for (const step of proc.steps) {
      const opt = optionById.get(state[step.id]);
      if (!opt) continue;
      selectedOptions.push({ stepId: step.id, stepTitle: step.title, option: opt });
      for (const t of opt.tags || []) tagSet.add(t);
      minTotal += opt.minAmount;
      maxTotal += opt.maxAmount;
    }
  } else if (processId === 'kitchen') {
    const pyOpt = optionById.get(state.pyeong);
    if (pyOpt?.estimatedLengthM) {
      metaNotes.push(`표준 주방 길이 자동 추정: 약 ${pyOpt.estimatedLengthM}`);
    }

    for (const step of proc.steps) {
      if (step.mode === 'multi') {
        const ids = Array.isArray(state[step.id]) ? state[step.id] : [];
        for (const id of ids) {
          const opt = optionById.get(id);
          if (!opt) continue;
          selectedOptions.push({ stepId: step.id, stepTitle: step.title, option: opt });
          for (const t of opt.tags || []) tagSet.add(t);
          minTotal += opt.minAmount;
          maxTotal += opt.maxAmount;
        }
      } else {
        const opt = optionById.get(state[step.id]);
        if (!opt) continue;
        selectedOptions.push({ stepId: step.id, stepTitle: step.title, option: opt });
        for (const t of opt.tags || []) tagSet.add(t);
        minTotal += opt.minAmount;
        maxTotal += opt.maxAmount;
      }
    }
  } else if (processId === 'full-remodel') {
    const pyOpt = optionById.get(state.pyeong);
    const pyMult = Number(pyOpt?.multiplier) || 1.0;
    const ageOpt = optionById.get(state.age);
    const finishOpt = optionById.get(state.finishLevel);
    const tradeIds = Array.isArray(state.includedTrades) ? state.includedTrades : [];

    if (pyOpt) {
      selectedOptions.push({ stepId: 'pyeong', stepTitle: '공급 평형', option: pyOpt });
      for (const t of pyOpt.tags || []) tagSet.add(t);
    }
    if (ageOpt) {
      selectedOptions.push({ stepId: 'age', stepTitle: '아파트 연식', option: ageOpt });
      for (const t of ageOpt.tags || []) tagSet.add(t);
      minTotal += ageOpt.minAmount * Math.max(0.85, pyMult);
      maxTotal += ageOpt.maxAmount * Math.max(0.85, pyMult);
      if (ageOpt.id === 'fr-age-over20') {
        autoNotices.push(
          '20년 이상 구축 아파트 기준 배관·단열·분전반 보강 예비비가 자동 반영되었습니다.'
        );
      }
    }
    if (finishOpt) {
      selectedOptions.push({ stepId: 'finishLevel', stepTitle: '미니멀 마감 레벨', option: finishOpt });
      for (const t of finishOpt.tags || []) tagSet.add(t);
      minTotal += finishOpt.minAmount * pyMult;
      maxTotal += finishOpt.maxAmount * pyMult;
    }

    let tradeCount = 0;
    for (const id of tradeIds) {
      const opt = optionById.get(id);
      if (!opt) continue;
      tradeCount += 1;
      selectedOptions.push({ stepId: 'includedTrades', stepTitle: '포함 공정', option: opt });
      for (const t of opt.tags || []) tagSet.add(t);
      const factor = opt.scaleByPyeong ? pyMult : 1.0;
      minTotal += opt.minAmount * factor;
      maxTotal += opt.maxAmount * factor;
    }

    if (tradeCount > 0) {
      // 전체 올수리 기본 가설·철거·보양·현장 관리비 범위 반영
      minTotal += 1900000 * pyMult;
      maxTotal += 2600000 * pyMult;
      metaNotes.push(`선택 공정 ${tradeCount}개 + 가설·보양·현장관리 기준 포함`);
    } else {
      minTotal = 0;
      maxTotal = 0;
    }
  }

  // 안전 ±10~15% 범위 보장 (기본 원가 분산 + 최소 12% 버퍼)
  const variance = Number(catalog.rangeVarianceRatio) || 0.12;
  let finalMin = 0;
  let finalMax = 0;
  if (minTotal > 0 || maxTotal > 0) {
    const mid = (minTotal + maxTotal) / 2;
    const rawMin = Math.min(minTotal, mid * (1 - variance / 2));
    const rawMax = Math.max(maxTotal, mid * (1 + variance / 2));
    finalMin = roundDisplayWon(rawMin);
    finalMax = roundDisplayWon(rawMax);
    if (finalMax < finalMin * 1.1) {
      finalMax = roundDisplayWon(finalMin * 1.12);
    }
  }

  return {
    processId,
    processLabel: proc.tabLabel,
    shortLabel: proc.shortLabel || proc.tabLabel,
    defaultScope: proc.defaultScope || '부분 시공',
    minAmount: finalMin,
    maxAmount: finalMax,
    formattedRange: formatWonRange(finalMin, finalMax),
    unlockedSteps: Array.from(unlockedStepSet),
    autoNotices,
    metaNotes,
    selectedOptions,
    tags: Array.from(tagSet),
    isEmpty: finalMin <= 0 && finalMax <= 0,
  };
}

/**
 * 다중 공정 장바구니 합산 계산
 */
export function calculateCartTotal(cartEntries = []) {
  const valid = cartEntries.filter((e) => e && !e.isEmpty && e.minAmount > 0);
  if (valid.length === 0) {
    return {
      count: 0,
      minAmount: 0,
      maxAmount: 0,
      formattedRange: '담긴 공정 없음',
      combinedScope: '부분 시공',
      allTags: [],
    };
  }

  let minSum = 0;
  let maxSum = 0;
  const tagSet = new Set();
  let hasFull = false;

  for (const entry of valid) {
    minSum += entry.minAmount;
    maxSum += entry.maxAmount;
    if (entry.processId === 'full-remodel') hasFull = true;
    for (const t of entry.tags || []) tagSet.add(t);
  }

  // 2개 이상 공정 동시 진행 시 소폭 중복 보양/관리비 효율 반영
  if (valid.length >= 2 && !hasFull) {
    minSum = roundDisplayWon(minSum * 0.97);
    maxSum = roundDisplayWon(maxSum * 0.98);
  }

  return {
    count: valid.length,
    minAmount: roundDisplayWon(minSum),
    maxAmount: roundDisplayWon(maxSum),
    formattedRange: formatWonRange(minSum, maxSum),
    combinedScope: hasFull || valid.length >= 3 ? '전체 리모델링' : '부분 시공',
    allTags: Array.from(tagSet),
  };
}

/**
 * 실제 우진 시공 완료 현장 사진(settingGallery) 자동 매칭
 * 선택한 옵션의 tags와 프로젝트 제목·자재·요약·키워드의 일치 점수 순으로 1~3장 반환
 */
export function matchSettingPhotos(settingGallery = [], tags = [], processId = '', limit = 3) {
  if (!Array.isArray(settingGallery) || settingGallery.length === 0) return [];

  const normalizedTags = (tags || [])
    .map((t) => String(t || '').trim().toLowerCase())
    .filter(Boolean);

  // 공정별 기본 보조 키워드 (매칭 공백 방지)
  const processFallbacks = {
    bathroom: ['욕실', '포세린', '타일', '조적욕조', '리바트 바스'],
    wallpaper: ['디아망', '도배', '회벽', '무몰딩'],
    flooring: ['에디톤', '스톤마루', '타일마루', '강마루', '마루'],
    film: ['보닥필름', '필름', '방염필름', '리폼'],
    'mid-door': ['중문', '현관', '파티션'],
    kitchen: ['주방', '싱크', '리바트', '대면형', '깜포르테'],
    'full-remodel': ['리모델링', '올수리', '무몰딩', '히든도어', '라인조명'],
  };
  const fallbackKeywords = processFallbacks[processId] || [];

  const scored = settingGallery.map((item) => {
    const haystack = String(item.searchText || '').toLowerCase();
    const matched = [];
    let score = 0;

    for (const tag of normalizedTags) {
      if (haystack.includes(tag)) {
        // 구체적인 긴 키워드일수록 높은 가중치 부여
        const weight = tag.length >= 4 ? 4 : 2;
        score += weight;
        if (!matched.includes(tag)) matched.push(tag);
      }
    }

    for (const fb of fallbackKeywords) {
      const low = fb.toLowerCase();
      if (haystack.includes(low)) {
        score += 1.5;
        if (matched.length < 3 && !matched.includes(fb)) matched.push(fb);
      }
    }

    // 주거/상업/관공서 중 실제 커버 사진이 있는 주거·관련 현장 우선
    if (item.category === '주거 리모델링') score += 0.3;

    return {
      ...item,
      score,
      matchedTags: matched.slice(0, 3),
    };
  });

  scored.sort((a, b) => b.score - a.score || (a.order || 99) - (b.order || 99));

  const top = scored.filter((s) => s.score > 0).slice(0, limit);
  if (top.length > 0) return top;
  return scored.slice(0, limit);
}

/**
 * 상담 폼(#reservation) 자동 입력용 구조화 요약문 생성
 */
export function buildInquiryHandoff({ activeEstimate, cartEntries = [], catalogDisclaimer = '' }) {
  const entries =
    cartEntries && cartEntries.length > 0
      ? cartEntries.filter((e) => e && !e.isEmpty)
      : activeEstimate && !activeEstimate.isEmpty
        ? [activeEstimate]
        : [];

  if (entries.length === 0) {
    return {
      scope: '부분 시공',
      budget: '협의',
      area: '',
      summary: '[비주얼 셀프 견적 상담 요청]\n원하시는 공정과 현장 실측 상담을 희망합니다.',
    };
  }

  const total =
    entries.length > 1
      ? calculateCartTotal(entries)
      : {
          formattedRange: entries[0].formattedRange,
          combinedScope: entries[0].defaultScope || '부분 시공',
        };

  // 평형 정보가 선택되어 있으면 추출
  let detectedArea = '';
  for (const e of entries) {
    const pySel = (e.selectedOptions || []).find((s) => s.stepId === 'pyeong');
    if (pySel?.option?.label) {
      detectedArea = pySel.option.label.replace(/\s*\(.+?\)/, '').trim();
      break;
    }
  }

  const lines = [
    '[비주얼 셀프 견적기 선택 스펙]',
    `- 예상 견적 범위: ${total.formattedRange}`,
  ];

  for (const entry of entries) {
    lines.push(`\n■ ${entry.processLabel} (${entry.formattedRange})`);
    for (const sel of entry.selectedOptions || []) {
      const qtySuffix = sel.qty ? ` × ${sel.qty}${sel.option.unitLabel || '개'}` : '';
      lines.push(`  · ${sel.stepTitle}: ${sel.option.label}${qtySuffix}`);
    }
    for (const notice of entry.autoNotices || []) {
      lines.push(`  * 참고: ${notice}`);
    }
  }

  if (catalogDisclaimer) {
    lines.push(`\n※ ${catalogDisclaimer}`);
  }

  return {
    scope: total.combinedScope,
    budget: total.formattedRange.replace(/^예상\s*/, ''),
    area: detectedArea,
    summary: lines.join('\n').slice(0, 1900),
  };
}

export const DEFAULT_CONTRACT_SPECIAL_NOTES = [
  '현장 최종 실측 결과에 따라 공사 금액 및 물량이 변동될 수 있습니다.',
  '인테리어 필름은 외부에서 보이는 면 시공을 기준으로 합니다.',
  '소방(감지기·스프링클러) 및 통신(인터폰·네트워크) 관련 공사는 별도입니다.',
  '관리사무소 공사 신고, 승강기(엘리베이터) 사용료 및 보양 예치금은 발주자 별도 부담입니다.',
  '공사 시점 제조사 자재 수급 상황에 따라 동급 이상 자재로 협의 변동될 수 있습니다.',
  '각 방 온도조절기 교체 및 배선 공사는 별도입니다.',
];

/**
 * 고객별 상담 견적서 저장 레코드 생성 (날짜/고객명 지정 다중 저장용)
 */
export function createSavedQuoteRecord({
  id,
  name,
  date,
  phone = '',
  memo = '',
  activeProcessId = 'bathroom',
  stateByProcess = {},
  cartEntries = [],
  activeEstimate = null,
}) {
  const effectiveEntries =
    Array.isArray(cartEntries) && cartEntries.length > 0
      ? cartEntries.filter((e) => e && !e.isEmpty)
      : activeEstimate && !activeEstimate.isEmpty
        ? [activeEstimate]
        : [];

  const totals =
    effectiveEntries.length > 1
      ? calculateCartTotal(effectiveEntries)
      : effectiveEntries.length === 1
        ? {
            minAmount: effectiveEntries[0].minAmount,
            maxAmount: effectiveEntries[0].maxAmount,
            formattedRange: effectiveEntries[0].formattedRange,
          }
        : { minAmount: 0, maxAmount: 0, formattedRange: '품목 미선택' };

  const safeDate = String(date || new Date().toISOString().slice(0, 10)).trim();
  const safeName = String(name || '').trim() || `${safeDate} 상담 견적`;

  const itemsSnapshot = effectiveEntries.map((entry) => ({
    processId: entry.processId,
    processLabel: entry.processLabel,
    formattedRange: entry.formattedRange,
    minAmount: entry.minAmount,
    maxAmount: entry.maxAmount,
    items: (entry.selectedOptions || []).map((s) => ({
      stepTitle: s.stepTitle,
      label: s.option.label,
      brand: s.option.brand || '',
      priceBadge: s.option.priceBadge || '',
      qty: s.qty || null,
      unitLabel: s.option.unitLabel || '',
    })),
  }));

  return {
    id: id || `quote-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    name: safeName,
    date: safeDate,
    phone: String(phone || '').trim(),
    memo: String(memo || '').trim(),
    updatedAt: new Date().toISOString(),
    activeProcessId,
    stateByProcess: JSON.parse(JSON.stringify(stateByProcess || {})),
    cartProcessIds: effectiveEntries.map((e) => e.processId),
    processLabels: effectiveEntries.map((e) => e.shortLabel || e.processLabel),
    processCount: effectiveEntries.length,
    minAmount: totals.minAmount,
    maxAmount: totals.maxAmount,
    summaryRange: totals.formattedRange,
    itemsSnapshot,
  };
}

/**
 * 최종 확정 견적서 → 우진토탈하우징 인테리어 표준 계약서 초안 생성
 * (계약금 10% / 중도금 60%(공사 당일) / 잔금 30%(공사 후 7일 이내) + 우진 유리 조항 반영)
 */
export function buildContractDraft({
  quote,
  company = {},
  finalAmountWon = 0,
  vatIncluded = false,
  startDate = '',
  endDate = '',
  siteAddress = '',
  customerName = '',
  customerPhone = '',
  specialNotes = DEFAULT_CONTRACT_SPECIAL_NOTES,
}) {
  const defaultMid =
    quote && quote.minAmount > 0
      ? roundDisplayWon((quote.minAmount + quote.maxAmount) / 2)
      : 0;
  const supplyAmount = Math.max(0, Math.round(Number(finalAmountWon) || defaultMid));
  const vatAmount = vatIncluded ? Math.round(supplyAmount * 0.1) : 0;
  const totalContractAmount = supplyAmount + vatAmount;

  const deposit10 = Math.round(totalContractAmount * 0.1);
  const progress60 = Math.round(totalContractAmount * 0.6);
  const balance30 = Math.max(0, totalContractAmount - deposit10 - progress60);

  const notesList = Array.isArray(specialNotes)
    ? specialNotes.map((s) => String(s || '').trim()).filter(Boolean)
    : String(specialNotes || '')
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);

  return {
    quoteId: quote?.id || '',
    quoteName: quote?.name || '최종 상담 견적',
    contractDate: new Date().toISOString().slice(0, 10),
    customerName: String(customerName || quote?.name || '').trim(),
    customerPhone: String(customerPhone || quote?.phone || '').trim(),
    siteAddress: String(siteAddress || '').trim(),
    startDate: String(startDate || '').trim(),
    endDate: String(endDate || '').trim(),
    contractor: {
      name: company.name || '우진토탈하우징',
      ceoName: company.ceoName || '구순진',
      businessNumber: company.businessNumber || '606-33-07774',
      phone: company.phone || '051-311-0141',
      address: company.address?.full || '부산광역시 사상구 강변대로 570, D동 7호 (부산건축자재판매단지)',
    },
    pricing: {
      supplyAmount,
      vatIncluded: Boolean(vatIncluded),
      vatAmount,
      totalContractAmount,
      deposit10,
      progress60,
      balance30,
    },
    itemsSnapshot: quote?.itemsSnapshot || [],
    specialNotes: notesList.length > 0 ? notesList : DEFAULT_CONTRACT_SPECIAL_NOTES,
  };
}

