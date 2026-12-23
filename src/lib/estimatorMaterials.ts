import fs from 'node:fs';
import path from 'node:path';
import type { CollectionEntry } from 'astro:content';

export interface CatalogOptionWithAsset {
  id: string;
  processId: string;
  stepId: string;
  label: string;
  specSummary: string;
  brand: string;
  priceMode: 'base' | 'delta' | 'unit';
  minAmount: number;
  maxAmount: number;
  priceBadge: string;
  productImage: string;
  imageExists: boolean;
  showroomAvailable: boolean;
  pros: string;
  tip: string;
  autoUnlockStepIds: string[];
  tags: string[];
  svgKind?: string;
  unitLabel?: string;
  defaultQty?: number;
  maxQty?: number;
  estimatedLengthM?: string;
  multiplier?: number;
  triggersLargeTileLabor?: boolean;
  triggersPlumbingWork?: boolean;
  scaleByPyeong?: boolean;
  defaultChecked?: boolean;
}

export interface SettingGalleryItem {
  slug: string;
  title: string;
  category: string;
  location: string;
  area: string;
  coverImage: string;
  coverAlt: string;
  galleryImages: { src: string; alt: string }[];
  materials: string[];
  summary: string;
  order: number;
  searchText: string;
}

/**
 * 빌드 타임에 public/images/materials/ 실물 사진 존재 여부를 자동 감지합니다.
 * 해당 경로에 WebP 파일만 올리고 재빌드하면 코드 수정 없이 실물 사진으로 즉시 전환됩니다.
 */
export function hydrateCatalogWithDiskImages<T extends { options: Record<string, unknown>[] }>(
  catalog: T
): T & { options: CatalogOptionWithAsset[] } {
  const publicRoot = path.join(process.cwd(), 'public');
  const options = (catalog.options || []).map((opt) => {
    const imgPath = String(opt.productImage || '');
    const cleanRel = imgPath.split('?')[0].replace(/^\/+/, '');
    const diskPath = cleanRel ? path.join(publicRoot, cleanRel) : '';
    const imageExists = Boolean(diskPath && fs.existsSync(diskPath));
    return {
      ...(opt as unknown as CatalogOptionWithAsset),
      imageExists,
    };
  });

  return {
    ...catalog,
    options,
  };
}

/**
 * Astro 빌드 시 src/content/projects/*.md 전체를 스캔해
 * 견적기 우측 세팅 사진 자동 매칭용 경량 인덱스(settingGallery)를 생성합니다.
 */
export function buildSettingGalleryIndex(
  projects: CollectionEntry<'projects'>[]
): SettingGalleryItem[] {
  return [...projects]
    .sort((a, b) => a.data.order - b.data.order)
    .filter((p) => Boolean(p.data.coverImage))
    .map((p) => {
      const galleryImages = (p.data.gallery || []).slice(0, 4).map((g) => ({
        src: g.src,
        alt: g.alt || p.data.title,
      }));
      const searchParts = [
        p.data.title,
        p.data.category,
        p.data.location,
        p.data.area,
        p.data.summary,
        ...(p.data.materials || []),
        ...(p.data.highlights || []),
        p.id,
      ];
      return {
        slug: p.id,
        title: p.data.title,
        category: p.data.category,
        location: p.data.location,
        area: p.data.area,
        coverImage: p.data.coverImage || '/images/hero-minimal.webp',
        coverAlt: p.data.coverAlt || p.data.title,
        galleryImages,
        materials: p.data.materials || [],
        summary: p.data.summary,
        order: p.data.order,
        searchText: searchParts.join(' '),
      };
    });
}
