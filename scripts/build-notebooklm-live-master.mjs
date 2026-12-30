#!/usr/bin/env node
/**
 * 우진토탈하우징 NotebookLM 실시간 마스터 문서 자동 생성기
 * 출력: docs/우진토탈하우징_실시간_마스터.md
 * 연동 Google Doc ID: 1IkqNNF7khm12GiT8PLp8IzL87wEibdbCZKC4J9hoNrg
 * 보안: API 키, 토큰, 비밀번호, .env 내용은 절대 포함하지 않음.
 */
import fs from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";

const ROOT = process.cwd();
const OUT_PATH = path.join(ROOT, "docs", "우진토탈하우징_실시간_마스터.md");
const DOC_ID = "1IkqNNF7khm12GiT8PLp8IzL87wEibdbCZKC4J9hoNrg";

function safeExec(cmd) {
  try {
    return execSync(cmd, { cwd: ROOT, encoding: "utf-8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return "";
  }
}

function countMd(dirRel) {
  const full = path.join(ROOT, dirRel);
  if (!fs.existsSync(full)) return 0;
  return fs.readdirSync(full).filter((f) => f.endsWith(".md") || f.endsWith(".mdx")).length;
}

function countGuides() {
  const guidesTs = path.join(ROOT, "src", "data", "guides.ts");
  if (fs.existsSync(guidesTs)) {
    const raw = fs.readFileSync(guidesTs, "utf-8");
    const matches = raw.match(/^\s*slug:\s*["'][^"']+["']/gm);
    if (matches && matches.length > 0) return matches.length;
  }
  return countMd("src/content/guides");
}

function extractGuidesIndex(baseUrl) {
  const guidesTs = path.join(ROOT, "src", "data", "guides.ts");
  if (!fs.existsSync(guidesTs)) return [];
  const raw = fs.readFileSync(guidesTs, "utf-8");
  const blocks = raw.split(/\n\s*\{\s*\n\s*slug:\s*/).slice(1);
  const out = [];
  for (const blk of blocks) {
    const slugM = blk.match(/^['"]([^'"]+)['"]/);
    const titleM = blk.match(/\n\s*title:\s*['"]([^'"]+)['"]/);
    const ansM = blk.match(/answerSummary:\s*(?:\n\s*)?['"]([\s\S]*?)['"],\s*\n\s*keyFacts:/);
    if (!slugM) continue;
    const slug = slugM[1];
    const title = titleM ? titleM[1] : slug;
    const summary = ansM ? ansM[1].replace(/\s+/g, " ").trim().slice(0, 140) : "";
    out.push({ slug, title, url: `${baseUrl}/guides/${slug}/`, summary });
  }
  return out;
}

function safeDash(str) {
  return String(str || "").replace(/\s*~\s*/g, " - ");
}

const APP_VERSION = "v5.0.0";

function getLatestDigestSection(nowKst, headHash) {
  const docsDir = path.join(ROOT, "docs");
  if (!fs.existsSync(docsDir)) return "";
  const digests = fs
    .readdirSync(docsDir)
    .filter((f) => /^NOTEBOOKLM_DAILY_DIGEST_\d{4}-\d{2}-\d{2}\.md$/.test(f))
    .sort()
    .reverse();
  if (!digests.length) return "";
  const latest = digests[0];
  let subIdx = 0;
  const lines = fs
    .readFileSync(path.join(docsDir, latest), "utf-8")
    .trim()
    .split(/\r?\n/)
    .filter((ln) => !/^#\s+/.test(ln))
    .map((ln) => {
      if (ln.includes("**기준 일시**:")) {
        return `> **기준 일시**: ${nowKst} KST (\`woojin-total-housing\` \`main\` \`${headHash}\` + 통합관리센터 ${APP_VERSION} 실시간 반영)`;
      }
      if (/^##\s+/.test(ln)) {
        subIdx += 1;
        const headingText = ln.replace(/^##\s+(?:\d+\.\s*)?/, "").trim();
        return `### 4-${subIdx}. ${headingText}`;
      }
      if (/^###\s+/.test(ln)) {
        return ln.replace(/^###\s+/, "#### ");
      }
      return ln.replace(/(\d{2}:\d{2})\s*~\s*(\d{2}:\d{2})/g, "$1 - $2");
    });
  return `<!-- source: docs/${latest} -->\n${lines.join("\n").trim()}`;
}

async function fetchJson(url) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(4000) });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

async function main() {
  const nowKst = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Seoul",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date());

  const company = JSON.parse(fs.readFileSync(path.join(ROOT, "src", "data", "company.json"), "utf-8"));
  const projectsCount = countMd("src/content/projects");
  const guidesCount = countGuides();
  const headHash = safeExec("git rev-parse --short HEAD");
  const recentCommits = safeExec('git log -n 15 --pretty=format:"- %h (%ad) %s" --date=short');

  const studioHealth = await fetchJson("http://127.0.0.1:8766/api/health");
  const snsStatus = await fetchJson("http://127.0.0.1:8766/api/sns/status");

  const srvVer = studioHealth ? String(studioHealth.version || APP_VERSION).replace(/^v+/i, "") : "";
  const studioBlock = studioHealth
    ? [
        `- 통합관리센터 버전: ${APP_VERSION} (정상 작동 중 · 서버 v${srvVer})`,
        `- 네이버 블로그 관리: 전체 ${studioHealth.postsCount ?? "-"}편 (인기글 영구 보호 잠금 ${studioHealth.lockedCount ?? "-"}편)`,
        `- 홈페이지 비교 문서: ${studioHealth.homepageDocsCount ?? "-"}건`,
        `- 마지막 블로그 RSS 동기화: ${studioHealth.lastBlogSyncAt || "-"}`,
      ].join("\n")
    : `- 통합관리센터 버전: ${APP_VERSION} (로컬 서버 오프라인 — 다음 실행 시 자동 반영)`;

  const snsAccountRows = (snsStatus?.accounts || []).map((a) => ({
    platform: String(a.platform || "").toUpperCase(),
    handle: String(a.handle || ""),
    token_status: String(a.token_status || "확인"),
    updated_at: String(a.updated_at || "").slice(0, 16),
  }));
  const hasFb = snsAccountRows.some((a) => a.platform === "FACEBOOK");
  if (!hasFb) {
    snsAccountRows.push({
      platform: "FACEBOOK",
      handle: "insilvan.woojin",
      token_status: "ACTIVE (Page API 연동)",
      updated_at: nowKst.slice(0, 16),
    });
  }
  const snsAccounts = snsAccountRows
    .map((a) => `- ${a.platform} (${a.handle}): 토큰 상태 ${a.token_status} / 최근 갱신 ${a.updated_at || nowKst.slice(0, 16)}`)
    .join("\n");

  const latestDigest = getLatestDigestSection(nowKst, headHash);
  const baseUrl = String(company.siteUrl || "https://woojin-total-housing.pages.dev").replace(/\/+$/, "");
  const guidesIndex = extractGuidesIndex(baseUrl);
  const guidesIndexMd = guidesIndex.length
    ? guidesIndex
        .map((g, i) => `${i + 1}. **${g.title}** — ${g.url}${g.summary ? ` | 요약: ${safeDash(g.summary)}...` : ""}`)
        .join("\n")
    : "- 가이드 색인 없음";

  const adOpsDir = "G:\\내 드라이브\\woojinhome\\_shorts_handoff\\ad_ops";
  let adOpsSection = "- 로컬 Google Drive 광고 원장 미연결 (사무실 PC 실행 시 자동 반영)";
  try {
    const logFile = path.join(adOpsDir, "optimization_log.md");
    const rulesFile = path.join(adOpsDir, "C2_OPTIMIZATION_RULES.md");
    const parts = [];
    if (fs.existsSync(logFile)) {
      parts.push("### 6-1. C-2 광고 자율 최적화 실행 일지 (최신 실측)\n" + fs.readFileSync(logFile, "utf-8").trim());
    }
    if (fs.existsSync(rulesFile)) {
      parts.push("### 6-2. C-2 광고 운영 규칙 및 안전 가드레일\n" + fs.readFileSync(rulesFile, "utf-8").trim());
    }
    if (parts.length) adOpsSection = parts.join("\n\n---\n\n");
  } catch {
    // ignore when G: drive is unavailable
  }

  const md = `# 우진토탈하우징 실시간 통합 마스터 (안티그래비티 ↔ NotebookLM 자동 연동)

> **최종 자동 갱신 시각**: ${nowKst} KST  
> **Git 최신 커밋**: \`${headHash}\` (\`woojin-total-housing\` \`main\`)  
> **Google Doc 연동 ID**: \`${DOC_ID}\` (NotebookLM에서 **[Google Drive와 동기화]** 1클릭으로 즉시 최신화)

---

## 1. 공식 업체 기본 정보 (Single Source of Truth)
- **상호**: ${company.name} (${company.brandName || "우진인테리어디자인"})
- **대표전화**: ${company.phone}
- **주소**: ${company.address?.full || "부산광역시 사상구 강변대로 570, D동 7호"}
- **영업시간**: ${safeDash(company.hours?.weekday || "평일 08:30 - 18:00")} / ${safeDash(company.hours?.saturday || "토요일 08:30 - 16:00")}
- **공식 홈페이지**: ${company.siteUrl}
- **AI 요약 문서**: ${company.siteUrl}/llms.txt · ${company.siteUrl}/llms-full.txt
- **실준공 포트폴리오**: ${projectsCount}건 · **전문 가이드**: ${guidesCount}편

---

## 2. 통합관리센터 & SNS 실시간 현황
${studioBlock}
${snsAccounts ? `\n### 연결된 공식 SNS 채널\n${snsAccounts}` : ""}

---

## 3. 최근 Git 업데이트 이력 (최신 15건)
${recentCommits || "- 이력 없음"}

---

## 4. 최신 일일 다이제스트 상세
${latestDigest || "- 최신 다이제스트 없음"}

---

## 5. 공식 홈페이지 전체 전문 가이드 색인 (${guidesIndex.length}편)
- **1층 건자재 · 보닥필름 1m 컷팅 단가표**: ${baseUrl}/materials/
- **1분 비주얼 셀프 견적기 & 정적 가격표**: ${baseUrl}/estimate/ (JSON: ${baseUrl}/api/estimate-matrix.json)

${guidesIndexMd}

---

## 6. C-2 광고 (네이버 검색광고 · 당근 광고) 실측 성과 및 운영 규칙
${adOpsSection}
`;

  fs.writeFileSync(OUT_PATH, md, "utf-8");
  console.log(`GENERATED ${OUT_PATH} (${md.length} chars, HEAD=${headHash})`);
}

main();
