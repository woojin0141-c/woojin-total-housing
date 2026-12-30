import type { APIRoute } from 'astro';
import company from '../../data/company.json';

export const prerender = true;

interface MetaCatalogRow {
  id: string;
  title: string;
  description: string;
  availability: string;
  condition: string;
  price: string;
  link: string;
  image_link: string;
  brand: string;
  google_product_category: string;
  item_group_id: string;
  product_type: string;
  custom_label_0: string;
  custom_label_1: string;
}

function csvEscape(value: string): string {
  const s = String(value ?? '');
  if (/[",\r\n]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

export const GET: APIRoute = () => {
  const baseUrl = company.siteUrl.replace(/\/+$/, '');
  const materialsUrl = `${baseUrl}/materials`;
  const showroomImg = `${baseUrl}/images/ig-covers/showroom-materials.jpg`;
  const heroImg = `${baseUrl}/images/ig-covers/woojin-studio-og.jpg`;

  // 4계층 피드 최적화 (정체성 서술형 상품명 + 명시적 스펙/규격 + 신뢰/출고 + 맥락)
  const items: MetaCatalogRow[] = [
    {
      id: 'WJ-BODAQ-NF-SOLID-1M',
      title: '현대L&C 보닥필름 비방염 솔리드·우드 인테리어 필름 1m 단위 재단 컷팅 폭 1220mm (주거 창호·문틀·가구 리폼용)',
      description:
        '부산 사상구 강변대로 570 D동 7호 현대L&C 경남 공식 총판 우진토탈하우징 1층 직영 공급. W·S·LS·LM·ZSW·PTW 비방염 정품 인테리어 필름 1m 단위 소매 재단 및 롤(30~50m) 도매 출고. 일반·반셀프 고객 시공자 도매가 직공급(VAT 별도), 평일 08:30-18:00/토 08:30-16:00 당일 픽업 및 부산·경남 화물 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '7300 KRW',
      link: `${materialsUrl}#hyundai-nonflame`,
      image_link: showroomImg,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-NF',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 보닥필름 비방염',
      custom_label_0: '1m단위컷팅',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-BODAQ-NF-MATTE-1M',
      title: '현대L&C 보닥필름 비방염 슈퍼매트·페인트·스톤 질감 인테리어 필름 1m 단위 컷팅 폭 1220mm (싱크대·붙박이장 무광 리폼)',
      description:
        '현대L&C 정품 M·DM·ZX·PNT·SMT·HD·HS 무광 슈퍼매트·페인트·스톤 인테리어 필름 1m 단위 소매 재단. 부산건축자재판매단지 D동 7호 1층 우진토탈하우징 시공자 도매가 직공급(VAT 별도), 당일 현장 픽업 및 평일 15시 이전 발주 부산·경남 화물 당일 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '9900 KRW',
      link: `${materialsUrl}#hyundai-nonflame`,
      image_link: showroomImg,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-NF',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 보닥필름 비방염',
      custom_label_0: '무광슈퍼매트',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-BODAQ-FR-SOLID-1M',
      title: '현대L&C 방염 보닥필름 솔리드·우드 1m 단위 재단 컷팅 폭 1220mm (상가·학원·오피스·관공서 방염필증 성적서 지원)',
      description:
        '소방법·다중이용업소법 대응 현대L&C 방염 인테리어 필름(W·S·LS·LM·ZSW·PTW) 1m 단위 소매 컷팅 및 롤 도매 공급. 정품 방염성능검사 성적서(방염필증) 발급 지원. 중소벤처기업부 여성기업확인서 보유 우진토탈하우징(부산 사상구 D동 7호) 직영 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '12200 KRW',
      link: `${materialsUrl}#hyundai-flame`,
      image_link: showroomImg,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-FR',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 방염 보닥필름',
      custom_label_0: '방염필증지원',
      custom_label_1: '상가관공서납품',
    },
    {
      id: 'WJ-YOUNGLIM-NF-1M',
      title: '영림 인테리어 필름 비방염 PW·PS·PX·IS 1m 단위 재단 컷팅 폭 1220mm (문틀·샤시·가구 리폼 도소매)',
      description:
        '영림 정품 인테리어 필름 비방염 기본·매트·스톤 전 라인업 1m 단위 소매 컷팅 시공자 도매가 직공급(VAT 별도). 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 1층 매장 당일 픽업 및 경남 화물 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '7300 KRW',
      link: `${materialsUrl}#younglim-film`,
      image_link: showroomImg,
      brand: '영림 (YOUNGLIM)',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-YOUNGLIM',
      product_type: '건자재 > 인테리어 필름 > 영림 필름',
      custom_label_0: '1m단위컷팅',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-COINTEC-NF-1M',
      title: '코인텍 인테리어 필름 비방염 실속형 ITA·SD·IT·EB 1m 단위 재단 컷팅 폭 1220mm (가성비 DIY·현장 시공 도소매)',
      description:
        '코인텍 인테리어 필름 비방염·방염 전 라인업 1m 단위 소매 컷팅 및 롤 도매 공급(6,700원/m~, VAT 별도). 부산건축자재판매단지 D동 7호 1층 우진토탈하우징 당일 픽업.',
      availability: 'in stock',
      condition: 'new',
      price: '6700 KRW',
      link: `${materialsUrl}#cointec-film`,
      image_link: showroomImg,
      brand: '코인텍 (Cointec)',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-COINTEC',
      product_type: '건자재 > 인테리어 필름 > 코인텍 필름',
      custom_label_0: '실속형컷팅',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-BODAQWALL-SEMI',
      title: '현대L&C 준불연 현대보닥월 · 보닥시리즈월 스틸보드 벽면 마감재 (관공서·학교·상가·병원 준불연 시험성적서 발급)',
      description:
        '건축법 시행령 제61조·다중이용업소법 대응 현대L&C 준불연 현대보닥월 및 스틸보드 도소매 출고. 준불연 시험성적서 발급 지원 및 여성기업확인서(606-33-07774) 관공서 수의계약 대응. 부산 사상구 D동 7호 우진토탈하우징 1층 도소매·2층 실물 쇼룸.',
      availability: 'in stock',
      condition: 'new',
      price: '45000 KRW',
      link: `${materialsUrl}`,
      image_link: showroomImg,
      brand: '현대L&C',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQWALL',
      product_type: '건자재 > 준불연 내장재 > 현대보닥월',
      custom_label_0: '준불연성적서',
      custom_label_1: '관공서여성기업',
    },
    {
      id: 'WJ-HIMPEL-HUGENTTE',
      title: '힘펠 휴젠뜨 복합 욕실 환풍기 제습·온풍·드라이 정품 직공급 (부산 사상구 당일 픽업 · 욕실 리모델링 핵심 자재)',
      description:
        '호텔식 아파트 욕실 리모델링 필수 정품 힘펠 휴젠뜨 복합환풍기(제습·온풍·환기·헤어드라이) 1층 건자재 매장 직공급. 부산 사상구 강변대로 570 D동 7호 당일 픽업 및 부산·경남 화물 출고. 문의 051-311-0141.',
      availability: 'in stock',
      condition: 'new',
      price: '320000 KRW',
      link: `${materialsUrl}`,
      image_link: heroImg,
      brand: '힘펠 (HIMPEL)',
      google_product_category: 'Home & Garden > Household Appliances > Climate Control Appliances > Ventilation Fans',
      item_group_id: 'WJ-BATH-MAT',
      product_type: '건자재 > 욕실 자재 > 힘펠 휴젠뜨 환풍기',
      custom_label_0: '호텔식욕실필수',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-ARDEX-TILE-ADH',
      title: '독일 아덱스(ARDEX) 600각 대형 포세린 타일 전용 접착제·방수재·줄눈재 도소매 (부산 사상구 1층 직영 매장)',
      description:
        '600x600 대형 포세린·이태리 수입타일 들뜸 방지 전용 독일 아덱스(ARDEX) 타일접착제·이중방수재·에폭시 줄눈재 도소매 공급. 부산건축자재판매단지 D동 7호 1층 우진토탈하우징 당일 픽업 및 현장 화물 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '28000 KRW',
      link: `${materialsUrl}`,
      image_link: showroomImg,
      brand: '아덱스 (ARDEX)',
      google_product_category: 'Hardware > Building Consumables > Adhesives & Sealants',
      item_group_id: 'WJ-BATH-MAT',
      product_type: '건자재 > 타일 부자재 > 아덱스 접착제',
      custom_label_0: '600각포세린전용',
      custom_label_1: '부산사상구당일픽업',
    },
  ];

  const headers: (keyof MetaCatalogRow)[] = [
    'id',
    'title',
    'description',
    'availability',
    'condition',
    'price',
    'link',
    'image_link',
    'brand',
    'google_product_category',
    'item_group_id',
    'product_type',
    'custom_label_0',
    'custom_label_1',
  ];

  const lines = [
    headers.join(','),
    ...items.map((item) => headers.map((h) => csvEscape(item[h])).join(',')),
  ];

  return new Response('\uFEFF' + lines.join('\r\n') + '\r\n', {
    status: 200,
    headers: {
      'Content-Type': 'text/csv; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
      'Access-Control-Allow-Origin': '*',
    },
  });
};
