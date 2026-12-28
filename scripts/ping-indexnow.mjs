#!/usr/bin/env node
/**
 * IndexNow 자동 색인 제출 스크립트 (Bing · ChatGPT Search · Naver · Yandex)
 *
 * 사용법:
 *   npm run indexnow              # 실배포 사이트 전체 주요 URL을 api.indexnow.org 로 즉시 제출
 *   node scripts/ping-indexnow.mjs --dry-run   # 전송할 payload만 출력하고 실제 전송 생략
 */

import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_INDEXNOW_KEY = 'a7c4e91f3b285d60c1f84a29e3b760d5';
const key = (process.env.INDEXNOW_KEY || DEFAULT_INDEXNOW_KEY).trim();
const isDryRun = process.argv.includes('--dry-run');

const rootDir = process.cwd();
const company = JSON.parse(
  fs.readFileSync(path.join(rootDir, 'src', 'data', 'company.json'), 'utf8')
);
const baseUrl = String(company.siteUrl || '').replace(/\/+$/, '');
const host = new URL(baseUrl).host;
const keyLocation = `${baseUrl}/${key}.txt`;

function collectUrls() {
  const urls = new Set([
    `${baseUrl}/`,
    `${baseUrl}/projects/`,
    `${baseUrl}/guides/`,
    `${baseUrl}/areas/`,
    `${baseUrl}/materials/`,
    `${baseUrl}/estimate/`,
    `${baseUrl}/privacy/`,
    `${baseUrl}/llms.txt`,
    `${baseUrl}/llms-full.txt`,
    `${baseUrl}/.well-known/agent-card.json`,
    `${baseUrl}/api/company-facts.json`,
    `${baseUrl}/api/estimate-matrix.json`,
    `${baseUrl}/rss.xml`,
  ]);

  // 1) dist/sitemap-0.xml 이 있으면 빌드된 전체 URL 자동 수집
  const sitemapPath = path.join(rootDir, 'dist', 'sitemap-0.xml');
  if (fs.existsSync(sitemapPath)) {
    const xml = fs.readFileSync(sitemapPath, 'utf8');
    for (const match of xml.matchAll(/<loc>([^<]+)<\/loc>/g)) {
      const loc = match[1].trim();
      if (loc.startsWith(baseUrl) && !loc.includes('/upload')) {
        urls.add(loc);
      }
    }
  } else {
    // 2) dist 미생성 시 소스에서 프로젝트·가이드 슬러그 직접 수집
    const projectsDir = path.join(rootDir, 'src', 'content', 'projects');
    if (fs.existsSync(projectsDir)) {
      for (const file of fs.readdirSync(projectsDir).sort()) {
        if (file.endsWith('.md')) {
          const slug = file.replace(/\.md$/, '');
          urls.add(`${baseUrl}/projects/${slug}/`);
        }
      }
    }
    const guidesFile = path.join(rootDir, 'src', 'data', 'guides.ts');
    if (fs.existsSync(guidesFile)) {
      const src = fs.readFileSync(guidesFile, 'utf8');
      for (const match of src.matchAll(/slug:\s*['"]([a-z0-9-]+)['"]/g)) {
        urls.add(`${baseUrl}/guides/${match[1]}/`);
      }
    }
    const areasFile = path.join(rootDir, 'src', 'data', 'areas.ts');
    if (fs.existsSync(areasFile)) {
      const src = fs.readFileSync(areasFile, 'utf8');
      for (const match of src.matchAll(/slug:\s*['"]([a-z0-9-]+)['"]/g)) {
        urls.add(`${baseUrl}/areas/${match[1]}/`);
      }
    }
  }

  return Array.from(urls).sort();
}

async function verifyKeyLive() {
  const res = await fetch(keyLocation, {
    headers: { 'User-Agent': 'WoojinIndexNowBot/1.0' },
  });
  const text = (await res.text()).trim();
  return { ok: res.ok && text === key, status: res.status, text };
}

async function main() {
  const urlList = collectUrls();
  const payload = {
    host,
    key,
    keyLocation,
    urlList,
  };

  console.log(`[IndexNow] Host: ${host}`);
  console.log(`[IndexNow] Key URL: ${keyLocation}`);
  console.log(`[IndexNow] Total URLs: ${urlList.length}`);

  if (isDryRun) {
    console.log(JSON.stringify(payload, null, 2));
    return;
  }

  const keyCheck = await verifyKeyLive();
  if (!keyCheck.ok) {
    console.error(
      `[IndexNow] 키 파일 검증 실패 (${keyLocation}): HTTP ${keyCheck.status}. 배포 완료 후 다시 실행하세요.`
    );
    process.exitCode = 1;
    return;
  }
  console.log(`[IndexNow] 키 파일 실배포 검증 통과 (HTTP ${keyCheck.status})`);

  const endpoints = [
    { name: 'IndexNow Global (Bing · ChatGPT Search · Yandex)', url: 'https://api.indexnow.org/indexnow' },
    { name: 'Naver SearchAdvisor IndexNow (Yeti)', url: 'https://searchadvisor.naver.com/indexnow' },
  ];

  let anySuccess = false;
  for (const ep of endpoints) {
    try {
      const res = await fetch(ep.url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify(payload),
      });
      const body = await res.text();
      if (res.status === 200 || res.status === 202) {
        anySuccess = true;
        console.log(`[IndexNow] ${ep.name} 제출 성공! HTTP ${res.status} (${urlList.length}개 URL)`);
      } else {
        console.warn(`[IndexNow] ${ep.name} 응답 HTTP ${res.status} — ${body.slice(0, 200)}`);
      }
    } catch (err) {
      console.warn(`[IndexNow] ${ep.name} 전송 경고: ${err.message}`);
    }
  }

  if (!anySuccess) {
    console.error('[IndexNow] 모든 엔드포인트 제출 실패');
    process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error('[IndexNow] 오류:', err);
  process.exitCode = 1;
});
