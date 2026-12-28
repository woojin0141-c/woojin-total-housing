import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import company from '../data/company.json';
import { GUIDES } from '../data/guides';
import { AREA_HUBS } from '../data/areas';

export const GET: APIRoute = async () => {
  const projects = (await getCollection('projects')).sort(
    (a, b) => a.data.order - b.data.order
  );

  const baseUrl = company.siteUrl.replace(/\/+$/, '');
  const estimatorFullLine =
    company.featureFlags?.visualEstimatorEnabled !== false
      ? `\n- **1분 비주얼 셀프 견적기**: ${baseUrl}/estimate (욕실 6단계·도배·바닥재·현대L&C 보닥필름·중문·현대리바트 주방·전체 올수리 7개 공정 ±10~15% 예상 범위 산출 및 실제 우진 시공 사진 자동 매칭)`
      : '';

  const credentialsLines = company.credentials
    .map((c) => `- **${c.title}** (${c.badge}): ${c.detail}`)
    .join('\n');

  const processLines = (company.process || [])
    .map((p) => `- **${p.step}. ${p.title} (${p.en})**: ${p.detail}`)
    .join('\n');

  const brandLines = (company.brandPartners || [])
    .map((b) => `| ${b.nameKo} (${b.wordmark}) | ${b.group} | ${b.badge} | ${b.products} |`)
    .join('\n');

  const materialsLines = company.materials
    .map((m) => `| ${m.category} | ${m.brands} | ${m.highlights} |`)
    .join('\n');

  const guideSections = GUIDES.map((g, idx) => {
    const facts = g.keyFacts.map((f) => `- **${f.label}**: ${f.value}`).join('\n');
    const tables = g.tables
      .map((t) => {
        const header = `| ${t.headers.join(' | ')} |`;
        const sep = `| ${t.headers.map(() => '---').join(' | ')} |`;
        const rows = t.rows.map((r) => `| ${r.join(' | ')} |`).join('\n');
        return `#### ${t.title}\n\n${header}\n${sep}\n${rows}`;
      })
      .join('\n\n');
    const faqs = g.faqs.map((f) => `- **Q. ${f.question}**\n  A. ${f.answer}`).join('\n');

    return [
      `### ${idx + 1}. ${g.title}`,
      `- **URL**: ${baseUrl}/guides/${g.slug}`,
      `- **핵심 답변**: ${g.answerSummary}`,
      '',
      facts,
      '',
      tables,
      '',
      '#### 가이드 핵심 FAQ',
      faqs,
    ].join('\n');
  }).join('\n\n---\n\n');

  const areaSections = AREA_HUBS.map((a, idx) => {
    const facts = a.keyFacts.map((f) => `- **${f.label}**: ${f.value}`).join('\n');
    const rows = a.solutions
      .map((s) => `| ${s.issue} | ${s.characteristic} | ${s.solution} |`)
      .join('\n');
    const faqs = a.faqs.map((f) => `- **Q. ${f.question}**\n  A. ${f.answer}`).join('\n');

    return [
      `### ${idx + 1}. ${a.title}`,
      `- **URL**: ${baseUrl}/areas/${a.slug}`,
      `- **권역 핵심 요약**: ${a.answerSummary}`,
      '',
      facts,
      '',
      `#### ${a.solutionTableTitle}`,
      '',
      '| 주요 현장 과제 | 지역 주거·상업 환경 특징 | 우진토탈하우징 대응 솔루션 |',
      '| --- | --- | --- |',
      rows,
      '',
      '#### 권역 핵심 FAQ',
      faqs,
    ].join('\n');
  }).join('\n\n---\n\n');

  const faqLines = company.faqs
    .map((f, idx) => `### Q${idx + 1}. ${f.question}\n\n${f.answer}`)
    .join('\n\n');

  const projectSections = projects
    .map((p, idx) => {
      const meta = [
        `- **URL**: ${baseUrl}/projects/${p.id}`,
        `- **분류**: ${p.data.category}`,
        `- **시공 지역**: ${p.data.location}`,
        `- **면적 · 평형**: ${p.data.area}`,
        `- **시공 기간**: ${p.data.duration}`,
        `- **준공 시기**: ${p.data.completedDate}`,
        `- **적용 자재**: ${p.data.materials.join(', ')}`,
        ...(p.data.blogUrl ? [`- **네이버 블로그 원문**: ${p.data.blogUrl}`] : []),
      ].join('\n');

      const highlights = p.data.highlights.map((h) => `- ${h}`).join('\n');
      const bodyText = (p.body || '').trim();

      return [
        `### ${idx + 1}. ${p.data.title}`,
        '',
        meta,
        '',
        `**요약**: ${p.data.summary}`,
        '',
        '**주요 시공 포인트**:',
        highlights,
        ...(bodyText ? ['', bodyText] : []),
      ].join('\n');
    })
    .join('\n\n---\n\n');

  const socialLines = [
    company.social.naverBlog.url ? `- 네이버 블로그: ${company.social.naverBlog.url}` : null,
    company.social.youtube.url
      ? `- 유튜브 (인테리어실무반): ${company.social.youtube.url} (고유 ID: ${company.social.youtube.channelUrl || 'https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g'})`
      : null,
    company.social.instagram.url ? `- 인스타그램: ${company.social.instagram.url}` : null,
    company.social.facebook?.url ? `- 페이스북 (인테리어실무반): ${company.social.facebook.url}` : null,
  ]
    .filter(Boolean)
    .join('\n');

  const body = `# ${company.fullName} — 전체 AI 지식 문서 (llms-full.txt)

> ${company.tagline}

## 1. 공식 업체 정보 (NAP · 위치 · 영업시간)

- **공식 상호**: ${company.fullName}
- **대표자 / 사업자등록번호**: ${company.ceoName} / ${company.businessNumber} (개업일 ${company.foundingDate})
- **대표전화 / 이메일**: ${company.phone} (${company.phoneInternational}) / ${company.email}
- **도로명 주소**: ${company.address.full} (우편번호 ${company.address.postalCode})
- **매장 · 쇼룸 구성**: ${company.address.detail}
- **좌표 (WGS84)**: 위도 ${company.address.geo?.latitude ?? 35.132873}, 경도 ${company.address.geo?.longitude ?? 128.965382}
- **네이버 지도**: ${company.address.naverMapUrl}
- **카카오맵**: ${company.address.kakaoMapUrl}
- **영업시간**: ${company.hours.summary} (${company.hours.note})
- **시공 · 자재 공급 가능 지역**: ${company.serviceAreas.join(' / ')}
- **공식 웹사이트**: ${baseUrl}/${estimatorFullLine}
- **전문 가이드 허브**: ${baseUrl}/guides
- **1층 건자재 도소매 · 보닥필름 m단위 컷팅 직공급 단가표**: ${baseUrl}/materials
- **권역별 시공 안내 허브**: ${baseUrl}/areas
- **요약 AI 문서**: ${baseUrl}/llms.txt
- **사이트맵**: ${baseUrl}/sitemap-index.xml

${company.description}

## 1-2. 핵심 설계·시공 기준 (Material Base · Architectural Detail · Showroom · Trust)

1. **30년 건자재 직영 기반**: 두 세대를 이어온 건자재 직영 인프라와 현대L&C 보닥필름 경남 총판을 바탕으로, 자재의 물성과 시공성을 가장 정확하게 이해하고 제안합니다.
2. **구조적 기본기와 정밀 마감**: 1등급 단열 창호·이중 방수 같은 기초 공정부터 무몰딩·9mm 슬림 문선·히든도어·조적욕조까지 오차 없는 마감을 구현합니다.
3. **2F 예약제 자재 쇼룸**: 1층 실무 자재 공간과 분리된 2층 상담 쇼룸에서 현대리바트·LX하우시스·현대L&C 실물 샘플을 조합하며 1:1 도면·3D 설계를 진행합니다.
4. **공식 파트너십 · 공공 실적**: 현대리바트 공식점(본사 직영 최대 3년 A/S)과 중소벤처기업부 여성기업확인서, 낙동아트센터·한국선급·국립수산물품질관리원 준공 실적으로 검증된 기준을 지킵니다.

## 2. 핵심 자격 및 차별화 강점

${credentialsLines}

## 3. 부산·경남·울산 권역별 시공 안내 (${AREA_HUBS.length}개 생활권)

${areaSections}

## 4. 분야별 전문 실무 가이드 (${GUIDES.length}편)

${guideSections}

## 5. 상담 및 시공 프로세스 (6단계)

${processLines}

## 6. 취급 주요 브랜드 (${(company.brandPartners || []).length}개사) 및 건자재 스펙 표

| 브랜드 | 분류 | 구분 | 주요 취급 품목 |
| --- | --- | --- | --- |
${brandLines}

### 자재 분류별 스펙 요약

| 자재 분류 | 주요 취급 브랜드 및 제품군 | 특징 및 적용 분야 |
| --- | --- | --- |
${materialsLines}

## 7. 시공 사례 포트폴리오 전체 상세 (${projects.length}건)

${projectSections}

## 8. 자주 묻는 질문 전체 (FAQ ${company.faqs.length}건)

${faqLines}

## 9. 공식 채널

${socialLines}
`;

  return new Response(body, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
    },
  });
};
