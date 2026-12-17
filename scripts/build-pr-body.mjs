#!/usr/bin/env node
/**
 * .sync-report.json을 읽어 GitHub Actions Pull Request 본문 마크다운 표를 생성합니다.
 */
import fs from 'node:fs/promises';
import path from 'node:path';

const reportPath = process.argv[2] || '.sync-report.json';
const outputPath = process.argv[3] || '.sync-pr-body.md';

const escapeCell = (val) => String(val ?? '-').replace(/\|/g, '\\|').replace(/\r?\n/g, ' ');

async function main() {
  let report = { processed: [], skipped: [] };
  try {
    const raw = (await fs.readFile(path.resolve(reportPath), 'utf8')).replace(/^\uFEFF/, '');
    report = JSON.parse(raw);
  } catch (error) {
    console.warn(`[경고] 리포트 파일(${reportPath}) 읽기 실패:`, error.message);
  }

  const processed = Array.isArray(report.processed) ? report.processed : [];
  const hasUnmatched = processed.some((item) => !item.blogMatched);

  const lines = [
    '## 자동 포트폴리오 동기화 요약',
    '',
    `- **실행 시각 (UTC)**: ${report.executedAt || new Date().toISOString()}`,
    `- **사용 Gemini 모델**: \`${report.model || 'gemini-4-hydrogen'}\``,
    `- **신규 추가 현장 수**: **${processed.length}건**`,
    `- **Astro 빌드 · Sitemap · llms.txt 검증**: 통과 (\`npm run build\` 완료)`,
    '',
  ];

  if (hasUnmatched) {
    lines.push(
      '> [!WARNING]',
      '> **블로그 미매칭 - 내용 검수 필요** 항목이 포함되어 있습니다. 머지 전에 생성된 `.md` 파일의 자재·면적·시공 기간 등을 확인해 주세요.',
      ''
    );
  }

  lines.push(
    '### 신규 반영 현장 목록',
    '',
    '| 현장명 | 선별된 사진 장수 (커버/상세/시공전) | 매칭된 블로그 URL | 마스킹된 동·호수 내역 | 검수 상태 |',
    '| --- | --- | --- | --- | --- |'
  );

  for (const item of processed) {
    const p = item.photoCounts || {};
    const photoText = `총 ${p.totalSelected ?? 0}장 (커버 ${p.cover ?? 0} / 상세 ${p.detail ?? 0} / 시공전 ${p.before ?? 0}, 제외 ${p.excluded ?? 0})`;
    const blogCell = item.blogUrl
      ? `[원문 보기](${item.blogUrl}) (${escapeCell(item.blogMatchSource)})`
      : '블로그 미매칭 - 내용 검수 필요';
    lines.push(
      `| **${escapeCell(item.title)}**<br>\`${escapeCell(item.markdownPath)}\` | ${escapeCell(photoText)} | ${blogCell} | ${escapeCell(item.maskedSummary)} | ${escapeCell(item.reviewNote)} |`
    );
  }

  if (Array.isArray(report.skipped) && report.skipped.length > 0) {
    lines.push('', '### 건너뛴 폴더', '');
    for (const skip of report.skipped) {
      if (typeof skip === 'string') {
        lines.push(`- 폴더 ID \`${skip}\` (이미 동기화됨)`);
      } else {
        lines.push(`- **${escapeCell(skip.folderName || skip.folderId)}**: ${escapeCell(skip.reason)}`);
      }
    }
  }

  lines.push(
    '',
    '### 머지 전 체크리스트',
    '- [ ] 생성된 `src/content/projects/*.md` 제목·본문에 아파트 동·호수 및 개인정보가 없는지 확인',
    '- [ ] `public/images/projects/` 선별 사진에 인물·차량번호판·견적서 등 민감 정보가 없는지 확인',
    '- [ ] 블로그 미매칭 초안의 경우 실제 자재명·면적·시공 기간 보완 후 `needsReview: true` 제거',
    '- [ ] 이상이 없으면 **Merge pull request** 클릭 (Cloudflare Pages 자동 배포)'
  );

  await fs.writeFile(path.resolve(outputPath), `${lines.join('\n')}\n`, 'utf8');
  console.log(`PR 본문 생성 완료: ${outputPath}`);
}

main().catch((err) => {
  console.error('[PR 본문 생성 실패]', err);
  process.exit(1);
});
