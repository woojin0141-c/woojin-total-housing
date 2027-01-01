#!/usr/bin/env node
/**
 * 우진토탈하우징 GEO / AI 검색 최상위 노출 상시 자동 점검 스크립트
 * 사용법: node scripts/audit-geo.mjs
 */

import fs from 'node:fs';
import path from 'node:path';

const rootDir = process.cwd();
const company = JSON.parse(
  fs.readFileSync(path.join(rootDir, 'src', 'data', 'company.json'), 'utf8')
);
const BASE = String(company.siteUrl || 'https://woojin-total-housing.pages.dev').replace(/\/+$/, '');

async function get(p) {
  const res = await fetch(`${BASE}${p}`, { redirect: 'follow' });
  const text = await res.text();
  return { status: res.status, headers: res.headers, text };
}

const checks = [];
function assert(name, ok, detail = '') {
  checks.push({ name, ok: Boolean(ok), detail });
  console.log(`${ok ? '✓' : '✗'} ${name}${detail ? ` — ${detail}` : ''}`);
}

async function main() {
  const [home, robots, sitemapIdx, sitemap0, llms, llmsFull, rss, upload, agentCard, companyFacts, metaCatalogCsv] = await Promise.all([
    get('/'),
    get('/robots.txt'),
    get('/sitemap-index.xml'),
    get('/sitemap-0.xml'),
    get('/llms.txt'),
    get('/llms-full.txt'),
    get('/rss.xml'),
    get('/upload/'),
    get('/.well-known/agent-card.json'),
    get('/api/company-facts.json'),
    get('/api/meta-catalog-feed.csv'),
  ]);

  assert('메인 페이지 HTTP 200', home.status === 200);
  assert('Content-Signal AI 허용 헤더', (home.headers.get('content-signal') || '').includes('ai-input=yes'), home.headers.get('content-signal') || '(none)');
  const linkHeader = home.headers.get('link') || '';
  assert(
    'HTTP Link llms.txt + agent-card + company-facts 디스커버리',
    linkHeader.includes('/llms.txt') && linkHeader.includes('/.well-known/agent-card.json') && linkHeader.includes('/api/company-facts.json'),
    linkHeader || '(none)'
  );
  assert('JSON-LD LocalBusiness + FAQPage + Speakable + dateModified + sameAs(채널ID)',
    home.text.includes('HomeAndConstructionBusiness') &&
    home.text.includes('FAQPage') &&
    home.text.includes('SpeakableSpecification') &&
    home.text.includes('"dateModified"') &&
    home.text.includes('UCf65LLL4mbrToK67peWgi2g'));
  assert('시맨틱 HTML 자재 표 (<table> + scope)', /<table[\s>][\s\S]*?<thead[\s>][\s\S]*?<th[^>]*scope=/i.test(home.text));
  assert('네이버 소유확인 메타 태그', home.text.includes('naver-site-verification'));

  let agentJson = null;
  try {
    agentJson = JSON.parse(agentCard.text);
  } catch {
    agentJson = null;
  }
  assert(
    'A2A /.well-known/agent-card.json HTTP 200 및 JSON 유효성',
    agentCard.status === 200 &&
      Boolean(agentJson?.name) &&
      Array.isArray(agentJson?.services) &&
      agentJson.services.length >= 7 &&
      Boolean(agentJson?.discovery?.companyFactsJson),
    agentJson ? `${agentJson.services.length} services, ${agentJson.credentials?.length || 0} credentials` : `HTTP ${agentCard.status}`
  );

  let factsJson = null;
  try {
    factsJson = JSON.parse(companyFacts.text);
  } catch {
    factsJson = null;
  }
  assert(
    '/api/company-facts.json HTTP 200 및 JSON 유효성',
    companyFacts.status === 200 &&
      factsJson?.organization?.phone === '051-311-0141' &&
      Array.isArray(factsJson?.projects) &&
      factsJson.projects.length >= 39 &&
      Array.isArray(factsJson?.guides) &&
      factsJson.guides.length >= 8 &&
      Array.isArray(factsJson?.organization?.sameAs) &&
      factsJson.organization.sameAs.some((u) => String(u).includes('UCf65LLL4mbrToK67peWgi2g')),
    factsJson ? `${factsJson.projects.length} projects, ${factsJson.guides.length} guides, ${factsJson.faqs?.length || 0} FAQs` : `HTTP ${companyFacts.status}`
  );

  const requiredBots = [
    'Googlebot', 'Bingbot', 'Yeti', 'NaverBot',
    'Daum', 'Daumoa', 'KakaoBot', 'Kakaotalk-Scrap', 'Kanana',
    'OAI-SearchBot', 'OAI-AdsBot', 'ChatGPT-User', 'GPTBot',
    'PerplexityBot', 'Perplexity-User',
    'Claude-SearchBot', 'Claude-User', 'ClaudeBot', 'claude-web',
    'Google-Extended', 'Applebot-Extended', 'DuckAssistBot', 'MistralAI-User',
    'meta-webindexer', 'Meta-ExternalFetcher', 'facebookexternalhit', 'FacebookBot', 'HatchFeed',
  ];
  const missingBots = requiredBots.filter((b) => !robots.text.includes(`User-agent: ${b}`));
  assert('robots.txt 최신 AI·검색 크롤러 허용', robots.status === 200 && missingBots.length === 0, missingBots.length ? `누락: ${missingBots.join(', ')}` : `${requiredBots.length}종 허용`);
  assert('robots.txt Sitemap 및 /upload 차단', robots.text.includes('sitemap-index.xml') && /Disallow:\s*\/upload/.test(robots.text));
  assert(
    'Meta Commerce 카탈로그 CSV 피드 (/api/meta-catalog-feed.csv)',
    metaCatalogCsv.status === 200 &&
      metaCatalogCsv.text.includes('id,title,description,availability,condition,price,link,image_link,brand') &&
      metaCatalogCsv.text.includes('WJ-BODAQ-NF-SOLID-1M'),
    `HTTP ${metaCatalogCsv.status}`
  );

  assert('sitemap-index.xml & sitemap-0.xml 정상', sitemapIdx.status === 200 && sitemap0.status === 200, `${(sitemap0.text.match(/<loc>/g) || []).length} URLs`);
  assert('llms.txt & llms-full.txt 정상', llms.status === 200 && llmsFull.status === 200 && llms.text.includes('최종 갱신'));
  assert('rss.xml 정상', rss.status === 200, `${(rss.text.match(/<item>/g) || []).length} items`);
  assert('/upload 4중 비노출(noindex + 헤더 + sitemap/llms/rss 제외)',
    /noindex,\s*nofollow/i.test(upload.text) &&
    (upload.headers.get('x-robots-tag') || '').includes('noindex') &&
    !sitemap0.text.includes('/upload') &&
    !llms.text.includes('/upload') &&
    !rss.text.includes('/upload'));

  const failed = checks.filter((c) => !c.ok);
  console.log(`\n[GEO Audit] 통과 ${checks.length - failed.length}/${checks.length}`);
  if (failed.length > 0) process.exitCode = 1;
}

main().catch((err) => {
  console.error('[GEO Audit] 오류:', err);
  process.exitCode = 1;
});
