import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const imageItemSchema = z.object({
  src: z.string(),
  alt: z.string(),
  section: z.string().optional(),
});

const blogLinkSchema = z.object({
  title: z.string(),
  url: z.string().url(),
});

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
    // 자동화 파이프라인(Google Drive + 네이버 블로그) 연동 시 사용하는 선택 필드
    coverImage: z.string().optional(),
    coverAlt: z.string().optional(),
    gallery: z.array(imageItemSchema).optional(),
    beforeImages: z.array(imageItemSchema).optional(),
    blogUrl: z.string().url().optional(),
    blogUrls: z.array(blogLinkSchema).optional(),
    youtubeUrl: z.string().url().optional(),
    youtubeTitle: z.string().optional(),
    youtubeVideos: z
      .array(
        z.object({
          url: z.string().url(),
          title: z.string(),
        })
      )
      .optional(),
    driveFolderId: z.string().optional(),
    needsReview: z.boolean().optional(),
  }),
});

export const collections = { projects };
