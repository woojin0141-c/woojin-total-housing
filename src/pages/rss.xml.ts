import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { getCollection } from 'astro:content';
import company from '../data/company.json';
import { GUIDES } from '../data/guides';

function parseCompletedDate(dateStr: string): Date {
  const match = String(dateStr || '').match(/^(\d{4})-(\d{2})(?:-(\d{2}))?/);
  if (match) {
    const [, y, m, d] = match;
    return new Date(`${y}-${m}-${d || '01'}T00:00:00+09:00`);
  }
  return new Date('2026-01-01T00:00:00+09:00');
}

export async function GET(context: APIContext) {
  const projects = (await getCollection('projects')).sort((a, b) => {
    const timeDiff =
      parseCompletedDate(b.data.completedDate).getTime() -
      parseCompletedDate(a.data.completedDate).getTime();
    if (timeDiff !== 0) return timeDiff;
    return a.data.order - b.data.order;
  });

  const site = context.site ?? company.siteUrl;

  const guideItems = GUIDES.map((guide) => ({
    title: `[전문 가이드] ${guide.title}`,
    description: guide.answerSummary,
    pubDate: parseCompletedDate(guide.updatedDate),
    link: `/guides/${guide.slug}/`,
    categories: ['전문 가이드', guide.shortTitle],
  }));

  const projectItems = projects.map((project) => ({
    title: project.data.title,
    description: `${project.data.category} | ${project.data.location} | ${project.data.area} — ${project.data.summary}`,
    pubDate: parseCompletedDate(project.data.completedDate),
    link: `/projects/${project.id}/`,
    categories: [project.data.category, project.data.location],
  }));

  return rss({
    title: `${company.fullName} — 시공 사례 및 전문 가이드`,
    description: company.description,
    site,
    customData: '<language>ko</language>',
    items: [...guideItems, ...projectItems],
  });
}
