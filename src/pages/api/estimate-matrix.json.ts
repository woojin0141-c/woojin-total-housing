import type { APIRoute } from 'astro';
import company from '../../data/company.json';

export const prerender = true;

export const GET: APIRoute = () => {
  const baseUrl = company.siteUrl.replace(/\/+$/, '');
  const payload = {
    schemaVersion: '2.1',
    updatedAt: '2026-12-31',
    currency: 'KRW',
    taxPolicy: {
      mode: 'VAT_EXCLUDED',
      vatRate: 0.1,
      notice: '모든 표시 공사비 및 1층 자재 직공급 단가는 부가가치세(VAT) 별도 기준입니다. 세금계산서·현금영수증 발행 시 10%가 가산됩니다.',
    },
    areaBasis: {
      fullRemodeling: '공급면적(평형) 기준 (전용면적 병기)',
      newApartmentPackages2027: '전용면적(㎡) 기준 (공급 평형 병기)',
    },
    provider: {
      name: company.fullName,
      businessNumber: company.businessNumber,
      constructionLicense: company.constructionLicense || '실내건축공사업 면허 보유',
      phone: company.phone,
      address: company.address.full,
      hours: company.hours.summary,
      reservationEndpoint: `${baseUrl}/api/inquiry`,
      reservationPage: `${baseUrl}/#reservation`,
      estimatorPage: `${baseUrl}/estimate/`,
      materialsPage: `${baseUrl}/materials/`,
    },
    fullRemodeling: [
      { area: '20평대 (공급 20~26평 · 전용 59㎡)', economy: '2,500만~3,200만 원', standard: '3,300만~4,200만 원', premium: '4,200만~5,200만 원', sashAddOn: '+640만~930만 원' },
      { area: '30평대 (공급 30~35평 · 전용 74~84㎡)', economy: '3,200만~4,000만 원', standard: '4,300만~5,300만 원', premium: '5,500만~6,800만 원', sashAddOn: '+850만~1,320만 원' },
      { area: '40평대 이상 (공급 40평+ · 전용 102㎡+)', economy: '4,400만~5,600만 원', standard: '5,800만~7,500만 원', premium: '7,500만~9,500만 원', sashAddOn: '+1,230만~1,780만 원' },
    ],
    bathroomGrades: [
      { grade: '부분 교체 (도기·수전·악세서리)', priceRange: '150만 원대~', duration: '1일' },
      { grade: '덧방 시공 (300×600 타일 기본)', priceRange: '220만~290만 원', duration: '2~3일' },
      { grade: '현대리바트 바스 (본사 직영 3년 A/S)', priceRange: '320만~410만 원', duration: '3~4일' },
      { grade: '600각 포세린 호텔형 (45도 졸리컷·휴젠뜨)', priceRange: '360만~480만 원', duration: '4~5일' },
      { grade: '전체 철거·조적욕조·매립수전 하이엔드', priceRange: '480만 원 이상', duration: '5~7일' },
    ],
    newApartmentPackages2027: [
      { tier: '실속 필수 패키지', area59: '290만~370만 원', area72_84: '330만~420만 원', scope: '현관 중문 · 바이오 탄성코트 · 에폭시 줄눈 · 실링팬/기본 간접등' },
      { tier: '베스트 인기 패키지', area59: '460만~590만 원', area72_84: '530만~680만 원', scope: '필수형 + 현대L&C 보닥필름 톤 통일 + 키친핏 냉장고장/홈바 + COB 조명' },
      { tier: '하이엔드 풀업그레이드', area59: '780만~1,050만 원', area72_84: '890만~1,220만 원', scope: '인기형 + 전체 LX 디아망 회벽 도배 + 현대리바트 더 룸 솔루션 맞춤가구' },
    ],
    filmCuttingDirectSupply: {
      location: '부산광역시 사상구 강변대로 570, D동 7호 (1층 직영 매장)',
      policy: '인테리어 업자·일반 소비자·반셀프 고객 모두 동일가 직공급 (1m 단위 소매 재단 컷팅, 폭 1,220mm 표준, 부가세 포함)',
      hyundaiBodaqNonFlamePerMeter: '8,100원~27,600원',
      hyundaiBodaqFlamePerMeter: '12,500원~36,300원',
      younglimPerMeter: '8,100원~25,900원',
      cointecPerMeter: '6,700원~24,300원',
      certificates: ['방염성능검사 성적서(방염필증)', '준불연 시험성적서(현대보닥월)'],
      logistics: '평일 08:30-18:00 / 토요일 08:30-16:00 당일 픽업 · 평일 15:00 이전 발주 부산/경남 화물 당일 출고',
    },
  };

  return new Response(JSON.stringify(payload, null, 2), {
    status: 200,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
      'Access-Control-Allow-Origin': '*',
    },
  });
};
