import type { APIRoute } from 'astro';
import company from '../../data/company.json';
import bodaqAll from '../../data/bodaq-all-468.json';
import younglimAll from '../../data/younglim-all-343.json';
import lxZinAll from '../../data/lx-zin-catalog.json';
import baekjoAll from '../../data/baekjo-catalog.json';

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

interface BodaqEntry {
  id: string;
  code: string;
  series: string;
  image: string;
  price1m: number | null;
  flamePrice1m: number | null;
  flameType?: string;
  priceLabel?: string;
}

interface YounglimEntry {
  id: string;
  code: string;
  name?: string;
  series: string;
  image: string;
  price1m: number | null;
  flamePrice1m: number | null;
  flameType?: string;
  priceLabel?: string;
}

interface LxZinEntry {
  id: string;
  code: string;
  series: string;
  group: string;
  category: string;
  brand: string;
  name: string;
  image: string;
  priceRef: number;
  unitLabel: string;
}

interface BaekjoEntry {
  id: string;
  code: string;
  name: string;
  series: string;
  productKind?: string;
  image: string;
  priceRef: number;
}

function csvEscape(value: string): string {
  const s = String(value ?? '');
  if (/[",\r\n]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

function resolveBodaqPrice1m(entry: BodaqEntry): number {
  if (typeof entry.price1m === 'number' && entry.price1m > 0) {
    return entry.price1m;
  }
  const prefix = entry.code.replace(/[0-9\-].*$/, '').toUpperCase();
  if (['W', 'S', 'LS', 'LM', 'ZSW', 'PTW'].includes(prefix)) return 8100;
  if (['ZX', 'M', 'DM', 'PNT', 'SMT', 'HD', 'HS'].includes(prefix)) return 11000;
  if (prefix === 'CP') return 10500;
  if (['RM', 'NS', 'TNS'].includes(prefix)) return 11600;
  if (prefix === 'PNC') return 14000;
  if (prefix === 'VM') return 12700;
  if (prefix === 'PM') return 13800;
  if (prefix === 'SPW') return 14700;
  if (['LW', 'APZ'].includes(prefix)) return 16000;
  if (prefix === 'UMI') return 22000;
  if (prefix === 'RF') return 27600;
  if (prefix === 'NF') return 36300;
  return 11000;
}

function resolveYounglimPrice1m(entry: YounglimEntry): number {
  if (typeof entry.price1m === 'number' && entry.price1m > 0) {
    return entry.price1m;
  }
  const prefix = entry.code.replace(/[0-9\-].*$/, '').toUpperCase();
  if (['PS', 'PW', 'PX', 'IS'].includes(prefix)) return 8100;
  if (prefix === 'PWE') return 17000;
  return 11000;
}

export const GET: APIRoute = () => {
  const baseUrl = company.siteUrl.replace(/\/+$/, '');
  const materialsUrl = `${baseUrl}/materials`;
  const proposalUrl = `${baseUrl}/proposal/`;

  // 1. 핵심 건자재·시공 패키지 18종 (기존 ID 유지 + 2027 우진 단가표 및 실물 이미지 100% 반영)
  const coreItems: MetaCatalogRow[] = [
    {
      id: 'WJ-BODAQ-NF-SOLID-1M',
      title: '현대L&C 보닥필름 비방염 솔리드(S)·우드(W) 인테리어 필름 1m 단위 재단 컷팅 폭 1220mm (주거 창호·문틀·가구 리폼용)',
      description:
        '부산 사상구 강변대로 570 D동 7호 현대L&C 경남 공식 총판 우진토탈하우징 1층 직영 공급. S 솔리드·W 우드 비방염 정품 인테리어 필름 1m 단위 소매 재단(8,100원/m, VAT 포함 · 인테리어 업자·일반 소비자 동일가) 및 롤(30~50m) 도매 출고. 평일 08:30-18:00/토 08:30-16:00 당일 픽업 및 부산·경남 화물 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '8100 KRW',
      link: `${materialsUrl}#hyundai-nonflame`,
      image_link: `${baseUrl}/images/materials/bodaq/S216.webp`,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-NF',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 보닥필름 비방염',
      custom_label_0: '1m단위컷팅',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-BODAQ-NF-MATTE-1M',
      title: '현대L&C 보닥필름 비방염 ZX 우드·슈퍼매트·페인트 질감 인테리어 필름 1m 단위 컷팅 폭 1220mm (싱크대·붙박이장 무광 리폼)',
      description:
        '현대L&C 정품 ZX 우드·PNT 페인트·SMT 슈퍼매트 인테리어 필름 1m 단위 소매 재단(11,000원/m, PNC 페인팅 콘크리트 14,000원/m, VAT 포함 · 인테리어 업자·일반 소비자 동일가). 부산건축자재판매단지 D동 7호 1층 우진토탈하우징 직공급, 당일 현장 픽업 및 평일 15시 이전 발주 부산·경남 화물 당일 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '11000 KRW',
      link: `${materialsUrl}#hyundai-nonflame`,
      image_link: `${baseUrl}/images/materials/bodaq/PNT01.webp`,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-NF',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 보닥필름 비방염',
      custom_label_0: '무광슈퍼매트ZX',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-BODAQ-FR-SOLID-1M',
      title: '현대L&C 방염 보닥필름 솔리드·기본 우드 1m 단위 재단 컷팅 폭 1220mm (상가·학원·오피스·관공서 방염필증 성적서 지원)',
      description:
        '소방법·다중이용업소법 대응 현대L&C 방염 인테리어 필름(솔리드·기본 우드 12,500원/m, VAT 포함 · 인테리어 업자·일반 소비자 동일가) 1m 단위 소매 컷팅 및 롤 도매 공급. 정품 방염성능검사 성적서(방염필증) 발급 지원. 중소벤처기업부 여성기업확인서 보유 우진토탈하우징(부산 사상구 D동 7호) 직영 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '12500 KRW',
      link: `${materialsUrl}#hyundai-flame`,
      image_link: `${baseUrl}/images/materials/film/grade-flame.webp`,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-FR',
      product_type: '건자재 > 인테리어 필름 > 현대L&C 방염 보닥필름',
      custom_label_0: '방염필증지원',
      custom_label_1: '상가관공서납품',
    },
    {
      id: 'WJ-YOUNGLIM-NF-1M',
      title: '영림 인테리어 필름 비방염 PS 솔리드·PW 우드·PX 발렌·페인팅 1m 단위 재단 컷팅 폭 1220mm (문틀·샤시·가구 리폼 도소매)',
      description:
        '영림 정품 인테리어 필름 PS 솔리드·PW 우드·PX 발렌시리즈·페인팅 1m 단위 소매 컷팅(8,100원/m, PWE 프리미엄우드 17,000원/m, 방염 12,500원/m, VAT 포함 · 인테리어 업자·일반 소비자 동일가). 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 1층 매장 당일 픽업 및 경남 화물 출고.',
      availability: 'in stock',
      condition: 'new',
      price: '8100 KRW',
      link: `${materialsUrl}#younglim-film`,
      image_link: `${baseUrl}/images/materials/younglim/PS003.webp`,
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
        '코인텍 인테리어 필름 비방염·방염 전 라인업 1m 단위 소매 컷팅 및 롤 도매 공급(6,700원/m~, VAT 포함 · 인테리어 업자·일반 소비자 동일가). 부산건축자재판매단지 D동 7호 1층 우진토탈하우징 당일 픽업.',
      availability: 'in stock',
      condition: 'new',
      price: '6700 KRW',
      link: `${materialsUrl}#cointec-film`,
      image_link: `${baseUrl}/images/materials/film/grade-solid.webp`,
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
      image_link: `${baseUrl}/images/projects/busan-gangseo-nakdong-art-center-public/cover.webp`,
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
      image_link: `${baseUrl}/images/materials/bathroom/vent-himpel.webp`,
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
      image_link: `${baseUrl}/images/materials/tile/ardex-x18.webp`,
      brand: '아덱스 (ARDEX)',
      google_product_category: 'Hardware > Building Consumables > Adhesives & Sealants',
      item_group_id: 'WJ-BATH-MAT',
      product_type: '건자재 > 타일 부자재 > 아덱스 접착제',
      custom_label_0: '600각포세린전용',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-HANSOL-FILM-1M',
      title: '한솔홈데코 한솔필름 인테리어 필름 솔리드·우드·매트 1m 단위 재단 컷팅 폭 1220mm (부산 사상구 1층 쇼룸 직공급)',
      description:
        '한솔홈데코 정품 한솔필름(인테리어 필름) 1m 단위 소매 재단 및 롤 도매 공급(8,100원/m~, VAT 포함 · 인테리어 업자·일반 소비자 동일가). 영림필름·현대 보닥필름과 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 1층 쇼룸에서 실물 컬러 비교 후 당일 픽업·부산 경남 화물 출고 가능.',
      availability: 'in stock',
      condition: 'new',
      price: '8100 KRW',
      link: `${materialsUrl}#hansol-film`,
      image_link: `${baseUrl}/images/materials/film/grade-wood.webp`,
      brand: '한솔홈데코 (HANSOL)',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-HANSOL-FILM',
      product_type: '건자재 > 인테리어 필름 > 한솔필름',
      custom_label_0: '1m단위컷팅',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-YOUNGLIM-DOOR-SET',
      title: '영림도어 ABS 방문 도어 · 9mm 문선 · 영림몰딩 마이너스몰딩 세트 (부산 아파트 리모델링 · 반셀프 자재 직판)',
      description:
        '영림 정품 ABS 도어·9mm 슬림 문선·영림몰딩·마이너스몰딩 자재 도소매 및 부산·경남 직영 시공. 부산건축자재판매단지 D동 7호 우진토탈하우징 1층 자재 쇼룸 실물 확인 및 현장 배송 지원. 문의 051-311-0141.',
      availability: 'in stock',
      condition: 'new',
      price: '220000 KRW',
      link: `${materialsUrl}#younglim-door`,
      image_link: `${baseUrl}/images/materials/door/younglim-abs.webp`,
      brand: '영림 (YOUNGLIM)',
      google_product_category: 'Hardware > Building Materials > Doors',
      item_group_id: 'WJ-YOUNGLIM-DOOR',
      product_type: '건자재 > 도어·몰딩 > 영림도어·영림몰딩',
      custom_label_0: '9mm문선마이너스몰딩',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-DONGWHA-NATUSJIN',
      title: '동화마루 동화자연마루 나투스진 · 나투스진 그란데 광폭 강마루 1평 기준 자재 (부산 사상구 1층 쇼룸 실물 비교)',
      description:
        '동화자연마루 나투스진·나투스진 그란데(사하라라이트·이모션블랑 등 인기 패턴) 정품 광폭 강마루 도소매 및 부산·경남 직영 마루 시공. 1층 쇼룸에서 영림·한솔 필름과 실물 컬러 매칭 비교 가능.',
      availability: 'in stock',
      condition: 'new',
      price: '120000 KRW',
      link: `${materialsUrl}#dongwha-maru`,
      image_link: `${baseUrl}/images/materials/flooring/mat-wide.webp`,
      brand: '동화자연마루 (DONGWHA)',
      google_product_category: 'Hardware > Building Materials > Flooring & Carpet',
      item_group_id: 'WJ-FLOORING',
      product_type: '건자재 > 바닥재 > 동화마루 강마루',
      custom_label_0: '광폭강마루나투스진',
      custom_label_1: '부산사상구쇼룸비교',
    },
    {
      id: 'WJ-HANSOL-MARU-SB',
      title: '한솔홈데코 한솔마루 SB마루 · 한솔강마루 1평 기준 친환경 바닥재 (습기·찍힘 강한 부산 아파트 마루 추천)',
      description:
        '한솔홈데코 정품 SB마루 및 한솔강마루 부산 사상구 1층 건축자재 쇼룸 실물 샘플 비교·도소매 공급 및 직영 시공. 동화마루와 실물 질감·색상 직접 비교 가능.',
      availability: 'in stock',
      condition: 'new',
      price: '115000 KRW',
      link: `${materialsUrl}#hansol-maru`,
      image_link: `${baseUrl}/images/materials/flooring/mat-hansol-sb-stone.webp`,
      brand: '한솔홈데코 (HANSOL)',
      google_product_category: 'Hardware > Building Materials > Flooring & Carpet',
      item_group_id: 'WJ-FLOORING',
      product_type: '건자재 > 바닥재 > 한솔마루 SB마루',
      custom_label_0: '친환경SB강마루',
      custom_label_1: '부산사상구쇼룸비교',
    },
    {
      id: 'WJ-HANSOL-STORYBOARD',
      title: '한솔홈데코 한솔스토리보드 무광 PET 가구 보드 (싱크대·붙박이장·아일랜드식탁 주방 가구 자재 부산 직판)',
      description:
        '한솔홈데코 정품 한솔스토리보드(포그그레이·도브화이트 등 무광 PET 친환경 가구재) 부산 사상구 1층 자재 매장 도소매 출고 및 2층 스튜디오 맞춤 싱크대·붙박이장 직영 제작.',
      availability: 'in stock',
      condition: 'new',
      price: '65000 KRW',
      link: `${materialsUrl}#hansol-storyboard`,
      image_link: `${baseUrl}/images/materials/kitchen/grade-pet.webp`,
      brand: '한솔홈데코 (HANSOL)',
      google_product_category: 'Hardware > Building Materials > Lumber & Sheet Stock',
      item_group_id: 'WJ-FURNITURE-BOARD',
      product_type: '건자재 > 가구재 > 한솔스토리보드',
      custom_label_0: '무광PET가구재',
      custom_label_1: '부산사상구당일픽업',
    },
    {
      id: 'WJ-LX-DIAMANT-WALL',
      title: 'LX지인 디아망벽지 회벽·퓨어화이트 프리미엄 실크벽지 1롤 (마이너스몰딩·9mm문선·실링팬·융스위치 최적 조합)',
      description:
        'LX하우시스 지인 디아망 회벽·퓨어화이트 등 도장 질감 프리미엄 실크벽지 부산 사상구 1층 자재 공급 및 2층 직영 도배 시공. 영림필름·동화마루·한솔마루와 실물 매칭 상담 지원.',
      availability: 'in stock',
      condition: 'new',
      price: '58000 KRW',
      link: `${materialsUrl}#lx-diamant`,
      image_link: `${baseUrl}/images/materials/wallpaper/grade-diamant.webp`,
      brand: 'LX지인 (LX Z:IN)',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-WALLPAPER',
      product_type: '건자재 > 벽지 > LX지인 디아망벽지',
      custom_label_0: '회벽질감프리미엄벽지',
      custom_label_1: '부산사상구쇼룸비교',
    },
    {
      id: 'WJ-DONGWHA-2027-PROMO',
      title: '2027 새해 한정 동화마루 나투스진·그란데 30% 특별할인 강마루 1평 기준 (부산 사상구 쇼룸 직영 · 2027년 1월 31일까지)',
      description:
        '2027년 1월 한정 동화자연마루 나투스진·그란데 광폭 강마루 30% 특별할인 프로모션. 1층 건자재 단독 구매(도소매) 및 2층 직영 마루 시공 모두 적용. 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 쇼룸 실물 비교·무료 상담 051-311-0141.',
      availability: 'in stock',
      condition: 'new',
      price: '84000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/flooring/mat-wide.webp`,
      brand: '동화자연마루 (DONGWHA)',
      google_product_category: 'Hardware > Building Materials > Flooring & Carpet',
      item_group_id: 'WJ-FLOORING-PROMO',
      product_type: '프로모션 > 바닥재 > 동화마루 2027 새해 30% 특가',
      custom_label_0: '2027새해30%특가',
      custom_label_1: '부산사상구쇼룸직영',
    },
    {
      id: 'WJ-PUBLIC-WOMEN-BIZ',
      title: '부산·경남 관공서·공공기관 여성기업 수의계약 인테리어 시공 (SMPP 606-33-07774 · 준불연 보닥월·방염필름 시험성적서 원스톱)',
      description:
        '중소벤처기업부 여성기업확인서(대표 구순진 · 606-33-07774 · SMPP 실시간 조회) 및 실내건축공사업 면허 보유 우진토탈하우징의 공공기관·학교·관공서 수의계약 인테리어 시공. 낙동아트센터·국립수산물품질관리원·한국선급(KR)·부산현대미술관 4대 공공 준공 실적 및 방염필증·준불연 성적서 원스톱 대응.',
      availability: 'in stock',
      condition: 'new',
      price: '10000000 KRW',
      link: `${baseUrl}/guides/busan-public-interior-contract`,
      image_link: `${baseUrl}/images/projects/busan-gangseo-nakdong-art-center-public/cover.webp`,
      brand: '우진토탈하우징 (여성기업)',
      google_product_category: 'Business & Industrial > Construction',
      item_group_id: 'WJ-PUBLIC-CONTRACT',
      product_type: '시공 서비스 > 관공서·공공기관 > 여성기업 수의계약 인테리어',
      custom_label_0: '여성기업수의계약',
      custom_label_1: '부산경남관공서실적',
    },
    {
      id: 'WJ-MINIMAL-9MM-30PY',
      title: '부산 30평대 아파트 무몰딩·무걸레받이·9mm 슬림 문선·히든도어·라인조명 미니멀 올수리 패키지 (실내건축공사업 면허 · VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징의 부산 아파트 미니멀 올수리 패키지(공사비 VAT 별도). 석고 평탄화 목공·9mm 문선·히든도어·매립/마그네틱 라인조명·LX 디아망·현대L&C 보닥필름 일괄 직영 시공.',
      availability: 'in stock',
      condition: 'new',
      price: '45000000 KRW',
      link: `${baseUrl}/guides/busan-minimal-interior-molding`,
      image_link: `${baseUrl}/images/materials/wood/frame-9mm.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-APARTMENT-MINIMAL',
      product_type: '시공 서비스 > 주거 리모델링 > 무몰딩 9mm 문선 미니멀 올수리',
      custom_label_0: '무몰딩9mm문선히든도어',
      custom_label_1: '부산아파트미니멀올수리',
    },
    {
      id: 'WJ-LIVART-THEROOM-KIDS',
      title: '현대리바트 더 룸 솔루션 좁은 아이방·학생방 맞춤 수납가구 패키지 (본사 직영 3년 A/S · 부산·김해·울산 실준공)',
      description:
        '2~3평 작은 방의 수납·책상·침대 동선을 최적화하는 현대리바트 공식점 더 룸 솔루션 맞춤 시공(본사 직영 최대 3년 A/S, VAT 별도). 하단 가락타운·김해 삼계구산·정관 한진해모로·울산 다운2우미린 5건 이상 실준공 완료.',
      availability: 'in stock',
      condition: 'new',
      price: '2800000 KRW',
      link: `${baseUrl}/guides/busan-small-kids-room-livart-theroom-guide`,
      image_link: `${baseUrl}/images/projects/busan-gimhae-livart-theroom-study/cover.webp`,
      brand: '현대리바트 (HYUNDAI LIVART)',
      google_product_category: 'Furniture > Bedroom Furniture',
      item_group_id: 'WJ-KIDS-ROOM',
      product_type: '시공 서비스 > 맞춤가구 > 현대리바트 더 룸 솔루션',
      custom_label_0: '현대리바트3년AS',
      custom_label_1: '좁은아이방맞춤가구',
    },
    {
      id: 'WJ-LIVART-WIN-L4',
      title: '현대리바트 리바트 윈도우 L4 30평 1세대 기준 1등급 창호(샷시) 공식 소비자가 (공사비 VAT 별도 · 철거/양중/보양 제외)',
      description:
        '현대리바트 공식 대리점 우진토탈하우징의 리바트 윈도우 L4 30평 아파트 1세대 기준 공식 소비자가(비확장 9,124,000원 / 확장 9,067,000원, VAT 별도, 철거·양중·보양 제외). 거실·방 발코니 24mm 유리·자동핸들·주방 터닝도어 포함. 실내건축공사업 면허 보유 직영 시공.',
      availability: 'in stock',
      condition: 'new',
      price: '9124000 KRW',
      link: `${baseUrl}/guides/busan-apartment-window-sash-comparison`,
      image_link: `${baseUrl}/images/materials/sash/livart-l3.webp`,
      brand: '현대리바트 (HYUNDAI LIVART)',
      google_product_category: 'Hardware > Building Materials > Windows',
      item_group_id: 'WJ-LIVART-WINDOW',
      product_type: '건자재 > 창호·샷시 > 현대리바트 리바트 윈도우 L4',
      custom_label_0: '리바트윈도우L4',
      custom_label_1: '30평창호공식소비자가',
    },
    {
      id: 'WJ-LIVART-WIN-L4P',
      title: '현대리바트 리바트 윈도우 L4+ 30평 1세대 기준 고급 단열 창호(샷시) 공식 소비자가 (공사비 VAT 별도 · 철거/양중/보양 제외)',
      description:
        '현대리바트 리바트 윈도우 L4+ 30평 1세대 기준 공식 소비자가(비확장 9,759,000원 / 확장 9,889,000원, VAT 별도, 철거·양중·보양 제외). 거실·방 발코니 고단열 L4+ 단창·이중창·자동핸들·터닝도어 구성. 부산·경남 실측 상담 051-311-0141.',
      availability: 'in stock',
      condition: 'new',
      price: '9759000 KRW',
      link: `${baseUrl}/guides/busan-apartment-window-sash-comparison`,
      image_link: `${baseUrl}/images/materials/sash/balcony-double.webp`,
      brand: '현대리바트 (HYUNDAI LIVART)',
      google_product_category: 'Hardware > Building Materials > Windows',
      item_group_id: 'WJ-LIVART-WINDOW',
      product_type: '건자재 > 창호·샷시 > 현대리바트 리바트 윈도우 L4+',
      custom_label_0: '리바트윈도우L4플러스',
      custom_label_1: '30평창호공식소비자가',
    },
    {
      id: 'WJ-LIVART-WIN-L6',
      title: '현대리바트 리바트 윈도우 L6 30평 1세대 기준 프리미엄 창호(샷시) 공식 소비자가 (공사비 VAT 별도 · 철거/양중/보양 제외)',
      description:
        '현대리바트 최상위 라인 리바트 윈도우 L6 30평 1세대 기준 공식 소비자가(비확장 10,424,000원 / 확장 10,762,000원, VAT 별도, 철거·양중·보양 제외). 해안가·고층 아파트 풍압·단열·방음 특화 1등급 창호 직영 시공.',
      availability: 'in stock',
      condition: 'new',
      price: '10424000 KRW',
      link: `${baseUrl}/guides/busan-apartment-window-sash-comparison`,
      image_link: `${baseUrl}/images/materials/sash/kcc-homecc.webp`,
      brand: '현대리바트 (HYUNDAI LIVART)',
      google_product_category: 'Hardware > Building Materials > Windows',
      item_group_id: 'WJ-LIVART-WINDOW',
      product_type: '건자재 > 창호·샷시 > 현대리바트 리바트 윈도우 L6',
      custom_label_0: '리바트윈도우L6프리미엄',
      custom_label_1: '30평창호공식소비자가',
    },
    {
      id: 'WJ-KUJEONG-GRANDTEX',
      title: '구정마루 그랜드텍스쳐 초광폭 원목질감 강마루 1평 기준 자재 (부산 사상구 쇼룸 실물 비교 · 직영 시공)',
      description:
        '구정마루 정품 그랜드텍스쳐 초광폭 원목질감 강마루 1평 기준 자재(104,900원/평, 시공 노무비 별도). 부산 사상구 강변대로 570 D동 7호 우진토탈하우징 쇼룸 실물 비교 및 부산·경남 직영 시공.',
      availability: 'in stock',
      condition: 'new',
      price: '104900 KRW',
      link: `${baseUrl}/proposal/`,
      image_link: `${baseUrl}/images/materials/flooring/mat-gangmaru.webp`,
      brand: '구정마루 (KUJEONG)',
      google_product_category: 'Hardware > Building Materials > Flooring & Carpet',
      item_group_id: 'WJ-FLOORING',
      product_type: '건자재 > 바닥재 > 구정마루 그랜드텍스쳐',
      custom_label_0: '구정마루초광폭',
      custom_label_1: '부산사상구쇼룸비교',
    },
    {
      id: 'WJ-KUJEONG-MARVELLOUS',
      title: '구정마루 마뷸러스 프리미엄 대리석·타일 질감 광폭 강마루 1평 기준 자재 (부산 사상구 쇼룸 직영 시공)',
      description:
        '구정마루 정품 마뷸러스 대리석·타일 질감 광폭 강마루 1평 기준 자재(115,600원/평, 시공 노무비 별도). 포세린 타일 감성과 마루의 보행감을 결합한 프리미엄 바닥재 직영 시공.',
      availability: 'in stock',
      condition: 'new',
      price: '115600 KRW',
      link: `${baseUrl}/proposal/`,
      image_link: `${baseUrl}/images/materials/flooring/mat-editone.webp`,
      brand: '구정마루 (KUJEONG)',
      google_product_category: 'Hardware > Building Materials > Flooring & Carpet',
      item_group_id: 'WJ-FLOORING',
      product_type: '건자재 > 바닥재 > 구정마루 마뷸러스',
      custom_label_0: '구정마루마뷸러스',
      custom_label_1: '부산사상구쇼룸비교',
    },
    {
      id: 'WJ-PKG-24-ECO',
      title: '부산 24평 아파트 실속형 올수리 표준 패키지 (평당 85만 · 광폭합지·2.2T장판·욕실덧방·일자싱크대 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 24평 실속형 올수리 표준 패키지(20,400,000원, 공사비 VAT 별도, 창호·확장 별도). 임대·가성비 리뉴얼 최적화 구성.',
      availability: 'in stock',
      condition: 'new',
      price: '20400000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/flooring/mat-sheet.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 24평 올수리 > 실속형 패키지',
      custom_label_0: '24평실속형올수리',
      custom_label_1: '실내건축공사업면허',
    },
    {
      id: 'WJ-PKG-24-STD',
      title: '부산 24평 아파트 표준형 올수리 패키지 (평당 120만 · 실크벽지·한솔강마루·표준욕실·PET싱크대·3연동중문 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 24평 실거주 표준형 올수리 패키지(28,800,000원, 공사비 VAT 별도, 창호·확장 별도). 친환경 실크도배·한솔 강마루·표준 욕실·PET E0 싱크대·초슬림 3연동 중문 포함.',
      availability: 'in stock',
      condition: 'new',
      price: '28800000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/mid-door/type-3slide.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 24평 올수리 > 표준형 패키지',
      custom_label_0: '24평표준형올수리',
      custom_label_1: '실내건축공사업면허',
    },
    {
      id: 'WJ-PKG-24-PRO',
      title: '부산 24평 아파트 고급형 올수리 패키지 (평당 160만 · LX디아망·광폭강마루·600각포세린욕실·9mm문선 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 24평 고급형 올수리 패키지(38,400,000원, 공사비 VAT 별도, 창호·확장 별도). LX 디아망·광폭 강마루·600각 포세린 졸리컷 욕실·9mm 문선·우물천장 간접조명 포함.',
      availability: 'in stock',
      condition: 'new',
      price: '38400000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/ref-renders/bath-hotel-600-beige.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 24평 올수리 > 고급형 패키지',
      custom_label_0: '24평고급형올수리',
      custom_label_1: '실내건축공사업면허',
    },
    {
      id: 'WJ-PKG-32-ECO',
      title: '부산 32평 아파트 실속형 올수리 패키지 (평당 85만 · 광폭합지·2.2T장판·욕실2칸기본·싱크대+신발장 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 32평 실속형 올수리 패키지(27,200,000원, 공사비 VAT 별도, 창호·확장 별도). 실속 예산으로 30평대 전체 리뉴얼.',
      availability: 'in stock',
      condition: 'new',
      price: '27200000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/kitchen/layout-linear.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 32평 올수리 > 실속형 패키지',
      custom_label_0: '32평실속형올수리',
      custom_label_1: '실내건축공사업면허',
    },
    {
      id: 'WJ-PKG-32-STD',
      title: '부산 32평 아파트 표준형 올인원 올수리 패키지 (평당 120만 · 실크도배·한솔강마루·욕실2칸·PET싱크대/붙박이장 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 대표 32평 표준형 올인원 올수리 패키지(38,500,800원, 공사비 VAT 별도, 창호·확장 별도). 친환경 실크도배·한솔 강마루·욕실 2칸 풀셋팅·PET E0 싱크대/붙박이장·3연동 중문 포함.',
      availability: 'in stock',
      condition: 'new',
      price: '38500800 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/kitchen/layout-island.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 32평 올수리 > 표준형 패키지',
      custom_label_0: '32평표준형올수리',
      custom_label_1: '실내건축공사업면허',
    },
    {
      id: 'WJ-PKG-32-PRO',
      title: '부산 32평 아파트 고급형 하이엔드 올수리 패키지 (평당 160만 · LX디아망·600각포세린욕실2칸·TV반매립·간접조명 · 공사비 VAT 별도)',
      description:
        '실내건축공사업 면허 보유 우진토탈하우징 32평 하이엔드 고급형 올수리 패키지(51,200,000원, 공사비 VAT 별도, 창호·확장 별도). LX 디아망·프리미엄 마루·600각 포세린 욕실 2칸·TV 반매립박스·간접조명 풀구성.',
      availability: 'in stock',
      condition: 'new',
      price: '51200000 KRW',
      link: `${baseUrl}/estimate/`,
      image_link: `${baseUrl}/images/materials/wood/tv-artwall.webp`,
      brand: '우진토탈하우징',
      google_product_category: 'Home & Garden > Home Improvement',
      item_group_id: 'WJ-REMODEL-PKG',
      product_type: '시공 서비스 > 32평 올수리 > 고급형 패키지',
      custom_label_0: '32평고급형올수리',
      custom_label_1: '실내건축공사업면허',
    },
  ];

  // 2. 현대L&C 보닥필름 공식 전 컬러 468종 (실물 공식 스와치 + 우진 1m 단가표)
  const bodaqRows: MetaCatalogRow[] = (bodaqAll.items as BodaqEntry[]).map((entry) => {
    const priceNum = resolveBodaqPrice1m(entry);
    const flameNote =
      typeof entry.flamePrice1m === 'number' && entry.flamePrice1m > 0
        ? `방염 선택 시 ${entry.flamePrice1m.toLocaleString('ko-KR')}원/m(방염필증 지원).`
        : '방염 주문 및 시험성적서 발급 지원.';
    return {
      id: `WJ-BODAQ-${entry.code.toUpperCase()}`,
      title: `현대L&C 보닥필름 ${entry.code} (${entry.series}) 인테리어 필름 1m 단위 재단 컷팅 폭 1220mm`,
      description: `현대L&C 정품 보닥필름 ${entry.code} (${entry.series} 시리즈, 폭 1220mm) 1m 단위 소매 컷팅 ${priceNum.toLocaleString('ko-KR')}원/m (VAT 포함 · 인테리어 업자·일반 소비자 동일가). ${flameNote} 부산 사상구 강변대로 570 엄궁동 건축자재판매단지 D동 7호 1층 우진토탈하우징 직영 당일 픽업·부산경남 화물 출고 (051-311-0141).`,
      availability: 'in stock',
      condition: 'new',
      price: `${priceNum} KRW`,
      link: `${proposalUrl}?q=${encodeURIComponent(entry.code)}`,
      image_link: `${baseUrl}${entry.image}`,
      brand: '현대L&C 보닥필름',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-BODAQ-ALL',
      product_type: `건자재 > 인테리어 필름 > 현대L&C 보닥필름 > ${entry.series}`,
      custom_label_0: `현대보닥-${entry.series}`,
      custom_label_1: entry.flamePrice1m === 12500 ? '방염12500원선택가능' : '1m단위컷팅당일픽업',
    };
  });

  // 3. 영림 인테리어 필름 공식 전 컬러 343종 (실물 공식 스와치 + 우진 1m 단가표)
  const younglimRows: MetaCatalogRow[] = (younglimAll.items as YounglimEntry[]).map((entry) => {
    const priceNum = resolveYounglimPrice1m(entry);
    const displayName = entry.name ? ` ${entry.name}` : '';
    const flameNote =
      typeof entry.flamePrice1m === 'number' && entry.flamePrice1m > 0
        ? `방염 선택 시 ${entry.flamePrice1m.toLocaleString('ko-KR')}원/m(방염필증 지원).`
        : '방염 주문 및 시험성적서 발급 지원.';
    return {
      id: `WJ-YL-${entry.code.toUpperCase()}`,
      title: `영림 인테리어 필름 ${entry.code}${displayName} (${entry.series}) 1m 단위 재단 컷팅 폭 1220mm`,
      description: `영림 정품 인테리어 필름 ${entry.code}${displayName} (${entry.series} 시리즈, 폭 1220mm) 1m 단위 소매 컷팅 ${priceNum.toLocaleString('ko-KR')}원/m (VAT 포함 · 인테리어 업자·일반 소비자 동일가). ${flameNote} 부산 사상구 강변대로 570 엄궁동 건축자재판매단지 D동 7호 1층 우진토탈하우징 직영 당일 픽업·부산경남 화물 출고 (051-311-0141).`,
      availability: 'in stock',
      condition: 'new',
      price: `${priceNum} KRW`,
      link: `${proposalUrl}?q=${encodeURIComponent(entry.code)}`,
      image_link: `${baseUrl}${entry.image}`,
      brand: '영림 (YOUNGLIM)',
      google_product_category: 'Hardware > Building Materials > Wall Paneling',
      item_group_id: 'WJ-YOUNGLIM-ALL',
      product_type: `건자재 > 인테리어 필름 > 영림 필름 > ${entry.series}`,
      custom_label_0: `영림필름-${entry.series}`,
      custom_label_1: entry.flamePrice1m === 12500 ? '방염12500원선택가능' : '1m단위컷팅당일픽업',
    };
  });

  // 4. LX하우시스 지인 전체 공식 라인업 910종 (디아망·베스띠·휘앙세·방염벽지·에디톤·강마루·시트바닥재·상업용바닥재·창호·중문·숨타일·하우스타일)
  const lxGroupMap: Record<string, string> = {
    '디아망': 'WJ-LX-DIAMANT-ALL',
    '베스띠': 'WJ-LX-BESTI-ALL',
    '휘앙세 합지': 'WJ-LX-WHIANGSE-ALL',
    '방염벽지': 'WJ-LX-FLAMEWALL-ALL',
    '숨타일': 'WJ-LX-SUMTILE-ALL',
    '에디톤 월': 'WJ-LX-EDITONEWALL-ALL',
    '에디톤': 'WJ-LX-EDITONE-ALL',
    '강마루': 'WJ-LX-GANGMARU-ALL',
    '시트 바닥재': 'WJ-LX-SHEET-ALL',
    '하우스 데코타일': 'WJ-LX-HOUSETILE-ALL',
    '상업용 바닥재': 'WJ-LX-COMMERCIAL-FLOOR-ALL',
    '창호(샷시)': 'WJ-LX-WINDOW-ALL',
    '중문': 'WJ-LX-MIDDOOR-ALL',
  };
  const lxRows: MetaCatalogRow[] = (lxZinAll.items as LxZinEntry[]).map((entry) => {
    const cleanId = entry.code.replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-|-$/g, '').toUpperCase();
    const isFloor = entry.category === 'flooring';
    const isWindow = entry.group === '창호(샷시)';
    const isDoor = entry.group === '중문';
    const groupId = lxGroupMap[entry.group] || 'WJ-LX-ALL';
    return {
      id: `WJ-LX-${cleanId}`,
      title: `${entry.brand} ${entry.name} ${entry.code} (${entry.unitLabel})`,
      description: `${entry.brand} 정품 ${entry.series} ${entry.name} (${entry.code}, ${entry.unitLabel}). 부산 사상구 강변대로 570 엄궁동 건축자재판매단지 D동 7호 우진토탈하우징 1층 자재 공급 및 2층 쇼룸 실물 샘플 비교·부산/경남 직영 책임 시공 상담 (051-311-0141).`,
      availability: 'in stock',
      condition: 'new',
      price: `${entry.priceRef} KRW`,
      link: `${proposalUrl}?q=${encodeURIComponent(entry.code)}`,
      image_link: `${baseUrl}${entry.image}`,
      brand: 'LX지인 (LX Z:IN)',
      google_product_category: isWindow
        ? 'Hardware > Building Materials > Windows'
        : isDoor
          ? 'Hardware > Building Materials > Doors'
          : isFloor
            ? 'Hardware > Building Materials > Flooring & Carpet'
            : 'Hardware > Building Materials > Wall Paneling',
      item_group_id: groupId,
      product_type: isWindow
        ? '건자재 > 창호·샷시 > LX지인 창호'
        : isDoor
          ? '건자재 > 중문 > LX지인 중문'
          : isFloor
            ? `건자재 > 바닥재 > LX지인 ${entry.group}`
            : `건자재 > 벽지·벽장재 > LX지인 ${entry.group}`,
      custom_label_0: `LX-${entry.group}`,
      custom_label_1: entry.group === '방염벽지' ? '소방법방염필증지원' : '부산사상구쇼룸직영시공',
    };
  });

  // 5. 백조씽크 공식 전 라인업 104종 (깜포르테 26 · 콰이어트 5 · 주방수전 38 · 프리미엄 싱크볼 35)
  const baekjoRows: MetaCatalogRow[] = (baekjoAll.items as BaekjoEntry[]).map((entry) => {
    const cleanId = entry.code.replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-|-$/g, '').toUpperCase();
    const isFaucet = entry.productKind === '수전' || String(entry.series || '').includes('수전');
    const groupId = isFaucet
      ? 'WJ-BAEKJO-FAUCET-ALL'
      : String(entry.series || '').includes('깜포르테')
        ? 'WJ-BAEKJO-CALMFORTE-ALL'
        : String(entry.series || '').includes('콰이어트')
          ? 'WJ-BAEKJO-QUIET-ALL'
          : 'WJ-BAEKJO-PREMIUM-ALL';
    return {
      id: `WJ-BAEKJO-${cleanId}`,
      title: `${entry.name} (${entry.code})`,
      description: `백조씽크 정품 ${entry.name} (${entry.series}, ${entry.code}). 부산 사상구 강변대로 570 엄궁동 D동 7호 우진토탈하우징 주방 리모델링 직영 시공 및 정품 자재 공급 상담 (051-311-0141).`,
      availability: 'in stock',
      condition: 'new',
      price: `${entry.priceRef} KRW`,
      link: `${proposalUrl}?q=${encodeURIComponent(entry.code)}`,
      image_link: `${baseUrl}${entry.image}`,
      brand: '백조씽크 (BAEKJO)',
      google_product_category: isFaucet
        ? 'Hardware > Plumbing > Plumbing Fixtures > Faucets'
        : 'Hardware > Plumbing > Plumbing Fixtures > Sinks > Kitchen & Utility Sinks',
      item_group_id: groupId,
      product_type: isFaucet ? '건자재 > 주방 수전 > 백조씽크' : `건자재 > 주방 싱크볼 > 백조씽크 ${entry.series}`,
      custom_label_0: `백조씽크-${entry.series}`,
      custom_label_1: '주방리모델링직영시공',
    };
  });

  const items: MetaCatalogRow[] = [...coreItems, ...bodaqRows, ...younglimRows, ...lxRows, ...baekjoRows];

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
