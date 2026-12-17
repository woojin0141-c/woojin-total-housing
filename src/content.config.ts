import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const projects = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/projects' }),
  schema: z.object({
    title: z.string(),
    category: z.enum(['주거 리모델링', '상업 공간', '관공서·공공기관']),
    location: z.string(),
    area: z.string(),
    duration: z.string(),
    completedDate: z.string(),
    summary: z.string(),
    highlights: z.array(z.string()),
    materials: z.array(z.string()),
    featured: z.boolean().default(true),
    order: z.number().default(99),
  }),
});

export const collections = { projects };
