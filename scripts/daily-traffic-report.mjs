#!/usr/bin/env node
/**
 * 우진토탈하우징 매일 아침 9시 접속자 · 유입 키워드 브리핑 스크립트
 *
 * 모듈형 설계 (추후 GA4 · 네이버 서치어드바이저 · 주간 비교 등 확장 용이):
 *  1) fetchCloudflareTraffic()     — Cloudflare Web Analytics (GraphQL RUM) 어제/7일 접속자 · 인기 페이지 · 유입 경로
 *  2) fetchSearchConsoleKeywords() — Google Search Console API 최근 7일 유입 검색 키워드 · 클릭 · 노출 · 평균 순위
 *  3) checkServicesHealth()        — 공식 홈페이지 + 고객 계약 포털 실시간 응답 점검 + 등록 시공 사례 수 집계
 *  4) deliverReport()              — Slack Webhook / Zapier Webhook / Resend 이메일 / GitHub Job Summary 다중 발송
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const SELF_TEST = process.argv.includes('--self-test');

const COMPANY_PATH = path.resolve(process.cwd(), 'src/data/company.json');
const company = JSON.parse(fs.readFileSync(COMPANY_PATH, 'utf8').replace(/^\uFEFF/, ''));

const SITE_URL = (process.env.SITE_URL || company.siteUrl || 'https://woojin-total-housing.pages.dev').replace(/\/+$/, '');
const PORTAL_URL = (process.env.PORTAL_URL || 'https://woojin-contract-portal.a-boss89.workers.dev').replace(/\/+$/, '');
const CF_ACCOUNT_ID = (process.env.CLOUDFLARE_ACCOUNT_ID || '').trim();
const CF_API_TOKEN = (process.env.CLOUDFLARE_API_TOKEN || '').trim();
const CF_SITE_TAG = (process.env.CLOUDFLARE_SITE_TAG || company.analytics?.cloudflareSiteTag || '').trim();
const GOOGLE_SA_RAW = (process.env.GOOGLE_SERVICE_ACCOUNT_JSON || '').trim();
const SLACK_WEBHOOK_URL = (process.env.SLACK_WEBHOOK_URL || '').trim();
const REPORT_WEBHOOK_URL = (process.env.REPORT_WEBHOOK_URL || '').trim();
const RESEND_API_KEY = (process.env.RESEND_API_KEY || '').trim();
const REPORT_TO_EMAIL = (process.env.REPORT_TO_EMAIL || 'a.boss89@gmail.com').trim();
const REPORT_FROM_EMAIL =
  (process.env.REPORT_FROM_EMAIL || '').trim() || '우진토탈하우징 리포트 <onboarding@resend.dev>';

function getKstDateInfo(now = new Date()) {
  const kstMs = now.getTime() + 9 * 60 * 60 * 1000;
  const kstNow = new Date(kstMs);
  const fmtDate = (d) => d.toISOString().slice(0, 10);

  const todayKst = fmtDate(kstNow);
  const yesterdayKstDate = new Date(kstMs - 24 * 60 * 60 * 1000);
  const yesterdayKst = fmtDate(yesterdayKstDate);
  const sevenDaysAgoKst = fmtDate(new Date(kstMs - 7 * 24 * 60 * 60 * 1000));
  const tenDaysAgoKst = fmtDate(new Date(kstMs - 10 * 24 * 60 * 60 * 1000));

  // KST 어제 00:00:00 ~ 오늘 00:00:00 을 UTC ISO로 변환
  const yesterdayStartUtc = new Date(`${yesterdayKst}T00:00:00+09:00`).toISOString();
  const yesterdayEndUtc = new Date(`${todayKst}T00:00:00+09:00`).toISOString();
  const weekStartUtc = new Date(`${sevenDaysAgoKst}T00:00:00+09:00`).toISOString();

  return {
    todayKst,
    yesterdayKst,
    sevenDaysAgoKst,
    tenDaysAgoKst,
    yesterdayStartUtc,
    yesterdayEndUtc,
    weekStartUtc,
  };
}

function base64Url(input) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(String(input), 'utf8');
  return buf.toString('base64').replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
}

function createGoogleServiceAccountJwt(sa, scope) {
  const nowSec = Math.floor(Date.now() / 1000);
  const header = base64Url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const payload = base64Url(
    JSON.stringify({
      iss: sa.client_email,
      scope,
      aud: sa.token_uri || 'https://oauth2.googleapis.com/token',
      iat: nowSec,
      exp: nowSec + 3600,
    })
  );
  const signingInput = `${header}.${payload}`;
  const signature = crypto
    .createSign('RSA-SHA256')
    .update(signingInput)
    .end()
    .sign(sa.private_key);
  return `${signingInput}.${base64Url(signature)}`;
}

async function getGoogleAccessToken(sa, scope) {
  const assertion = createGoogleServiceAccountJwt(sa, scope);
  const res = await fetch(sa.token_uri || 'https://oauth2.googleapis.com/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer',
      assertion,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.access_token) {
    throw new Error(data.error_description || data.error || `OAuth HTTP ${res.status}`);
  }
  return data.access_token;
}

// ============================================================
// 1. Cloudflare Web Analytics (방문자 · 페이지뷰 · 유입 경로)
// ============================================================
async function fetchCloudflareTraffic(dates) {
  if (!CF_API_TOKEN || !CF_ACCOUNT_ID || !CF_SITE_TAG) {
    return {
      status: 'unconfigured',
      note: 'GitHub Secrets에 CLOUDFLARE_API_TOKEN (Account Analytics: Read)을 등록하면 어제/7일 방문자·인기 페이지·유입 경로가 자동 집계됩니다.',
      yesterdayVisits: 0,
      yesterdayPageviews: 0,
      weekVisits: 0,
      weekPageviews: 0,
      topPages: [],
      topReferrers: [],
    };
  }

  const query = `
    query WoojinTraffic($accountTag: string!, $siteTag: string!, $yStart: Time!, $yEnd: Time!, $wStart: Time!) {
      viewer {
        accounts(filter: { accountTag: $accountTag }) {
          yesterday: rumPageloadEventsAdaptiveGroups(
            limit: 1
            filter: { siteTag: $siteTag, datetime_geq: $yStart, datetime_lt: $yEnd }
          ) {
            count
            sum { visits }
          }
          week: rumPageloadEventsAdaptiveGroups(
            limit: 1
            filter: { siteTag: $siteTag, datetime_geq: $wStart, datetime_lt: $yEnd }
          ) {
            count
            sum { visits }
          }
          topPages: rumPageloadEventsAdaptiveGroups(
            limit: 10
            orderBy: [sum_visits_DESC]
            filter: { siteTag: $siteTag, datetime_geq: $wStart, datetime_lt: $yEnd }
          ) {
            count
            sum { visits }
            dimensions { requestPath }
          }
          topReferrers: rumPageloadEventsAdaptiveGroups(
            limit: 15
            orderBy: [sum_visits_DESC]
            filter: { siteTag: $siteTag, datetime_geq: $wStart, datetime_lt: $yEnd }
          ) {
            count
            sum { visits }
            dimensions { refererHost }
          }
        }
      }
    }
  `;

  try {
    const res = await fetch('https://api.cloudflare.com/client/v4/graphql', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${CF_API_TOKEN}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        query,
        variables: {
          accountTag: CF_ACCOUNT_ID,
          siteTag: CF_SITE_TAG,
          yStart: dates.yesterdayStartUtc,
          yEnd: dates.yesterdayEndUtc,
          wStart: dates.weekStartUtc,
        },
      }),
    });
    const json = await res.json();
    if (!res.ok || (Array.isArray(json.errors) && json.errors.length > 0)) {
      const msg = json.errors?.[0]?.message || `HTTP ${res.status}`;
      return { status: 'error', note: `Cloudflare Analytics 조회 오류: ${msg}`, yesterdayVisits: 0, yesterdayPageviews: 0, weekVisits: 0, weekPageviews: 0, topPages: [], topReferrers: [] };
    }

    const acct = json.data?.viewer?.accounts?.[0] || {};
    const y = acct.yesterday?.[0] || { count: 0, sum: { visits: 0 } };
    const w = acct.week?.[0] || { count: 0, sum: { visits: 0 } };

    const topPages = (acct.topPages || []).map((row) => ({
      path: row.dimensions?.requestPath || '/',
      visits: Number(row.sum?.visits || 0),
      pageviews: Number(row.count || 0),
    }));
    const topReferrers = (acct.topReferrers || []).map((row) => ({
      host: row.dimensions?.refererHost || '직접 접속 (Direct)',
      visits: Number(row.sum?.visits || 0),
    }));

    return {
      status: 'ok',
      yesterdayVisits: Number(y.sum?.visits || 0),
      yesterdayPageviews: Number(y.count || 0),
      weekVisits: Number(w.sum?.visits || 0),
      weekPageviews: Number(w.count || 0),
      topPages,
      topReferrers,
      channelBreakdown: classifyTrafficChannels(topReferrers, topPages),
    };
  } catch (err) {
    return {
      status: 'error',
      note: `Cloudflare Analytics 네트워크 오류: ${err instanceof Error ? err.message : String(err)}`,
      yesterdayVisits: 0,
      yesterdayPageviews: 0,
      weekVisits: 0,
      weekPageviews: 0,
      topPages: [],
      topReferrers: [],
    };
  }
}

// ============================================================
// 2. Google Search Console API (검색 유입 키워드 · 클릭 · 노출 · 순위)
// ============================================================
async function fetchSearchConsoleKeywords(dates) {
  if (!GOOGLE_SA_RAW) {
    return {
      status: 'unconfigured',
      note: 'GOOGLE_SERVICE_ACCOUNT_JSON 시크릿이 설정되지 않았습니다.',
      serviceAccountEmail: '',
      totalClicks: 0,
      totalImpressions: 0,
      avgCtr: 0,
      avgPosition: 0,
      keywords: [],
      topPages: [],
    };
  }

  let sa;
  try {
    sa = JSON.parse(GOOGLE_SA_RAW);
  } catch {
    return {
      status: 'error',
      note: 'GOOGLE_SERVICE_ACCOUNT_JSON 형식이 올바르지 않습니다.',
      serviceAccountEmail: '',
      totalClicks: 0,
      totalImpressions: 0,
      avgCtr: 0,
      avgPosition: 0,
      keywords: [],
      topPages: [],
    };
  }

  const saEmail = String(sa.client_email || '');
  try {
    const token = await getGoogleAccessToken(sa, 'https://www.googleapis.com/auth/webmasters.readonly');
    const siteProperty = encodeURIComponent(`${SITE_URL}/`);
    const endpoint = `https://searchconsole.googleapis.com/webmasters/v3/sites/${siteProperty}/searchAnalytics/query`;

    const queryGsc = async (dimensions, rowLimit = 15) => {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          startDate: dates.tenDaysAgoKst,
          endDate: dates.yesterdayKst,
          dimensions,
          rowLimit,
        }),
      });
      const json = await res.json().catch(() => ({}));
      return { ok: res.ok, status: res.status, json };
    };

    const [kwRes, pageRes] = await Promise.all([queryGsc(['query'], 15), queryGsc(['page'], 5)]);

    if (!kwRes.ok) {
      const errMsg = kwRes.json?.error?.message || `HTTP ${kwRes.status}`;
      console.error(`[GSC] API error (HTTP ${kwRes.status}): ${errMsg}`);
      const isPerm = /sufficient permission/i.test(errMsg);
      return {
        status: isPerm ? 'needs_permission' : 'error',
        serviceAccountEmail: saEmail,
        note: isPerm
          ? `Google Search Console [설정 → 사용자 및 권한 → 사용자 추가]에서 서비스 계정(${saEmail})을 '제한됨(읽기)' 권한으로 1회 추가해 주세요.`
          : `Google Search Console 조회 오류 (HTTP ${kwRes.status}): ${errMsg}`,
        totalClicks: 0,
        totalImpressions: 0,
        avgCtr: 0,
        avgPosition: 0,
        keywords: [],
        topPages: [],
      };
    }

    const keywords = (kwRes.json.rows || []).map((r) => ({
      keyword: r.keys?.[0] || '(미확인)',
      clicks: Number(r.clicks || 0),
      impressions: Number(r.impressions || 0),
      ctr: Number(((r.ctr || 0) * 100).toFixed(1)),
      position: Number((r.position || 0).toFixed(1)),
    }));

    const topPages = (pageRes.ok ? pageRes.json.rows || [] : []).map((r) => ({
      page: String(r.keys?.[0] || '').replace(SITE_URL, '') || '/',
      clicks: Number(r.clicks || 0),
      impressions: Number(r.impressions || 0),
      position: Number((r.position || 0).toFixed(1)),
    }));

    const totalClicks = keywords.reduce((s, k) => s + k.clicks, 0);
    const totalImpressions = keywords.reduce((s, k) => s + k.impressions, 0);
    const avgCtr = totalImpressions > 0 ? Number(((totalClicks / totalImpressions) * 100).toFixed(1)) : 0;
    const avgPosition =
      keywords.length > 0
        ? Number((keywords.reduce((s, k) => s + k.position, 0) / keywords.length).toFixed(1))
        : 0;

    return {
      status: 'ok',
      serviceAccountEmail: saEmail,
      totalClicks,
      totalImpressions,
      avgCtr,
      avgPosition,
      keywords,
      topPages,
    };
  } catch (err) {
    return {
      status: 'error',
      serviceAccountEmail: saEmail,
      note: `Google Search Console API 예외: ${err instanceof Error ? err.message : String(err)}`,
      totalClicks: 0,
      totalImpressions: 0,
      avgCtr: 0,
      avgPosition: 0,
      keywords: [],
      topPages: [],
    };
  }
}

// ============================================================
// 3. 홈페이지 · 고객 포털 실시간 상태 점검
// ============================================================
async function checkEndpoint(name, url) {
  const start = Date.now();
  try {
    const res = await fetch(url, { method: 'GET', redirect: 'follow' });
    return { name, url, ok: res.ok, status: res.status, latencyMs: Date.now() - start };
  } catch (err) {
    return {
      name,
      url,
      ok: false,
      status: 0,
      latencyMs: Date.now() - start,
      error: err instanceof Error ? err.message : String(err),
    };
  }
}

async function checkServicesHealth() {
  const projectsDir = path.resolve(process.cwd(), 'src/content/projects');
  const projectCount = fs.existsSync(projectsDir)
    ? fs.readdirSync(projectsDir).filter((f) => f.endsWith('.md')).length
    : 0;

  const [homepage, portal] = await Promise.all([
    checkEndpoint('공식 홈페이지', `${SITE_URL}/`),
    checkEndpoint('고객 계약 포털', `${PORTAL_URL}/api/health`),
  ]);

  return { projectCount, homepage, portal };
}

// ============================================================
// 4. 보고서 포맷 생성 (Markdown · Slack · HTML Email)
// ============================================================
function classifyTrafficChannels(referrers = [], pages = []) {
  const buckets = new Map();
  const add = (label, visits) => {
    if (!visits) return;
    buckets.set(label, (buckets.get(label) || 0) + visits);
  };

  for (const r of referrers) {
    const h = String(r.host || '').toLowerCase();
    const v = Number(r.visits || 0);
    if (!h || h.includes('직접') || h === 'direct' || h.includes('woojin-total-housing.pages.dev')) {
      add('직접 접속 · 즐겨찾기/링크', v);
    } else if (h.includes('blog.naver.com') || h.includes('m.blog.naver.com')) {
      add('네이버 블로그 (woojin0141)', v);
    } else if (h.includes('map.naver.com') || h.includes('place.naver.com') || h.includes('m.place.naver.com')) {
      add('네이버 스마트플레이스/지도', v);
    } else if (h.includes('naver.com')) {
      add('네이버 검색', v);
    } else if (h.includes('google.')) {
      add('구글 검색 · 지도', v);
    } else if (h.includes('daangn.') || h.includes('karrot')) {
      add('당근 비즈프로필', v);
    } else if (h.includes('youtube.com') || h.includes('youtu.be')) {
      add('유튜브 (@인실반)', v);
    } else if (h.includes('instagram.com') || h.includes('l.instagram.com')) {
      add('인스타그램 (@insil_van)', v);
    } else if (h.includes('bing.com') || h.includes('chatgpt.com') || h.includes('perplexity.ai') || h.includes('claude.ai')) {
      add('AI 검색 · Bing (ChatGPT/Perplexity)', v);
    } else if (h.includes('daum.net') || h.includes('kakao.com')) {
      add('다음 · 카카오', v);
    } else {
      add(`기타 외부 (${r.host})`, v);
    }
  }

  const landingHighlights = {
    daangnVisits: pages.filter((p) => String(p.path || '').startsWith('/daangn')).reduce((s, p) => s + Number(p.visits || 0), 0),
    estimateVisits: pages.filter((p) => String(p.path || '').startsWith('/estimate')).reduce((s, p) => s + Number(p.visits || 0), 0),
    guideVisits: pages.filter((p) => String(p.path || '').startsWith('/guides')).reduce((s, p) => s + Number(p.visits || 0), 0),
    projectVisits: pages.filter((p) => String(p.path || '').startsWith('/projects')).reduce((s, p) => s + Number(p.visits || 0), 0),
  };

  const channels = Array.from(buckets.entries())
    .map(([channel, visits]) => ({ channel, visits }))
    .sort((a, b) => b.visits - a.visits);

  return { channels, landingHighlights };
}

function escapeHtml(text) {
  return String(text ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function buildReports({ dates, traffic, gsc, health }) {
  const headline = `[우진토탈하우징 모닝 리포트] ${dates.todayKst} (어제 ${dates.yesterdayKst} 기준)`;

  const trafficLine =
    traffic.status === 'ok'
      ? `어제 방문자 **${traffic.yesterdayVisits}명** (페이지뷰 ${traffic.yesterdayPageviews}회) / 최근 7일 **${traffic.weekVisits}명** (${traffic.weekPageviews}회)`
      : traffic.note;

  const keywordSummaryLine =
    gsc.status === 'ok'
      ? gsc.keywords.length > 0
        ? `최근 집계 클릭 **${gsc.totalClicks}회** · 노출 **${gsc.totalImpressions}회** · 평균 CTR ${gsc.avgCtr}% · 평균 순위 ${gsc.avgPosition}위`
        : '아직 최근 기간 내 Google 검색 노출 키워드가 집계 전입니다 (신규 색인 초기 3~7일 소요).'
      : gsc.note;

  const mdLines = [
    `# ${headline}`,
    '',
    '## 1. 홈페이지 접속자 현황 (Cloudflare Web Analytics)',
    `- ${trafficLine}`,
  ];

  const channels = traffic.channelBreakdown?.channels || classifyTrafficChannels(traffic.topReferrers, traffic.topPages).channels;
  const landing = traffic.channelBreakdown?.landingHighlights || classifyTrafficChannels(traffic.topReferrers, traffic.topPages).landingHighlights;

  if (channels.length > 0) {
    mdLines.push('', '### 최근 7일 채널별 유입 분석');
    for (const c of channels.slice(0, 7)) {
      mdLines.push(`- ${c.channel} — ${c.visits}명`);
    }
    mdLines.push(
      `- 주요 랜딩 방문: 시공 사례 ${landing.projectVisits}명 · 가이드 ${landing.guideVisits}명 · 셀프 견적 ${landing.estimateVisits}명 · 당근 혜택 ${landing.daangnVisits}명`
    );
  }
  if (traffic.topPages?.length > 0) {
    mdLines.push('', '### 최근 7일 인기 페이지 Top 5');
    for (const p of traffic.topPages.slice(0, 5)) {
      mdLines.push(`- \`${p.path}\` — 방문 ${p.visits}명 / 조회 ${p.pageviews}회`);
    }
  }
  if (traffic.topReferrers?.length > 0) {
    mdLines.push('', '### 최근 7일 원시 유입 도메인 Top 5');
    for (const r of traffic.topReferrers.slice(0, 5)) {
      mdLines.push(`- ${r.host} — ${r.visits}명`);
    }
  }

  mdLines.push('', '## 2. 검색 키워드 유입 현황 (Google Search Console)', `- ${keywordSummaryLine}`);

  if (gsc.keywords?.length > 0) {
    mdLines.push('', '| 순위 | 검색 키워드 | 클릭 | 노출 | CTR | 평균 순위 |', '| :---: | :--- | ---: | ---: | ---: | ---: |');
    gsc.keywords.slice(0, 10).forEach((k, idx) => {
      mdLines.push(`| ${idx + 1} | ${k.keyword} | ${k.clicks} | ${k.impressions} | ${k.ctr}% | ${k.position} |`);
    });
  }

  mdLines.push(
    '',
    '## 3. 서비스 가동 상태',
    `- 공식 홈페이지 (${SITE_URL}): ${health.homepage.ok ? `정상 (HTTP ${health.homepage.status}, ${health.homepage.latencyMs}ms)` : `점검 필요 (${health.homepage.error || health.homepage.status})`}`,
    `- 고객 계약 포털 (${PORTAL_URL}): ${health.portal.ok ? `정상 (HTTP ${health.portal.status}, ${health.portal.latencyMs}ms)` : `점검 필요 (${health.portal.error || health.portal.status})`}`,
    `- 등록된 시공 사례 포트폴리오: 총 ${health.projectCount}건`
  );

  const markdown = mdLines.join('\n');

  const slackLines = [
    `*${headline}*`,
    '',
    `*1) 접속자 현황*`,
    `• ${trafficLine.replace(/\*\*/g, '*')}`,
    ...(channels.length
      ? [`• 채널별 유입(7일): ${channels.slice(0, 4).map((c) => `${c.channel}(${c.visits})`).join(', ')}`]
      : []),
    `• 주요 랜딩(7일): 사례 ${landing.projectVisits} · 가이드 ${landing.guideVisits} · 셀프견적 ${landing.estimateVisits} · 당근 ${landing.daangnVisits}`,
    ...(traffic.topPages?.length
      ? [`• 인기 페이지: ${traffic.topPages.slice(0, 3).map((p) => `${p.path}(${p.visits})`).join(', ')}`]
      : []),
    '',
    `*2) 검색 키워드 유입 (구글)*`,
    `• ${keywordSummaryLine.replace(/\*\*/g, '*')}`,
    ...(gsc.keywords?.length
      ? gsc.keywords
          .slice(0, 7)
          .map((k, i) => `  ${i + 1}. "${k.keyword}" — 클릭 ${k.clicks} / 노출 ${k.impressions} / ${k.position}위`)
      : []),
    '',
    `*3) 서비스 상태*`,
    `• 홈페이지: ${health.homepage.ok ? '✅ 정상' : '⚠️ 점검필요'} (${health.homepage.latencyMs}ms) · 포트폴리오 ${health.projectCount}건`,
    `• 계약 포털: ${health.portal.ok ? '✅ 정상' : '⚠️ 점검필요'} (${health.portal.latencyMs}ms)`,
  ];
  const slackText = slackLines.join('\n');

  const kwRowsHtml = gsc.keywords?.length
    ? `<table style="width:100%;border-collapse:collapse;margin-top:12px;font-size:13px;">
        <thead>
          <tr style="background:#F8F7F4;border-bottom:1px solid #181818;text-align:left;">
            <th style="padding:8px;">키워드</th>
            <th style="padding:8px;text-align:right;">클릭</th>
            <th style="padding:8px;text-align:right;">노출</th>
            <th style="padding:8px;text-align:right;">평균 순위</th>
          </tr>
        </thead>
        <tbody>
          ${gsc.keywords
            .slice(0, 10)
            .map(
              (k) => `<tr style="border-bottom:1px solid #E5E3DD;">
                <td style="padding:8px;">${escapeHtml(k.keyword)}</td>
                <td style="padding:8px;text-align:right;font-weight:600;">${k.clicks}</td>
                <td style="padding:8px;text-align:right;">${k.impressions}</td>
                <td style="padding:8px;text-align:right;">${k.position}위</td>
              </tr>`
            )
            .join('')}
        </tbody>
      </table>`
    : '';

  const htmlEmail = `
    <div style="font-family:Pretendard,-apple-system,BlinkMacSystemFont,sans-serif;color:#181818;background:#FFFFFF;max-width:640px;margin:0 auto;padding:24px;border:1px solid #E5E3DD;">
      <p style="margin:0;font-size:11px;letter-spacing:0.12em;color:#6B6A66;text-transform:uppercase;">WOOJIN TOTAL HOUSING · DAILY BRIEFING</p>
      <h1 style="margin:8px 0 20px;font-size:20px;border-bottom:1px solid #181818;padding-bottom:12px;">${escapeHtml(headline)}</h1>
      <div style="background:#F8F7F4;border:1px solid #E5E3DD;padding:16px;margin-bottom:16px;">
        <h2 style="margin:0 0 8px;font-size:14px;">1. 홈페이지 접속자 & 채널별 유입 현황</h2>
        <p style="margin:0;font-size:13px;line-height:1.7;">${escapeHtml(trafficLine.replace(/\*\*/g, ''))}</p>
        ${
          channels.length
            ? `<div style="margin-top:10px;padding-top:10px;border-top:1px solid #E5E3DD;font-size:12px;line-height:1.8;">
                <strong>채널별 유입(7일):</strong> ${channels
                  .slice(0, 5)
                  .map((c) => `${escapeHtml(c.channel)} ${c.visits}명`)
                  .join(' · ')}<br/>
                <strong>핵심 랜딩(7일):</strong> 시공사례 ${landing.projectVisits}명 · 가이드 ${landing.guideVisits}명 · 셀프견적 ${landing.estimateVisits}명 · 당근혜택 ${landing.daangnVisits}명
              </div>`
            : ''
        }
      </div>
      <div style="background:#FFFFFF;border:1px solid #E5E3DD;padding:16px;margin-bottom:16px;">
        <h2 style="margin:0 0 8px;font-size:14px;">2. 검색 키워드 유입 (Google Search Console)</h2>
        <p style="margin:0;font-size:13px;line-height:1.7;">${escapeHtml(keywordSummaryLine.replace(/\*\*/g, ''))}</p>
        ${kwRowsHtml}
      </div>
      <div style="background:#F8F7F4;border:1px solid #E5E3DD;padding:16px;font-size:13px;line-height:1.8;">
        <h2 style="margin:0 0 8px;font-size:14px;">3. 서비스 가동 상태</h2>
        <div>• 공식 홈페이지: <strong>${health.homepage.ok ? '정상' : '점검 필요'}</strong> (${health.homepage.latencyMs}ms) · 시공 사례 ${health.projectCount}건</div>
        <div>• 고객 계약 포털: <strong>${health.portal.ok ? '정상' : '점검 필요'}</strong> (${health.portal.latencyMs}ms)</div>
      </div>
    </div>
  `;

  return { headline, markdown, slackText, htmlEmail };
}

async function deliverReport(reports, rawData) {
  const sent = [];

  // 1) Slack Incoming Webhook
  if (SLACK_WEBHOOK_URL) {
    const res = await fetch(SLACK_WEBHOOK_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: reports.slackText }),
    });
    if (res.ok) sent.push('slack');
    else console.error(`[Slack] 전송 실패: HTTP ${res.status}`);
  }

  // 2) Generic / Zapier Webhook (Zapier -> Slack woojinTH / Gmail 등 자유 확장)
  if (REPORT_WEBHOOK_URL) {
    const res = await fetch(REPORT_WEBHOOK_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        headline: reports.headline,
        text: reports.slackText,
        markdown: reports.markdown,
        html: reports.htmlEmail,
        data: rawData,
      }),
    });
    if (res.ok) sent.push('webhook');
    else console.error(`[Webhook] 전송 실패: HTTP ${res.status}`);
  }

  // 3) Resend 이메일 발송
  if (RESEND_API_KEY && REPORT_TO_EMAIL) {
    const res = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${RESEND_API_KEY}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        from: REPORT_FROM_EMAIL,
        to: REPORT_TO_EMAIL.split(',').map((s) => s.trim()).filter(Boolean),
        subject: reports.headline,
        text: reports.slackText,
        html: reports.htmlEmail,
      }),
    });
    if (res.ok) sent.push('resend-email');
    else console.error(`[Resend] 전송 실패: HTTP ${res.status}`);
  }

  // 4) GitHub Actions Job Summary
  if (process.env.GITHUB_STEP_SUMMARY) {
    fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, `${reports.markdown}\n`);
    sent.push('github-summary');
  }

  return sent;
}

async function runSelfTest() {
  const dates = getKstDateInfo(new Date('2026-12-22T00:00:00Z'));
  if (dates.todayKst !== '2026-12-22' || dates.yesterdayKst !== '2026-12-21') {
    throw new Error(`KST 날짜 계산 오류: ${JSON.stringify(dates)}`);
  }
  const sample = buildReports({
    dates,
    traffic: {
      status: 'ok',
      yesterdayVisits: 42,
      yesterdayPageviews: 118,
      weekVisits: 265,
      weekPageviews: 740,
      topPages: [{ path: '/', visits: 120, pageviews: 210 }],
      topReferrers: [{ host: 'search.naver.com', visits: 85 }],
    },
    gsc: {
      status: 'ok',
      totalClicks: 19,
      totalImpressions: 340,
      avgCtr: 5.6,
      avgPosition: 6.4,
      keywords: [{ keyword: '부산 관공서 인테리어 수의계약', clicks: 7, impressions: 64, ctr: 10.9, position: 2.3 }],
      topPages: [],
    },
    health: {
      projectCount: 22,
      homepage: { ok: true, status: 200, latencyMs: 120 },
      portal: { ok: true, status: 200, latencyMs: 140 },
    },
  });
  if (!sample.markdown.includes('부산 관공서 인테리어 수의계약') || !sample.slackText.includes('42명')) {
    throw new Error('리포트 포맷 생성 검증 실패');
  }
  console.log('OK: daily-traffic-report self-test passed');
}

async function main() {
  if (SELF_TEST) {
    await runSelfTest();
    return;
  }

  const dates = getKstDateInfo();
  console.log(`[Daily Report] ${dates.todayKst} KST 리포트 수집 시작...`);

  const [traffic, gsc, health] = await Promise.all([
    fetchCloudflareTraffic(dates),
    fetchSearchConsoleKeywords(dates),
    checkServicesHealth(),
  ]);

  const rawData = { dates, traffic, gsc, health };
  const reports = buildReports(rawData);

  console.log('\n' + reports.markdown + '\n');

  const channels = await deliverReport(reports, rawData);
  console.log(`[Daily Report] 발송 완료 채널: ${channels.length > 0 ? channels.join(', ') : '없음(콘솔 출력만)'}`);
}

main().catch((err) => {
  console.error('[Daily Report] 실행 실패:', err);
  process.exit(1);
});
