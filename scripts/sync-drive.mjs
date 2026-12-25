#!/usr/bin/env node
/**
 * 우진토탈하우징 포트폴리오 자동 동기화 스크립트
 *
 * Google Drive ('woojinhome') 신규 시공 현장 폴더 →
 * 개인정보(동·호수) 마스킹 → Gemini Vision + sharp 사진 분류/WebP 변환 →
 * 네이버 블로그(link.txt 우선 / RSS 유사도 매칭 / 폴백) 본문 요약 →
 * Astro Content Collection Markdown(src/content/projects/*.md) 자동 생성
 *
 * 필수 환경변수 (모두 process.env로 주입, 코드 내 하드코딩 금지):
 * - GOOGLE_SERVICE_ACCOUNT_JSON
 * - GOOGLE_DRIVE_FOLDER_ID
 * - GEMINI_API_KEY
 *
 * 선택 환경변수:
 * - GEMINI_MODEL (기본값: gemini-4-hydrogen)
 * - NAVER_BLOG_ID (기본값: woojin0141)
 * - TARGET_YEAR (기본값: 2026 — 해당 연도에 작성된 네이버 블로그 매칭 현장만 업로드)
 * - MAX_PROJECTS_PER_RUN (기본값: 2)
 * - TARGET_FOLDER_NAME (특정 폴더명 1건만 지정 테스트)
 * - PENDING_PR_FOLDER_IDS (현재 열려 있는 자동 PR에 이미 포함된 폴더 ID 목록, 쉼표 구분)
 * - SYNC_REPORT_PATH (기본값: .sync-report.json)
 * - DRY_RUN ('true' 설정 시 파일 미생성 드라이런)
 */

import fs from 'node:fs/promises';
import fsSync from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { google } from 'googleapis';
import { GoogleGenAI } from '@google/genai';
import sharp from 'sharp';
import * as cheerio from 'cheerio';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');

const PROJECTS_DIR = path.join(ROOT_DIR, 'src', 'content', 'projects');
const IMAGES_BASE_DIR = path.join(ROOT_DIR, 'public', 'images', 'projects');
const SYNCED_RECORD_PATH = path.join(ROOT_DIR, 'src', 'data', 'synced-folders.json');
const REPORTS_DIR = path.join(ROOT_DIR, 'reports');
const UNCLASSIFIED_REPORT_MD_PATH = path.join(REPORTS_DIR, 'unclassified-sites.md');
const UNCLASSIFIED_REPORT_JSON_PATH = path.join(REPORTS_DIR, 'unclassified-sites.json');
const QUALITY_RULES_PATH = path.join(ROOT_DIR, 'config', 'woojin_quality_rules.json');

const DEFAULT_QUALITY_RULES = {
  typos: [
    { wrong: '펜트리장', right: '팬트리장' },
    { wrong: '펜트리', right: '팬트리' },
    { wrong: '힘펠 휴젠트', right: '힘펠 휴젠뜨' },
    { wrong: '휴젠트', right: '휴젠뜨' },
    { wrong: '깜뽀르떼', right: '깜포르테' },
    { wrong: '캄포르떼', right: '깜포르테' },
    { wrong: '깜뽀르테', right: '깜포르테' },
    { wrong: '실링펜', right: '실링팬' },
    { wrong: '아메리칸스텐다드', right: '아메리칸스탠다드' },
    { wrong: '스텐다드', right: '스탠다드' },
    { wrong: 'LG하우시스', right: 'LX하우시스' },
    { wrong: '현대엘엔씨', right: '현대L&C' },
    { wrong: '명지아파트인테리', right: '명지아파트인테리어', matchRegex: '명지아파트인테리(?!어)' },
    { wrong: '포쉐린', right: '포세린' },
    { wrong: '리모댈링', right: '리모델링' },
    { wrong: '보닥필림', right: '보닥필름' },
  ],
  legacyShowroomPhrases: ['동래점 쇼룸', '동래점'],
  driveSync: {
    summaryMinLength: 20,
    summaryMaxLength: 260,
    requiredSpecRows: ['시공 지역', '면적 · 평형', '시공 범위', '주요 자재'],
  },
};

function loadWoojinQualityRules() {
  try {
    if (fsSync.existsSync(QUALITY_RULES_PATH)) {
      const parsed = JSON.parse(fsSync.readFileSync(QUALITY_RULES_PATH, 'utf8').replace(/^\uFEFF/, ''));
      if (parsed && typeof parsed === 'object') {
        return { ...DEFAULT_QUALITY_RULES, ...parsed };
      }
    }
  } catch {
    // fallback to DEFAULT_QUALITY_RULES
  }
  return DEFAULT_QUALITY_RULES;
}

const WOOJIN_QUALITY_RULES = loadWoojinQualityRules();

/**
 * 공통 품질 게이트 정규화:
 * 1) 개인정보(동·호수·휴대전화) 마스킹 유지
 * 2) config/woojin_quality_rules.json 기반 7대 표준 표기·오타 자동 정규화
 * 3) 폐기된 구 동래점 쇼룸 문구 제거
 */
export function normalizeWoojinQualityText(input, rules = WOOJIN_QUALITY_RULES) {
  const { cleaned, maskedItems } = maskPersonalInfo(String(input ?? ''));
  let text = cleaned;
  const typoFixes = [];
  const legacyRemoved = [];

  for (const phrase of rules.legacyShowroomPhrases || []) {
    if (phrase && text.includes(phrase)) {
      text = text.split(phrase).join('');
      legacyRemoved.push(phrase);
    }
  }

  for (const item of rules.typos || []) {
    if (!item?.wrong || !item?.right) continue;
    const re = item.matchRegex
      ? new RegExp(item.matchRegex, 'g')
      : new RegExp(item.wrong.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
    if (re.test(text)) {
      text = text.replace(re, item.right);
      typoFixes.push(`${item.wrong}→${item.right}`);
    }
  }

  text = text
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  return {
    text,
    maskedItems,
    typoFixes: [...new Set(typoFixes)],
    legacyRemoved: [...new Set(legacyRemoved)],
  };
}

/**
 * 새 현장 마크다운 GEO 품질 게이트 검증:
 * - Answer-First 3줄 이내 핵심 요약(summary) 존재 및 길이 검증
 * - GEO 스펙 표(## 시공 스펙 요약 + 필수 4행) 존재 검증
 * - 7대 오타 잔존 0건 검증
 */
export function validateGeoProjectMarkdown(mdContent, draft, rules = WOOJIN_QUALITY_RULES) {
  const errors = [];
  const warnings = [];
  const syncCfg = rules.driveSync || DEFAULT_QUALITY_RULES.driveSync;
  const summaryText = String(draft?.summary || '').trim();
  const summaryLines = summaryText.split(/\r?\n/).filter((l) => l.trim().length > 0);

  if (!summaryText || summaryText.length < (syncCfg.summaryMinLength || 20)) {
    errors.push(`Answer-First 요약(summary) 길이 부족 (${summaryText.length}자)`);
  }
  if (summaryLines.length > 3) {
    errors.push(`Answer-First 요약은 3줄 이내여야 함 (${summaryLines.length}줄)`);
  }
  if (summaryText.length > (syncCfg.summaryMaxLength || 260)) {
    warnings.push(`Answer-First 요약이 다소 김 (${summaryText.length}자)`);
  }

  if (!mdContent.includes('## 시공 스펙 요약') || !mdContent.includes('| 항목 | 내용 |')) {
    errors.push('GEO 시공 스펙 요약 표(## 시공 스펙 요약) 누락');
  }
  for (const rowLabel of syncCfg.requiredSpecRows || []) {
    if (!mdContent.includes(`| ${rowLabel} |`)) {
      errors.push(`GEO 스펙 표 필수 항목 누락: ${rowLabel}`);
    }
  }

  for (const item of rules.typos || []) {
    if (!item?.wrong) continue;
    const re = item.matchRegex
      ? new RegExp(item.matchRegex)
      : new RegExp(item.wrong.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    if (re.test(mdContent)) {
      errors.push(`7대 표준 표기 위반 잔존: ${item.wrong}→${item.right}`);
    }
  }

  return { ok: errors.length === 0, errors, warnings };
}

const ALLOWED_IMAGE_MIME_TYPES = new Set([
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
]);
const ALLOWED_IMAGE_EXT_RE = /\.(jpe?g|png|webp)$/i;
const VALID_CATEGORIES = new Set(['주거 리모델링', '상업 공간', '관공서·공공기관']);

// ---------------------------------------------------------------------------
// 1. 유틸리티 & 개인정보(동·호수) 자동 마스킹
// ---------------------------------------------------------------------------

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function redactTokenForLog(raw) {
  const trimmed = raw.trim();
  if (trimmed.length <= 2) return '***';
  return `${trimmed[0]}${'*'.repeat(Math.max(1, trimmed.length - 2))}${trimmed[trimmed.length - 1]}`;
}

/**
 * 아파트 동·호수 및 고객 휴대전화 번호 등 개인정보를 정규식으로 제거합니다.
 * 부산 지역 행정동(예: 우동, 좌동, 감전동, 주례동)이나 날짜(2026-12),
 * 대표전화(051-311-0141), 평형(32-34평)은 오탐하지 않도록 정교하게 구성합니다.
 */
export function maskPersonalInfo(input) {
  if (!input || typeof input !== 'string') {
    return { cleaned: '', maskedItems: [] };
  }

  let text = input;
  const maskedItems = [];

  const applyPattern = (regex, label) => {
    text = text.replace(regex, (match) => {
      maskedItems.push({
        label,
        redacted: redactTokenForLog(match),
      });
      return ' ';
    });
  };

  // 1) "101동 1203호", "제101동 502호", "A동 1203호", "101동-1203호", "신평한성기린2동508호"
  applyPattern(
    /(?<![0-9A-Za-z])(?:제\s*)?\d{1,4}\s*동\s*[-/~,\s]*\d{2,4}\s*호(?![가-힣0-9])/g,
    '동·호수'
  );
  applyPattern(
    /(?<![가-힣0-9A-Za-z])(?:제\s*)?[A-Za-z]\s*동\s*[-/~,\s]*\d{2,4}\s*호(?![가-힣0-9])/g,
    '동·호수'
  );

  // 2) "101동", "제203동", "센텀101동" (숫자+동 형태만 매칭해 '감전동', '해운대동' 등 지명 보존)
  applyPattern(
    /(?<![0-9A-Za-z])(?:제\s*)?\d{1,4}\s*동(?![가-힣0-9])/g,
    '동 번호'
  );

  // 3) "1203호", "B102호", "제302호" (2~4자리 호수; '1호선' 등 제외)
  applyPattern(
    /(?<![0-9A-Za-z])(?:제\s*)?\d{2,4}\s*호(?![가-힣0-9선])/g,
    '호수'
  );
  applyPattern(
    /(?<![가-힣0-9A-Za-z])(?:제\s*)?[A-Za-z]\d{2,4}\s*호(?![가-힣0-9선])/g,
    '호수'
  );

  // 4) 하이픈/슬래시 결합형 동-호수: "101-1203", "205-804", "101/1203"
  //    단, 4자리 연도(2024-1203 등), 전화번호 일부(051-311-0141), 단위 앞(32-34평) 제외
  applyPattern(
    /(?<![0-9-])(?!19\d{2}|20\d{2})\d{3,4}\s*[-/]\s*\d{3,4}(?!\s*[-0-9]|\s*(?:평|㎡|m2|mm|cm|년|월|일|주))/g,
    '동-호수'
  );

  // 5) 개인 휴대전화 번호 (010-XXXX-XXXX)
  applyPattern(/(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)/g, '개인 연락처');

  // 마스킹 후 남은 빈 괄호·중복 공백·구분자 정리
  const cleaned = text
    .replace(/\(\s*\)/g, '')
    .replace(/\[\s*\]/g, '')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\s+([,.)\]])/g, '$1')
    .replace(/([(\[])\s+/g, '$1')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  return { cleaned, maskedItems };
}

function summarizeMaskedItems(items) {
  if (!items || items.length === 0) return '해당 없음';
  const counts = new Map();
  for (const item of items) {
    counts.set(item.label, (counts.get(item.label) || 0) + 1);
  }
  const summary = [...counts.entries()].map(([label, count]) => `${label} ${count}건`).join(', ');
  const samples = [...new Set(items.map((i) => i.redacted))].slice(0, 4).join(', ');
  return `${summary} 제거 (${samples})`;
}

/**
 * YAML 문자열 안전 이스케이프
 */
function yamlString(value) {
  const safe = String(value ?? '')
    .replace(/\r?\n/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return JSON.stringify(safe);
}

/**
 * 파일명·URL에 사용할 안전한 ASCII 슬러그 생성
 */
export function buildSafeSlug(candidateSlug, fallbackDate, folderId) {
  const cleaned = String(candidateSlug || '')
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);

  if (cleaned && cleaned.length >= 4) {
    return cleaned;
  }

  const datePart = String(fallbackDate || new Date().toISOString().slice(0, 7)).replace(/[^0-9]/g, '');
  const idPart = String(folderId || 'site')
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '')
    .slice(0, 8);
  return `project-${datePart}-${idPart || 'new'}`;
}

function stripJsonFence(text) {
  const trimmed = String(text || '').trim();
  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)\s*```/i);
  return fenced ? fenced[1].trim() : trimmed;
}

function parseJsonSafely(text) {
  const raw = stripJsonFence(text);
  try {
    return JSON.parse(raw);
  } catch {
    const startObj = raw.indexOf('{');
    const startArr = raw.indexOf('[');
    const start =
      startObj === -1 ? startArr : startArr === -1 ? startObj : Math.min(startObj, startArr);
    if (start === -1) throw new Error(`JSON 파싱 실패: ${raw.slice(0, 200)}`);
    const end = Math.max(raw.lastIndexOf('}'), raw.lastIndexOf(']'));
    return JSON.parse(raw.slice(start, end + 1));
  }
}

// ---------------------------------------------------------------------------
// 2. 기존 프로젝트 및 동기화 이력 로딩 (중복 방지 + 수동 작성 파일 보호)
// ---------------------------------------------------------------------------

async function loadSyncState() {
  let syncedData = { synced: [] };
  try {
    const raw = (await fs.readFile(SYNCED_RECORD_PATH, 'utf8')).replace(/^\uFEFF/, '');
    const parsed = JSON.parse(raw);
    if (parsed && Array.isArray(parsed.synced)) {
      syncedData = parsed;
    }
  } catch {
    syncedData = { synced: [] };
  }

  const syncedFolderIds = new Set();
  const syncedFolderNames = new Set();
  for (const entry of syncedData.synced) {
    if (entry.folderId) syncedFolderIds.add(entry.folderId);
    if (entry.maskedFolderName) syncedFolderNames.add(entry.maskedFolderName.toLowerCase());
  }

  const existingSlugs = new Set();
  let maxOrder = 0;

  try {
    const files = await fs.readdir(PROJECTS_DIR);
    for (const file of files) {
      if (!file.endsWith('.md')) continue;
      existingSlugs.add(file.replace(/\.md$/i, ''));
      const content = await fs.readFile(path.join(PROJECTS_DIR, file), 'utf8');
      const fmMatch = content.match(/^---\r?\n([\s\S]*?)\r?\n---/);
      if (fmMatch) {
        const fm = fmMatch[1];
        const driveIdMatch = fm.match(/^driveFolderId:\s*["']?([^"'\r\n]+)["']?/m);
        if (driveIdMatch) {
          syncedFolderIds.add(driveIdMatch[1].trim());
        }
        const orderMatch = fm.match(/^order:\s*(\d+)/m);
        if (orderMatch) {
          const val = Number.parseInt(orderMatch[1], 10);
          if (!Number.isNaN(val) && val > maxOrder) maxOrder = val;
        }
      }
    }
  } catch {
    // src/content/projects 디렉터리가 아직 없는 경우
  }

  return { syncedData, syncedFolderIds, syncedFolderNames, existingSlugs, maxOrder };
}

function ensureUniqueSlug(baseSlug, existingSlugs) {
  let candidate = baseSlug;
  let suffix = 2;
  while (existingSlugs.has(candidate)) {
    candidate = `${baseSlug}-${suffix}`;
    suffix += 1;
  }
  existingSlugs.add(candidate);
  return candidate;
}

// ---------------------------------------------------------------------------
// 3. Google Drive API 클라이언트
// ---------------------------------------------------------------------------

function createDriveClient(serviceAccountJsonRaw) {
  let credentials;
  const normalized = String(serviceAccountJsonRaw || '').replace(/^\uFEFF/, '').trim();
  try {
    credentials = JSON.parse(normalized);
  } catch {
    // Base64로 인코딩된 JSON 문자열도 호환 지원
    const decoded = Buffer.from(normalized, 'base64').toString('utf8').replace(/^\uFEFF/, '');
    credentials = JSON.parse(decoded);
  }

  const auth = new google.auth.GoogleAuth({
    credentials,
    scopes: ['https://www.googleapis.com/auth/drive.readonly'],
  });

  return google.drive({ version: 'v3', auth });
}

async function listDriveSubfolders(drive, parentFolderId) {
  const folders = [];
  let pageToken = undefined;

  do {
    const res = await drive.files.list({
      q: `'${parentFolderId}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false`,
      fields: 'nextPageToken, files(id, name, createdTime, modifiedTime)',
      orderBy: 'createdTime desc',
      pageSize: 100,
      pageToken,
      supportsAllDrives: true,
      includeItemsFromAllDrives: true,
    });
    if (res.data.files) folders.push(...res.data.files);
    pageToken = res.data.nextPageToken || undefined;
  } while (pageToken);

  return folders;
}

/**
 * 현장 폴더 내 파일(이미지, link.txt, info.txt)을 조회합니다.
 * 현장 폴더 안에 '시공전', '시공후' 등 1단계 하위 폴더가 있는 경우까지 함께 탐색합니다.
 */
async function listProjectFolderAssets(drive, folderId) {
  const images = [];
  let linkTxtFile = null;
  let infoTxtFile = null;

  async function scanFolder(targetId, depth, hintPrefix) {
    let pageToken = undefined;
    const childFolders = [];

    do {
      const res = await drive.files.list({
        q: `'${targetId}' in parents and trashed = false`,
        fields: 'nextPageToken, files(id, name, mimeType, size, createdTime)',
        orderBy: 'name asc',
        pageSize: 200,
        pageToken,
        supportsAllDrives: true,
        includeItemsFromAllDrives: true,
      });

      for (const file of res.data.files || []) {
        if (file.mimeType === 'application/vnd.google-apps.folder') {
          if (depth < 1) childFolders.push(file);
          continue;
        }

        if (!linkTxtFile && /^link\.txt$/i.test(file.name || '')) {
          linkTxtFile = file;
          continue;
        }

        if (!infoTxtFile && /^info\.txt$/i.test(file.name || '')) {
          infoTxtFile = file;
          continue;
        }

        const isImageMime = ALLOWED_IMAGE_MIME_TYPES.has((file.mimeType || '').toLowerCase());
        const isImageExt = ALLOWED_IMAGE_EXT_RE.test(file.name || '');
        if (isImageMime || isImageExt) {
          images.push({
            id: file.id,
            name: file.name,
            mimeType: file.mimeType,
            hint: hintPrefix ? `${hintPrefix}/${file.name}` : file.name,
            createdTime: file.createdTime,
          });
        }
      }

      pageToken = res.data.nextPageToken || undefined;
    } while (pageToken);

    for (const sub of childFolders) {
      await scanFolder(sub.id, depth + 1, sub.name);
    }
  }

  await scanFolder(folderId, 0, '');
  return { images, linkTxtFile, infoTxtFile };
}

function normalizeManualCategory(raw) {
  const val = String(raw || '').trim();
  if (!val) return '';
  if (VALID_CATEGORIES.has(val)) return val;
  if (/관공서|공공|기관|미술관|학교|구청|시청|도서관/.test(val)) return '관공서·공공기관';
  if (/상업|상가|매장|오피스|사무실|카페|병원|학원|식당/.test(val)) return '상업 공간';
  if (/주거|아파트|주택|빌라|리모델링/.test(val)) return '주거 리모델링';
  return '';
}

/**
 * 보류 현장 해소용 수동 오버라이드 파일(info.txt)을 파싱합니다.
 * 지원 키: 현장명, 카테고리, 지역, 평형, 시공범위, 시공기간, 준공일, 주요자재, 요약, 블로그URL(선택)
 */
export function parseInfoTxt(rawText) {
  const text = String(rawText || '').replace(/^\uFEFF/, '');
  const meta = {
    title: '',
    category: '',
    location: '',
    area: '',
    scope: '',
    duration: '',
    completedDate: '',
    materials: [],
    summary: '',
    blogUrl: '',
  };
  const maskedItems = [];

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    const match = line.match(/^([^:=]+)\s*[:=]\s*(.+)$/);
    if (!match) continue;

    const key = match[1].trim().toLowerCase().replace(/\s+/g, '');
    const rawVal = match[2].trim();
    if (!rawVal) continue;

    if (['블로그', '블로그url', '블로그주소', 'blogurl', 'blog', 'url'].includes(key)) {
      const extracted = extractNaverBlogUrl(rawVal) || (/^https?:\/\//i.test(rawVal) ? rawVal : '');
      if (extracted) meta.blogUrl = extracted;
      continue;
    }

    const masked = maskPersonalInfo(rawVal);
    maskedItems.push(...masked.maskedItems);
    const val = masked.cleaned;
    if (!val) continue;

    if (['현장명', '제목', 'title', 'name', 'sitename'].includes(key)) {
      meta.title = val;
    } else if (['카테고리', '분류', 'category'].includes(key)) {
      meta.category = normalizeManualCategory(val);
    } else if (['지역', '위치', '주소', 'location'].includes(key)) {
      meta.location = val;
    } else if (['평형', '면적', '규모', 'area'].includes(key)) {
      meta.area = val;
    } else if (['시공범위', '공사범위', '범위', 'scope'].includes(key)) {
      meta.scope = val;
    } else if (['시공기간', '공사기간', '기간', 'duration'].includes(key)) {
      meta.duration = val;
    } else if (['준공일', '완료일', '준공시기', '날짜', 'date', 'completeddate'].includes(key)) {
      const ym = val.match(/(\d{4})[.\-/](\d{1,2})/);
      if (ym) {
        meta.completedDate = `${ym[1]}-${ym[2].padStart(2, '0')}`;
      }
    } else if (['주요자재', '자재', '브랜드', 'materials'].includes(key)) {
      meta.materials = val
        .split(/[,/]+/)
        .map((s) => s.trim())
        .filter(Boolean);
    } else if (['요약', '메모', '설명', 'summary', 'memo'].includes(key)) {
      meta.summary = val;
    }
  }

  const hasValidData = Boolean(
    meta.title || meta.category || meta.area || meta.scope || meta.location || meta.summary
  );

  return { meta, maskedItems, hasValidData };
}

async function downloadDriveFileBuffer(drive, fileId) {
  const res = await drive.files.get(
    { fileId, alt: 'media', supportsAllDrives: true },
    { responseType: 'arraybuffer' }
  );
  return Buffer.from(res.data);
}

// ---------------------------------------------------------------------------
// 4. Gemini Vision + sharp 사진 분류 및 WebP 변환
// ---------------------------------------------------------------------------

/**
 * Gemini Vision 토큰 절감을 위한 저해상도 임시 썸네일(최대 가로 512px JPEG) 생성
 */
async function createVisionThumbnail(originalBuffer) {
  return sharp(originalBuffer)
    .rotate()
    .resize({ width: 512, height: 512, fit: 'inside', withoutEnlargement: true })
    .jpeg({ quality: 65 })
    .toBuffer();
}

/**
 * 선별된 원본 이미지를 WebP(최대 가로 1600px, quality 84, EXIF 메타데이터 삭제)로 변환
 * - 완성 사진(cover / after)에는 고급 건축 사진 자동 보정(은은한 밝기·대비·선명도·흐림 완화)을 기본 적용
 * - sharp에서 .withMetadata()를 호출하지 않으면 EXIF/GPS 등 메타데이터가 기본 삭제됩니다.
 */
export async function convertOriginalToWebp(originalBuffer, outputPath, options = {}) {
  const enableStudioGrade =
    options.studioGrade !== false && String(process.env.ENABLE_STUDIO_GRADE || 'true').toLowerCase() !== 'false';
  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  let pipeline = sharp(originalBuffer)
    .rotate()
    .resize({ width: 1600, withoutEnlargement: true });

  if (enableStudioGrade) {
    pipeline = pipeline
      .normalize({ lower: 1, upper: 99 })
      .modulate({ brightness: 1.03, saturation: 1.04 })
      .linear(1.04, -4)
      .sharpen({ sigma: 0.9, m1: 0.8, m2: 1.5 });
  }

  await pipeline.webp({ quality: 84 }).toFile(outputPath);
}

const FALLBACK_GEMINI_MODEL = 'gemini-3.5-flash-lite';
const MAX_VISION_IMAGES_PER_FOLDER = 64;
let primaryModelCooldownUntil = 0;

/**
 * 대용량 폴더(예: 200~700장)에서 전체 공간·시점을 균등하게 대표하는 최대 N장을 추출합니다.
 */
function sampleImagesEvenly(images, maxCount = MAX_VISION_IMAGES_PER_FOLDER) {
  if (!Array.isArray(images) || images.length <= maxCount) return images;
  const sampled = [];
  const step = (images.length - 1) / (maxCount - 1);
  const used = new Set();
  for (let i = 0; i < maxCount; i += 1) {
    const idx = Math.round(i * step);
    if (!used.has(idx) && images[idx]) {
      used.add(idx);
      sampled.push(images[idx]);
    }
  }
  return sampled;
}

/**
 * Gemini API 503/429 일시적 혼잡 대응 재시도 + 서킷브레이커 폴백 호출 헬퍼
 * 주 모델이 지속 혼잡(503/429)이면 10분간 즉시 폴백 모델을 사용해 배치별 24초 지연을 제거합니다.
 */
async function generateContentWithRetry(ai, primaryModel, request) {
  const now = Date.now();
  const skipPrimary =
    primaryModel !== FALLBACK_GEMINI_MODEL && now < primaryModelCooldownUntil;
  const modelsToTry = skipPrimary ? [FALLBACK_GEMINI_MODEL] : [primaryModel];
  if (!skipPrimary && primaryModel !== FALLBACK_GEMINI_MODEL) {
    modelsToTry.push(FALLBACK_GEMINI_MODEL);
  }

  let lastError;
  for (const modelName of modelsToTry) {
    const maxAttempts = modelName === FALLBACK_GEMINI_MODEL ? 3 : 2;
    for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
      try {
        return await ai.models.generateContent({
          ...request,
          model: modelName,
        });
      } catch (error) {
        lastError = error;
        const msg = String(error?.message || error || '');
        const isTransient =
          msg.includes('503') ||
          msg.includes('429') ||
          msg.includes('UNAVAILABLE') ||
          msg.includes('RESOURCE_EXHAUSTED') ||
          msg.includes('high demand');
        if (!isTransient) break;
        const waitMs = attempt * 3000;
        console.warn(
          `  [재시도 ${attempt}/${maxAttempts}] 모델(${modelName}) 일시적 혼잡(503/429) → ${waitMs / 1000}초 후 재시도`
        );
        await sleep(waitMs);
      }
    }
    if (modelName !== modelsToTry[modelsToTry.length - 1]) {
      primaryModelCooldownUntil = Date.now() + 10 * 60 * 1000;
      console.warn(
        `  [폴백] 주 모델(${modelName}) 혼잡 지속 → 10분간 폴백 모델(${FALLBACK_GEMINI_MODEL})로 즉시 전환`
      );
    }
  }
  throw lastError;
}

/**
 * 블로그 본문(1편 또는 복수 편)에서 사진 선별용 구역(zone) 및 시각 체크리스트를 사전 추출합니다.
 * 이를 통해 Gemini Vision이 블로그에서 실제로 강조한 공간·자재·가구 컷을 빠짐없이 찾아 매칭합니다.
 */
async function extractBlogPhotoPlanWithGemini(ai, model, maskedFolderName, blogPosts) {
  const posts = Array.isArray(blogPosts) ? blogPosts.filter((p) => p && p.text) : [];
  if (posts.length === 0) return null;

  const combinedText = posts
    .map(
      (p, idx) =>
        `[블로그 ${idx + 1}편] 제목: ${p.title || '(제목 없음)'}\nURL: ${p.canonicalUrl || ''}\n본문:\n${String(p.text || '').slice(0, 6000)}`
    )
    .join('\n\n---\n\n');

  const prompt = `당신은 인테리어 포트폴리오 사진·콘텐츠 매칭 디렉터입니다.
아래 네이버 블로그 글(${posts.length}편)을 읽고, 구글 드라이브 현장 사진 중에서 블로그 내용과 정확히 일치하는 사진들을 빠짐없이 골라내기 위한 [시각 매칭 체크리스트]를 JSON으로만 출력하세요.

[현장명]: ${maskedFolderName}
[블로그 원문]:
${combinedText}

[작성 규칙]
1. expectedScope: 블로그 전체가 다루는 시공 범위를 아래 4개 중 하나로 정확히 분류
   - "욕실 전용" (욕실 1~3개소만 시공/소개한 경우)
   - "주방·부분 시공" (주방·방·필름·중문 등 특정 일부 공간만 시공한 경우)
   - "전체 리모델링" (거실·주방·욕실·침실 등 집 전체를 시공한 경우)
   - "상업·공공" (상가·오피스·관공서·전시장 등)
2. zones: 블로그가 소개하는 핵심 공간/편별 구역을 1~4개로 분리하세요.
   - 블로그가 2편(예: 1편 공용욕실 + 2편 안방욕실, 또는 1편 3층 모자이크 욕실 + 2편 2층 블랙 욕실)이면 반드시 각 편/층별 욕실을 별도 zone으로 나누세요!
   - 각 zone의 visualCues에는 사진으로 육안 식별 가능한 구체적 시각 특징 4~8개를 넣으세요 (예: "노랑 모자이크 타일", "하늘색 대형 맞춤 욕실장", "아치형 거울", "블랙 조적욕조", "매립 수전", "타일 세면대", "블랙 자동개폐 변기", "삼각형 맞춤 욕실장", "반조적 모루유리 파티션", "브론즈 유리 샤워부스").
3. targetCount: 각 구역당 선별 목표 장수 (2개 구역이면 각 4~5장, 3개 구역이면 각 3~4장, 단일 구역이면 6~8장).

반드시 아래 JSON 스키마로만 출력하세요:
{
  "expectedScope": "욕실 전용" | "주방·부분 시공" | "전체 리모델링" | "상업·공공",
  "zones": [
    {
      "zoneId": "영문소문자-하이픈 ID (예: 3f-mosaic-bath, 2f-black-bath, common-bath, master-bath)",
      "sectionTitle": "홈페이지 갤러리 소제목 (예: 01. 3층 자녀 욕실 — 600각 포세린 & 모자이크 타일)",
      "visualCues": ["시각 특징1", "시각 특징2", "시각 특징3", "시각 특징4"],
      "targetCount": 5
    }
  ]
}`;

  try {
    const response = await generateContentWithRetry(ai, model, {
      contents: [{ role: 'user', parts: [{ text: prompt }] }],
      config: {
        responseMimeType: 'application/json',
        temperature: 0.1,
      },
    });

    const parsed = parseJsonSafely(response.text || '{}');
    const validScopes = new Set(['욕실 전용', '주방·부분 시공', '전체 리모델링', '상업·공공']);
    const expectedScope = validScopes.has(parsed?.expectedScope)
      ? parsed.expectedScope
      : '전체 리모델링';
    const zones = Array.isArray(parsed?.zones)
      ? parsed.zones
          .filter((z) => z && (z.zoneId || z.sectionTitle))
          .slice(0, 4)
          .map((z, idx) => ({
            zoneId: String(z.zoneId || `zone-${idx + 1}`)
              .toLowerCase()
              .replace(/[^a-z0-9-]+/g, '-')
              .replace(/^-|-$/g, '') || `zone-${idx + 1}`,
            sectionTitle: maskPersonalInfo(String(z.sectionTitle || `구역 ${idx + 1}`)).cleaned,
            visualCues: Array.isArray(z.visualCues)
              ? z.visualCues
                  .map((c) => maskPersonalInfo(String(c || '').trim()).cleaned)
                  .filter(Boolean)
                  .slice(0, 10)
              : [],
            targetCount: Math.max(2, Math.min(8, Number(z.targetCount) || 4)),
          }))
      : [];

    if (zones.length === 0) return null;
    return { expectedScope, zones };
  } catch (error) {
    console.warn(`  [경고] 블로그 시각 체크리스트 추출 실패 (기본 분류 모드로 진행):`, error.message);
    return null;
  }
}

async function classifyImagesWithGemini(
  ai,
  model,
  maskedFolderName,
  imageEntries,
  blogPhotoPlan = null
) {
  const BATCH_SIZE = 8;
  const results = [];

  const planGuideText =
    blogPhotoPlan && Array.isArray(blogPhotoPlan.zones) && blogPhotoPlan.zones.length > 0
      ? `\n[블로그 원문 기반 시각 매칭 기준 — 매우 중요]\n- 블로그 예상 시공 범위: "${blogPhotoPlan.expectedScope}"\n- 구역별 시각 체크리스트:\n${blogPhotoPlan.zones
          .map(
            (z) =>
              `  * zoneId="${z.zoneId}" (${z.sectionTitle}): ${z.visualCues.join(', ')}`
          )
          .join('\n')}\n- 각 사진이 위 zoneId 중 어디에 해당하는지 정확히 판별하고, 실제로 사진 속에 보이는 visualCues를 matchedFeatures 배열에 기록하세요.\n- 만약 블로그 예상 시공 범위가 "욕실 전용"인데 사진이 거실·주방·침실·현관이라면 matchesBlogScope=false로 표시하세요.\n`
      : '';

  const validZoneIds = new Set((blogPhotoPlan?.zones || []).map((z) => z.zoneId));

  for (let i = 0; i < imageEntries.length; i += BATCH_SIZE) {
    const batch = imageEntries.slice(i, i + BATCH_SIZE);
    const parts = [
      {
        text: `당신은 인테리어 리모델링 포트폴리오 전문 사진 검수자입니다.
현장명(동·호수 제거됨): "${maskedFolderName}"${planGuideText}
아래 ${batch.length}장의 사진을 순서대로 분석하여 JSON 배열로만 응답하세요.
각 사진의 분류 기준:
1. "after_best": 시공이 완료된 상태이며 수평·밝기·구도가 좋고 포트폴리오에 올리기 적합한 완성 컷 (공사 중 철거/배선 노출/비닐 보양 전체 덮임은 제외)
2. "before": 철거·보양·공사 전 상태이며 비교용으로 공간이 명확하게 보이는 단독 원본 컷
3. "exclude": 흔들림, 초점 불량, 너무 어둡거나 어수선한 미완성 컷, 2분할/4분할 콜라주 합성 이미지, 인물 얼굴·관람객 다수 노출·차량 번호판·견적서·서류·주소 등 민감 정보가 노출된 컷

반드시 아래 JSON 배열 스키마로만 출력하세요:
[
  {
    "index": 0,
    "category": "after_best" | "before" | "exclude",
    "score": 1~10 (품질 및 구도 점수, 숫자),
    "space": "거실" | "주방" | "욕실" | "현관" | "침실" | "드레스룸" | "상업공간" | "사무공간" | "외부" | "기타",
    "matchedZone": "위 zoneId 중 정확히 일치하는 값, 해당 없으면 'other'",
    "matchedFeatures": ["이 사진에서 실제로 명확히 보이는 블로그 시각 특징들 (최대 4개)"],
    "shotType": "전경" | "세면대·거울" | "샤워·욕조" | "변기·수납장" | "디테일" | "시공전",
    "hasProtectiveWrapOrDust": true | false (수전·샤워기·거울 모서리 등에 흰색 보호비닐/테이프나 심한 시공 분진이 보이면 true),
    "matchesBlogScope": true | false (사진의 공간이 블로그 예상 시공 범위와 일치하면 true, 전혀 다른 공간이면 false),
    "isCoverCandidate": true | false (대표 커버에 적합한 넓고 밝고 깨끗한 완성 컷 여부 — 보호비닐/테이프/인물/공사 흔적/범위 불일치 시 반드시 false),
    "misclassifiedHint": "" 또는 "사진 속 간판·건물명 등이 현장명과 명백히 다를 때만 불일치 내용 1줄 기재 (일치하거나 불명확하면 빈 문자열)",
    "alt": "블로그 구역과 사진 속 실제 자재·가구 특징을 반영한 간결하고 정확한 한국어 캡션 (아파트 동·호수 및 개인정보 절대 금지)",
    "reason": "분류 사유 1줄 요약"
  }
]`,
      },
    ];

    batch.forEach((entry, localIdx) => {
      const maskedHint = maskPersonalInfo(entry.hint).cleaned;
      parts.push({ text: `[사진 index=${localIdx}] 파일 힌트: ${maskedHint}` });
      parts.push({
        inlineData: {
          mimeType: 'image/jpeg',
          data: entry.thumbBuffer.toString('base64'),
        },
      });
    });

    try {
      const response = await generateContentWithRetry(ai, model, {
        contents: [{ role: 'user', parts }],
        config: {
          responseMimeType: 'application/json',
          temperature: 0.1,
        },
      });

      const parsed = parseJsonSafely(response.text || '[]');
      const items = Array.isArray(parsed) ? parsed : [];

      for (let localIdx = 0; localIdx < batch.length; localIdx += 1) {
        const match = items.find((item) => Number(item.index) === localIdx) || items[localIdx];
        const category =
          match && ['after_best', 'before', 'exclude'].includes(match.category)
            ? match.category
            : 'exclude';
        const rawZone = String(match?.matchedZone || '').trim().toLowerCase();
        const matchedZone = validZoneIds.has(rawZone) ? rawZone : 'other';
        const matchedFeatures = Array.isArray(match?.matchedFeatures)
          ? match.matchedFeatures
              .map((f) => maskPersonalInfo(String(f || '').trim()).cleaned)
              .filter(Boolean)
              .slice(0, 5)
          : [];
        const validShotTypes = new Set([
          '전경',
          '세면대·거울',
          '샤워·욕조',
          '변기·수납장',
          '디테일',
          '시공전',
        ]);
        const shotType = validShotTypes.has(match?.shotType) ? match.shotType : '전경';
        const hasProtectiveWrapOrDust = Boolean(match?.hasProtectiveWrapOrDust);
        const matchesBlogScope =
          match && typeof match.matchesBlogScope === 'boolean' ? match.matchesBlogScope : true;

        results.push({
          ...batch[localIdx],
          category,
          score: Number(match?.score) || 5,
          space: String(match?.space || '기타'),
          matchedZone,
          matchedFeatures,
          shotType,
          hasProtectiveWrapOrDust,
          matchesBlogScope,
          isCoverCandidate:
            Boolean(match?.isCoverCandidate) && !hasProtectiveWrapOrDust && matchesBlogScope,
          misclassifiedHint: maskPersonalInfo(String(match?.misclassifiedHint || '')).cleaned,
          alt: maskPersonalInfo(String(match?.alt || `${maskedFolderName} 시공 사진`)).cleaned,
          reason: String(match?.reason || ''),
        });
      }
    } catch (error) {
      console.warn(`[경고] 이미지 배치(${i}~${i + batch.length - 1}) Gemini 분류 실패:`, error.message);
      for (const entry of batch) {
        results.push({
          ...entry,
          category: 'exclude',
          score: 0,
          space: '기타',
          matchedZone: 'other',
          matchedFeatures: [],
          shotType: '전경',
          hasProtectiveWrapOrDust: false,
          matchesBlogScope: true,
          isCoverCandidate: false,
          misclassifiedHint: '',
          alt: `${maskedFolderName} 시공 사진`,
          reason: '분류 API 오류로 제외',
        });
      }
    }
  }

  return results;
}

/**
 * 분류 결과에서 블로그 구역(zone)·핵심 특징 커버리지·구도 중복 방지·보양 상태 감점을 반영해
 * 대표 커버 1장 + 상세 6~12장 + 시공전 최대 2장을 균형 있게 선별합니다.
 */
export function selectPortfolioPhotos(classifiedImages, blogPhotoPlan = null) {
  const allAfterBest = classifiedImages.filter((img) => img.category === 'after_best');

  // 블로그 시공 범위와 실제 사진 공간 불일치 감지 (예: 욕실 전용 블로그에 거실·주방 폴더가 매칭된 경우 차단)
  const narrowScope =
    blogPhotoPlan && ['욕실 전용', '주방·부분 시공'].includes(blogPhotoPlan.expectedScope);
  const mismatchedScopeCount = allAfterBest.filter((img) => img.matchesBlogScope === false).length;
  const scopeMismatchRatio =
    allAfterBest.length > 0 ? mismatchedScopeCount / allAfterBest.length : 0;
  const scopeMismatch = Boolean(
    narrowScope && allAfterBest.length >= 3 && scopeMismatchRatio >= 0.6
  );

  // 범위 일치 사진 우선 사용 (좁은 범위 블로그에서 엉뚱한 공간 사진 혼입 차단)
  const scopeFilteredAfter =
    narrowScope && allAfterBest.some((img) => img.matchesBlogScope !== false)
      ? allAfterBest.filter((img) => img.matchesBlogScope !== false)
      : allAfterBest;

  const effectiveScore = (img) => {
    const featureBonus = Math.min(2.5, (img.matchedFeatures?.length || 0) * 0.5);
    const wrapPenalty = img.hasProtectiveWrapOrDust ? 3.5 : 0;
    const zoneBonus = img.matchedZone && img.matchedZone !== 'other' ? 1.0 : 0;
    return (Number(img.score) || 5) + featureBonus + zoneBonus - wrapPenalty;
  };

  const afterBest = [...scopeFilteredAfter].sort((a, b) => {
    if (Boolean(a.isCoverCandidate) !== Boolean(b.isCoverCandidate)) {
      return a.isCoverCandidate ? -1 : 1;
    }
    if (Boolean(a.hasProtectiveWrapOrDust) !== Boolean(b.hasProtectiveWrapOrDust)) {
      return a.hasProtectiveWrapOrDust ? 1 : -1;
    }
    return effectiveScore(b) - effectiveScore(a);
  });

  const beforeCandidates = classifiedImages
    .filter((img) => img.category === 'before')
    .sort((a, b) => (Number(b.score) || 0) - (Number(a.score) || 0));

  const cover = afterBest[0] || null;
  const remainingAfter = afterBest.slice(1);

  const zones = Array.isArray(blogPhotoPlan?.zones) ? blogPhotoPlan.zones : [];
  const zoneMap = new Map(zones.map((z) => [z.zoneId, z]));
  const maxDetails = zones.length >= 2 ? Math.min(12, Math.max(8, zones.length * 5)) : 8;

  let selectedDetail = [];

  if (zones.length > 0 && remainingAfter.some((img) => zoneMap.has(img.matchedZone))) {
    // 구역별 균형 라운드로빈 + 특징 커버리지 최대화 + 동일 (구역, 구도) 중복 최대 2장 제한
    const pool = [...remainingAfter];
    const pickedIds = new Set();
    const coveredFeaturesByZone = new Map(zones.map((z) => [z.zoneId, new Set()]));
    const shotCountByKey = new Map();
    const pickedCountByZone = new Map(zones.map((z) => [z.zoneId, 0]));

    if (cover && zoneMap.has(cover.matchedZone)) {
      const fSet = coveredFeaturesByZone.get(cover.matchedZone);
      for (const f of cover.matchedFeatures || []) fSet.add(f);
      const cKey = `${cover.matchedZone}::${cover.shotType || '전경'}`;
      shotCountByKey.set(cKey, 1);
    }

    const pickBestForZone = (zoneId, allowOverShotCap = false) => {
      const covered = coveredFeaturesByZone.get(zoneId) || new Set();
      let bestIdx = -1;
      let bestVal = -Infinity;

      for (let i = 0; i < pool.length; i += 1) {
        const img = pool[i];
        const idKey = img.id || img.name || i;
        if (pickedIds.has(idKey)) continue;
        if (img.matchedZone !== zoneId) continue;

        const sType = img.shotType || '전경';
        const shotKey = `${zoneId}::${sType}`;
        const existingShotCount = shotCountByKey.get(shotKey) || 0;
        if (!allowOverShotCap && existingShotCount >= 2) continue;

        const newFeatures = (img.matchedFeatures || []).filter((f) => !covered.has(f)).length;
        const newShotBonus = existingShotCount === 0 ? 2.5 : -1.0;
        const wrapPenalty = img.hasProtectiveWrapOrDust ? 3.5 : 0;
        const val = (Number(img.score) || 5) + newFeatures * 2.5 + newShotBonus - wrapPenalty;

        if (val > bestVal) {
          bestVal = val;
          bestIdx = i;
        }
      }

      if (bestIdx === -1) return null;
      const chosen = pool[bestIdx];
      const idKey = chosen.id || chosen.name || bestIdx;
      pickedIds.add(idKey);
      for (const f of chosen.matchedFeatures || []) covered.add(f);
      const shotKey = `${zoneId}::${chosen.shotType || '전경'}`;
      shotCountByKey.set(shotKey, (shotCountByKey.get(shotKey) || 0) + 1);
      pickedCountByZone.set(zoneId, (pickedCountByZone.get(zoneId) || 0) + 1);
      return {
        ...chosen,
        section: zoneMap.get(zoneId)?.sectionTitle || undefined,
      };
    };

    // 1차 라운드로빈: 모든 구역이 목표 장수(targetCount)까지 고르게 채워지도록 순환 선별
    let madeProgress = true;
    while (selectedDetail.length < maxDetails && madeProgress) {
      madeProgress = false;
      for (const z of zones) {
        if (selectedDetail.length >= maxDetails) break;
        const quota = Math.max(2, Number(z.targetCount) || 4);
        if ((pickedCountByZone.get(z.zoneId) || 0) >= quota) continue;
        const nextImg = pickBestForZone(z.zoneId, false);
        if (nextImg) {
          selectedDetail.push(nextImg);
          madeProgress = true;
        }
      }
    }

    // 2차 보충: 남은 슬롯이 있으면 구도 제한을 유지한 채 구역 순환 보충 → 마지막에만 완화
    for (const allowOver of [false, true]) {
      let extraProgress = true;
      while (selectedDetail.length < maxDetails && extraProgress) {
        extraProgress = false;
        for (const z of zones) {
          if (selectedDetail.length >= maxDetails) break;
          const nextImg = pickBestForZone(z.zoneId, allowOver);
          if (nextImg) {
            selectedDetail.push(nextImg);
            extraProgress = true;
          }
        }
      }
    }

    // 구역 순서대로 정렬 (01번 구역 사진들 → 02번 구역 사진들)
    const zoneOrder = new Map(zones.map((z, idx) => [z.zoneId, idx]));
    selectedDetail.sort((a, b) => {
      const oa = zoneOrder.has(a.matchedZone) ? zoneOrder.get(a.matchedZone) : 99;
      const ob = zoneOrder.has(b.matchedZone) ? zoneOrder.get(b.matchedZone) : 99;
      return oa - ob;
    });

    // 그래도 부족하면 미분류(other) 고품질 컷으로 보충
    if (selectedDetail.length < Math.min(6, remainingAfter.length)) {
      for (let i = 0; i < pool.length && selectedDetail.length < maxDetails; i += 1) {
        const img = pool[i];
        const idKey = img.id || img.name || i;
        if (pickedIds.has(idKey)) continue;
        pickedIds.add(idKey);
        selectedDetail.push(img);
      }
    }
  } else {
    // 기본 모드 (블로그 구역 플랜 없을 때): 공간 + 구도 다양성 우선 선별
    const usedKeys = new Set(cover ? [`${cover.space}::${cover.shotType || '전경'}`] : []);
    const overflow = [];

    for (const img of remainingAfter) {
      if (selectedDetail.length >= maxDetails) break;
      const key = `${img.space}::${img.shotType || '전경'}`;
      if (!usedKeys.has(key)) {
        selectedDetail.push(img);
        usedKeys.add(key);
      } else {
        overflow.push(img);
      }
    }

    for (const img of overflow) {
      if (selectedDetail.length >= maxDetails) break;
      selectedDetail.push(img);
    }
  }

  const selectedBefore = beforeCandidates.slice(0, 2);

  const misclassifiedHints = classifiedImages
    .map((img) => img.misclassifiedHint)
    .filter((hint) => Boolean(hint && hint.trim().length > 0));

  const zoneCounts = {};
  for (const img of selectedDetail) {
    const z = img.matchedZone || 'other';
    zoneCounts[z] = (zoneCounts[z] || 0) + 1;
  }

  return {
    cover: cover
      ? {
          ...cover,
          section: zoneMap.get(cover.matchedZone)?.sectionTitle || undefined,
        }
      : null,
    details: selectedDetail,
    befores: selectedBefore,
    excludedCount: classifiedImages.filter((img) => img.category === 'exclude').length,
    misclassifiedHints: [...new Set(misclassifiedHints)],
    scopeMismatch,
    scopeMismatchRatio: Number(scopeMismatchRatio.toFixed(2)),
    zoneCounts,
  };
}

// ---------------------------------------------------------------------------
// 5. 네이버 블로그 매칭 (link.txt 우선 → RSS 유사도 → 안전 본문 크롤링)
// ---------------------------------------------------------------------------

export function normalizeNaverBlogUrl(rawUrl) {
  const trimmed = String(rawUrl || '').trim().replace(/[),.;]+$/, '');
  if (!trimmed) return null;
  try {
    const u = new URL(trimmed);
    if (u.hostname.endsWith('blog.naver.com')) {
      const segments = u.pathname.split('/').filter(Boolean);
      const blogIdParam = u.searchParams.get('blogId');
      const logNoParam = u.searchParams.get('logNo');
      if (blogIdParam && logNoParam) {
        return `https://blog.naver.com/${blogIdParam}/${logNoParam}`;
      }
      if (segments.length >= 1 && logNoParam && !/^PostView\.naver$/i.test(segments[0])) {
        return `https://blog.naver.com/${segments[0]}/${logNoParam}`;
      }
      if (segments.length >= 2 && /^\d+$/.test(segments[1])) {
        return `https://blog.naver.com/${segments[0]}/${segments[1]}`;
      }
    }
    return trimmed;
  } catch {
    return trimmed;
  }
}

export function extractAllNaverBlogUrls(text) {
  const matches = String(text || '').match(/https?:\/\/(?:m\.)?blog\.naver\.com\/[^\s"'<>|,\]]+/gi) || [];
  const seen = new Set();
  const urls = [];
  for (const raw of matches) {
    const normalized = normalizeNaverBlogUrl(raw);
    if (normalized && !seen.has(normalized)) {
      seen.add(normalized);
      urls.push(normalized);
    }
  }
  return urls;
}

function extractNaverBlogUrl(text) {
  const all = extractAllNaverBlogUrls(text);
  return all.length > 0 ? all[0] : null;
}

export function toMobileNaverBlogUrl(rawUrl) {
  try {
    const u = new URL(rawUrl);
    if (u.hostname === 'm.blog.naver.com') return u.toString();

    if (u.hostname.endsWith('blog.naver.com')) {
      const blogIdParam = u.searchParams.get('blogId');
      const logNoParam = u.searchParams.get('logNo');
      if (blogIdParam && logNoParam) {
        return `https://m.blog.naver.com/${blogIdParam}/${logNoParam}`;
      }
      const segments = u.pathname.split('/').filter(Boolean);
      if (segments.length >= 2) {
        return `https://m.blog.naver.com/${segments[0]}/${segments[1]}`;
      }
    }
  } catch {
    // URL 파싱 실패 시 원본 반환
  }
  return rawUrl;
}

export function cleanSiteQueryForMatching(text) {
  return String(text || '')
    // 앞부분 YY.MM / YYYY.MM / YYYY-MM / YYYY_ 날짜 접두사 제거 (예: "26.09 명지대방 욕실2개" -> "명지대방 욕실")
    .replace(/(?:^|\s)(?:20)?\d{2}[.\-_/]\d{1,2}(?=\s|_|$)/g, ' ')
    // 수량 접미사 정규화 (예: "욕실2개소", "욕실3개" -> "욕실")
    .replace(/([가-힣]+)\d+\s*(?:개소|개|곳|편)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

function tokenizeKorean(text) {
  const stopWords = new Set([
    '인테리어',
    '리모델링',
    '시공',
    '현장',
    '완료',
    '사례',
    '부산',
    '경남',
    '울산',
    '창원',
    '김해',
    '양산',
    '진주',
    '해운대',
    '동래',
    '사상',
    '강서',
    '사하',
    '수영',
    '기장',
    '정관',
    '서면',
    '명지',
    '우진토탈하우징',
    '우진인테리어디자인',
    '아파트',
    '주택',
    '상가',
    '공사',
    '타운하우스',
  ]);

  const normalized = cleanSiteQueryForMatching(text);
  return normalized
    .toLowerCase()
    .replace(/[^0-9a-z가-힣]+/g, ' ')
    .split(/\s+/)
    .filter((token) => token.length >= 2 && !/^\d{1,2}$/.test(token) && !stopWords.has(token));
}

function bigrams(str) {
  const clean = cleanSiteQueryForMatching(str)
    .toLowerCase()
    .replace(/[^0-9a-z가-힣]+/g, '');
  const set = new Set();
  for (let i = 0; i < clean.length - 1; i += 1) {
    set.add(clean.slice(i, i + 2));
  }
  return set;
}

export function scoreBlogSimilarity(maskedFolderName, postTitle, postDescription) {
  const cleanedFolder = cleanSiteQueryForMatching(maskedFolderName);
  const folderTokens = tokenizeKorean(cleanedFolder);
  const postText = `${postTitle} ${postDescription}`.toLowerCase();
  const postTitleCompact = String(postTitle || '').toLowerCase().replace(/\s+/g, '');
  const postTokens = new Set(tokenizeKorean(postText));

  if (folderTokens.length === 0) return 0;

  let matchedTokens = 0;
  let exactSubstringHits = 0;
  for (const token of folderTokens) {
    if (postTokens.has(token)) {
      matchedTokens += 1;
    } else if (postText.includes(token) || postTitleCompact.includes(token)) {
      matchedTokens += 0.9;
    } else if (token.length >= 4) {
      // 복합 단지명(예: "명지대방" vs "명지대방노블랜드") 부분 매칭 보완
      const head = token.slice(0, 2);
      const tail = token.slice(2);
      if (tail.length >= 2 && postTitleCompact.includes(head) && postTitleCompact.includes(tail)) {
        matchedTokens += 0.85;
      }
    }
    if (token.length >= 2 && (postTitle.toLowerCase().includes(token) || postTitleCompact.includes(token))) {
      exactSubstringHits += 1;
    }
  }

  const tokenRecall = matchedTokens / folderTokens.length;

  const folderBi = bigrams(cleanedFolder);
  const titleBi = bigrams(postTitle);
  let biIntersect = 0;
  for (const b of folderBi) {
    if (titleBi.has(b)) biIntersect += 1;
  }
  const dice = folderBi.size + titleBi.size > 0 ? (2 * biIntersect) / (folderBi.size + titleBi.size) : 0;

  const bonus = Math.min(0.25, exactSubstringHits * 0.1);
  return Number((tokenRecall * 0.6 + dice * 0.25 + bonus).toFixed(4));
}

/**
 * 네이버 블로그 RSS(RFC 2822) 또는 모바일 HTML의 작성일 문자열을 파싱합니다.
 * 예: "Wed, 15 Apr 2026 10:00:00 +0900", "2026. 4. 15. 14:30", "2026-04-15", "3시간 전"
 */
export function parseBlogPublishedDate(rawDateStr, referenceDate = new Date()) {
  const raw = String(rawDateStr || '').trim();
  if (!raw) return null;

  const toKstParts = (dateObj) => {
    const kst = new Date(dateObj.getTime() + 9 * 60 * 60 * 1000);
    const year = kst.getUTCFullYear();
    const month = String(kst.getUTCMonth() + 1).padStart(2, '0');
    const day = String(kst.getUTCDate()).padStart(2, '0');
    return { year, yearMonth: `${year}-${month}`, dateStr: `${year}-${month}-${day}`, raw };
  };

  // 1) "YYYY. M. D." / "YYYY-MM-DD" / "YYYY년 M월 D일"
  const ymdMatch = raw.match(/(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})/);
  if (ymdMatch) {
    const year = Number.parseInt(ymdMatch[1], 10);
    const month = Number.parseInt(ymdMatch[2], 10);
    const day = Number.parseInt(ymdMatch[3], 10);
    if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
      return {
        year,
        yearMonth: `${year}-${String(month).padStart(2, '0')}`,
        dateStr: `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`,
        raw,
      };
    }
  }

  // 2) 네이버 상대 시각 ("방금 전", "12분 전", "3시간 전", "어제")
  if (/방금\s*전|초\s*전|분\s*전/.test(raw)) {
    return toKstParts(referenceDate);
  }
  const hoursAgo = raw.match(/(\d+)\s*시간\s*전/);
  if (hoursAgo) {
    const ms = Number.parseInt(hoursAgo[1], 10) * 60 * 60 * 1000;
    return toKstParts(new Date(referenceDate.getTime() - ms));
  }
  if (/어제/.test(raw)) {
    return toKstParts(new Date(referenceDate.getTime() - 24 * 60 * 60 * 1000));
  }

  // 3) RFC 2822 / ISO Date 문자열
  const parsed = new Date(raw);
  if (!Number.isNaN(parsed.getTime())) {
    return toKstParts(parsed);
  }

  return null;
}

async function fetchNaverRssPosts(blogId) {
  const rssUrl = `https://rss.blog.naver.com/${encodeURIComponent(blogId)}.xml`;
  try {
    const res = await fetch(rssUrl, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (compatible; WoojinPortfolioSync/1.0)',
        Accept: 'application/rss+xml, application/xml, text/xml',
      },
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) {
      console.warn(`[경고] 네이버 RSS 응답 오류 (${res.status}): ${rssUrl}`);
      return [];
    }

    const xml = await res.text();
    const $ = cheerio.load(xml, { xmlMode: true });
    const posts = [];

    $('item').each((_, el) => {
      const title = $(el).find('title').first().text().trim();
      const link = $(el).find('link').first().text().trim();
      const description = $(el)
        .find('description')
        .first()
        .text()
        .replace(/<[^>]+>/g, ' ')
        .replace(/\s+/g, ' ')
        .trim();
      const pubDate = $(el).find('pubDate').first().text().trim();
      const publishedDate = parseBlogPublishedDate(pubDate);
      if (title && link) {
        posts.push({ title, link, description, pubDate, publishedDate });
      }
    });

    return posts;
  } catch (error) {
    console.warn(`[경고] 네이버 RSS 조회 실패 (폴백 진행):`, error.message);
    return [];
  }
}

/**
 * 동일 현장 폴더에 연결되는 1편/2편/3편 네이버 블로그 글을 모두 찾아 시간순으로 반환합니다.
 */
export function findMatchingBlogPosts(maskedFolderName, rssPosts, { targetYear = null, maxPosts = 3 } = {}) {
  const scored = [];
  for (const post of rssPosts || []) {
    if (targetYear && post.publishedDate?.year && post.publishedDate.year !== targetYear) {
      continue;
    }
    const score = scoreBlogSimilarity(maskedFolderName, post.title, post.description);
    if (score >= 0.42) {
      scored.push({ post, score });
    }
  }
  if (scored.length === 0) return [];

  scored.sort((a, b) => b.score - a.score);
  const topScore = scored[0].score;
  // 최고 점수와 근접한 동일 현장 연작 글(예: 공용욕실 1편 + 안방욕실 2편)을 함께 묶음
  const selected = scored
    .filter((item) => item.score >= Math.max(0.45, topScore - 0.16))
    .slice(0, maxPosts);

  // 작성일 오름차순(1편 → 2편) 정렬
  selected.sort((a, b) => {
    const da = a.post.publishedDate?.dateStr || '';
    const db = b.post.publishedDate?.dateStr || '';
    if (da && db && da !== db) return da.localeCompare(db);
    return b.score - a.score;
  });

  return selected;
}

export function findBestMatchingBlogPost(maskedFolderName, rssPosts) {
  const matches = findMatchingBlogPosts(maskedFolderName, rssPosts, { maxPosts: 1 });
  return matches.length > 0 ? matches[0] : null;
}

async function fetchNaverMobileBlogBody(blogUrl) {
  const mobileUrl = toMobileNaverBlogUrl(blogUrl);
  // 네이버 블로그 요청 간 2~3초 안전 대기
  const delayMs = 2000 + Math.floor(Math.random() * 1000);
  await sleep(delayMs);

  try {
    const res = await fetch(mobileUrl, {
      headers: {
        'User-Agent':
          'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
        'Accept-Language': 'ko-KR,ko;q=0.9',
      },
      signal: AbortSignal.timeout(15000),
    });

    if (!res.ok) {
      console.warn(`[경고] 모바일 블로그 본문 요청 실패 (${res.status}): ${mobileUrl}`);
      return null;
    }

    const html = await res.text();
    const $ = cheerio.load(html);
    $('script, style, noscript, iframe, .se-sticker, .blog_tag').remove();

    const title =
      $('.se-title-text').first().text().trim() ||
      $('meta[property="og:title"]').attr('content')?.trim() ||
      $('title').first().text().trim();

    const rawPublishedDate =
      $('.se_publishDate').first().text().trim() ||
      $('.blog_date').first().text().trim() ||
      $('span.date').first().text().trim() ||
      $('meta[property="article:published_time"]').attr('content')?.trim() ||
      $('time').first().attr('datetime')?.trim() ||
      $('time').first().text().trim() ||
      '';
    const publishedDate = parseBlogPublishedDate(rawPublishedDate);

    const container =
      $('.se-main-container').first().length > 0
        ? $('.se-main-container').first()
        : $('#postViewArea').first().length > 0
          ? $('#postViewArea').first()
          : $('.post_ct').first();

    const rawText = (container.length > 0 ? container.text() : $('body').text())
      .replace(/\r/g, '')
      .replace(/[ \t]+/g, ' ')
      .replace(/\n{3,}/g, '\n\n')
      .trim();

    if (!rawText || rawText.length < 40) {
      console.warn(`[경고] 블로그 본문 추출 결과가 너무 짧아 폴백 처리합니다: ${mobileUrl}`);
      return null;
    }

    return {
      title,
      text: rawText.slice(0, 12000),
      canonicalUrl: blogUrl,
      publishedDate,
    };
  } catch (error) {
    console.warn(`[경고] 모바일 블로그 본문 조회 오류 (폴백 진행):`, error.message);
    return null;
  }
}

// ---------------------------------------------------------------------------
// 6. Gemini 포트폴리오 콘텐츠 정리 (블로그 매칭 모드 / 폴백 모드)
// ---------------------------------------------------------------------------

async function generatePortfolioDraftWithGemini(ai, model, context) {
  const { maskedFolderName, folderDate, selectedPhotos, blogContent, manualInfo = null } = context;

  const photoSummaryLines = [
    selectedPhotos.cover
      ? `- [대표 커버] 공간: ${selectedPhotos.cover.space} / 설명: ${selectedPhotos.cover.alt}`
      : null,
    ...selectedPhotos.details.map(
      (p, idx) => `- [시공완료 ${idx + 1}] 공간: ${p.space} / 설명: ${p.alt}`
    ),
    ...selectedPhotos.befores.map(
      (p, idx) => `- [시공전 ${idx + 1}] 공간: ${p.space} / 설명: ${p.alt}`
    ),
  ]
    .filter(Boolean)
    .join('\n');

  const isMatched = Boolean(blogContent && blogContent.text);
  const manualInfoLines = manualInfo
    ? [
        manualInfo.title ? `- 확인된 현장명: ${manualInfo.title}` : null,
        manualInfo.category ? `- 확인된 카테고리: ${manualInfo.category}` : null,
        manualInfo.location ? `- 확인된 지역: ${manualInfo.location}` : null,
        manualInfo.area ? `- 확인된 평형/규모: ${manualInfo.area}` : null,
        manualInfo.scope ? `- 확인된 시공 범위: ${manualInfo.scope}` : null,
        manualInfo.duration ? `- 확인된 시공 기간: ${manualInfo.duration}` : null,
        manualInfo.completedDate ? `- 확인된 준공 시기: ${manualInfo.completedDate}` : null,
        manualInfo.materials?.length > 0 ? `- 확인된 주요 자재: ${manualInfo.materials.join(', ')}` : null,
        manualInfo.summary ? `- 담당자 메모: ${manualInfo.summary}` : null,
      ]
        .filter(Boolean)
        .join('\n')
    : '';

  const prompt = isMatched
    ? `당신은 부산·경남 인테리어 리모델링 전문 업체 '우진토탈하우징(우진인테리어디자인)'의 콘텐츠 에디터입니다.
아래 현장 정보와 네이버 블로그 본문을 바탕으로 공식 홈페이지 포트폴리오용 JSON 데이터를 작성하세요.

[필수 준수 규칙]
1. 아파트 동·호수(예: 101동, 1203호, 101-1203) 및 개인 이름·연락처는 절대 포함하지 마세요.
2. 과장된 광고 문구 대신 사실 위주로 간결하고 신뢰감 있게 작성하세요.
3. 확인되지 않은 자재 브랜드, 모델명, 시공 금액은 절대 지어내지 마세요.
4. category는 반드시 다음 3개 중 하나만 선택: "주거 리모델링", "상업 공간", "관공서·공공기관"

[입력 데이터]
- 드라이브 폴더명(마스킹 완료): ${maskedFolderName}
- 기준 준공 시기(추정): ${folderDate}
- 선별된 사진 정보:
${photoSummaryLines || '- (사진 정보 없음)'}
- 네이버 블로그 제목: ${blogContent.title}
- 네이버 블로그 본문(마스킹 완료):
${blogContent.text}

[출력 JSON 스키마]
{
  "slug": "영문 소문자와 하이픈만 사용한 URL 슬러그 (예: busan-sasang-34py-remodeling, 동호수 금지)",
  "title": "트렌디한 건축·인테리어 매거진 스타일 제목 — '[감각적인 핵심 자재·공간 컨셉], [지역/단지명 평형] [공간 유형]' 형식 (예: '이태리 포세린 & 브론즈 글라스, 명지대방노블랜드 34평 호텔식 욕실', 동·호수 금지)",
  "category": "주거 리모델링" | "상업 공간" | "관공서·공공기관",
  "location": "시/구 단위 위치 (예: 부산광역시 사상구, 미확인 시 '부산·경남')",
  "area": "면적 및 평형 (예: 112㎡ (34평형), 미확인 시 '현장 맞춤 시공')",
  "duration": "시공 기간 (예: 4주, 미확인 시 '공정별 협의')",
  "completedDate": "YYYY-MM 형식",
  "scope": "시공 범위 요약 (예: 전체 리모델링 / 주방·욕실·도배·바닥 등)",
  "summary": "2줄 이내(80~140자)의 간결한 핵심 요약",
  "highlights": ["핵심 시공 포인트 3~5개 (배열)"],
  "materials": ["본문에서 확인된 적용 브랜드 및 자재 목록 (미확인 시 ['현장 맞춤 정품 자재 적용'])"],
  "overview": "프로젝트 개요 1~2문단 (사실 위주)",
  "keyPoints": ["핵심 시공 포인트 상세 설명 항목 3~5개 (각 항목은 '**소제목**: 설명' 형태)"],
  "result": "시공 결과 요약 1문단"
}`
    : `당신은 부산·경남 인테리어 리모델링 전문 업체 '우진토탈하우징(우진인테리어디자인)'의 콘텐츠 에디터입니다.
이번 현장은 매칭되는 네이버 블로그 글이 없는 [폴백 초안 모드]입니다.
오직 폴더명과 선별된 사진에서 확인되는 사실만으로 간결한 초안을 작성하세요.

[매우 중요한 금지 규칙]
1. 확인되지 않은 자재 브랜드(현대리바트, LX, 보닥필름 등), 정확한 모델명, 시공 금액, 공사 기간은 절대 추측해 적지 마세요!
2. 아파트 동·호수(101동, 1203호 등) 및 개인정보는 절대 포함하지 마세요.
3. 확인되지 않은 항목은 "현장 확인 필요" 또는 사진에서 확인된 일반 표현(예: "현장 확인 필요 (블로그 미매칭)")으로 정직하게 기재하세요.
4. category는 반드시 "주거 리모델링", "상업 공간", "관공서·공공기관" 중 하나만 선택하세요.

[입력 데이터]
- 드라이브 폴더명(마스킹 완료): ${maskedFolderName}
- 기준 준공 시기(폴더 생성 기준): ${folderDate}
${manualInfoLines ? `- 담당자 제공 수동 메타데이터(info.txt):\n${manualInfoLines}\n` : ''}- 선별된 사진 관찰 내용:
${photoSummaryLines || '- (선별된 사진 없음)'}

[출력 JSON 스키마]
{
  "slug": "영문 소문자와 하이픈만 사용한 URL 슬러그 (동호수 금지)",
  "title": "폴더명 기반 간결한 제목 (동·호수 금지)",
  "category": "주거 리모델링" | "상업 공간" | "관공서·공공기관",
  "location": "폴더명에서 확인된 지역 (미확인 시 '부산·경남')",
  "area": "폴더명에서 확인된 평형 (미확인 시 '현장 확인 필요')",
  "duration": "현장 확인 필요",
  "completedDate": "YYYY-MM 형식",
  "scope": "폴더명과 사진에서 확인되는 시공 범위 요약",
  "summary": "2줄 이내의 사실 기반 간결한 요약 (추측 금지)",
  "highlights": ["사진 및 폴더명에서 확인되는 사실 위주 포인트 2~4개"],
  "materials": ["현장 확인 필요 (블로그 미매칭 - 담당자 검수 후 기입)"],
  "overview": "폴더명과 선별된 사진 기준으로 확인되는 사실만 간결히 정리한 1문단",
  "keyPoints": ["사진에서 확인되는 공간별 마감 특징 2~4개 ('**공간명**: 설명' 형태, 미확인 브랜드 추측 금지)"],
  "result": "시공 완료 사진 기준 정리 문장 1문단 (추후 담당자 검수 후 세부 스펙 보완 가능)"
}`;

  const response = await generateContentWithRetry(ai, model, {
    contents: prompt,
    config: {
      responseMimeType: 'application/json',
      temperature: 0.2,
    },
  });

  const data = parseJsonSafely(response.text || '{}');

  // Gemini 출력값 전체에도 2차 개인정보 마스킹 + 7대 오타·구문구 품질 게이트 정규화 적용
  const allExtraMasked = [];
  const cleanText = (val, fallback = '') => {
    const { text, maskedItems } = normalizeWoojinQualityText(String(val ?? fallback));
    allExtraMasked.push(...maskedItems);
    return text || fallback;
  };
  const cleanArray = (arr, fallbackArr) => {
    const list = Array.isArray(arr)
      ? arr.map((item) => cleanText(item)).filter(Boolean)
      : [];
    return list.length > 0 ? list : fallbackArr;
  };

  const category =
    (manualInfo?.category && VALID_CATEGORIES.has(manualInfo.category) && manualInfo.category) ||
    (VALID_CATEGORIES.has(data.category) ? data.category : '주거 리모델링');
  const completedDateMatch = String(manualInfo?.completedDate || data.completedDate || folderDate).match(/\d{4}-\d{2}/);
  const completedDate = completedDateMatch ? completedDateMatch[0] : folderDate;

  return {
    draft: {
      slug: cleanText(data.slug, ''),
      title: cleanText(manualInfo?.title || data.title, `${maskedFolderName} 시공 사례`),
      category,
      location: cleanText(manualInfo?.location || data.location, '부산·경남'),
      area: cleanText(manualInfo?.area || data.area, isMatched ? '현장 맞춤 시공' : '현장 확인 필요'),
      duration: cleanText(manualInfo?.duration || data.duration, isMatched ? '공정별 협의' : '현장 확인 필요'),
      completedDate,
      scope: cleanText(manualInfo?.scope || data.scope, '인테리어 리모델링 시공'),
      summary: cleanText(
        data.summary,
        manualInfo?.summary || `${manualInfo?.title || maskedFolderName} 현장의 인테리어 리모델링 시공 사례입니다.`
      ),
      highlights: cleanArray(data.highlights, ['현장 맞춤 공정 진행 및 마감 완료']),
      materials:
        manualInfo?.materials && manualInfo.materials.length > 0
          ? manualInfo.materials
          : cleanArray(
              data.materials,
              isMatched
                ? ['현장 맞춤 정품 자재 적용']
                : ['현장 확인 필요 (담당자 검수 후 기입)']
            ),
      overview: cleanText(
        data.overview,
        `${manualInfo?.title || maskedFolderName} 현장의 인테리어 리모델링 시공 기록입니다.`
      ),
      keyPoints: cleanArray(data.keyPoints, ['**공간 마감**: 현장 여건에 맞춘 깔끔한 마감 시공']),
      result: cleanText(
        data.result,
        '공정별 검수를 거쳐 깔끔하게 시공을 마무리했습니다.'
      ),
    },
    extraMasked: allExtraMasked,
  };
}

// ---------------------------------------------------------------------------
// 7. Astro Content Collection Markdown 생성 (기존 스키마 100% 호환)
// ---------------------------------------------------------------------------

export function renderProjectMarkdown({
  draft,
  order,
  folderId,
  coverImagePath,
  coverAlt,
  galleryItems,
  beforeItems,
  blogUrl,
  blogUrls = [],
  blogMatched,
}) {
  const norm = (s) => normalizeWoojinQualityText(String(s ?? '')).text;
  const safeDraft = {
    ...draft,
    title: norm(draft.title),
    category: norm(draft.category),
    location: norm(draft.location),
    area: norm(draft.area),
    duration: norm(draft.duration),
    scope: norm(draft.scope),
    summary: norm(draft.summary),
    highlights: (draft.highlights || []).map((h) => norm(h)).filter(Boolean),
    materials: (draft.materials || []).map((m) => norm(m)).filter(Boolean),
    overview: norm(draft.overview),
    keyPoints: (draft.keyPoints || []).map((pt) => norm(pt)).filter(Boolean),
    result: norm(draft.result),
  };
  const safeCoverAlt = coverAlt ? norm(coverAlt) : coverAlt;
  const safeGalleryItems = (galleryItems || []).map((item) => ({
    ...item,
    alt: norm(item.alt),
    section: item.section ? norm(item.section) : item.section,
  }));
  const safeBeforeItems = (beforeItems || []).map((item) => ({
    ...item,
    alt: norm(item.alt),
  }));

  const fmLines = [
    '---',
    `title: ${yamlString(safeDraft.title)}`,
    `category: ${yamlString(safeDraft.category)}`,
    `location: ${yamlString(safeDraft.location)}`,
    `area: ${yamlString(safeDraft.area)}`,
    `duration: ${yamlString(safeDraft.duration)}`,
    `completedDate: ${yamlString(safeDraft.completedDate)}`,
    `summary: ${yamlString(safeDraft.summary)}`,
    'highlights:',
    ...safeDraft.highlights.map((h) => `  - ${yamlString(h)}`),
    'materials:',
    ...safeDraft.materials.map((m) => `  - ${yamlString(m)}`),
    'featured: true',
    `order: ${order}`,
  ];

  if (coverImagePath) {
    fmLines.push(`coverImage: ${yamlString(coverImagePath)}`);
    if (safeCoverAlt) fmLines.push(`coverAlt: ${yamlString(safeCoverAlt)}`);
  }

  if (safeGalleryItems.length > 0) {
    fmLines.push('gallery:');
    for (const item of safeGalleryItems) {
      fmLines.push(`  - src: ${yamlString(item.src)}`);
      fmLines.push(`    alt: ${yamlString(item.alt)}`);
      if (item.section) {
        fmLines.push(`    section: ${yamlString(item.section)}`);
      }
    }
  }

  if (safeBeforeItems.length > 0) {
    fmLines.push('beforeImages:');
    for (const item of safeBeforeItems) {
      fmLines.push(`  - src: ${yamlString(item.src)}`);
      fmLines.push(`    alt: ${yamlString(item.alt)}`);
    }
  }

  if (blogUrl) {
    fmLines.push(`blogUrl: ${yamlString(blogUrl)}`);
  }

  if (Array.isArray(blogUrls) && blogUrls.length > 1) {
    fmLines.push('blogUrls:');
    for (const linkItem of blogUrls) {
      if (!linkItem?.url) continue;
      fmLines.push(`  - title: ${yamlString(norm(linkItem.title || '네이버 블로그 원문'))}`);
      fmLines.push(`    url: ${yamlString(linkItem.url)}`);
    }
  }

  if (folderId) {
    fmLines.push(`driveFolderId: ${yamlString(folderId)}`);
  }

  if (!blogMatched) {
    fmLines.push('needsReview: true');
  }

  fmLines.push('---');

  const escapePipe = (s) => String(s || '').replace(/\|/g, '\\|');

  const bodyLines = [
    '',
    '## 프로젝트 개요',
    '',
    safeDraft.overview,
    '',
    '## 시공 스펙 요약',
    '',
    '| 항목 | 내용 |',
    '| --- | --- |',
    `| 시공 지역 | ${escapePipe(safeDraft.location)} |`,
    `| 면적 · 평형 | ${escapePipe(safeDraft.area)} |`,
    `| 시공 범위 | ${escapePipe(safeDraft.scope)} |`,
    `| 주요 자재 | ${escapePipe(safeDraft.materials.join(', '))} |`,
    '',
    '## 핵심 시공 포인트',
    '',
    ...safeDraft.keyPoints.map((pt) => `- ${pt.replace(/^(?:[-•]\s+|\*(?!\*)\s*)/, '')}`),
    '',
    '## 시공 결과',
    '',
    safeDraft.result,
  ];

  if (Array.isArray(blogUrls) && blogUrls.length > 1) {
    bodyLines.push(
      '',
      '> 자세한 현장 이야기와 추가 시공 사진은 우진토탈하우징 네이버 블로그 원문에서도 확인하실 수 있습니다.',
      ...blogUrls.map(
        (b, idx) =>
          `> - **${idx + 1}편**: [${norm(b.title || `우진토탈하우징 네이버 블로그 ${idx + 1}편`)}](${b.url})`
      )
    );
  } else if (blogUrl) {
    bodyLines.push(
      '',
      `> 자세한 현장 이야기는 [우진토탈하우징 네이버 블로그 원문](${blogUrl})에서도 확인하실 수 있습니다.`
    );
  } else {
    bodyLines.push(
      '',
      '> ※ 본 글은 드라이브 현장 사진 기반으로 자동 생성된 초안(블로그 미매칭)입니다. 담당자 검수 후 세부 자재 및 시공 내용을 보완해 주세요.'
    );
  }

  const rendered = `${fmLines.join('\n')}\n${bodyLines.join('\n')}\n`;
  const geoCheck = validateGeoProjectMarkdown(rendered, safeDraft);
  if (!geoCheck.ok) {
    throw new Error(`[GEO 품질 게이트 실패] ${geoCheck.errors.join(' / ')}`);
  }
  return rendered;
}

// ---------------------------------------------------------------------------
// 8. 메인 파이프라인 실행
// ---------------------------------------------------------------------------

function normalizeForMatch(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/[^0-9a-z가-힣]+/g, '');
}

/**
 * 사용자가 입력한 target_folder_name(전체 또는 일부)과 가장 유사한 폴더 1건을 찾습니다.
 * 정확 일치 → 공백/기호 무시 부분 일치 → 토큰/바이그램 유사도 순으로 평가합니다.
 */
export function findBestMatchingFolder(targetName, folders) {
  const rawQuery = String(targetName || '').trim();
  if (!rawQuery || !Array.isArray(folders) || folders.length === 0) return null;

  const queryLower = rawQuery.toLowerCase();
  const queryNorm = normalizeForMatch(maskPersonalInfo(rawQuery).cleaned || rawQuery);
  const queryBi = bigrams(queryNorm);
  const queryTokens = rawQuery
    .toLowerCase()
    .replace(/[^0-9a-z가-힣]+/g, ' ')
    .split(/\s+/)
    .filter((t) => t.length >= 1);

  let bestFolder = null;
  let bestScore = 0;

  for (const folder of folders) {
    const rawName = String(folder.name || '').trim();
    const maskedName = maskPersonalInfo(rawName).cleaned || rawName;
    const nameLower = rawName.toLowerCase();
    const nameNorm = normalizeForMatch(maskedName);

    let score = 0;
    if (nameLower === queryLower || nameNorm === queryNorm) {
      score = 1.0;
    } else if (queryNorm && nameNorm.includes(queryNorm)) {
      score = 0.85 + Math.min(0.14, (queryNorm.length / Math.max(1, nameNorm.length)) * 0.14);
    } else if (nameNorm && queryNorm.includes(nameNorm)) {
      score = 0.8;
    } else {
      let tokenHits = 0;
      for (const token of queryTokens) {
        if (nameLower.includes(token) || nameNorm.includes(token)) {
          tokenHits += 1;
        }
      }
      const tokenScore = queryTokens.length > 0 ? tokenHits / queryTokens.length : 0;

      const nameBi = bigrams(nameNorm);
      let biIntersect = 0;
      for (const b of queryBi) {
        if (nameBi.has(b)) biIntersect += 1;
      }
      const dice =
        queryBi.size + nameBi.size > 0 ? (2 * biIntersect) / (queryBi.size + nameBi.size) : 0;

      score = tokenScore * 0.65 + dice * 0.35;
    }

    if (score > bestScore) {
      bestScore = score;
      bestFolder = folder;
    }
  }

  if (bestFolder && bestScore >= 0.2) {
    return { folder: bestFolder, score: Number(bestScore.toFixed(4)) };
  }
  return null;
}

const UNCLASSIFIED_REASON_LABELS = {
  BLOG_UNMATCHED: '블로그 미매칭',
  NON_TARGET_YEAR: '대상 연도(2026) 아님',
  BLOG_DATE_UNKNOWN: '블로그 작성일 확인 불가',
  BLOG_FETCH_FAILED: '블로그 본문 조회 실패',
  NO_IMAGES: '지원 이미지 없음',
  IMAGE_LOAD_FAILED: '이미지 다운로드/처리 실패',
  INSUFFICIENT_PHOTOS: '완성 커버 사진 부족',
  SUSPECTED_MISCLASSIFICATION: '오분류·간판 불일치 의심',
  CONTENT_PHOTO_MISMATCH: '블로그 내용·드라이브 사진 불일치',
};

const UNCLASSIFIED_RECOMMENDED_ACTIONS = {
  BLOG_UNMATCHED: '2026년 블로그 글이 있다면 link.txt, 블로그 없이 수동 등록할 현장은 info.txt 추가 후 재실행',
  NON_TARGET_YEAR: '2026년 시공 현장이 아니면 보류 유지 (예외 게시 시 수동 등록)',
  BLOG_DATE_UNKNOWN: '블로그 게시일 확인 후 link.txt 점검 또는 수동 등록',
  BLOG_FETCH_FAILED: '블로그 공개 상태·URL 확인 후 재실행',
  NO_IMAGES: '시공 완료 원본 사진(JPG/PNG/WEBP) 업로드 후 재실행',
  IMAGE_LOAD_FAILED: '손상/미지원 이미지 파일 점검 후 재실행',
  INSUFFICIENT_PHOTOS: '보호비닐·인물 없는 시공 완료 대표 사진 추가 후 재실행',
  SUSPECTED_MISCLASSIFICATION: '폴더명·실제 현장명(간판) 확인 및 사진 정리 후 수동 검수',
  CONTENT_PHOTO_MISMATCH: '블로그 시공 범위(예: 욕실 전용)와 드라이브 폴더 사진(예: 전체 리모델링)이 서로 다르므로 정확한 드라이브 폴더 확인 후 재연결',
};

export function renderUnclassifiedReportMarkdown({
  executedAt,
  targetYear,
  unclassifiedItems,
  pendingPrFolderIds = [],
}) {
  const esc = (val) => String(val ?? '-').replace(/\|/g, '\\|').replace(/\r?\n/g, ' ');
  const items = Array.isArray(unclassifiedItems) ? unclassifiedItems : [];

  const lines = [
    '# 비분류 · 오분류 · 보류 현장 검수 보고서',
    '',
    `- **최종 갱신 시각 (UTC)**: ${executedAt || new Date().toISOString()}`,
    `- **자동 업로드 기준**: 네이버 블로그 작성일이 **${targetYear}년**으로 명확히 매칭되고, 완성 사진 및 오분류 검수를 통과한 현장만 업로드`,
    `- **보류/비분류 현장 수**: **${items.length}건**`,
  ];

  if (pendingPrFolderIds.length > 0) {
    lines.push(`- **검수 대기 중 Open PR 폴더 수**: **${pendingPrFolderIds.length}건** (중복 PR 생성 방지 적용)`);
  }

  lines.push(
    '',
    '> 이 보고서의 현장들은 홈페이지(`src/content/projects/`)에 **업로드되지 않았습니다**. 아래 사유를 확인한 뒤 추후 `link.txt` 추가, 폴더명 수정, 사진 보강 또는 수동 등록으로 처리하세요.',
    ''
  );

  if (items.length === 0) {
    lines.push('현재 비분류·오분류로 보류된 현장이 없습니다.');
  } else {
    lines.push(
      '| 현장 폴더명 (마스킹) | 분류 코드 | 상세 사유 | 매칭 시도 블로그 / 작성일 | 권장 후속 조치 |',
      '| --- | --- | --- | --- | --- |'
    );
    for (const item of items) {
      const codeLabel = UNCLASSIFIED_REASON_LABELS[item.code] || item.code || '기타 보류';
      const blogInfo = item.blogUrl
        ? `[링크](${item.blogUrl})${item.blogPublishedDate ? ` (${esc(item.blogPublishedDate)})` : ''}`
        : '-';
      const action = item.recommendedAction || UNCLASSIFIED_RECOMMENDED_ACTIONS[item.code] || '담당자 수동 확인';
      lines.push(
        `| **${esc(item.folderName)}**<br>\`${esc(item.folderId)}\` | \`${esc(item.code)}\`<br>(${esc(codeLabel)}) | ${esc(item.reason)} | ${blogInfo} | ${esc(action)} |`
      );
    }
  }

  return `${lines.join('\n')}\n`;
}

async function writeUnclassifiedReports({
  executedAt,
  targetYear,
  unclassifiedItems,
  pendingPrFolderIds,
  dryRun,
}) {
  const payload = {
    updatedAt: executedAt,
    targetYear,
    pendingPrFolderIds,
    items: unclassifiedItems,
  };
  const md = renderUnclassifiedReportMarkdown({
    executedAt,
    targetYear,
    unclassifiedItems,
    pendingPrFolderIds,
  });

  if (!dryRun) {
    await fs.mkdir(REPORTS_DIR, { recursive: true });
    await fs.writeFile(UNCLASSIFIED_REPORT_JSON_PATH, `${JSON.stringify(payload, null, 2)}\n`, 'utf8');
    await fs.writeFile(UNCLASSIFIED_REPORT_MD_PATH, md, 'utf8');
  }
  return { payload, md };
}

async function runSyncPipeline() {
  const dryRun = process.env.DRY_RUN === 'true' || process.argv.includes('--dry-run');
  const serviceAccountJson = process.env.GOOGLE_SERVICE_ACCOUNT_JSON;
  const rootFolderId = process.env.GOOGLE_DRIVE_FOLDER_ID;
  const geminiApiKey = process.env.GEMINI_API_KEY;
  const geminiModel = process.env.GEMINI_MODEL || 'gemini-4-hydrogen';
  const naverBlogId = process.env.NAVER_BLOG_ID || 'woojin0141';
  const targetYear = Number.parseInt(process.env.TARGET_YEAR || '2026', 10) || 2026;
  const maxProjectsPerRun = Math.max(
    1,
    Number.parseInt(process.env.MAX_PROJECTS_PER_RUN || '2', 10) || 2
  );
  const targetFolderName = (process.env.TARGET_FOLDER_NAME || '').trim();
  const targetFolderId = (process.env.TARGET_FOLDER_ID || '').trim();
  const forceResync = process.env.FORCE_RESYNC === 'true';
  const targetBlogUrlRaw = (process.env.TARGET_BLOG_URL || '').trim();
  const targetBlogUrls = targetFolderName || targetFolderId
    ? extractAllNaverBlogUrls(targetBlogUrlRaw)
    : [];
  const pendingPrFolderIds = new Set(
    String(process.env.PENDING_PR_FOLDER_IDS || '')
      .split(/[\s,;]+/)
      .map((id) => id.trim())
      .filter(Boolean)
  );
  const reportPath = path.resolve(ROOT_DIR, process.env.SYNC_REPORT_PATH || '.sync-report.json');

  const missingEnv = [];
  if (!serviceAccountJson) missingEnv.push('GOOGLE_SERVICE_ACCOUNT_JSON');
  if (!rootFolderId) missingEnv.push('GOOGLE_DRIVE_FOLDER_ID');
  if (!geminiApiKey) missingEnv.push('GEMINI_API_KEY');

  if (missingEnv.length > 0) {
    console.error(`[오류] 필수 환경변수가 설정되지 않았습니다: ${missingEnv.join(', ')}`);
    process.exit(1);
  }

  console.log('=== 우진토탈하우징 드라이브 포트폴리오 동기화 시작 ===');
  console.log(`- Gemini 모델: ${geminiModel}`);
  console.log(`- 네이버 블로그 ID: ${naverBlogId}`);
  console.log(`- 업로드 기준 연도: ${targetYear}년 (네이버 블로그 작성일 매칭 필수)`);
  console.log(`- 검수 대기 중 Open PR 제외 폴더: ${pendingPrFolderIds.size}개`);
  console.log(
    `- 처리 제한: ${targetFolderName ? `지정 폴더("${targetFolderName}") 1건` : `최대 ${maxProjectsPerRun}건`}`
  );
  if (dryRun) console.log('- 실행 모드: DRY_RUN (파일 저장 생략)');

  const drive = createDriveClient(serviceAccountJson);
  const ai = new GoogleGenAI({ apiKey: geminiApiKey });

  const state = await loadSyncState();
  const allFolders = await listDriveSubfolders(drive, rootFolderId);
  console.log(`- 드라이브 최상위 현장 폴더 조회 완료: 총 ${allFolders.length}개`);

  const executedAt = new Date().toISOString();
  const report = {
    executedAt,
    model: geminiModel,
    targetYear,
    processed: [],
    skipped: [],
    unclassified: [],
    pendingPrFolderIds: [...pendingPrFolderIds],
  };

  // 이미 main에 동기화되었거나 현재 Open PR에서 검수 대기 중인 폴더 제외
  const unsyncedFolders = allFolders.filter((folder) => {
    const maskedName = maskPersonalInfo(folder.name || '').cleaned;
    if (pendingPrFolderIds.has(folder.id)) {
      report.skipped.push({
        folderId: folder.id,
        folderName: maskedName || folder.id,
        reason: '이미 열려 있는 자동 PR에서 검수 대기 중 (중복 PR 방지)',
      });
      return false;
    }
    return !(
      state.syncedFolderIds.has(folder.id) ||
      state.syncedFolderNames.has(maskedName.toLowerCase())
    );
  });

  let foldersToScan = [];
  if (targetFolderId) {
    const inRoot = allFolders.find((f) => f.id === targetFolderId);
    if (inRoot) {
      console.log(`- 지정 폴더 ID 매칭 성공: "${maskPersonalInfo(inRoot.name).cleaned}" (${inRoot.id})`);
      foldersToScan = [inRoot];
    } else {
      try {
        const metaRes = await drive.files.get({
          fileId: targetFolderId,
          fields: 'id, name, createdTime, modifiedTime',
          supportsAllDrives: true,
        });
        if (metaRes.data?.id) {
          console.log(
            `- 지정 폴더 ID 직접 조회 성공: "${maskPersonalInfo(metaRes.data.name || targetFolderId).cleaned}" (${metaRes.data.id})`
          );
          foldersToScan = [metaRes.data];
        }
      } catch (err) {
        console.error(`[오류] 지정 폴더 ID(${targetFolderId}) 조회 실패:`, err.message);
        await writeReport(reportPath, report);
        return;
      }
    }
  } else if (targetFolderName) {
    const searchPool = forceResync ? allFolders : unsyncedFolders;
    const bestUnsynced = findBestMatchingFolder(targetFolderName, searchPool);
    if (bestUnsynced) {
      const chosen = bestUnsynced.folder;
      console.log(
        `- 지정 폴더 유사도 매칭 성공: "${maskPersonalInfo(chosen.name).cleaned}" (유사도 ${bestUnsynced.score})`
      );
      foldersToScan = [chosen];
    } else {
      const bestAny = findBestMatchingFolder(targetFolderName, allFolders);
      if (bestAny) {
        console.log(
          `[건너뜀] 지정한 폴더("${maskPersonalInfo(bestAny.folder.name).cleaned}")는 이미 동기화되었거나 Open PR 대기 중입니다.`
        );
        report.skipped.push({
          folderId: bestAny.folder.id,
          folderName: maskPersonalInfo(bestAny.folder.name).cleaned,
          reason: '이미 동기화됨 또는 Open PR 대기 중',
        });
        await writeReport(reportPath, report);
        return;
      }
      console.log(
        `[안내] TARGET_FOLDER_NAME("${targetFolderName}")과 유사한 폴더를 찾지 못했습니다.`
      );
      await writeReport(reportPath, report);
      return;
    }
  } else {
    foldersToScan = unsyncedFolders;
  }

  if (foldersToScan.length === 0) {
    console.log('[안내] 새롭게 검토할 미반영 현장 폴더가 없습니다.');
    await writeUnclassifiedReports({
      executedAt,
      targetYear,
      unclassifiedItems: report.unclassified,
      pendingPrFolderIds: [...pendingPrFolderIds],
      dryRun,
    });
    await writeReport(reportPath, report);
    return;
  }

  // RSS 피드는 1회만 조회해 재사용
  const rssPosts = await fetchNaverRssPosts(naverBlogId);
  const rssTargetYearCount = rssPosts.filter((p) => p.publishedDate?.year === targetYear).length;
  console.log(
    `- 네이버 블로그 RSS 최근 글 조회: 총 ${rssPosts.length}건 (이 중 ${targetYear}년 글 ${rssTargetYearCount}건)`
  );

  let nextOrder = state.maxOrder + 1;

  const deferToUnclassified = ({
    folderId,
    folderName,
    code,
    reason,
    blogUrl = null,
    blogPublishedDate = null,
    recommendedAction = null,
  }) => {
    console.warn(`  [보류/비분류] "${folderName}" → [${code}] ${reason}`);
    const entry = {
      folderId,
      folderName,
      code,
      reason,
      blogUrl,
      blogPublishedDate,
      recommendedAction: recommendedAction || UNCLASSIFIED_RECOMMENDED_ACTIONS[code] || '담당자 수동 확인',
      checkedAt: executedAt,
    };
    report.unclassified.push(entry);
    report.skipped.push({
      folderId,
      folderName,
      reason: `[${code}] ${reason}`,
    });
  };

  for (const folder of foldersToScan) {
    if (report.processed.length >= maxProjectsPerRun) {
      console.log(
        `\n- 1회 최대 처리 건수(${maxProjectsPerRun}건)에 도달해 이번 실행의 신규 업로드를 마칩니다.`
      );
      break;
    }

    const folderMask = maskPersonalInfo(folder.name || '');
    const maskedFolderName = folderMask.cleaned || `시공현장-${folder.id.slice(0, 6)}`;
    const allMaskedForFolder = [...folderMask.maskedItems];

    console.log(`\n▶ 현장 검토 시작: "${maskedFolderName}" (ID: ${folder.id})`);

    // 1) 이미지, link.txt, info.txt 목록 조회 (아직 원본 다운로드 전)
    const { images, linkTxtFile, infoTxtFile } = await listProjectFolderAssets(drive, folder.id);
    console.log(
      `  - 이미지 파일 ${images.length}장 발견 / link.txt: ${linkTxtFile ? '있음' : '없음'} / info.txt: ${infoTxtFile ? '있음' : '없음'}`
    );

    if (images.length === 0) {
      deferToUnclassified({
        folderId: folder.id,
        folderName: maskedFolderName,
        code: 'NO_IMAGES',
        reason: '지원 이미지(JPG/PNG/WEBP) 파일이 없음',
      });
      continue;
    }

    // 1-2) 보류 현장 해소용 info.txt 수동 오버라이드 파싱
    let manualInfo = null;
    if (infoTxtFile) {
      try {
        const infoBuf = await downloadDriveFileBuffer(drive, infoTxtFile.id);
        const parsedInfo = parseInfoTxt(infoBuf.toString('utf8'));
        allMaskedForFolder.push(...parsedInfo.maskedItems);
        if (parsedInfo.hasValidData) {
          manualInfo = parsedInfo.meta;
          console.log(
            `  ✓ [수동 오버라이드] info.txt 감지 (현장명=${manualInfo.title || maskedFolderName}, 카테고리=${manualInfo.category || '자동'})`
          );
        }
      } catch (error) {
        console.warn(`  [경고] info.txt 읽기 실패:`, error.message);
      }
    }

    const isManualOverride = Boolean(manualInfo);
    const effectiveSiteName = manualInfo?.title || maskedFolderName;

    // 2) 네이버 블로그 매칭 (workflow 복수 URL → info.txt → link.txt 복수 URL → RSS 연작 다중 매칭)
    let matchedBlogCandidates = [];
    let blogMatchSource = '미매칭';

    if (targetBlogUrls.length > 0) {
      matchedBlogCandidates = targetBlogUrls.map((url) => ({ url, rssPublishedDate: null }));
      blogMatchSource =
        targetBlogUrls.length > 1
          ? `workflow TARGET_BLOG_URL 지정 (${targetBlogUrls.length}편)`
          : 'workflow TARGET_BLOG_URL 지정';
    } else if (manualInfo?.blogUrl) {
      matchedBlogCandidates = extractAllNaverBlogUrls(manualInfo.blogUrl).map((url) => ({
        url,
        rssPublishedDate: null,
      }));
      blogMatchSource = 'info.txt 지정';
    }

    if (matchedBlogCandidates.length === 0 && linkTxtFile) {
      try {
        const linkBuf = await downloadDriveFileBuffer(drive, linkTxtFile.id);
        const extractedUrls = extractAllNaverBlogUrls(linkBuf.toString('utf8'));
        if (extractedUrls.length > 0) {
          matchedBlogCandidates = extractedUrls.map((url) => ({ url, rssPublishedDate: null }));
          blogMatchSource =
            extractedUrls.length > 1 ? `link.txt 지정 (${extractedUrls.length}편)` : 'link.txt 지정';
          console.log(`  - link.txt 블로그 URL 확인 (${extractedUrls.length}편): ${extractedUrls.join(', ')}`);
        }
      } catch (error) {
        console.warn(`  [경고] link.txt 읽기 실패:`, error.message);
      }
    }

    if (matchedBlogCandidates.length === 0 && rssPosts.length > 0) {
      const rssMatches = findMatchingBlogPosts(effectiveSiteName, rssPosts, {
        targetYear: null,
        maxPosts: 3,
      });
      if (rssMatches.length > 0) {
        matchedBlogCandidates = rssMatches.map((m) => ({
          url: normalizeNaverBlogUrl(m.post.link) || m.post.link,
          rssPublishedDate: m.post.publishedDate || null,
          title: m.post.title,
          score: m.score,
        }));
        blogMatchSource =
          rssMatches.length > 1
            ? `RSS 연작 자동 매칭 (${rssMatches.length}편, 최고 유사도 ${Math.max(...rssMatches.map((m) => m.score))})`
            : `RSS 자동 매칭 (유사도 ${rssMatches[0].score})`;
        console.log(
          `  - RSS 블로그 매칭 (${rssMatches.length}편): ${rssMatches.map((m) => `"${m.post.title}"`).join(' + ')}`
        );
      }
    }

    let matchedBlogUrl = matchedBlogCandidates[0]?.url || null;
    let fetchedBlogPosts = [];
    let blogContent = null;
    let effectivePublishedDate = null;

    if (!isManualOverride) {
      if (matchedBlogCandidates.length === 0) {
        deferToUnclassified({
          folderId: folder.id,
          folderName: maskedFolderName,
          code: 'BLOG_UNMATCHED',
          reason: `매칭되는 네이버 블로그 글 없음 (명확한 ${targetYear}년 자료만 업로드 정책)`,
        });
        continue;
      }

      let nonTargetYearReason = null;
      let dateUnknownFound = false;
      for (const candidate of matchedBlogCandidates) {
        if (candidate.rssPublishedDate && candidate.rssPublishedDate.year !== targetYear) {
          nonTargetYearReason = `매칭된 블로그 글 작성일(${candidate.rssPublishedDate.dateStr})이 ${targetYear}년이 아님`;
          continue;
        }
        const fetched = await fetchNaverMobileBlogBody(candidate.url);
        if (!fetched) continue;

        const pubDate = candidate.rssPublishedDate || fetched.publishedDate || null;
        if (!pubDate) {
          dateUnknownFound = true;
          continue;
        }
        if (pubDate.year !== targetYear) {
          nonTargetYearReason = `네이버 블로그 작성일(${pubDate.dateStr})이 ${targetYear}년이 아님`;
          continue;
        }

        const titleMask = maskPersonalInfo(fetched.title);
        const bodyMask = maskPersonalInfo(fetched.text);
        allMaskedForFolder.push(...titleMask.maskedItems, ...bodyMask.maskedItems);
        fetchedBlogPosts.push({
          title: titleMask.cleaned,
          text: bodyMask.cleaned,
          canonicalUrl: candidate.url,
          publishedDate: pubDate,
        });
      }

      if (fetchedBlogPosts.length === 0) {
        if (nonTargetYearReason) {
          deferToUnclassified({
            folderId: folder.id,
            folderName: maskedFolderName,
            code: 'NON_TARGET_YEAR',
            reason: nonTargetYearReason,
            blogUrl: matchedBlogUrl,
          });
        } else if (dateUnknownFound) {
          deferToUnclassified({
            folderId: folder.id,
            folderName: maskedFolderName,
            code: 'BLOG_DATE_UNKNOWN',
            reason: `네이버 블로그 작성일을 확인할 수 없어 ${targetYear}년 여부 검증 불가`,
            blogUrl: matchedBlogUrl,
          });
        } else {
          deferToUnclassified({
            folderId: folder.id,
            folderName: maskedFolderName,
            code: 'BLOG_FETCH_FAILED',
            reason: `네이버 블로그 본문 조회 실패 (${blogMatchSource})`,
            blogUrl: matchedBlogUrl,
          });
        }
        continue;
      }

      matchedBlogUrl = fetchedBlogPosts[0].canonicalUrl;
      effectivePublishedDate = fetchedBlogPosts[0].publishedDate;
      console.log(
        `  ✓ ${targetYear}년 네이버 블로그 ${fetchedBlogPosts.length}편 매칭 검증 통과 (기준 작성일: ${effectivePublishedDate.dateStr})`
      );

      blogContent = {
        title:
          fetchedBlogPosts.length > 1
            ? fetchedBlogPosts.map((p, idx) => `[${idx + 1}편] ${p.title}`).join(' + ')
            : fetchedBlogPosts[0].title,
        text:
          fetchedBlogPosts.length > 1
            ? fetchedBlogPosts
                .map((p, idx) => `[블로그 ${idx + 1}편: ${p.title}]\n${p.text.slice(0, 6000)}`)
                .join('\n\n---\n\n')
            : fetchedBlogPosts[0].text,
        canonicalUrl: matchedBlogUrl,
        posts: fetchedBlogPosts,
      };
    } else {
      // info.txt 수동 오버라이드 모드: 블로그 URL이 있으면 보강 시도, 실패/미매칭이어도 계속 진행
      for (const candidate of matchedBlogCandidates) {
        const fetched = await fetchNaverMobileBlogBody(candidate.url);
        if (!fetched) continue;
        const pubDate = candidate.rssPublishedDate || fetched.publishedDate || null;
        const titleMask = maskPersonalInfo(fetched.title);
        const bodyMask = maskPersonalInfo(fetched.text);
        allMaskedForFolder.push(...titleMask.maskedItems, ...bodyMask.maskedItems);
        fetchedBlogPosts.push({
          title: titleMask.cleaned,
          text: bodyMask.cleaned,
          canonicalUrl: candidate.url,
          publishedDate: pubDate,
        });
      }
      if (fetchedBlogPosts.length > 0) {
        matchedBlogUrl = fetchedBlogPosts[0].canonicalUrl;
        effectivePublishedDate = fetchedBlogPosts[0].publishedDate || null;
        blogContent = {
          title:
            fetchedBlogPosts.length > 1
              ? fetchedBlogPosts.map((p, idx) => `[${idx + 1}편] ${p.title}`).join(' + ')
              : fetchedBlogPosts[0].title,
          text:
            fetchedBlogPosts.length > 1
              ? fetchedBlogPosts
                  .map((p, idx) => `[블로그 ${idx + 1}편: ${p.title}]\n${p.text.slice(0, 6000)}`)
                  .join('\n\n---\n\n')
              : fetchedBlogPosts[0].text,
          canonicalUrl: matchedBlogUrl,
          posts: fetchedBlogPosts,
        };
        blogMatchSource = `info.txt 수동 오버라이드 + 블로그 ${fetchedBlogPosts.length}편`;
      } else {
        blogMatchSource = matchedBlogUrl
          ? 'info.txt 수동 오버라이드 (블로그 본문 조회 생략)'
          : 'info.txt 수동 오버라이드';
      }
    }

    const fallbackYearMonth =
      manualInfo?.completedDate ||
      effectivePublishedDate?.yearMonth ||
      (folder.createdTime || new Date().toISOString()).slice(0, 7);

    // 3-2) 블로그 본문 기반 시각 매칭 체크리스트(zones + visualCues + expectedScope) 사전 추출
    const blogPhotoPlan =
      fetchedBlogPosts.length > 0
        ? await extractBlogPhotoPlanWithGemini(ai, geminiModel, effectiveSiteName, fetchedBlogPosts)
        : null;
    if (blogPhotoPlan) {
      console.log(
        `  ✓ 블로그 시각 매칭 플랜 추출: 범위="${blogPhotoPlan.expectedScope}", 구역 ${blogPhotoPlan.zones.length}개 (${blogPhotoPlan.zones.map((z) => z.zoneId).join(', ')})`
      );
    }

    // 4) 검증 통과 현장에 한해 균등 샘플링(최대 64장) + 8개 병렬 다운로드 & 썸네일 생성
    const imagesToInspect = sampleImagesEvenly(images, MAX_VISION_IMAGES_PER_FOLDER);
    if (images.length > imagesToInspect.length) {
      console.log(
        `  - 대용량 폴더 최적화: 원본 ${images.length}장 중 전체 구간 균등 샘플 ${imagesToInspect.length}장 분석`
      );
    }
    const imageEntries = [];
    const DL_CONCURRENCY = 8;
    for (let i = 0; i < imagesToInspect.length; i += DL_CONCURRENCY) {
      const chunk = imagesToInspect.slice(i, i + DL_CONCURRENCY);
      const settled = await Promise.all(
        chunk.map(async (img) => {
          try {
            const originalBuffer = await downloadDriveFileBuffer(drive, img.id);
            const thumbBuffer = await createVisionThumbnail(originalBuffer);
            return { ...img, originalBuffer, thumbBuffer };
          } catch (error) {
            console.warn(`  [경고] 이미지 다운로드/썸네일 변환 실패 (${img.name}):`, error.message);
            return null;
          }
        })
      );
      for (const entry of settled) {
        if (entry) imageEntries.push(entry);
      }
    }

    if (imageEntries.length === 0) {
      deferToUnclassified({
        folderId: folder.id,
        folderName: maskedFolderName,
        code: 'IMAGE_LOAD_FAILED',
        reason: '이미지 다운로드 또는 썸네일 변환에 모두 실패함',
        blogUrl: matchedBlogUrl,
        blogPublishedDate: effectivePublishedDate?.dateStr || null,
      });
      continue;
    }

    // 5) 블로그 시각 체크리스트 기반 Gemini Vision 사진 매칭 · 구역 균형 선별
    const classified = await classifyImagesWithGemini(
      ai,
      geminiModel,
      effectiveSiteName,
      imageEntries,
      blogPhotoPlan
    );
    const selected = selectPortfolioPhotos(classified, blogPhotoPlan);

    console.log(
      `  - 사진 선별 결과: 커버 ${selected.cover ? 1 : 0}장 / 상세 ${selected.details.length}장 / 시공전 ${selected.befores.length}장 / 제외 ${selected.excludedCount}장 / 구역별 ${JSON.stringify(selected.zoneCounts)}`
    );

    if (!isManualOverride && selected.scopeMismatch) {
      deferToUnclassified({
        folderId: folder.id,
        folderName: maskedFolderName,
        code: 'CONTENT_PHOTO_MISMATCH',
        reason: `블로그 범위("${blogPhotoPlan?.expectedScope}")와 드라이브 사진 공간 불일치율 ${Math.round(selected.scopeMismatchRatio * 100)}% — 잘못된 드라이브 폴더 매칭 차단`,
        blogUrl: matchedBlogUrl,
        blogPublishedDate: effectivePublishedDate?.dateStr || null,
      });
      continue;
    }

    if (!isManualOverride && selected.misclassifiedHints.length > 0) {
      deferToUnclassified({
        folderId: folder.id,
        folderName: maskedFolderName,
        code: 'SUSPECTED_MISCLASSIFICATION',
        reason: `사진 내 간판·현장명 불일치 의심: ${selected.misclassifiedHints.join(' / ')}`,
        blogUrl: matchedBlogUrl,
        blogPublishedDate: effectivePublishedDate?.dateStr || null,
      });
      continue;
    }

    if (!selected.cover) {
      deferToUnclassified({
        folderId: folder.id,
        folderName: maskedFolderName,
        code: 'INSUFFICIENT_PHOTOS',
        reason: '대표 커버로 적합한 시공 완료(after_best) 사진이 없음',
        blogUrl: matchedBlogUrl,
        blogPublishedDate: effectivePublishedDate?.dateStr || null,
      });
      continue;
    }

    // 6) Gemini 콘텐츠 생성
    const { draft, extraMasked } = await generatePortfolioDraftWithGemini(ai, geminiModel, {
      maskedFolderName: effectiveSiteName,
      folderDate: fallbackYearMonth,
      selectedPhotos: selected,
      blogContent,
      manualInfo,
    });
    allMaskedForFolder.push(...extraMasked);

    const existingSyncedRecord = (state.syncedData.synced || []).find(
      (item) => item.folderId === folder.id && item.slug
    );
    const canOverwriteExisting = Boolean(forceResync && (targetFolderId || targetFolderName) && existingSyncedRecord);
    const baseSlug = buildSafeSlug(draft.slug, draft.completedDate, folder.id);
    const slug = canOverwriteExisting
      ? existingSyncedRecord.slug
      : ensureUniqueSlug(baseSlug, state.existingSlugs);
    const projectImageDir = path.join(IMAGES_BASE_DIR, slug);
    const projectMarkdownPath = path.join(PROJECTS_DIR, `${slug}.md`);

    // 7) 선별된 원본 사진 WebP 변환 저장 (최대 1600px, quality 80, EXIF 삭제)
    let coverImagePath = null;
    let coverAlt = null;
    const galleryItems = [];
    const beforeItems = [];

    if (!dryRun) {
      const versionSuffix = canOverwriteExisting
        ? `?v=${new Date().toISOString().replace(/\D/g, '').slice(0, 12)}`
        : '';
      if (canOverwriteExisting) {
        await fs.rm(projectImageDir, { recursive: true, force: true });
      }
      if (selected.cover) {
        const outPath = path.join(projectImageDir, 'cover.webp');
        await convertOriginalToWebp(selected.cover.originalBuffer, outPath);
        coverImagePath = `/images/projects/${slug}/cover.webp${versionSuffix}`;
        coverAlt = selected.cover.alt;
      }

      for (let idx = 0; idx < selected.details.length; idx += 1) {
        const item = selected.details[idx];
        const filename = `after-${String(idx + 1).padStart(2, '0')}.webp`;
        const outPath = path.join(projectImageDir, filename);
        await convertOriginalToWebp(item.originalBuffer, outPath);
        galleryItems.push({
          src: `/images/projects/${slug}/${filename}${versionSuffix}`,
          alt: item.alt,
          section: item.section || undefined,
        });
      }

      for (let idx = 0; idx < selected.befores.length; idx += 1) {
        const item = selected.befores[idx];
        const filename = `before-${String(idx + 1).padStart(2, '0')}.webp`;
        const outPath = path.join(projectImageDir, filename);
        await convertOriginalToWebp(item.originalBuffer, outPath, { studioGrade: false });
        beforeItems.push({
          src: `/images/projects/${slug}/${filename}${versionSuffix}`,
          alt: item.alt,
        });
      }

      const blogLinkItems = fetchedBlogPosts.map((p) => ({
        title: p.title,
        url: p.canonicalUrl,
      }));

      // 8) Markdown 생성 (일반 모드는 덮어쓰기 방지, FORCE_RESYNC 모드에서만 지정 현장 갱신 허용)
      const mdContent = renderProjectMarkdown({
        draft,
        order: nextOrder,
        folderId: folder.id,
        coverImagePath,
        coverAlt,
        galleryItems,
        beforeItems,
        blogUrl: matchedBlogUrl || undefined,
        blogUrls: blogLinkItems,
        blogMatched: Boolean(blogContent),
      });

      await fs.writeFile(projectMarkdownPath, mdContent, {
        encoding: 'utf8',
        flag: canOverwriteExisting ? 'w' : 'wx',
      });

      // 9) synced-folders.json 기록 갱신
      const newRecord = {
        folderId: folder.id,
        maskedFolderName: effectiveSiteName,
        slug,
        title: draft.title,
        markdownPath: `src/content/projects/${slug}.md`,
        blogMatched: Boolean(blogContent),
        blogUrl: matchedBlogUrl || null,
        blogUrls: blogLinkItems.map((b) => b.url),
        blogPublishedDate: effectivePublishedDate?.dateStr || manualInfo?.completedDate || null,
        manualOverride: isManualOverride,
        imageCounts: {
          cover: selected.cover ? 1 : 0,
          detail: galleryItems.length,
          before: beforeItems.length,
          excluded: selected.excludedCount,
        },
        syncedAt: new Date().toISOString(),
      };
      if (canOverwriteExisting) {
        const idx = state.syncedData.synced.findIndex((item) => item.folderId === folder.id);
        if (idx >= 0) state.syncedData.synced[idx] = newRecord;
        else state.syncedData.synced.push(newRecord);
      } else {
        state.syncedData.synced.push(newRecord);
      }

      await fs.writeFile(
        SYNCED_RECORD_PATH,
        `${JSON.stringify(state.syncedData, null, 2)}\n`,
        'utf8'
      );
    }

    nextOrder += 1;

    const projectReport = {
      folderId: folder.id,
      maskedFolderName: effectiveSiteName,
      slug,
      title: draft.title,
      markdownPath: `src/content/projects/${slug}.md`,
      photoCounts: {
        cover: selected.cover ? 1 : 0,
        detail: selected.details.length,
        before: selected.befores.length,
        excluded: selected.excludedCount,
        totalSelected: (selected.cover ? 1 : 0) + selected.details.length + selected.befores.length,
      },
      blogMatched: Boolean(blogContent),
      blogUrl: matchedBlogUrl || null,
      blogPublishedDate: effectivePublishedDate?.dateStr || manualInfo?.completedDate || null,
      blogMatchSource,
      reviewNote: isManualOverride
        ? blogContent
          ? 'info.txt 수동 오버라이드 + 블로그 매칭 (최종 검수 권장)'
          : 'info.txt 수동 오버라이드 - 초안 검수 필요'
        : `${targetYear}년 블로그 정상 매칭 (최종 검수 권장)`,
      maskedSummary: summarizeMaskedItems(allMaskedForFolder),
    };

    report.processed.push(projectReport);
    console.log(`  ✓ 완료: ${projectReport.markdownPath} (${projectReport.reviewNote})`);
  }

  await writeUnclassifiedReports({
    executedAt,
    targetYear,
    unclassifiedItems: report.unclassified,
    pendingPrFolderIds: [...pendingPrFolderIds],
    dryRun,
  });

  await writeReport(reportPath, report);
  console.log(
    `\n=== 동기화 완료: 신규 업로드 ${report.processed.length}건 / 비분류·보류 보고서 ${report.unclassified.length}건 ===`
  );
}

async function writeReport(reportPath, report) {
  await fs.writeFile(reportPath, `${JSON.stringify(report, null, 2)}\n`, 'utf8');
}

// ---------------------------------------------------------------------------
// 9. 로컬 자체 검증 모드 (--self-test: 자격증명 없이 핵심 로직 검증)
// ---------------------------------------------------------------------------

async function runSelfTest() {
  console.log('=== scripts/sync-drive.mjs 로컬 자체 검증 (--self-test) ===');

  // 1) 개인정보(동·호수) 마스킹 테스트
  const samples = [
    {
      input: '부산 해운대 센텀파크 101동 1203호 34평 미니멀 리모델링',
      mustNotInclude: ['101동', '1203호'],
      mustInclude: ['부산', '해운대', '센텀파크', '34평'],
    },
    {
      input: '사상구 감전동 OO아파트 105-804 전체 시공 (010-1234-5678)',
      mustNotInclude: ['105-804', '010-1234-5678'],
      mustInclude: ['사상구', '감전동', 'OO아파트'],
    },
    {
      input: '우동 마린시티 A동 2402호 2026-12 완공 32-34평 051-311-0141',
      mustNotInclude: ['2402호', 'A동'],
      mustInclude: ['우동', '마린시티', '2026-12', '32-34평', '051-311-0141'],
    },
    {
      input: '24.13 신평한성기린2동508호',
      mustNotInclude: ['2동', '508호'],
      mustInclude: ['신평한성기린'],
    },
  ];

  for (const s of samples) {
    const { cleaned, maskedItems } = maskPersonalInfo(s.input);
    for (const forbidden of s.mustNotInclude) {
      if (cleaned.includes(forbidden)) {
        throw new Error(`마스킹 누락: "${forbidden}"가 결과에 남아있음 -> "${cleaned}"`);
      }
    }
    for (const expected of s.mustInclude) {
      if (!cleaned.includes(expected)) {
        throw new Error(`오탐 제거: "${expected}"가 결과에서 사라짐 -> "${cleaned}"`);
      }
    }
    console.log(`  ✓ 마스킹 통과: "${cleaned}" (${summarizeMaskedItems(maskedItems)})`);
  }

  // 2-1) 폴더명 유사도 매칭 테스트 (일부 키워드/공백 차이 포함)
  const fakeFolders = [
    { id: 'f1', name: '2026_부산 해운대 센텀파크 101동 1203호 34평' },
    { id: 'f2', name: '김해 장유 상가 현대보닥월 시공' },
  ];
  const folderMatch = findBestMatchingFolder('센텀파크 34평', fakeFolders);
  if (!folderMatch || folderMatch.folder.id !== 'f1') {
    throw new Error(`폴더명 유사도 매칭 실패: ${JSON.stringify(folderMatch)}`);
  }
  console.log(`  ✓ 폴더명 유사도 매칭 통과: "${maskPersonalInfo(folderMatch.folder.name).cleaned}" (유사도 ${folderMatch.score})`);

  // 2) RSS 유사도 매칭 테스트
  const fakePosts = [
    {
      title: '해운대 센텀파크 34평 무몰딩 히든도어 미니멀 인테리어 후기',
      link: 'https://blog.naver.com/woojin0141/223000000001',
      description: '부산 해운대 센텀파크 34평 현대리바트 주방 시공 완료',
    },
    {
      title: '김해 장유 상가 현대보닥월 준불연 벽면재 시공',
      link: 'https://blog.naver.com/woojin0141/223000000002',
      description: '경남 김해 오피스 인테리어',
    },
  ];
  const matched = findBestMatchingBlogPost('부산 해운대 센텀파크 34평 리모델링', fakePosts);
  if (!matched || matched.post.link !== fakePosts[0].link) {
    throw new Error('RSS 유사도 매칭 실패');
  }
  console.log(`  ✓ RSS 매칭 통과: "${matched.post.title}" (유사도 ${matched.score})`);

  // 3) 모바일 블로그 URL 변환 테스트
  const mobileUrl = toMobileNaverBlogUrl('https://blog.naver.com/woojin0141/223000000001');
  if (mobileUrl !== 'https://m.blog.naver.com/woojin0141/223000000001') {
    throw new Error(`모바일 URL 변환 실패: ${mobileUrl}`);
  }
  console.log(`  ✓ 모바일 URL 변환 통과: ${mobileUrl}`);

  // 4) sharp WebP 변환 및 EXIF 메타데이터 삭제 테스트 (메모리 내 테스트 이미지)
  const sampleBuf = await sharp({
    create: { width: 2000, height: 1200, channels: 3, background: { r: 22, g: 32, b: 50 } },
  })
    .jpeg()
    .toBuffer();

  const webpBuf = await sharp(sampleBuf)
    .rotate()
    .resize({ width: 1600, withoutEnlargement: true })
    .webp({ quality: 80 })
    .toBuffer();
  const meta = await sharp(webpBuf).metadata();
  if (meta.format !== 'webp' || meta.width !== 1600 || meta.exif) {
    throw new Error(`sharp WebP/리사이즈/EXIF 삭제 검증 실패: ${JSON.stringify(meta)}`);
  }
  console.log(`  ✓ sharp WebP 변환 통과: format=${meta.format}, width=${meta.width}, exif=${Boolean(meta.exif)}`);

  // 5) Markdown 출력 포맷 테스트
  const md = renderProjectMarkdown({
    draft: {
      slug: 'busan-centum-34py',
      title: '부산 해운대 센텀파크 34평 미니멀 리모델링',
      category: '주거 리모델링',
      location: '부산광역시 해운대구',
      area: '112㎡ (34평형)',
      duration: '4주',
      completedDate: '2026-12',
      scope: '전체 리모델링',
      summary: '무몰딩과 히든도어로 완성한 해운대 34평 미니멀 주거 리모델링입니다.',
      highlights: ['무몰딩 천장 시공', '9mm 문선 및 히든도어'],
      materials: ['현대리바트 주방', 'LX 디아망 벽지'],
      overview: '현장 개요 테스트입니다.',
      keyPoints: ['**미니멀 마감**: 깔끔한 직선 라인을 구현했습니다.'],
      result: '성공적으로 준공했습니다.',
    },
    order: 4,
    folderId: 'test-folder-id',
    coverImagePath: '/images/projects/busan-centum-34py/cover.webp',
    coverAlt: '거실 시공 완료 전경',
    galleryItems: [{ src: '/images/projects/busan-centum-34py/after-01.webp', alt: '주방 마감 컷' }],
    beforeItems: [{ src: '/images/projects/busan-centum-34py/before-01.webp', alt: '시공 전 거실' }],
    blogUrl: 'https://blog.naver.com/woojin0141/223000000001',
    blogMatched: true,
  });

  if (
    !md.includes('driveFolderId: "test-folder-id"') ||
    !md.includes('| 시공 지역 | 부산광역시 해운대구 |') ||
    !md.includes('- **미니멀 마감**:') ||
    md.includes('- *미니멀 마감**:')
  ) {
    throw new Error(`Markdown 렌더링 형식 검증 실패:\n${md}`);
  }
  console.log('  ✓ Markdown 스키마·표·볼드 문법 렌더링 통과');

  // 6) 네이버 블로그 작성일 파싱 및 2026년 필터 검증
  const refNow = new Date('2026-12-18T10:00:00+09:00');
  const dRss2026 = parseBlogPublishedDate('Wed, 15 Apr 2026 10:00:00 +0900', refNow);
  const dKo2025 = parseBlogPublishedDate('2025. 11. 2. 18:20', refNow);
  const dRel = parseBlogPublishedDate('3시간 전', refNow);
  if (
    dRss2026?.year !== 2026 ||
    dRss2026?.yearMonth !== '2026-04' ||
    dKo2025?.year !== 2025 ||
    dKo2025?.dateStr !== '2025-11-02' ||
    dRel?.year !== 2026
  ) {
    throw new Error(
      `블로그 작성일 파싱 검증 실패: ${JSON.stringify({ dRss2026, dKo2025, dRel })}`
    );
  }
  console.log('  ✓ 네이버 블로그 작성일 파싱(2026년 필터 기준) 통과');

  // 7) 비분류·오분류 보고서 렌더링 검증
  const reportMd = renderUnclassifiedReportMarkdown({
    executedAt: '2026-12-18T00:00:00.000Z',
    targetYear: 2026,
    unclassifiedItems: [
      {
        folderId: 'folder-old',
        folderName: '시립미술관',
        code: 'SUSPECTED_MISCLASSIFICATION',
        reason: '사진 내 간판(부산현대미술관)과 폴더명 불일치',
      },
    ],
    pendingPrFolderIds: ['folder-pending-1'],
  });
  if (
    !reportMd.includes('SUSPECTED_MISCLASSIFICATION') ||
    !reportMd.includes('시립미술관') ||
    !reportMd.includes('Open PR 폴더 수')
  ) {
    throw new Error('비분류 보고서 렌더링 검증 실패');
  }
  console.log('  ✓ 비분류·오분류 보고서 렌더링 통과');

  // 8) info.txt 수동 오버라이드 파싱 검증
  const parsedInfo = parseInfoTxt(`
# 보류 현장 수동 메타데이터
현장명: 부산현대미술관 101동 전시실 환경개선
카테고리: 공공기관
지역: 부산광역시 사하구
평형: 220㎡ (66평형)
시공범위: 전시실 벽면 준불연 보닥월 및 바닥 시공
준공일: 2026-09
주요자재: 준불연 현대보닥월, 상업용 데코타일
블로그URL: https://blog.naver.com/woojin0141/224000000001
`);
  if (
    !parsedInfo.hasValidData ||
    parsedInfo.meta.title.includes('101동') ||
    parsedInfo.meta.category !== '관공서·공공기관' ||
    parsedInfo.meta.area !== '220㎡ (66평형)' ||
    parsedInfo.meta.completedDate !== '2026-09' ||
    parsedInfo.meta.materials.length !== 2 ||
    !parsedInfo.meta.blogUrl.includes('blog.naver.com')
  ) {
    throw new Error(`info.txt 파싱 검증 실패: ${JSON.stringify(parsedInfo)}`);
  }
  console.log('  ✓ info.txt 수동 오버라이드 파싱 및 마스킹 통과');

  // 9) v2 복수 블로그 URL 파싱 & 날짜 접두사 폴더 연작 매칭 테스트
  const multiUrls = extractAllNaverBlogUrls(
    'https://blog.naver.com/woojin0141?Redirect=Log&logNo=224399764429&from=postView, https://m.blog.naver.com/woojin0141/224401837010'
  );
  if (
    multiUrls.length !== 2 ||
    multiUrls[0] !== 'https://blog.naver.com/woojin0141/224399764429' ||
    multiUrls[1] !== 'https://blog.naver.com/woojin0141/224401837010'
  ) {
    throw new Error(`복수 블로그 URL 정규화 실패: ${JSON.stringify(multiUrls)}`);
  }
  const seriesPosts = [
    {
      title: '600각포세린 타일과 모자이크의 조합, 정관파스텔라 타운하우스 욕실 인테리어',
      link: 'https://blog.naver.com/woojin0141/224399764429',
      description: '기장 정관파스텔라 3층 자녀 욕실 모자이크 타일',
      publishedDate: { year: 2026, dateStr: '2026-09-03' },
    },
    {
      title: '기장 정관파스텔라 타운하우스 블랙욕실 인테리어 (조적욕조, 매립수전, 타일세면대)',
      link: 'https://blog.naver.com/woojin0141/224401837010',
      description: '기장 정관파스텔라 2층 블랙 욕실',
      publishedDate: { year: 2026, dateStr: '2026-09-05' },
    },
    {
      title: '부산 해운대 센텀파크 34평 거실 리모델링',
      link: 'https://blog.naver.com/woojin0141/224999999999',
      description: '해운대 전체 리모델링',
      publishedDate: { year: 2026, dateStr: '2026-10-01' },
    },
  ];
  const matchedSeries = findMatchingBlogPosts('26.07 정관파스텔라 욕실3개소', seriesPosts, {
    targetYear: 2026,
  });
  if (
    matchedSeries.length !== 2 ||
    matchedSeries[0].post.link !== seriesPosts[0].link ||
    matchedSeries[1].post.link !== seriesPosts[1].link
  ) {
    throw new Error(`날짜 접두사 연작 다중 매칭 실패: ${JSON.stringify(matchedSeries)}`);
  }
  console.log(`  ✓ v2 복수 URL 정규화 및 날짜 접두사 연작 매칭 통과 (${matchedSeries.length}편)`);

  // 10) v2 구역 균형 + 구도 중복 방지 + 보양비닐 감점 + 범위 불일치 차단 테스트
  const mockPlan = {
    expectedScope: '욕실 전용',
    zones: [
      {
        zoneId: '3f-mosaic',
        sectionTitle: '01. 3층 자녀 욕실',
        visualCues: ['노랑 모자이크', '하늘색 맞춤장', '아치형 거울'],
        targetCount: 4,
      },
      {
        zoneId: '2f-black',
        sectionTitle: '02. 2층 블랙 욕실',
        visualCues: ['조적욕조', '타일세면대', '블랙변기', '삼각형수납장'],
        targetCount: 4,
      },
    ],
  };
  const mockClassified = [
    // 2층 세면대 사진 5장 (일부는 보호비닐 있음) — 구버전이면 이게 전부 뽑혀버림!
    { id: 'b1', category: 'after_best', score: 9.5, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['타일세면대'], shotType: '세면대·거울', hasProtectiveWrapOrDust: true, matchesBlogScope: true, isCoverCandidate: false, alt: '비닐 낀 세면대' },
    { id: 'b2', category: 'after_best', score: 9.0, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['타일세면대', '조적욕조'], shotType: '전경', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: true, alt: '깨끗한 2층 전경' },
    { id: 'b3', category: 'after_best', score: 8.8, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['타일세면대'], shotType: '세면대·거울', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '2층 세면대 1' },
    { id: 'b4', category: 'after_best', score: 8.7, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['타일세면대'], shotType: '세면대·거울', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '2층 세면대 2' },
    { id: 'b5', category: 'after_best', score: 8.6, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['타일세면대'], shotType: '세면대·거울', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '2층 세면대 3' },
    { id: 'b6', category: 'after_best', score: 8.2, space: '욕실', matchedZone: '2f-black', matchedFeatures: ['블랙변기', '삼각형수납장'], shotType: '변기·수납장', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '2층 블랙변기·삼각형장' },
    // 3층 모자이크·하늘색장 사진 3장 (점수가 살짝 낮아도 균형 선별되어야 함!)
    { id: 'm1', category: 'after_best', score: 8.1, space: '욕실', matchedZone: '3f-mosaic', matchedFeatures: ['노랑 모자이크', '아치형 거울'], shotType: '전경', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '3층 모자이크 전경' },
    { id: 'm2', category: 'after_best', score: 8.0, space: '욕실', matchedZone: '3f-mosaic', matchedFeatures: ['하늘색 맞춤장'], shotType: '변기·수납장', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '3층 하늘색 수납장' },
    { id: 'm3', category: 'after_best', score: 7.9, space: '욕실', matchedZone: '3f-mosaic', matchedFeatures: ['노랑 모자이크'], shotType: '샤워·욕조', hasProtectiveWrapOrDust: false, matchesBlogScope: true, isCoverCandidate: false, alt: '3층 욕조' },
  ];
  const sel = selectPortfolioPhotos(mockClassified, mockPlan);
  const pickedIds = sel.details.map((d) => d.id);
  if (
    sel.cover?.id !== 'b2' ||
    !pickedIds.includes('m1') ||
    !pickedIds.includes('m2') ||
    !pickedIds.includes('b6') ||
    sel.details[0]?.section !== '01. 3층 자녀 욕실'
  ) {
    throw new Error(`v2 구역 균형 선별 실패: cover=${sel.cover?.id}, details=${JSON.stringify(pickedIds)}`);
  }
  const mismatchCheck = selectPortfolioPhotos(
    [
      { id: 'x1', category: 'after_best', score: 9, space: '거실', matchesBlogScope: false, isCoverCandidate: false },
      { id: 'x2', category: 'after_best', score: 9, space: '주방', matchesBlogScope: false, isCoverCandidate: false },
      { id: 'x3', category: 'after_best', score: 9, space: '침실', matchesBlogScope: false, isCoverCandidate: false },
      { id: 'x4', category: 'after_best', score: 8, space: '욕실', matchesBlogScope: true, isCoverCandidate: true },
    ],
    mockPlan
  );
  if (!mismatchCheck.scopeMismatch) {
    throw new Error('v2 블로그 범위·사진 불일치 차단 검증 실패');
  }
  console.log('  ✓ v2 구역 균형 선별·구도 중복 제한·보양 감점·범위 불일치 차단 통과');

  // 11) v4.0 공통 품질 게이트: 동·호수 마스킹 + 7대 오타 자동 정규화 + GEO 요약/스펙 표 검증
  const qgMd = renderProjectMarkdown({
    draft: {
      slug: 'test-quality-gate-34py',
      title: '명지 101동 1203호 펜트리장·힘펠 휴젠트·실링펜 리모델링',
      category: '주거 리모델링',
      location: '부산광역시 강서구',
      area: '112㎡ (34평형)',
      duration: '4주',
      completedDate: '2026-12',
      scope: '전체 리모델링',
      summary: '깜뽀르떼 싱크볼과 아메리칸스텐다드 도기, LG하우시스 벽지, 현대엘엔씨 보닥필름을 적용한 명지 34평 시공 사례입니다.',
      highlights: ['펜트리장 맞춤 시공', '힘펠 휴젠트 설치'],
      materials: ['LG하우시스 디아망', '현대엘엔씨 보닥필름', '아메리칸스텐다드 도기'],
      overview: '동래점 쇼룸이 아닌 사상구 직영 매장에서 상담 후 캄포르떼 싱크볼과 실링펜을 시공했습니다.',
      keyPoints: ['**욕실**: 아메리칸스텐다드와 힘펠 휴젠트로 쾌적하게 마감했습니다.'],
      result: '명지아파트인테리어 기준에 맞춰 준공했습니다.',
    },
    order: 99,
    folderId: 'test-qg-folder',
    coverImagePath: '/images/projects/test-quality-gate-34py/cover.webp',
    coverAlt: '펜트리장과 실링펜 마감 컷',
    galleryItems: [],
    beforeItems: [],
    blogUrl: 'https://blog.naver.com/woojin0141/224000000099',
    blogMatched: true,
  });

  for (const forbidden of ['101동', '1203호', '펜트리', '휴젠트', '깜뽀르떼', '캄포르떼', '실링펜', '아메리칸스텐다드', 'LG하우시스', '현대엘엔씨', '동래점']) {
    if (qgMd.includes(forbidden)) {
      throw new Error(`v4.0 품질 게이트 정규화 실패 — 금지 문자열 잔존: ${forbidden}`);
    }
  }
  for (const expected of ['팬트리장', '힘펠 휴젠뜨', '깜포르테', '실링팬', '아메리칸스탠다드', 'LX하우시스', '현대L&C', '명지아파트인테리어', '## 시공 스펙 요약']) {
    if (!qgMd.includes(expected)) {
      throw new Error(`v4.0 품질 게이트 정규화 실패 — 표준어 누락: ${expected}`);
    }
  }
  const badCheck = validateGeoProjectMarkdown('---\nsummary: "짧음"\n---\n본문만 있음', { summary: '짧음' });
  if (badCheck.ok || badCheck.errors.length < 2) {
    throw new Error(`v4.0 GEO 필수 검증 차단 실패: ${JSON.stringify(badCheck)}`);
  }
  console.log('  ✓ v4.0 공통 품질 게이트 (동·호수 마스킹 + 7대 오타 정규화 + GEO 스펙 표 검증) 통과');

  console.log('=== 모든 자체 검증 항목 통과! ===');
}

// 직접 실행 시 진입점
if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  if (process.argv.includes('--self-test')) {
    runSelfTest().catch((err) => {
      console.error('[자체 검증 실패]', err);
      process.exit(1);
    });
  } else {
    runSyncPipeline().catch((err) => {
      console.error('[동기화 오류]', err);
      process.exit(1);
    });
  }
}
