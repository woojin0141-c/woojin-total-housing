import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import company from '../data/company.json';

export const GET: APIRoute = async () => {
  const projects = (await getCollection('projects')).sort(
    (a, b) => a.data.order - b.data.order
  );

  const baseUrl = company.siteUrl.replace(/\/+$/, '');

  const materialsLines = company.materials
    .map((m) => `- **${m.category}**: ${m.brands} — ${m.highlights}`)
    .join('\n');

  const credentialsLines = company.credentials
    .map((c) => `- **${c.title}** (${c.badge}): ${c.detail}`)
    .join('\n');

  const processLines = (company.process || [])
    .map((p) => `- **${p.step}. ${p.title}**: ${p.detail}`)
    .join('\n');

  const projectLines = projects
    .map(
      (p) =>
        `- [${p.data.title}](${baseUrl}/projects/${p.id}): ${p.data.category} | ${p.data.location} | ${p.data.area} | ${p.data.summary}`
    )
    .join('\n');

  const faqLines = company.faqs
    .map((f) => `- **Q. ${f.question}**\n  A. ${f.answer}`)
    .join('\n');

  const socialLines = [
    company.social.naverBlog.url
      ? `- 네이버 블로그: ${company.social.naverBlog.url}`
      : null,
    company.social.youtube.url
      ? `- 유튜브 (인테리어실무반): ${company.social.youtube.url}`
      : null,
    company.social.instagram.url
      ? `- 인스타그램: ${company.social.instagram.url}`
      : null,
  ]
    .filter(Boolean)
    .join('\n');

  const body = `# ${company.fullName}

> ${company.tagline}

## 업체 개요

- **상호명**: ${company.fullName}
- **대표전화**: ${company.phone}
- **주소**: ${company.address.full} (${company.address.detail})
- **영업시간**: ${company.hours.summary}
- **시공 및 공급 지역**: ${company.serviceAreas.join(', ')}
- **공식 웹사이트**: ${baseUrl}/

${company.description}

## 주요 자격 및 핵심 강점

${credentialsLines}

## 상담 및 시공 프로세스

${processLines}

## 취급 브랜드 및 건자재

${materialsLines}

## 주요 페이지 경로

- [홈페이지 (전체 안내)](${baseUrl}/): 주요 사업 영역, 시공 사례 요약, 취급 브랜드·자재 표, FAQ, 오시는 길 및 상담 문의
- [시공 사례 포트폴리오 목록](${baseUrl}/projects): 부산·경남 주거·상업·관공서 시공 사례 아카이브
- [AI 전체 지식 문서 (llms-full.txt)](${baseUrl}/llms-full.txt): 전체 시공 사례 본문·스펙 표·FAQ 전문
- [개인정보 처리방침](${baseUrl}/privacy): 상담 예약 개인정보 수집·이용 목적, 항목, 보유 기간 및 보호책임자 안내
- [RSS 피드 (XML)](${baseUrl}/rss.xml): 시공 사례 최신 글 피드
- [사이트맵 (XML)](${baseUrl}/sitemap-index.xml): 전체 정적 페이지 색인

## 시공 사례 포트폴리오

${projectLines}

## 자주 묻는 질문 (FAQ)

${faqLines}

## 공식 채널

${socialLines}
`;

  return new Response(body, {
    headers: {
      'Content-Type': 'text/plain; charset=utf-8',
    },
  });
};
