#!/usr/bin/env node
/**
 * 구글 시트 '인테리어 견적서 표준단가표' [홈페이지_공개견적_옵션] 탭 → src/data/estimator-catalog.json 동기화 스크립트
 *
 * - 환경변수(GOOGLE_SERVICE_ACCOUNT_JSON)가 미설정되었거나 --dry-run 실행 시
 *   기존 src/data/estimator-catalog.json을 손상 없이 유지하며 스키마 유효성만 검증합니다.
 * - 시트 동기화 시에도 기존 options의 부가 메타(svgKind, unitLabel, multiplier 등)를 보존하고
 *   유효성 검증을 통과한 경우에만 JSON 파일을 갱신합니다.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '..');
const CATALOG_PATH = path.join(ROOT_DIR, 'src', 'data', 'estimator-catalog.json');

const DEFAULT_SPREADSHEET_ID = '1KdYMNtnFDdRrXWt6Zr00gR-4TN9DrIFFtb31Aq6ZMvQ';
const DEFAULT_SHEET_TAB = '홈페이지_공개견적_옵션';
const VALID_PRICE_MODES = new Set(['base', 'delta', 'unit']);

export function validateOption(opt, validProcessIds) {
  const errors = [];
  if (!opt || typeof opt !== 'object') return ['옵션이 객체가 아닙니다.'];
  if (!opt.id || typeof opt.id !== 'string') errors.push('id 누락');
  if (!opt.processId || (validProcessIds && !validProcessIds.has(opt.processId))) {
    errors.push(`processId 오류 (${opt.processId})`);
  }
  if (!opt.stepId || typeof opt.stepId !== 'string') errors.push('stepId 누락');
  if (!opt.label || typeof opt.label !== 'string') errors.push('label 누락');
  if (!VALID_PRICE_MODES.has(opt.priceMode)) errors.push(`priceMode 오류 (${opt.priceMode})`);
  if (!Number.isFinite(Number(opt.minAmount))) errors.push('minAmount 숫자 오류');
  if (!Number.isFinite(Number(opt.maxAmount))) errors.push('maxAmount 숫자 오류');
  if (Number(opt.minAmount) > Number(opt.maxAmount)) errors.push('minAmount > maxAmount');
  if (!opt.priceBadge || typeof opt.priceBadge !== 'string') errors.push('priceBadge 누락');
  if (!Array.isArray(opt.autoUnlockStepIds)) errors.push('autoUnlockStepIds 배열 오류');
  if (!Array.isArray(opt.tags)) errors.push('tags 배열 오류');
  return errors;
}

export function validateCatalog(catalog) {
  const errors = [];
  if (!catalog || !Array.isArray(catalog.processes) || !Array.isArray(catalog.options)) {
    return ['processes 또는 options 배열이 없습니다.'];
  }
  const validProcessIds = new Set(catalog.processes.map((p) => p.id));
  const seenIds = new Set();

  for (const opt of catalog.options) {
    if (seenIds.has(opt.id)) {
      errors.push(`중복 옵션 ID: ${opt.id}`);
    }
    seenIds.add(opt.id);
    const optErrors = validateOption(opt, validProcessIds);
    if (optErrors.length > 0) {
      errors.push(`[${opt.id || 'unknown'}] ${optErrors.join(', ')}`);
    }
  }
  return errors;
}

function parseBool(value, fallback = false) {
  if (typeof value === 'boolean') return value;
  const s = String(value ?? '').trim().toLowerCase();
  if (['true', 'y', 'yes', '1', 'o', '예'].includes(s)) return true;
  if (['false', 'n', 'no', '0', 'x', '아니오'].includes(s)) return false;
  return fallback;
}

function parseCsvList(value) {
  if (Array.isArray(value)) return value.map((v) => String(v).trim()).filter(Boolean);
  return String(value ?? '')
    .split(',')
    .map((v) => v.trim())
    .filter(Boolean);
}

export function mapSheetRowsToOptions(rows, existingOptions = []) {
  if (!Array.isArray(rows) || rows.length < 2) return [];
  const headers = rows[0].map((h) => String(h || '').trim());
  const existingMap = new Map(existingOptions.map((o) => [o.id, o]));
  const result = [];

  for (let i = 1; i < rows.length; i += 1) {
    const row = rows[i];
    if (!row || row.every((c) => !String(c ?? '').trim())) continue;

    const record = {};
    headers.forEach((h, idx) => {
      record[h] = row[idx] ?? '';
    });

    if (record.active !== '' && !parseBool(record.active, true)) {
      continue;
    }

    const id = String(record.id || '').trim();
    if (!id) continue;
    const prev = existingMap.get(id) || {};

    result.push({
      ...prev,
      id,
      processId: String(record.processId || prev.processId || '').trim(),
      stepId: String(record.stepId || prev.stepId || '').trim(),
      label: String(record.label || prev.label || '').trim(),
      specSummary: String(record.specSummary || prev.specSummary || '').trim(),
      brand: String(record.brand || prev.brand || '').trim(),
      priceMode: String(record.priceMode || prev.priceMode || 'delta').trim(),
      minAmount: Number(String(record.minAmount ?? prev.minAmount ?? 0).replace(/,/g, '')),
      maxAmount: Number(String(record.maxAmount ?? prev.maxAmount ?? 0).replace(/,/g, '')),
      priceBadge: String(record.priceBadge || prev.priceBadge || '').trim(),
      productImage: String(record.productImage || prev.productImage || '').trim(),
      showroomAvailable: parseBool(record.showroomAvailable, Boolean(prev.showroomAvailable)),
      pros: String(record.pros || prev.pros || '').trim(),
      tip: String(record.tip || prev.tip || '').trim(),
      autoUnlockStepIds:
        record.autoUnlockStepIds !== ''
          ? parseCsvList(record.autoUnlockStepIds)
          : Array.isArray(prev.autoUnlockStepIds)
            ? prev.autoUnlockStepIds
            : [],
      tags:
        record.tags !== ''
          ? parseCsvList(record.tags)
          : Array.isArray(prev.tags)
            ? prev.tags
            : [],
    });
  }
  return result;
}

async function main() {
  const isDryRun = process.argv.includes('--dry-run');
  const currentCatalog = JSON.parse(fs.readFileSync(CATALOG_PATH, 'utf8'));

  const currentErrors = validateCatalog(currentCatalog);
  if (currentErrors.length > 0) {
    console.error('[ERROR] 기존 estimator-catalog.json 스키마 오류:', currentErrors);
    process.exit(1);
  }
  console.log(
    `[OK] 현재 estimator-catalog.json 유효성 통과 (공정 ${currentCatalog.processes.length}개 / 옵션 ${currentCatalog.options.length}개)`
  );

  const saJson = process.env.GOOGLE_SERVICE_ACCOUNT_JSON;
  const spreadsheetId =
    process.env.ESTIMATOR_SHEET_ID ||
    currentCatalog.sheetSource?.spreadsheetId ||
    DEFAULT_SPREADSHEET_ID;
  const sheetTab =
    process.env.ESTIMATOR_SHEET_TAB ||
    currentCatalog.sheetSource?.sheetName ||
    DEFAULT_SHEET_TAB;

  if (isDryRun || !saJson) {
    console.log(
      isDryRun
        ? '[DRY-RUN] 시트 쓰기 없이 로컬 카탈로그 검증만 완료했습니다.'
        : '[INFO] GOOGLE_SERVICE_ACCOUNT_JSON 미설정 — 기존 estimator-catalog.json을 안전하게 유지합니다.'
    );
    return;
  }

  const { google } = await import('googleapis');
  const credentials = JSON.parse(saJson);
  const auth = new google.auth.GoogleAuth({
    credentials,
    scopes: ['https://www.googleapis.com/auth/spreadsheets.readonly'],
  });
  const sheets = google.sheets({ version: 'v4', auth });

  const res = await sheets.spreadsheets.values.get({
    spreadsheetId,
    range: `${sheetTab}!A1:Q500`,
  });
  const rows = res.data.values || [];
  const nextOptions = mapSheetRowsToOptions(rows, currentCatalog.options);

  if (nextOptions.length === 0) {
    console.log(`[INFO] 시트 탭(${sheetTab})에 반영할 옵션 행이 없어 기존 JSON을 유지합니다.`);
    return;
  }

  const nextCatalog = {
    ...currentCatalog,
    updatedAt: new Date().toISOString().slice(0, 10),
    options: nextOptions,
  };
  const nextErrors = validateCatalog(nextCatalog);
  if (nextErrors.length > 0) {
    console.error('[ERROR] 시트 데이터 유효성 검증 실패 — 기존 JSON 유지:', nextErrors);
    process.exit(1);
  }

  fs.writeFileSync(CATALOG_PATH, `${JSON.stringify(nextCatalog, null, 2)}\n`, 'utf8');
  console.log(`[SUCCESS] 구글 시트(${sheetTab}) → estimator-catalog.json 동기화 완료 (${nextOptions.length}건)`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((err) => {
    console.error('[ERROR] 시트 동기화 실패:', err);
    process.exit(1);
  });
}
