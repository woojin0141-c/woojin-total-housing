import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import company from '../../data/company.json';
import { GUIDES } from '../../data/guides';
import { AREA_HUBS } from '../../data/areas';

export const GET: APIRoute = async () => {
  const projects = (await getCollection('projects')).sort(
    (a, b) => a.data.order - b.data.order
  );

  const baseUrl = company.siteUrl.replace(/\/+$/, '');
  const generatedAt = new Date().toISOString();
  const updatedDate = generatedAt.slice(0, 10);

  const sameAs = Array.from(
    new Set(
      [
        company.social.naverBlog.url,
        company.social.youtube.url,
        company.social.youtube.channelUrl,
        company.social.instagram.url,
        'https://www.instagram.com/insil_van',
        company.social.facebook?.url,
      ].filter((u): u is string => Boolean(u && u.trim().length > 0))
    )
  );

  const payload = {
    schemaVersion: '2.0',
    generatedAt,
    updatedDate,
    organization: {
      name: company.name,
      subName: company.subName,
      fullName: company.fullName,
      tagline: company.tagline,
      description: company.description,
      siteUrl: `${baseUrl}/`,
      ceoName: company.ceoName,
      businessNumber: company.businessNumber,
      foundingDate: company.foundingDate,
      phone: company.phone,
      phoneInternational: company.phoneInternational,
      email: company.email,
      address: company.address,
      hours: company.hours,
      serviceAreas: company.serviceAreas,
      credentials: company.credentials,
      dualInstagram: [
        'https://www.instagram.com/woojin_totalhousing',
        'https://www.instagram.com/insil_van',
      ],
      sameAs,
    },
    discovery: {
      llmsTxt: `${baseUrl}/llms.txt`,
      llmsFullTxt: `${baseUrl}/llms-full.txt`,
      agentCardJson: `${baseUrl}/.well-known/agent-card.json`,
      estimateMatrixJson: `${baseUrl}/api/estimate-matrix.json`,
      metaCatalogFeedCsv: `${baseUrl}/api/meta-catalog-feed.csv`,
    },
    activePromotions: [
      {
        id: 'dongwha-2027-newyear-30',
        title: '2027년 1월 한정 동화자연마루(나투스진·그란데) 30% 특별할인',
        validFrom: '2026-12-31',
        validThrough: '2027-01-31',
        scope: '1층 건자재 도소매 단독 구매 및 2층 직영 시공 모두 적용',
        url: `${baseUrl}/estimate`,
      },
    ],
    services: [
      {
        id: 'apartment-full-remodeling',
        name: '아파트 전체 리모델링',
        summary: '부산·경남·울산 구축 올수리, 1등급 창호·단열·배관·무몰딩·9mm 문선·히든도어·매립/마그네틱 라인조명 미니멀 마감 (화명코오롱 45평·삼한골든뷰 35평·명지 호반 34평 실준공)',
      },
      {
        id: 'bathroom-remodeling',
        name: '욕실 리모델링',
        summary: '전체철거·독일 아덱스 방수, 600각 포세린·45도 졸리컷·조적욕조·매립수전·힘펠 휴젠뜨·현대리바트 바스',
      },
      {
        id: 'kitchen-interior',
        name: '주방 인테리어',
        summary: '현대리바트 키친 정품 시공(시공제품 3년 A/S), 대면형 아일랜드, 깜포르테 싱크볼',
      },
      {
        id: 'lived-in-partial-remodeling',
        name: '거주 중 부분 리모델링',
        summary: '보양·분진 차단 일자별 압축 공정 및 좁은 아이방 현대리바트 더 룸 솔루션 맞춤가구 단독 시공',
      },
      {
        id: 'film-wallpaper-flooring',
        name: '인테리어 필름·도배·바닥재',
        summary: '현대L&C 보닥필름 경남 총판 정품 리폼, LX하우시스 디아망 도배, 이건·한솔·노바마루·에디톤',
      },
      {
        id: 'public-commercial-contract',
        name: '관공서·상업 수의계약 시공',
        summary: '중소벤처기업부 여성기업확인서(SMPP 606-33-07774) 보유, 낙동아트센터·국립수산물품질관리원·한국선급(KR)·부산현대미술관 4대 공공 실적, 준불연 벽장재·방염필름·방염 타일카펫 시험성적서 및 준공 서류 일괄 지원',
      },
      {
        id: 'materials-wholesale-showroom',
        name: '1층 건자재 도소매·2층 쇼룸 상담',
        summary: '부산건축자재판매단지 1층 도소매 매장(보닥필름 m단위 컷팅·보닥월·공구/부자재) 및 2층 실물 자재 1:1 쇼룸',
      },
    ],
    counts: {
      projects: projects.length,
      guides: GUIDES.length,
      areaHubs: AREA_HUBS.length,
      brandPartners: (company.brandPartners || []).length,
      faqs: (company.faqs || []).length,
    },
    brandPartners: company.brandPartners || [],
    materials: company.materials || [],
    process: company.process || [],
    areaHubs: AREA_HUBS.map((a) => ({
      slug: a.slug,
      title: a.title,
      shortTitle: a.shortTitle,
      url: `${baseUrl}/areas/${a.slug}`,
      answerSummary: a.answerSummary,
    })),
    guides: GUIDES.map((g) => ({
      slug: g.slug,
      title: g.title,
      shortTitle: g.shortTitle,
      updatedDate: g.updatedDate,
      url: `${baseUrl}/guides/${g.slug}`,
      answerSummary: g.answerSummary,
      targetQueries: g.targetQueries,
      relatedProjectSlugs: g.relatedProjectSlugs,
      faqCount: g.faqs.length,
    })),
    projects: projects.map((p) => ({
      slug: p.id,
      title: p.data.title,
      category: p.data.category,
      location: p.data.location,
      area: p.data.area,
      duration: p.data.duration,
      completedDate: p.data.completedDate,
      url: `${baseUrl}/projects/${p.id}`,
      summary: p.data.summary,
      highlights: p.data.highlights,
      materials: p.data.materials,
      ...(p.data.blogUrl ? { blogUrl: p.data.blogUrl } : {}),
    })),
    faqs: company.faqs || [],
    discovery: {
      agentCard: `${baseUrl}/.well-known/agent-card.json`,
      companyFactsJson: `${baseUrl}/api/company-facts.json`,
      llmsTxt: `${baseUrl}/llms.txt`,
      llmsFullTxt: `${baseUrl}/llms-full.txt`,
      sitemap: `${baseUrl}/sitemap-index.xml`,
      rss: `${baseUrl}/rss.xml`,
      reservationUrl: `${baseUrl}/#reservation`,
    },
  };

  return new Response(`${JSON.stringify(payload, null, 2)}\n`, {
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
      'Access-Control-Allow-Origin': '*',
    },
  });
};
