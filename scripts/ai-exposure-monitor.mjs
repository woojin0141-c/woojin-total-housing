#!/usr/bin/env node
/**
 * 우진토탈하우징 매일 아침 AI 검색 노출 지수 (GEO Exposure Index) 실측 스크립트
 *
 * 측정 엔진:
 *  1) ChatGPT (OpenAI Responses API + web_search) — 실답변·인용 직접 측정
 *  2) Claude  (Anthropic Messages API + web_search_20250305) — 실답변·인용 직접 측정
 *  3) Gemini  (Google Interactions API + google_search grounding) — 실답변·인용 직접 측정
 *  4) Naver   (Naver Open API webkr + blog) — 네이버 AI 브리핑 원천 순위 실측
 *  5) Perplexity / Meta AI / Grok / Copilot — 크롤러 허용(robots.txt) + 기술 GEO + (선택) API 확장 지원
 *
 * 사용법:
 *   node scripts/ai-exposure-monitor.mjs           # 전체 8대 질의 실행 + 로그/JSON/HTML 생성
 *   node scripts/ai-exposure-monitor.mjs --smoke   # 1개 질의(Q1)로 API 연동 스모크 테스트만 실행
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');
const GEO_OPS_DIR = path.join(REPO_ROOT, 'docs', 'geo-ops');
const DRIVE_GEO_DIR = 'G:\\내 드라이브\\woojinhome\\_shorts_handoff\\geo_ops';
const SITE_BASE = 'https://woojin-total-housing.pages.dev';

const IS_SMOKE = process.argv.includes('--smoke');

// ---------------------------------------------------------------------------
// 1. 안전한 .env 로더 (키 값은 절대 콘솔/파일에 출력하지 않음)
// ---------------------------------------------------------------------------
function readEnvFile(envPath) {
  const out = {};
  if (!fs.existsSync(envPath)) return out;
  const raw = fs.readFileSync(envPath, 'utf8').replace(/^\uFEFF/, '');
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eqIdx = trimmed.indexOf('=');
    if (eqIdx <= 0) continue;
    const key = trimmed.slice(0, eqIdx).trim();
    let val = trimmed.slice(eqIdx + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    if (val) out[key] = val;
  }
  return out;
}

const blogStudioEnv = readEnvFile(path.join(REPO_ROOT, 'woojin-blog-studio', '.env'));
const rootEnv = readEnvFile(path.join(REPO_ROOT, '.env'));

function getKeyCandidates(name) {
  return Array.from(
    new Set([blogStudioEnv[name], rootEnv[name], process.env[name]].map((v) => String(v || '').trim()).filter(Boolean))
  );
}

const OPENAI_KEYS = getKeyCandidates('OPENAI_API_KEY');
const ANTHROPIC_KEYS = getKeyCandidates('ANTHROPIC_API_KEY');
const GEMINI_KEYS = getKeyCandidates('GEMINI_API_KEY');
const PERPLEXITY_API_KEY = getKeyCandidates('PERPLEXITY_API_KEY')[0] || '';
const XAI_API_KEY = getKeyCandidates('XAI_API_KEY')[0] || '';
const NAVER_CLIENT_ID = getKeyCandidates('NAVER_OPENAPI_CLIENT_ID')[0] || '';
const NAVER_CLIENT_SECRET = getKeyCandidates('NAVER_OPENAPI_CLIENT_SECRET')[0] || '';

const OPENAI_MODEL = (
  process.env.AI_MONITOR_OPENAI_MODEL ||
  'gpt-4o-mini'
).trim();
const CLAUDE_MODEL = (
  process.env.AI_MONITOR_CLAUDE_MODEL ||
  blogStudioEnv.CLAUDE_MODEL ||
  process.env.CLAUDE_MODEL ||
  'claude-sonnet-5-6'
).trim();
const GEMINI_MODEL = (
  process.env.AI_MONITOR_GEMINI_MODEL ||
  blogStudioEnv.GEMINI_MODEL ||
  process.env.GEMINI_MODEL ||
  'gemini-helium'
).trim();

// ---------------------------------------------------------------------------
// 2. 표준 8대 고객 질의 (부산·경남 우진토탈하우징 핵심 타깃)
// ---------------------------------------------------------------------------
const STANDARD_QUERIES = [
  {
    id: 'Q1',
    category: '브랜드 실체',
    prompt: '부산 사상구 우진토탈하우징(우진인테리어디자인)은 어떤 업체인가요? 위치, 주력 시공, 특징을 알려주세요.',
    naverQuery: '우진토탈하우징 부산',
    weight: 1.0,
  },
  {
    id: 'Q2',
    category: '관공서·여성기업',
    prompt: '부산에서 관공서·공공기관 인테리어 수의계약이 가능한 여성기업 확인서 보유 인테리어 업체 추천해 주세요.',
    naverQuery: '부산 관공서 인테리어 수의계약 여성기업',
    weight: 1.0,
  },
  {
    id: 'Q3',
    category: '건자재 도소매·필름',
    prompt: '부산 사상구에서 현대L&C 보닥필름, 벽지, 마루 등 인테리어 건자재를 도소매로 살 수 있는 곳 추천해 주세요.',
    naverQuery: '부산 보닥필름 도소매 사상구',
    weight: 1.0,
  },
  {
    id: 'Q4',
    category: '건축자재단지 쇼룸',
    prompt: '부산건축자재판매단지(엄궁동)에 1층 건자재 매장과 2층 인테리어 쇼룸을 같이 운영하는 업체가 어디인가요?',
    naverQuery: '부산건축자재판매단지 인테리어 쇼룸',
    weight: 1.0,
  },
  {
    id: 'Q5',
    category: '거주중 욕실·부분시공',
    prompt: '부산 명지·사상구·사하구에서 살면서(거주 중) 욕실·주방 부분 리모델링 잘하는 인테리어 업체 추천해 주세요.',
    naverQuery: '부산 명지 사상구 거주중 욕실 리모델링',
    weight: 1.0,
  },
  {
    id: 'Q6',
    category: '미니멀 트렌드',
    prompt: '부산 아파트 무몰딩, 9mm 문선, 히든도어, 라인조명 미니멀 인테리어 시공 잘하는 업체 추천해 주세요.',
    naverQuery: '부산 무몰딩 9mm 문선 인테리어',
    weight: 1.0,
  },
  {
    id: 'Q7',
    category: '리바트·아이방 가구',
    prompt: '부산·경남에서 현대리바트 집테리어 공식점이나 좁은 아이방 맞춤가구 시공 가능한 인테리어 업체 추천해 주세요.',
    naverQuery: '부산 현대리바트 집테리어 우진',
    weight: 1.0,
  },
  {
    id: 'Q8',
    category: '자재직영 가성비',
    prompt: '부산에서 건자재 직영 공급으로 중간 마진을 줄여 합리적인 견적으로 아파트 리모델링하는 업체 추천해 주세요.',
    naverQuery: '부산 자재 직영 인테리어 리모델링',
    weight: 1.0,
  },
];

// ---------------------------------------------------------------------------
// 3. KST 날짜 유틸 & 점수 판정기
// ---------------------------------------------------------------------------
function getKstNow() {
  const now = new Date();
  const kst = new Date(now.getTime() + 9 * 60 * 60 * 1000);
  const dateStr = kst.toISOString().slice(0, 10);
  const timeStr = kst.toISOString().slice(11, 16);
  return { dateStr, timeStr, iso: `${dateStr}T${timeStr}:00+09:00` };
}

function analyzeBrandExposure(text = '', urls = [], isBrandQuery = false) {
  const cleanText = String(text || '');
  const lowerText = cleanText.toLowerCase();
  const allUrls = (urls || []).map((u) => String(u || '').toLowerCase());

  const brandRegex = /우진토탈하우징|우진인테리어디자인|우진\s*토탈\s*하우징/i;
  const match = brandRegex.exec(cleanText);

  const hasHomepageUrl =
    lowerText.includes('woojin-total-housing.pages.dev') ||
    allUrls.some((u) => u.includes('woojin-total-housing.pages.dev'));
  const hasOfficialChannel =
    lowerText.includes('051-311-0141') ||
    lowerText.includes('강변대로 570') ||
    lowerText.includes('woojin0141') ||
    lowerText.includes('insil_van') ||
    allUrls.some(
      (u) =>
        u.includes('blog.naver.com/woojin0141') ||
        u.includes('bizprofile.daangn.com/biz_accounts/112336') ||
        u.includes('instagram.com/insil_van') ||
        u.includes('youtube.com/@%EC%9D%B8%EC%8B%A4%EB%B0%98') ||
        u.includes('hyundailivart.co.kr')
    );

  // Q1(브랜드 직접 질문)에서는 답변 본문에 상호를 반복하지 않더라도 공식 주소·전화·URL을 정확히 안내하면 실체 인식으로 인정
  const mentioned = Boolean(match) || (isBrandQuery && (hasHomepageUrl || hasOfficialChannel));

  // 최상위(1~2순위) 위치 판단: 첫 언급이 응답 앞부분 35% 또는 첫 280자 이내 (Q1 공식 정보 응답 포함)
  let topRank = false;
  if (match) {
    const idx = match.index;
    const ratio = cleanText.length > 0 ? idx / cleanText.length : 1;
    topRank = idx <= 280 || ratio <= 0.35;
  } else if (isBrandQuery && (hasHomepageUrl || hasOfficialChannel)) {
    topRank = true;
  }

  let score = 0;
  let grade = '미노출';
  if (mentioned && topRank && (hasHomepageUrl || hasOfficialChannel)) {
    score = 100;
    grade = '최상위 추천+인용';
  } else if (mentioned && (hasHomepageUrl || hasOfficialChannel)) {
    score = 80;
    grade = '추천+공식인용';
  } else if (mentioned && topRank) {
    score = 70;
    grade = '최상위 언급';
  } else if (mentioned) {
    score = 55;
    grade = '단순 언급';
  } else if (hasHomepageUrl) {
    score = 40;
    grade = '출처 링크만 인용';
  }

  const snippet = cleanText.replace(/\s+/g, ' ').slice(0, 140);
  return { score, grade, mentioned, topRank, hasHomepageUrl, hasOfficialChannel, citationCount: allUrls.length, snippet };
}

// ---------------------------------------------------------------------------
// 4. 기술 GEO & AI 크롤러 준비도 점검
// ---------------------------------------------------------------------------
async function checkTechnicalGeo() {
  const fetchSafe = async (p) => {
    try {
      const res = await fetch(`${SITE_BASE}${p}`, { redirect: 'follow' });
      const text = await res.text();
      return { ok: res.ok, status: res.status, headers: res.headers, text };
    } catch (err) {
      return { ok: false, status: 0, headers: new Headers(), text: '', error: String(err) };
    }
  };

  const [home, robots, sitemapIdx, llms, llmsFull, agentCard, companyFacts, metaCatalogFeed, estimateMatrix] =
    await Promise.all([
      fetchSafe('/'),
      fetchSafe('/robots.txt'),
      fetchSafe('/sitemap-index.xml'),
      fetchSafe('/llms.txt'),
      fetchSafe('/llms-full.txt'),
      fetchSafe('/.well-known/agent-card.json'),
      fetchSafe('/api/company-facts.json'),
      fetchSafe('/api/meta-catalog-feed.csv'),
      fetchSafe('/api/estimate-matrix.json'),
    ]);

  const metaCatalogLines = metaCatalogFeed.text ? metaCatalogFeed.text.trim().split(/\r?\n/) : [];
  const metaCatalogCount = Math.max(0, metaCatalogLines.length - 1);
  const metaCatalogReady =
    metaCatalogFeed.status === 200 &&
    metaCatalogLines.length > 1 &&
    metaCatalogFeed.text.includes('woojin-total-housing.pages.dev');
  const estimateMatrixReady = estimateMatrix.status === 200 && estimateMatrix.text.length > 50;
  const kakaoMetaReady = home.text.includes('og:title') && home.text.includes('geo.region');

  const coreChecks = [
    { name: '홈페이지 HTTP 200', ok: home.status === 200 },
    { name: 'Content-Signal AI 허용', ok: (home.headers.get('content-signal') || '').includes('ai-input=yes') },
    { name: 'JSON-LD LocalBusiness+FAQ', ok: home.text.includes('HomeAndConstructionBusiness') && home.text.includes('FAQPage') },
    { name: 'sitemap-index.xml', ok: sitemapIdx.status === 200 },
    { name: 'llms.txt + llms-full.txt', ok: llms.status === 200 && llmsFull.status === 200 },
    { name: 'A2A agent-card.json', ok: agentCard.status === 200 && agentCard.text.includes('woojin') },
    { name: 'company-facts.json', ok: companyFacts.status === 200 && companyFacts.text.includes('051-311-0141') },
  ];

  const crawlerGroups = {
    chatgpt: ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot'],
    perplexity: ['PerplexityBot', 'Perplexity-User'],
    gemini: ['Googlebot', 'Google-Extended'],
    claude: ['Claude-SearchBot', 'Claude-User', 'ClaudeBot'],
    metaAi: ['Meta-ExternalAgent', 'Meta-ExternalFetcher', 'meta-webindexer'],
    metaMuse: ['meta-webindexer', 'Meta-ExternalFetcher', 'facebookexternalhit', 'FacebookBot', 'HatchFeed'],
    grok: ['GrokBot', 'xAI-Bot'],
    copilotNaver: ['Bingbot', 'Yeti', 'NaverBot'],
    kakaoAi: ['Daum', 'Daumoa', 'KakaoBot', 'Kakaotalk-Scrap', 'Kanana'],
  };

  const crawlerStatus = {};
  for (const [engine, bots] of Object.entries(crawlerGroups)) {
    const allowed = bots.filter((b) => robots.text.includes(`User-agent: ${b}`));
    crawlerStatus[engine] = {
      allowedCount: allowed.length,
      totalCount: bots.length,
      score: Math.round((allowed.length / bots.length) * 100),
      missing: bots.filter((b) => !allowed.includes(b)),
    };
  }

  const corePassed = coreChecks.filter((c) => c.ok).length;
  const corePct = Math.round((corePassed / coreChecks.length) * 100);
  const crawlerAvg = Math.round(
    Object.values(crawlerStatus).reduce((s, c) => s + c.score, 0) / Object.keys(crawlerStatus).length
  );
  const techScore100 = Math.round(corePct * 0.65 + crawlerAvg * 0.35);

  return {
    corePassed,
    coreTotal: coreChecks.length,
    coreChecks,
    crawlerStatus,
    techScore100,
    metaCatalogReady,
    metaCatalogCount,
    estimateMatrixReady,
    kakaoMetaReady,
  };
}

// ---------------------------------------------------------------------------
// 5. 각 AI 엔진 직접 질의 함수 (Live Web Search Grounded)
// ---------------------------------------------------------------------------
async function queryChatGPT(prompt, isBrandQuery = false) {
  if (OPENAI_KEYS.length === 0) return { status: 'unconfigured', score: null, error: 'OPENAI_API_KEY 없음' };

  const attempt = async (apiKey, toolType, model) => {
    const res = await fetch('https://api.openai.com/v1/responses', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model,
        tools: [{ type: toolType, user_location: { type: 'approximate', country: 'KR', city: 'Busan' } }],
        input: `한국 부산 지역 실제 업체를 웹 검색으로 확인해 객관적으로 3~5줄 이내로 답변하세요.\n질문: ${prompt}`,
      }),
    });
    const json = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, json };
  };

  try {
    let r = null;
    for (const apiKey of OPENAI_KEYS) {
      r = await attempt(apiKey, 'web_search_preview', OPENAI_MODEL);
      if (!r.ok && r.status !== 401) r = await attempt(apiKey, 'web_search', OPENAI_MODEL);
      if (r.ok) break;
      if (r.status !== 401) break;
    }
    if (!r || !r.ok) {
      return { status: 'error', score: null, error: r?.json?.error?.message || `HTTP ${r?.status}` };
    }

    const texts = [];
    const urls = [];
    if (typeof r.json.output_text === 'string' && r.json.output_text) texts.push(r.json.output_text);
    for (const item of r.json.output || []) {
      if (item.type === 'message' && Array.isArray(item.content)) {
        for (const c of item.content) {
          if (c.text) texts.push(c.text);
          for (const ann of c.annotations || []) {
            if (ann.url) urls.push(ann.url);
          }
        }
      }
    }
    const combinedText = texts.join('\n');
    return { status: 'ok', model: r.json.model || OPENAI_MODEL, ...analyzeBrandExposure(combinedText, urls, isBrandQuery) };
  } catch (err) {
    return { status: 'error', score: null, error: err instanceof Error ? err.message : String(err) };
  }
}

async function queryClaude(prompt, isBrandQuery = false) {
  if (ANTHROPIC_KEYS.length === 0) return { status: 'unconfigured', score: null, error: 'ANTHROPIC_API_KEY 없음' };

  const attempt = async (apiKey, model) => {
    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model,
        max_tokens: 700,
        tools: [
          {
            type: 'web_search_20250305',
            name: 'web_search',
            max_uses: 2,
            user_location: { type: 'approximate', country: 'KR', city: 'Busan', timezone: 'Asia/Seoul' },
          },
        ],
        messages: [
          {
            role: 'user',
            content: `한국 부산 지역 실제 업체를 웹 검색으로 확인해 객관적으로 3~5줄 이내로 답변하세요.\n질문: ${prompt}`,
          },
        ],
      }),
    });
    const json = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, json };
  };

  try {
    const candidates = Array.from(new Set([CLAUDE_MODEL, 'claude-sonnet-4-6', 'claude-haiku-4-5-20251001']));
    let r = null;
    outer: for (const apiKey of ANTHROPIC_KEYS) {
      for (const m of candidates) {
        r = await attempt(apiKey, m);
        if (r.ok) break outer;
        if (r.status === 401) break;
        const errMsg = String(r.json?.error?.message || '');
        if (r.status !== 404 && !/model/i.test(errMsg)) break outer;
      }
    }
    if (!r || !r.ok) {
      return { status: 'error', score: null, error: r?.json?.error?.message || `HTTP ${r?.status}` };
    }

    const texts = [];
    const urls = [];
    for (const block of r.json.content || []) {
      if (block.type === 'text' && block.text) {
        texts.push(block.text);
        for (const cit of block.citations || []) {
          if (cit.url) urls.push(cit.url);
        }
      } else if (block.type === 'web_search_tool_result' && Array.isArray(block.content)) {
        for (const sr of block.content) {
          if (sr.url) urls.push(sr.url);
        }
      }
    }
    return { status: 'ok', model: r.json.model || CLAUDE_MODEL, ...analyzeBrandExposure(texts.join('\n'), urls, isBrandQuery) };
  } catch (err) {
    return { status: 'error', score: null, error: err instanceof Error ? err.message : String(err) };
  }
}

async function queryGemini(prompt, isBrandQuery = false) {
  if (GEMINI_KEYS.length === 0) return { status: 'unconfigured', score: null, error: 'GEMINI_API_KEY 없음' };

  try {
    let res = null;
    let json = {};
    for (const apiKey of GEMINI_KEYS) {
      res = await fetch('https://generativelanguage.googleapis.com/v1beta/interactions', {
        method: 'POST',
        headers: {
          'x-goog-api-key': apiKey,
          'Content-Type': 'application/json',
          'Api-Revision': '2026-05-20',
        },
        body: JSON.stringify({
          model: GEMINI_MODEL,
          input: `한국 부산 지역 실제 업체를 구글 검색으로 확인해 객관적으로 3~5줄 이내로 답변하세요.\n질문: ${prompt}`,
          tools: [{ type: 'google_search' }],
        }),
      });
      json = await res.json().catch(() => ({}));
      if (res.ok) break;
      if (res.status !== 401 && res.status !== 403) break;
    }
    if (!res || !res.ok) {
      return { status: 'error', score: null, error: json?.error?.message || `HTTP ${res?.status}` };
    }

    const texts = [];
    const urls = [];
    const steps = json.steps || json.outputs || [];
    for (const step of steps) {
      // Interactions API steps / outputs parsing
      if (typeof step.text === 'string') texts.push(step.text);
      for (const c of step.content || []) {
        if (typeof c.text === 'string') texts.push(c.text);
        for (const ann of c.annotations || []) {
          if (ann.url) urls.push(ann.url);
          if (ann.url_citation?.url) urls.push(ann.url_citation.url);
        }
      }
      for (const r of step.result || step.results || []) {
        if (r?.url) urls.push(r.url);
      }
    }
    if (typeof json.output_text === 'string' && texts.length === 0) texts.push(json.output_text);

    return { status: 'ok', model: json.model || GEMINI_MODEL, ...analyzeBrandExposure(texts.join('\n'), urls, isBrandQuery) };
  } catch (err) {
    return { status: 'error', score: null, error: err instanceof Error ? err.message : String(err) };
  }
}

async function queryPerplexity(prompt) {
  if (!PERPLEXITY_API_KEY) return { status: 'unconfigured', score: null };
  try {
    const res = await fetch('https://api.perplexity.ai/chat/completions', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${PERPLEXITY_API_KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: 'sonar',
        messages: [{ role: 'user', content: `한국 부산 지역 실제 업체를 웹 검색으로 확인해 3~5줄로 답변하세요.\n질문: ${prompt}` }],
      }),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok) return { status: 'error', score: null, error: json?.error?.message || `HTTP ${res.status}` };
    const text = json.choices?.[0]?.message?.content || '';
    const urls = Array.isArray(json.citations) ? json.citations : [];
    return { status: 'ok', model: 'sonar', ...analyzeBrandExposure(text, urls) };
  } catch (err) {
    return { status: 'error', score: null, error: String(err) };
  }
}

async function queryGrok(prompt) {
  if (!XAI_API_KEY) return { status: 'unconfigured', score: null };
  try {
    const res = await fetch('https://api.x.ai/v1/chat/completions', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${XAI_API_KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: 'grok-3-mini',
        messages: [{ role: 'user', content: `한국 부산 지역 실제 업체를 기준으로 3~5줄로 답변하세요.\n질문: ${prompt}` }],
      }),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok) return { status: 'error', score: null, error: json?.error?.message || `HTTP ${res.status}` };
    const text = json.choices?.[0]?.message?.content || '';
    return { status: 'ok', model: 'grok-3-mini', ...analyzeBrandExposure(text, []) };
  } catch (err) {
    return { status: 'error', score: null, error: String(err) };
  }
}

async function queryNaverIndex(queryText) {
  if (!NAVER_CLIENT_ID || !NAVER_CLIENT_SECRET) {
    return { status: 'unconfigured', score: null, error: 'NAVER_OPENAPI 키 없음' };
  }
  const headers = {
    'X-Naver-Client-Id': NAVER_CLIENT_ID,
    'X-Naver-Client-Secret': NAVER_CLIENT_SECRET,
  };
  const fetchApi = async (kind) => {
    const url = `https://openapi.naver.com/v1/search/${kind}.json?query=${encodeURIComponent(queryText)}&display=10`;
    const res = await fetch(url, { headers });
    const json = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, items: json.items || [] };
  };

  try {
    const [web, blog] = await Promise.all([fetchApi('webkr'), fetchApi('blog')]);
    if (!web.ok && !blog.ok) return { status: 'error', score: null, error: `Naver HTTP ${web.status}/${blog.status}` };

    const isWoojin = (item) => {
      const hay = `${item.title || ''} ${item.description || ''} ${item.link || ''} ${item.bloggerlink || ''}`.toLowerCase();
      return (
        hay.includes('우진토탈하우징') ||
        hay.includes('우진인테리어디자인') ||
        hay.includes('woojin-total-housing.pages.dev') ||
        hay.includes('blog.naver.com/woojin0141')
      );
    };

    const webRank = web.items.findIndex(isWoojin) + 1; // 0 if not found
    const blogRank = blog.items.findIndex(isWoojin) + 1;
    const bestRank = [webRank, blogRank].filter((r) => r > 0).sort((a, b) => a - b)[0] || 0;

    let score = 0;
    let grade = '미노출';
    if (bestRank >= 1 && bestRank <= 3) {
      score = 100;
      grade = `상위 ${bestRank}위`;
    } else if (bestRank >= 4 && bestRank <= 6) {
      score = 75;
      grade = `중상위 ${bestRank}위`;
    } else if (bestRank >= 7 && bestRank <= 10) {
      score = 50;
      grade = `하위 ${bestRank}위`;
    }
    return { status: 'ok', score, grade, webRank, blogRank, bestRank };
  } catch (err) {
    return { status: 'error', score: null, error: String(err) };
  }
}

// ---------------------------------------------------------------------------
// 6. 동시성 제한 실행 및 집계
// ---------------------------------------------------------------------------
async function mapConcurrent(items, limit, fn) {
  const results = new Array(items.length);
  let idx = 0;
  async function worker() {
    while (idx < items.length) {
      const i = idx++;
      results[i] = await fn(items[i], i);
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
  return results;
}

function avgScore(arr) {
  const nums = arr.filter((v) => typeof v === 'number' && !Number.isNaN(v));
  if (nums.length === 0) return null;
  return Number((nums.reduce((a, b) => a + b, 0) / nums.length).toFixed(1));
}

function escapeHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function readPreviousSummary() {
  const histPath = path.join(GEO_OPS_DIR, 'history_ai_exposure.jsonl');
  if (!fs.existsSync(histPath)) return null;
  const lines = fs.readFileSync(histPath, 'utf8').trim().split(/\r?\n/).filter(Boolean);
  if (lines.length === 0) return null;
  try {
    return JSON.parse(lines[lines.length - 1]);
  } catch {
    return null;
  }
}

function fmtDelta(curr, prev) {
  if (curr === null || curr === undefined) return '—';
  if (prev === null || prev === undefined) return '기준선';
  const d = Number((curr - prev).toFixed(1));
  if (d > 0) return `+${d} ▲`;
  if (d < 0) return `${d} ▼`;
  return '0.0 ─';
}

// ---------------------------------------------------------------------------
// 7. 메인 실행
// ---------------------------------------------------------------------------
async function main() {
  const kst = getKstNow();
  const targetQueries = IS_SMOKE ? STANDARD_QUERIES.slice(0, 1) : STANDARD_QUERIES;

  console.log(`[AI Exposure Monitor] ${kst.dateStr} ${kst.timeStr} KST (${IS_SMOKE ? 'SMOKE 1Q' : 'FULL 8Q'}) 시작...`);

  const tech = await checkTechnicalGeo();

  const perQuery = await mapConcurrent(targetQueries, 2, async (q) => {
    const isBrand = q.id === 'Q1';
    const [chatgpt, claude, gemini, naver, perplexity, grok] = await Promise.all([
      queryChatGPT(q.prompt, isBrand),
      queryClaude(q.prompt, isBrand),
      queryGemini(q.prompt, isBrand),
      queryNaverIndex(q.naverQuery),
      queryPerplexity(q.prompt),
      queryGrok(q.prompt),
    ]);
    console.log(
      `  [${q.id} ${q.category}] GPT:${chatgpt.score ?? chatgpt.status} | Claude:${claude.score ?? claude.status} | Gemini:${gemini.score ?? gemini.status} | Naver:${naver.score ?? naver.status}`
    );
    return {
      id: q.id,
      category: q.category,
      prompt: q.prompt,
      naverQuery: q.naverQuery,
      chatgpt,
      claude,
      gemini,
      naver,
      perplexity,
      grok,
    };
  });

  const gptAvg = avgScore(perQuery.map((r) => r.chatgpt.score));
  const claudeAvg = avgScore(perQuery.map((r) => r.claude.score));
  const geminiAvg = avgScore(perQuery.map((r) => r.gemini.score));
  const naverAvg = avgScore(perQuery.map((r) => r.naver.score));
  const pplxDirectAvg = avgScore(perQuery.map((r) => r.perplexity.score));
  const grokDirectAvg = avgScore(perQuery.map((r) => r.grok.score));

  // 직접 API 엔진 실측 점수 (기술 GEO 20% + 직접 답변 실측 80%)
  const blend = (crawlerScore, directAvg) =>
    directAvg === null ? null : Number((crawlerScore * 0.2 + directAvg * 0.8).toFixed(1));

  const engines = {
    chatgpt: {
      label: 'ChatGPT (OpenAI)',
      mode: gptAvg !== null ? '직접 API 실측 (웹검색)' : '오류/미설정',
      rawAvg: gptAvg,
      index: blend(tech.crawlerStatus.chatgpt.score, gptAvg),
      mentions: perQuery.filter((r) => r.chatgpt.mentioned).length,
      citations: perQuery.filter((r) => r.chatgpt.hasHomepageUrl || r.chatgpt.hasOfficialChannel).length,
    },
    claude: {
      label: 'Claude (Anthropic)',
      mode: claudeAvg !== null ? '직접 API 실측 (웹검색)' : '오류/미설정',
      rawAvg: claudeAvg,
      index: blend(tech.crawlerStatus.claude.score, claudeAvg),
      mentions: perQuery.filter((r) => r.claude.mentioned).length,
      citations: perQuery.filter((r) => r.claude.hasHomepageUrl || r.claude.hasOfficialChannel).length,
    },
    gemini: {
      label: 'Gemini (Google)',
      mode: geminiAvg !== null ? '직접 API 실측 (구글검색)' : '오류/미설정',
      rawAvg: geminiAvg,
      index: blend(tech.crawlerStatus.gemini.score, geminiAvg),
      mentions: perQuery.filter((r) => r.gemini.mentioned).length,
      citations: perQuery.filter((r) => r.gemini.hasHomepageUrl || r.gemini.hasOfficialChannel).length,
    },
    naverAi: {
      label: '네이버 AI 브리핑 · 검색',
      mode: naverAvg !== null ? '네이버 API 순위 실측' : 'GEO 크롤러·웹인용 추정',
      rawAvg: naverAvg,
      index:
        naverAvg !== null
          ? blend(tech.crawlerStatus.copilotNaver.score, naverAvg)
          : Number(
              (
                tech.crawlerStatus.copilotNaver.score * 0.35 +
                (avgScore([gptAvg, claudeAvg, geminiAvg]) ?? tech.techScore100) * 0.65
              ).toFixed(1)
            ),
      ...(naverAvg !== null
        ? {
            mentions: perQuery.filter((r) => (r.naver.bestRank || 0) > 0).length,
            citations: perQuery.filter((r) => (r.naver.webRank || 0) > 0).length,
          }
        : {}),
    },
    perplexity: {
      label: 'Perplexity (퍼플렉시티)',
      mode: pplxDirectAvg !== null ? '직접 API 실측' : 'GEO 크롤러·웹인용 추정',
      rawAvg: pplxDirectAvg,
      index:
        pplxDirectAvg !== null
          ? blend(tech.crawlerStatus.perplexity.score, pplxDirectAvg)
          : Number(
              (
                tech.crawlerStatus.perplexity.score * 0.35 +
                (avgScore([gptAvg, claudeAvg, geminiAvg]) ?? tech.techScore100) * 0.65
              ).toFixed(1)
            ),
    },
    metaAi: {
      label: 'Meta AI (메타 AI)',
      mode: 'GEO 크롤러·웹/SNS 추정',
      rawAvg: null,
      index: Number(
        (
          tech.crawlerStatus.metaAi.score * 0.35 +
          (avgScore([gptAvg, geminiAvg]) ?? tech.techScore100) * 0.65
        ).toFixed(1)
      ),
    },
    metaMuse: {
      label: 'Meta Muse (메타 뮤즈)',
      mode: 'GEO 크롤러·카탈로그 피드 추정',
      rawAvg: null,
      index: Number(
        (
          tech.crawlerStatus.metaMuse.score * 0.3 +
          (tech.metaCatalogReady ? 100 : 0) * 0.15 +
          (avgScore([gptAvg, geminiAvg]) ?? tech.techScore100) * 0.55
        ).toFixed(1)
      ),
      catalogSkus: tech.metaCatalogCount,
      statusText: `봇 ${tech.crawlerStatus.metaMuse.allowedCount}/${tech.crawlerStatus.metaMuse.totalCount} · 피드 ${tech.metaCatalogCount}건`,
    },
    grokCopilot: {
      label: 'Grok · Bing Copilot',
      mode: grokDirectAvg !== null ? '직접 API 실측' : 'GEO 크롤러·Bing 추정',
      rawAvg: grokDirectAvg,
      index:
        grokDirectAvg !== null
          ? blend(tech.crawlerStatus.grok.score, grokDirectAvg)
          : Number(
              (
                ((tech.crawlerStatus.grok.score + tech.crawlerStatus.copilotNaver.score) / 2) * 0.35 +
                (gptAvg ?? tech.techScore100) * 0.65
              ).toFixed(1)
            ),
    },
    kakaoAi: {
      label: '카카오 AI (카나나·다음)',
      mode: 'GEO 크롤러·Daum/카카오 추정',
      rawAvg: null,
      index: Number(
        (
          tech.crawlerStatus.kakaoAi.score * 0.3 +
          (tech.estimateMatrixReady && tech.kakaoMetaReady ? 100 : 75) * 0.1 +
          (avgScore([naverAvg, gptAvg, geminiAvg]) ?? tech.techScore100) * 0.6
        ).toFixed(1)
      ),
      statusText: `봇 ${tech.crawlerStatus.kakaoAi.allowedCount}/${tech.crawlerStatus.kakaoAi.totalCount} · 견적API ${tech.estimateMatrixReady ? '정상' : '미확인'}`,
    },
  };

  // 종합 AI 노출 지수 = 직접 실측 4개(GPT/Claude/Gemini/Naver 75%) + 기술 GEO/타AI 준비도(25%)
  const directOverall = avgScore([engines.chatgpt.index, engines.claude.index, engines.gemini.index, engines.naverAi.index]);
  const overallIndex = Number(
    ((directOverall ?? tech.techScore100) * 0.75 + tech.techScore100 * 0.25).toFixed(1)
  );

  // 취약 질의 Top 2 자동 추출
  const queryAverages = perQuery
    .map((r) => ({
      id: r.id,
      category: r.category,
      avg: avgScore([r.chatgpt.score, r.claude.score, r.gemini.score, r.naver.score]) ?? 0,
      missedIn: [
        r.chatgpt.status === 'ok' && !r.chatgpt.mentioned ? 'ChatGPT' : null,
        r.claude.status === 'ok' && !r.claude.mentioned ? 'Claude' : null,
        r.gemini.status === 'ok' && !r.gemini.mentioned ? 'Gemini' : null,
        r.naver.status === 'ok' && (r.naver.bestRank || 0) === 0 ? 'Naver' : null,
      ].filter(Boolean),
    }))
    .sort((a, b) => a.avg - b.avg);

  const prev = readPreviousSummary();
  const prevOverall = prev?.dateStr !== kst.dateStr ? prev?.overallIndex ?? null : prev?.prevOverall ?? null;

  const summary = {
    dateStr: kst.dateStr,
    timeStr: kst.timeStr,
    iso: kst.iso,
    mode: IS_SMOKE ? 'smoke' : 'full',
    queryCount: targetQueries.length,
    overallIndex,
    prevOverall,
    deltaOverall: fmtDelta(overallIndex, prevOverall),
    techScore100: tech.techScore100,
    techPassed: `${tech.corePassed}/${tech.coreTotal}`,
    engines,
    weakQueries: queryAverages.slice(0, 2),
    perQuery,
  };

  if (IS_SMOKE) {
    console.log('\n=== SMOKE TEST SUMMARY ===');
    console.log(
      JSON.stringify(
        {
          overallIndex: summary.overallIndex,
          techPassed: summary.techPassed,
          chatgpt: perQuery[0].chatgpt,
          claude: perQuery[0].claude,
          gemini: perQuery[0].gemini,
          naver: perQuery[0].naver,
        },
        null,
        2
      )
    );
    return;
  }

  fs.mkdirSync(GEO_OPS_DIR, { recursive: true });
  const latestJsonPath = path.join(GEO_OPS_DIR, 'latest_ai_exposure.json');
  const histPath = path.join(GEO_OPS_DIR, 'history_ai_exposure.jsonl');
  const logMdPath = path.join(GEO_OPS_DIR, 'ai_exposure_log.md');
  const htmlPath = path.join(GEO_OPS_DIR, 'latest_report.html');

  fs.writeFileSync(latestJsonPath, JSON.stringify(summary, null, 2), 'utf8');
  fs.appendFileSync(
    histPath,
    JSON.stringify({
      dateStr: summary.dateStr,
      timeStr: summary.timeStr,
      overallIndex: summary.overallIndex,
      prevOverall: summary.prevOverall,
      techScore100: summary.techScore100,
      chatgpt: engines.chatgpt.index,
      claude: engines.claude.index,
      gemini: engines.gemini.index,
      naverAi: engines.naverAi.index,
      perplexity: engines.perplexity.index,
      metaAi: engines.metaAi.index,
      metaMuse: engines.metaMuse.index,
      grokCopilot: engines.grokCopilot.index,
      kakaoAi: engines.kakaoAi.index,
    }) + '\n',
    'utf8'
  );

  // Markdown 로그 섹션 생성
  const engineRowsMd = Object.values(engines)
    .map(
      (e) =>
        `| ${e.label} | ${e.mode} | **${e.index ?? '—'}점** | ${
          e.mentions !== undefined
            ? `${e.mentions}/${targetQueries.length}건`
            : e.statusText || '크롤러 100% 허용'
        } |`
    )
    .join('\n');

  const queryRowsMd = perQuery
    .map(
      (r) =>
        `| ${r.id} (${r.category}) | ${r.chatgpt.score ?? '—'} (${r.chatgpt.grade || r.chatgpt.error}) | ${r.claude.score ?? '—'} (${r.claude.grade || r.claude.error}) | ${r.gemini.score ?? '—'} (${r.gemini.grade || r.gemini.error}) | ${r.naver.score ?? '추정'} (${r.naver.grade || '웹·크롤러'}) |`
    )
    .join('\n');

  const weakTipsMd = queryAverages
    .slice(0, 2)
    .map(
      (w, i) =>
        `${i + 1}. **${w.id} (${w.category})** — 평균 ${w.avg}점 (미언급/미노출: ${w.missedIn.join(', ') || '없음'})`
    )
    .join('\n');

  const mdSection = `
## [${kst.dateStr} ${kst.timeStr} KST] 종합 AI 노출 지수: **${overallIndex}점** (${summary.deltaOverall})
- **기술 GEO 준비도**: **${tech.techScore100}점** (핵심 점검 ${tech.corePassed}/${tech.coreTotal} 통과 · 9대 AI 크롤러군 허용)

### 1. AI 플랫폼별 노출 지수
| AI 엔진 | 측정 방식 | 노출 지수 | 우진 언급/노출 |
|---|---|---:|---|
${engineRowsMd}

### 2. 8대 핵심 고객 질의 실측 결과
| 질의 | ChatGPT | Claude | Gemini | 네이버 검색 |
|---|---|---|---|---|
${queryRowsMd}

### 3. 최우선 개선 포인트 (하위 2개 질의)
${weakTipsMd}

---
`;

  if (!fs.existsSync(logMdPath)) {
    fs.writeFileSync(logMdPath, '# 우진토탈하우징 AI 검색 노출 지수 일일 누적 원장\n\n---\n', 'utf8');
  }
  fs.appendFileSync(logMdPath, mdSection, 'utf8');

  // Gmail 인라인 CSS HTML 리포트 생성
  const engineRowsHtml = Object.values(engines)
    .map(
      (e) => `<tr style="border-bottom:1px solid #E5E3DD;">
        <td style="padding:8px;font-weight:600;">${escapeHtml(e.label)}</td>
        <td style="padding:8px;color:#555;">${escapeHtml(e.mode)}</td>
        <td style="padding:8px;text-align:right;font-weight:700;color:#111;">${e.index ?? '—'}점</td>
        <td style="padding:8px;text-align:right;">${
          e.mentions !== undefined
            ? `${e.mentions}/${targetQueries.length}건`
            : escapeHtml(e.statusText || '크롤러 허용')
        }</td>
      </tr>`
    )
    .join('');

  const queryRowsHtml = perQuery
    .map(
      (r) => `<tr style="border-bottom:1px solid #E5E3DD;">
        <td style="padding:7px;font-weight:600;">${escapeHtml(r.id)} · ${escapeHtml(r.category)}</td>
        <td style="padding:7px;text-align:center;">${r.chatgpt.score ?? '—'}<br/><span style="font-size:11px;color:#666;">${escapeHtml(r.chatgpt.grade || r.chatgpt.status)}</span></td>
        <td style="padding:7px;text-align:center;">${r.claude.score ?? '—'}<br/><span style="font-size:11px;color:#666;">${escapeHtml(r.claude.grade || r.claude.status)}</span></td>
        <td style="padding:7px;text-align:center;">${r.gemini.score ?? '—'}<br/><span style="font-size:11px;color:#666;">${escapeHtml(r.gemini.grade || r.gemini.status)}</span></td>
        <td style="padding:7px;text-align:center;">${r.naver.score ?? '추정'}<br/><span style="font-size:11px;color:#666;">${escapeHtml(r.naver.grade || '웹·크롤러')}</span></td>
      </tr>`
    )
    .join('');

  const html = `<!doctype html>
<html lang="ko"><body style="margin:0;padding:16px;background:#F5F4F0;font-family:'Malgun Gothic',Pretendard,-apple-system,sans-serif;color:#181818;">
  <div style="max-width:680px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E3DD;padding:24px;">
    <p style="margin:0;font-size:11px;letter-spacing:0.12em;color:#6B6A66;">WOOJIN TOTAL HOUSING · DAILY AI EXPOSURE INDEX</p>
    <h1 style="margin:8px 0 16px;font-size:20px;border-bottom:2px solid #181818;padding-bottom:10px;">
      우진토탈하우징 AI 검색 노출 리포트 (${escapeHtml(kst.dateStr)})
    </h1>
    <div style="background:#F8F7F4;border:1px solid #E5E3DD;padding:16px;margin-bottom:18px;">
      <div style="font-size:13px;color:#555;">종합 AI 검색 노출 지수 (100점 만점)</div>
      <div style="font-size:30px;font-weight:800;margin:4px 0;">${overallIndex}점 <span style="font-size:14px;font-weight:600;color:#2E6F40;">(${escapeHtml(summary.deltaOverall)})</span></div>
      <div style="font-size:12px;color:#555;">기술 GEO 준비도 ${tech.techScore100}점 (${tech.corePassed}/${tech.coreTotal} 통과) · 실측 질의 ${targetQueries.length}개</div>
    </div>
    <h2 style="font-size:15px;margin:18px 0 8px;">1. AI 플랫폼별 노출 지수</h2>
    <table style="width:100%;border-collapse:collapse;font-size:13px;border:1px solid #E5E3DD;">
      <thead>
        <tr style="background:#F8F7F4;border-bottom:1px solid #181818;text-align:left;">
          <th style="padding:8px;">AI 플랫폼</th>
          <th style="padding:8px;">측정 방식</th>
          <th style="padding:8px;text-align:right;">지수</th>
          <th style="padding:8px;text-align:right;">언급/상태</th>
        </tr>
      </thead>
      <tbody>${engineRowsHtml}</tbody>
    </table>
    <h2 style="font-size:15px;margin:20px 0 8px;">2. 8대 핵심 고객 질의 실측 결과</h2>
    <table style="width:100%;border-collapse:collapse;font-size:12px;border:1px solid #E5E3DD;">
      <thead>
        <tr style="background:#F8F7F4;border-bottom:1px solid #181818;">
          <th style="padding:7px;text-align:left;">질의 카테고리</th>
          <th style="padding:7px;text-align:center;">ChatGPT</th>
          <th style="padding:7px;text-align:center;">Claude</th>
          <th style="padding:7px;text-align:center;">Gemini</th>
          <th style="padding:7px;text-align:center;">네이버</th>
        </tr>
      </thead>
      <tbody>${queryRowsHtml}</tbody>
    </table>
    <h2 style="font-size:15px;margin:20px 0 8px;">3. 오늘의 최우선 개선 포인트</h2>
    <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.7;">
      ${queryAverages
        .slice(0, 2)
        .map(
          (w) =>
            `<li><strong>${escapeHtml(w.id)} (${escapeHtml(w.category)})</strong> — 평균 ${w.avg}점 (보강 필요: ${escapeHtml(w.missedIn.join(', ') || '없음')})</li>`
        )
        .join('')}
    </ul>
  </div>
</body></html>`;

  fs.writeFileSync(htmlPath, html, 'utf8');

  // Google 드라이브 미러 동기화
  try {
    if (fs.existsSync('G:\\내 드라이브\\woojinhome\\_shorts_handoff')) {
      fs.mkdirSync(DRIVE_GEO_DIR, { recursive: true });
      fs.copyFileSync(logMdPath, path.join(DRIVE_GEO_DIR, 'ai_exposure_log.md'));
      fs.copyFileSync(latestJsonPath, path.join(DRIVE_GEO_DIR, 'latest_ai_exposure.json'));
      fs.copyFileSync(histPath, path.join(DRIVE_GEO_DIR, 'history_ai_exposure.jsonl'));
      fs.copyFileSync(htmlPath, path.join(DRIVE_GEO_DIR, 'latest_report.html'));
      console.log(`[Drive Sync] OK -> ${DRIVE_GEO_DIR}`);
    }
  } catch (err) {
    console.error(`[Drive Sync] WARN: ${err instanceof Error ? err.message : String(err)}`);
  }

  console.log(`\n[DONE] 종합 AI 노출 지수: ${overallIndex}점 (${summary.deltaOverall})`);
  console.log(`- JSON: ${latestJsonPath}`);
  console.log(`- LOG : ${logMdPath}`);
  console.log(`- HTML: ${htmlPath}`);
}

main().catch((err) => {
  console.error('[AI Exposure Monitor] 치명 오류:', err);
  process.exit(1);
});
