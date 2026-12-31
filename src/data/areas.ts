export interface AreaSolutionRow {
  issue: string;
  characteristic: string;
  solution: string;
}

export interface AreaFaq {
  question: string;
  answer: string;
}

export interface AreaHubItem {
  slug: string;
  eyebrow: string;
  regionName: string;
  shortTitle: string;
  title: string;
  metaDescription: string;
  updatedDate: string;
  ogImage: string;
  answerSummary: string;
  locationKeywords: string[];
  fallbackProjectSlugs: string[];
  relatedGuideSlugs: string[];
  keyFacts: { label: string; value: string }[];
  solutionTableTitle: string;
  solutions: AreaSolutionRow[];
  faqs: AreaFaq[];
  inquiryScope: '전체 리모델링' | '부분 시공' | '건자재 · 쇼룸';
}

export const AREA_HUBS: AreaHubItem[] = [
  {
    slug: 'busan-gangseo-myeongji',
    eyebrow: 'Service Area 01 · Busan Gangseo & Myeongji',
    regionName: '부산 강서구 명지',
    shortTitle: '강서구 · 명지국제신도시 · 오션시티',
    title: '부산 강서구 · 명지국제신도시 · 오션시티 인테리어 리모델링',
    metaDescription:
      '부산 강서구 명지국제신도시·오션시티 아파트 리모델링, 호텔식 욕실(600각 포세린·브론즈유리), 현대리바트 주방·맞춤가구, 낙동아트센터 공공시설 시공 실적을 보유한 우진토탈하우징 지역 전문 안내.',
    updatedDate: '2026-12-23',
    ogImage: '/images/projects/myeongji-hobanjium-34py-remodeling/cover.webp',
    answerSummary:
      '부산 강서구 명지국제신도시·오션시티는 10년 차 전후 준신축 대단지(명지대방노블랜드·호반베르디움·엘크루블루오션·퀸덤 등)와 해안가 해풍 환경이 공존하는 지역입니다. 사상구 부산건축자재판매단지에서 차량 15분 거리의 우진토탈하우징(051-311-0141)은 명지 주거·욕실 부분 시공부터 낙동아트센터(987석 콘서트홀) 공공시설까지 최다 실적을 보유하고 있습니다.',
    locationKeywords: ['강서구', '명지'],
    fallbackProjectSlugs: [
      'myeongji-hobanjium-34py-remodeling',
      'busan-gangseo-myeongji-daebang-34py-bathroom',
      'myeongji-elcru-blueocean-47py-remodeling',
      'busan-gangseo-myeongji-qeendem-bathroom-remodeling',
      'busan-gangseo-nakdong-art-center-public',
    ],
    relatedGuideSlugs: [
      'busan-myeongji-bathroom-remodeling',
      'busan-minimal-interior-molding',
      'busan-interior-film-reform-vs-replace',
    ],
    keyFacts: [
      { label: '주요 대상 단지', value: '명지대방노블랜드 · 호반베르디움 · 엘크루블루오션 · 퀸덤 · 에코델타시티' },
      { label: '쇼룸 접근성', value: '사상 엄궁동 부산건축자재판매단지 1·2층 쇼룸 차량 약 15분' },
      { label: '핵심 인기 공정', value: '이태리 600각 포세린 욕실 · 무몰딩/간접조명 · 보닥필름 리폼 · 리바트 가구' },
      { label: '공공 검증 실적', value: '명지국제신도시 낙동아트센터 1·2차 방염필름·타일카펫 시공 완료' },
    ],
    solutionTableTitle: '명지국제신도시 · 오션시티 주거·상업 환경별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '해풍 · 해안가 결로 및 창호 틈새',
        characteristic: '낙동강 하구·바다 인접 단지로 겨울철 발코니 결로와 창호 기밀 저하 빈발',
        solution: '결로 취약 벽체 보강·탄성코트 시공, 1등급 로이유리 창호 및 고기밀 실리콘 코킹 마감',
      },
      {
        issue: '10년 차 준신축 부분 리모델링 수요',
        characteristic: '구조·창호 상태는 양호하나 욕실 노후, 칙칙한 체리/오크 필름, 수납 부족 개선 필요',
        solution: '이태리 600각 포세린 욕실 2개소 + 현대L&C 보닥필름 창호·도어 리폼 + 현대리바트 붙박이·시스템장',
      },
      {
        issue: '입주·거주 중 부분 시공 일정 관리',
        characteristic: '이사 일정이 촉박하거나 거주 중 욕실·주방만 교체해야 하는 세대 다수',
        solution: '전용 분진 차단 보양, 1층 직영 자재 선출고, 공정 압축 스케줄로 생활 불편 최소화',
      },
      {
        issue: '명지 상업시설 · 문화/공공시설 소방 기준',
        characteristic: '신도시 학원·오피스·문화시설의 방염·준불연 소방법 준수 및 행정 서류 필수',
        solution: '여성기업확인서 수의계약 대응, 준불연 현대보닥월·방염 보닥필름·방염 타일카펫 정품 시험성적서 완비',
      },
    ],
    faqs: [
      {
        question: '명지국제신도시·오션시티에서 욕실 2개소와 필름만 부분 시공도 가능한가요?',
        answer:
          '네, 명지대방노블랜드·명지 퀸덤·호반베르디움 등 준신축 단지에서 욕실 2개소 단독 시공(600각 포세린·브론즈유리 샤워부스·매립수전)과 현대L&C 보닥필름 리폼만 조합하는 부분 시공을 가장 많이 진행합니다.',
      },
      {
        question: '사상구 2층 쇼룸에서 명지 현장까지 무료 실측 오시나요?',
        answer:
          '네, 우진토탈하우징은 사상구 엄궁동 부산건축자재판매단지에 위치해 을숙도대교·신호대교를 통해 명지까지 약 15분 거리입니다. 무료 현장 실측과 2층 쇼룸 실물 자재 비교 상담을 모두 지원합니다.',
      },
      {
        question: '에코델타시티 신축 입주 세대의 맞춤가구·도배·중문 시공도 가능한가요?',
        answer:
          '네, 신축 무옵션 입주 세대에 맞춘 LX 디아망 도배, 현대리바트 붙박이장·더 룸 솔루션 아이방 맞춤가구, 슬림 중문·실링팬·간접조명 패키지 시공이 가능합니다.',
      },
    ],
    inquiryScope: '부분 시공',
  },
  {
    slug: 'busan-sasang-saha',
    eyebrow: 'Service Area 02 · Busan Sasang & Saha',
    regionName: '부산 사상구 · 사하구',
    shortTitle: '사상구 · 사하구 구축 올수리 · 쇼룸 직영',
    title: '부산 사상구 · 사하구 구축 아파트 올수리 · 거주 중 리모델링',
    metaDescription:
      '부산 사상구 엄궁동 부산건축자재판매단지 1·2층 직영 쇼룸 거점! 엄궁롯데캐슬리버 46평, 엄궁대림 32평, 장림윌더하임 28평, 다대롯데캐슬 33평 실제 시공 기반 사상·사하 인테리어 가이드.',
    updatedDate: '2026-12-23',
    ogImage: '/images/projects/busan-saha-jangrim-wilderheim-28py-remodeling/cover.webp',
    answerSummary:
      '우진토탈하우징 본점(1층 건자재 도소매 · 2층 인테리어 상담 쇼룸)이 위치한 부산 사상구 엄궁동과 인접 사하구(장림·다대·하단·당리)는 15~30년 차 구축 아파트 올수리와 거주 중 부분 시공 수요가 높은 핵심 거점입니다. 엄궁롯데캐슬리버 46평·엄궁대림 32평·장림윌더하임 28평·다대롯데캐슬 33평 등 검증된 실사례와 신속한 직영 A/S를 제공합니다.',
    locationKeywords: ['사상구', '사하구', '엄궁', '장림', '다대', '하단'],
    fallbackProjectSlugs: [
      'busan-sasang-umgung-lotte-castle-46py',
      'busan-sasang-eomgung-daelim-32py-remodeling',
      'busan-saha-jangrim-wilderheim-28py-remodeling',
      'daedae-lotte-castle-33py-remodeling',
    ],
    relatedGuideSlugs: [
      'busan-old-apartment-window-remodeling',
      'busan-bodak-film-wholesale',
      'busan-minimal-interior-molding',
    ],
    keyFacts: [
      { label: '직영 매장·쇼룸 위치', value: '부산 사상구 강변대로 570, D동 7호 (엄궁동 부산건축자재판매단지)' },
      { label: '대표 검증 실적', value: '엄궁롯데캐슬 46평 · 엄궁대림 32평 · 장림윌더하임 28평 · 다대롯데캐슬 33평' },
      { label: '구축 특화 공법', value: '1등급 로이유리 창호(현대L&C·현대리바트·KCC·이건·LX 지인) · 배관/단열 보강 · 평탄화 목공' },
      { label: '자재 직공급 강점', value: '1층 건자재 도소매 직영으로 유통 마진 절감 및 긴급 자재 즉시 출고' },
    ],
    solutionTableTitle: '사상구 · 사하구 구축 아파트 환경별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '20년 이상 구축 창호 외풍 · 결로',
        characteristic: '알루미늄·노후 이중창의 단열 성능 저하 및 다대·장림 해안 바람 유입',
        solution: '현대L&C 1등급 창호·현대리바트 창호·KCC·이건창호·LX하우시스 지인 1등급 로이유리 창호 교체 및 발코니 단열·기밀 우레탄폼/코킹 시공',
      },
      {
        issue: '구축 벽체·천장 뒤틀림과 노후 배관',
        characteristic: '철거 후 드러나는 벽체 기울기, 분배기·욕실 방수 노후, 전기 용량 부족',
        solution: '욕실 전체철거·이중 방수, 분배기 점검·배선 증설, 석고보드 평탄화 목공으로 직선 마감 구현',
      },
      {
        issue: '짐이 있는 거주 중 리모델링',
        characteristic: '이사 없이 주방·욕실·도배·바닥을 단계별로 교체해야 하는 가족 세대',
        solution: '엄궁롯데캐슬 46평·엄궁대림 32평 실전 노하우 기반 보양·분진 차단·일자별 압축 공정 운영',
      },
      {
        issue: '자재 직접 확인 및 신속한 사후 관리',
        characteristic: '사진만으로 자재 질감·색상을 결정하기 어렵고 시공 후 A/S 대응 걱정',
        solution: '사상 엄궁동 2층 쇼룸에서 실물 샘플 직접 비교, 생활권 인접 직영팀의 신속한 A/S 지원',
      },
    ],
    faqs: [
      {
        question: '20년 넘은 사하구·사상구 구축 아파트 올수리 시 가장 먼저 투자해야 할 공정은 무엇인가요?',
        answer:
          '장림윌더하임 28평·다대롯데캐슬 33평 시공 사례처럼 구축 올수리는 1등급 로이유리 창호(샤시), 욕실 전체철거·방수, 노후 배관·전기 점검, 벽체 평탄화 목공을 최우선으로 잡아야 입주 후 결로·누수 하자를 원천 예방할 수 있습니다.',
      },
      {
        question: '엄궁동 2층 쇼룸 방문 시 예약 없이도 상담이 가능한가요?',
        answer:
          '1층 건자재 도소매 매장은 평일 08:30~18:00, 토요일 08:30~16:00 언제든 방문 가능하며, 2층 인테리어 1:1 전담 상담은 대표전화(051-311-0141) 또는 홈페이지 사전 예약 시 대기 없이 도면·자재 맞춤 상담을 받으실 수 있습니다.',
      },
      {
        question: '살면서 진행하는 거주 중 리모델링은 공사 기간이 얼마나 걸리나요?',
        answer:
          '범위에 따라 다르지만 욕실 1~2개소·주방·도배·필름 중심의 거주 중 부분 시공은 보통 1~2주 내외로 일자별 동선을 분리해 생활 불편을 최소화하며 진행합니다.',
      },
    ],
    inquiryScope: '전체 리모델링',
  },
  {
    slug: 'busan-haeundae-suyeong-gijang',
    eyebrow: 'Service Area 03 · Haeundae, Suyeong & Gijang',
    regionName: '부산 해운대구 · 수영구 · 기장군',
    shortTitle: '해운대 · 수영 · 기장 정관 리모델링',
    title: '부산 해운대구 · 수영구 · 기장 정관 아파트·타운하우스 리모델링',
    metaDescription:
      '부산 해운대 좌동 SK뷰 24평, 수영구 광안비치그린 22평, 기장 정관파스텔라 타운하우스 블랙욕실·조적욕조, 기장군 아파트 부분 시공까지 동부산권 프리미엄 리모델링 전문 안내.',
    updatedDate: '2026-12-23',
    ogImage: '/images/projects/gijang-jeonggwan-pastella-bathroom-remodeling/cover.webp?v=20261222v3',
    answerSummary:
      '해운대구·수영구·기장군(정관·일광·기장읍)은 신혼집·해안가 구축 아파트와 타운하우스·대형 평형 하이엔드 욕실 수요가 공존하는 동부산 핵심 권역입니다. 우진토탈하우징(051-311-0141)은 정관파스텔라 조적욕조·매립수전 블랙욕실, 해운대 좌동 SK뷰 24평, 광안비치그린 22평 및 기장군 욕실·주방·탄성 시공 실적 기반으로 정밀 시공을 제공합니다.',
    locationKeywords: ['해운대구', '수영구', '기장군', '정관', '광안', '좌동'],
    fallbackProjectSlugs: [
      'gijang-jeonggwan-pastella-bathroom-remodeling',
      'haeundae-jwadong-sk-view-24py-remodeling',
      'busan-suyeong-gwang-an-beach-green-22py',
    ],
    relatedGuideSlugs: [
      'busan-suyeong-haeundae-namgu-livart-total-showroom',
      'busan-gijang-bathroom-kitchen-field-checklist',
      'busan-myeongji-bathroom-remodeling',
      'busan-old-apartment-window-remodeling',
    ],
    keyFacts: [
      { label: '주요 시공 권역', value: '해운대 좌동·센텀·마린시티 · 수영 광안·남천 · 기장읍·정관·일광신도시' },
      { label: '대표 실사례', value: '정관파스텔라 타운하우스 욕실 · 해운대 좌동 SK뷰 24평 · 광안비치그린 22평' },
      { label: '특화 디테일', value: '600각 포세린 45도 졸리컷 · 조적욕조/매립수전 · 좁은 주방 구조 개선' },
      { label: '자재·보증 기준', value: '현대리바트 시공제품 3년 A/S · 독일 아덱스 방수/접착 · LX 디아망 정품' },
    ],
    solutionTableTitle: '해운대 · 수영 · 기장 주거 유형별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '해운대·수영 20평대 구축·신혼집 좁은 주방',
        characteristic: '구축 22~24평형의 답답한 주방 동선과 부족한 가전·수납 공간',
        solution: '해운대 좌동 SK뷰·광안비치그린처럼 냉장고장 재배치, 우드&화이트 톤 정리, 실링팬·간접조명 개방감 극대화',
      },
      {
        issue: '기장·정관 타운하우스 & 호텔식 욕실 맞춤 시공',
        characteristic: '기성 욕실 패키지 대신 조적욕조·매립수전·타일세면대 등 하이엔드 디테일 희망',
        solution: '정관파스텔라 실사례처럼 독일 아덱스 방수·600각 포세린·45도 졸리컷·아메리칸스탠다드 블랙 도기 정밀 시공',
      },
      {
        issue: '기장·일광 아파트 실속형 부분 리모델링',
        characteristic: '욕실 2개소·주방 타일/싱크대·베란다 탄성·필름 등 핵심 공정 중심 예산 최적화',
        solution: '공용 600×600 / 안방 300×600 타일 분리 설계, 현대리바트 M100 주방, 마루→장판 차액 필름 전환 전략',
      },
      {
        issue: '해안 인접 단지 염분·습기 관리',
        characteristic: '광안리·해운대·기장 해안 습기로 인한 발코니 곰팡이 및 욕실 환기 문제',
        solution: '벽체 보강 후 탄성코트, 힘펠 휴젠뜨 복합환풍기(제습·온풍), 방습 마감재 적용',
      },
    ],
    faqs: [
      {
        question: '기장 정관·일광이나 해운대에서도 사상구 본점 시공팀이 직접 시공하나요?',
        answer:
          '네, 우진토탈하우징은 기장 정관파스텔라, 기장읍 아파트, 해운대 좌동 SK뷰, 수영구 광안비치그린 등 동부산 전 지역을 직영 공정 관리로 직접 실측·시공합니다.',
      },
      {
        question: '조적욕조·매립수전·타일세면대 같은 호텔식 욕실은 누수 걱정 없나요?',
        answer:
          '조적욕조와 매립수전은 일반 욕실보다 방수 품질이 핵심입니다. 전체 철거 후 독일 아덱스(ARDEX) 방수재 기반 2차 방수와 담수 테스트를 거치고, 배관 점검과 정밀 졸리컷 마감으로 누수 리스크를 차단합니다.',
      },
      {
        question: '20평대 구축 신혼집 리모델링 예산은 어떻게 효율적으로 배분하나요?',
        answer:
          '창호·욕실·주방 등 기본기에 우선 투자하고, 상태가 양호한 도어·창틀은 현대L&C 보닥필름 리폼으로 톤을 맞추면 전체 교체 대비 합리적인 예산으로 신축 이상의 완성도를 얻을 수 있습니다.',
      },
    ],
    inquiryScope: '전체 리모델링',
  },
  {
    slug: 'busan-busanjin-dongnae',
    eyebrow: 'Service Area 04 · Busanjin, Dongnae & Geumjeong',
    regionName: '부산진구 · 동래구 · 금정구',
    shortTitle: '부산진구 · 동래구 · 금정구 리모델링',
    title: '부산진구 · 동래구 · 금정구 아파트 리모델링 · 부분 시공',
    metaDescription:
      '부산진구 삼한골든뷰센트럴파크 35평, 전포협성그린피아 25평, 동래 명륜2차아이파크 25평, 금정구 금림빌라 25평 실사례 기반 부산 도심권 아파트·빌라 리모델링 전문 가이드.',
    updatedDate: '2026-12-23',
    ogImage: '/images/projects/busanjingu-samhan-goldenview-35py-remodeling/cover.webp',
    answerSummary:
      '부산진구(서면·전포·가야·부암)·동래구(명륜·사직·온천)·금정구(구서·장전)는 신축급 대단지 하이엔드 마감과 30년 차 구축 아파트·빌라의 구조 변경 수요가 모두 활발한 부산 도심 중심권입니다. 삼한골든뷰센트럴파크 35평·전포협성 25평·명륜2차아이파크 25평·금림빌라 25평 실사례로 검증된 우진토탈하우징(051-311-0141)이 맞춤 시공합니다.',
    locationKeywords: ['부산진구', '동래구', '금정구', '전포', '명륜', '서면'],
    fallbackProjectSlugs: [
      'busanjingu-samhan-goldenview-35py-remodeling',
      'busan-busanjingu-25py-jeonpo-hyeopseong',
      'dongnae-myeongryun-ipark-25py-remodeling',
      'busan-geumjeong-geumrim-villa-25py',
    ],
    relatedGuideSlugs: [
      'busan-minimal-interior-molding',
      'busan-interior-film-reform-vs-replace',
      'busan-old-apartment-window-remodeling',
    ],
    keyFacts: [
      { label: '주요 시공 권역', value: '부산진구 서면·전포·가야 · 동래 명륜·사직·온천 · 금정 구서·부곡' },
      { label: '대표 검증 실적', value: '삼한골든뷰 35평 · 전포협성 25평 · 명륜2차아이파크 25평 · 금림빌라 25평' },
      { label: '핵심 인기 공정', value: '무몰딩·라인조명·9mm 문선 · 대면형 11자 주방 · 보닥필름 부분 리폼' },
      { label: '도심 단지 대응', value: '엘리베이터 보양 · 주말 무소음 규정 준수 · 민원 예방 사전 안내' },
    ],
    solutionTableTitle: '부산진구 · 동래구 · 금정구 도심권 주거별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '준신축 30평대 하이엔드 미니멀 업그레이드',
        characteristic: '삼한골든뷰·명륜아이파크 등 도심 대단지의 라인조명·포세린·히든도어 고급화 수요',
        solution: '무몰딩 평탄화, 천장 라인조명, 딥그레이 포세린 타일, LX 디아망 회벽 도배로 호텔급 톤앤매너 구현',
      },
      {
        issue: '25평 구축 아파트·빌라의 좁은 ㄱ자 주방',
        characteristic: '30년 된 구축의 어두운 주방과 부족한 조리·식사 공간',
        solution: '금림빌라 25평·전포협성 25평 실사례처럼 대면형 11자 주방 구조 변경 + 현대리바트 도브화이트 가구',
      },
      {
        issue: '도심 아파트 부분 리폼(필름·도배·바닥)',
        characteristic: '전체 철거 없이 우드&화이트 톤 정리와 실속형 부분 리모델링 희망',
        solution: '명륜2차아이파크 25평 사례처럼 현대L&C 보닥필름 창호·도어 리폼 + 와이드 스톤마루 조합으로 비용 절감',
      },
      {
        issue: '고층·대단지 관리사무소 규정 및 소음 관리',
        characteristic: '작업 시간 제한, 승강기 보양, 이웃 동의서 및 분진 민원 관리 필수',
        solution: '착공 전 보양·안내문 비치, 소음 공정(철거·목공) 평일 집중 배치 및 깔끔한 현장 정리',
      },
    ],
    faqs: [
      {
        question: '동래 명륜아이파크 같은 준신축 아파트에서 필름·도배·조명만 부분 시공할 수 있나요?',
        answer:
          '네, 명륜2차아이파크 25평 실제 시공 사례처럼 구조와 뼈대가 양호한 준신축은 현대L&C 보닥필름 리폼, LX 디아망 도배, 간접조명·실링팬만 조합해도 신축 모델하우스 수준의 분위기를 합리적 비용으로 만들 수 있습니다.',
      },
      {
        question: '30년 된 빌라나 구축 25평도 대면형 11자 주방으로 바꿀 수 있나요?',
        answer:
          '현장 실측 시 수도·배수·후드 배기 경로를 확인해 가능 여부를 정확히 진단합니다. 금정구 금림빌라 25평처럼 배관·동선을 재설계하면 좁은 구축에서도 쾌적한 대면형 11자 주방 구현이 가능합니다.',
      },
      {
        question: '서면·부산진구 상가나 오피스 인테리어도 함께 진행하시나요?',
        answer:
          '네, 주거 리모델링뿐 아니라 부산 중구 한국선급(KR), 영도구 국립수산물품질관리원 등 다수의 오피스·회의실·상업 공간 방염·준불연 인테리어 실적을 보유하고 있습니다.',
      },
    ],
    inquiryScope: '전체 리모델링',
  },
  {
    slug: 'gyeongnam-changwon-gimhae-yangsan',
    eyebrow: 'Service Area 05 · Gyeongnam (Changwon, Gimhae, Yangsan)',
    regionName: '경남 창원 · 김해 · 양산',
    shortTitle: '경남 창원 · 김해 · 양산 주거·관공서·보닥필름',
    title: '경남 창원 · 김해 · 양산 아파트 리모델링 · 관공서 수의계약 · 보닥필름 총판',
    metaDescription:
      '현대L&C 보닥필름 경남 총판/대리점이자 여성기업확인서 보유 우진토탈하우징! 창원·김해·양산·진주·거제 주거 리모델링, 관공서·학교 수의계약, 준불연 현대보닥월 도소매 공급 안내.',
    updatedDate: '2026-12-28',
    ogImage: '/images/projects/busan-nfqs-conference-room-public/cover.webp',
    answerSummary:
      '우진토탈하우징(부산 사상구 강변대로 570 D동 7호 · 051-311-0141)은 현대L&C 보닥필름 경남 총판/대리점이자 중소벤처기업부 여성기업확인서 보유 업체로서, 경남 창원·김해·양산·진주·거제·통영·밀양 전역에 아파트 리모델링, 현대리바트 더 룸 맞춤가구, 관공서·공공기관 수의계약 인테리어, 1층 건자재 보닥필름 m단위 컷팅(시공자 도매가 직공급) 출고를 원스톱으로 지원합니다.',
    locationKeywords: ['경상남도', '경남', '창원', '김해', '양산', '진주', '거제', '통영', '밀양'],
    fallbackProjectSlugs: [
      'changwon-previllage-custom-furniture',
      'gimhae-samgye-gusan-ipark-kids-room',
      'busan-gimhae-livart-theroom-study',
      'gyeongnam-geoje-duplex-remodeling',
    ],
    relatedGuideSlugs: [
      'busan-bodak-film-wholesale',
      'busan-small-kids-room-livart-theroom-guide',
      'busan-public-interior-contract',
      'busan-commercial-office-fire-safety-interior',
    ],
    keyFacts: [
      { label: '경남 공식 지위', value: '현대L&C 보닥필름 경남 총판/대리점 · 여성기업확인서(SMPP 조회 가능)' },
      { label: '경남 실준공 · 대응 권역', value: '창원·김해·거제 실준공 다수 + 양산·진주·통영·밀양 실측·자재 직배송' },
      { label: '사상 본점 출발 리드타임', value: '김해·양산 20~35분 / 창원 40~50분 / 거제·밀양·진주·통영 사전 예약 실측·평일 15시 화물 당일 출고' },
      { label: '1층 직공급 혜택', value: '보닥필름·영림·코인텍 m단위 컷팅 시공자 도매가 직공급 (/materials)' },
    ],
    solutionTableTitle: '경남 창원 · 김해 · 양산 고객 유형별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '경남 관공서 · 학교 · 공기업 수의계약',
        characteristic: '여성기업 수의계약 자격, 준불연·방염 시험성적서, 3D 품의 시안 및 행정 서류 필요',
        solution: '낙동아트센터·국립수산물품질관리원·한국선급 준공 경험 기반으로 3D 시안부터 준공계까지 원스톱 지원',
      },
      {
        issue: '김해·양산·창원 인테리어 업체 자재 수급',
        characteristic: '현대L&C 보닥필름, 준불연 현대보닥월, 벽지·바닥재의 신속한 정품 공급 필요',
        solution: '남해고속도로 인접 사상 엄궁동 1층 도소매 매장에서 경남 총판 조건으로 당일 출고·배송 지원',
      },
      {
        issue: '김해 장유·율하 · 양산 물금·사송 주거 리모델링',
        characteristic: '신축 입주 맞춤가구·도배부터 15년 차 아파트 욕실·주방·필름 리모델링 수요',
        solution: '사상구 2층 쇼룸 1회 방문으로 전 자재 일괄 선정 후 직영팀 책임 시공 및 투명한 항목별 견적',
      },
      {
        issue: '경남 상가·학원·병원 소방법 방염 기준',
        characteristic: '다중이용업소·학원·의료시설의 방염필증·준불연 내장재 의무 적용',
        solution: '준불연 현대보닥월, 방염 보닥필름, 방염 타일카펫, 흡음 패널 정품 시공 및 방염필증 일괄 발급',
      },
      {
        issue: '양산·진주·통영·밀양 원거리 실측 및 자재 직배송',
        characteristic: '지역 내 대형 자재 쇼룸 및 총판 직영 시공팀 부재로 선택 폭 제한',
        solution: '사상구 본점 출발 권역별 예약 실측(김해·양산 평일/토 상시, 창원·거제·진주·통영·밀양 사전 배정) + 1층 보닥필름 m단위 컷팅 평일 15시 당일 화물 출고',
      },
    ],
    faqs: [
      {
        question: '창원·김해·양산·거제 관공서나 학교도 여성기업 수의계약 시공이 가능한가요?',
        answer:
          '네, 우진토탈하우징은 중소벤처기업부 발급 여성기업확인서를 보유하고 있어 부산뿐만 아니라 창원·김해·양산·진주·거제 등 경상남도 전역의 공공기관·교육청·지자체 수의계약이 가능합니다.',
      },
      {
        question: '김해·양산에서 현대L&C 보닥필름이나 준불연 현대보닥월 자재만 도소매 구매할 수 있나요?',
        answer:
          '네, 현대L&C 보닥필름 경남 총판/대리점으로서 시공 사업자 및 일반 고객 모두 1층 매장 방문 또는 전화(051-311-0141) 발주로 자재만 구매하실 수 있으며, 필요 시 정품 시험성적서도 함께 제공합니다.',
      },
      {
        question: '양산·김해 아파트 리모델링도 무료 현장 실측이 지원되나요?',
        answer:
          '네, 사상구 본점에서 차량 20~30분 권역인 김해·양산은 물론 창원 등 경남 주요 지역 모두 사전 상담 후 현장 방문 실측과 2층 쇼룸 자재 미팅을 진행합니다.',
      },
    ],
    inquiryScope: '건자재 · 쇼룸',
  },
  {
    slug: 'ulsan-remodeling',
    eyebrow: 'Service Area 06 · Ulsan Metropolitan City',
    regionName: '울산광역시',
    shortTitle: '울산 신축 입주 · 아파트 리모델링 · 맞춤가구',
    title: '울산 신축 아파트 무옵션 입주 인테리어 · 리모델링 · 현대리바트 맞춤가구',
    metaDescription:
      '울산 다운2우미린더시그니처 34평 신축 입주 인테리어(LX 디아망 회벽 도배·현대리바트 맞춤가구 더 룸 솔루션·실링팬·간접조명) 실사례 기반 울산 전 지역 리모델링 안내.',
    updatedDate: '2026-12-23',
    ogImage: '/images/projects/ulsan-daun2-umirin-34py-interior/cover.webp',
    answerSummary:
      '울산광역시(울주군 다운2지구·남구·중구·북구·동구)는 신축 무옵션 입주 세대의 LX 디아망 도배·현대리바트 맞춤가구·조명 패키지 수요와 기존 아파트 전체·부분 리모델링 수요가 함께 높은 지역입니다. 울산 다운2우미린더시그니처 34평 실제 준공 실적을 보유한 우진토탈하우징(051-311-0141)이 직영 책임 시공과 현대리바트 3년 A/S를 제공합니다.',
    locationKeywords: ['울산'],
    fallbackProjectSlugs: [
      'ulsan-daun2-umirin-34py-interior',
      'myeongji-hobanjium-34py-remodeling',
      'busanjingu-samhan-goldenview-35py-remodeling',
    ],
    relatedGuideSlugs: [
      'busan-ulsan-new-apartment-movein-interior',
      'busan-minimal-interior-molding',
      'busan-interior-film-reform-vs-replace',
    ],
    keyFacts: [
      { label: '울산 대표 준공 실적', value: '울산 다운2우미린더시그니처 34평 신축 입주 인테리어 완료' },
      { label: '신축 인기 패키지', value: 'LX 디아망 도배 · 현대리바트 맞춤가구(더 룸 솔루션) · 실링팬 · 라인/간접조명' },
      { label: '시공 대응 지역', value: '울산 울주군(다운2·범서·언양) · 남구 · 중구 · 북구 · 동구 전역' },
      { label: '공식 브랜드 보증', value: '현대리바트 공식 파트너(시공제품 3년 A/S) · 현대L&C 보닥필름 정품 시공' },
    ],
    solutionTableTitle: '울산 신축 입주 · 구축 리모델링 유형별 우진토탈하우징 대응 솔루션',
    solutions: [
      {
        issue: '신축 무옵션 입주 아파트 가성비 업그레이드',
        characteristic: '건설사 유상옵션 대신 입주 전 합리적 비용으로 도배·조명·가구·중문을 완성하려는 수요',
        solution: '울산 다운2우미린더시그니처 실사례처럼 LX 디아망 회벽 도배 + 실링팬/다운라이트 + 리바트 붙박이장 일괄 시공',
      },
      {
        issue: '좁은 아이방 · 학생방 맞춤 수납 설계',
        characteristic: '2~3평대 작은 방에 침대·책상·옷장을 기성 가구로 넣으면 동선이 막히는 문제',
        solution: '현대리바트 더 룸 솔루션 기반 벽체 일체형 책상·책장·붙박이장·수납 벤치 맞춤 제작',
      },
      {
        issue: '신축 기본 체리/그레이 톤 필름 통일',
        characteristic: '신축이라도 취향에 맞지 않는 아트월·창호·주방 가구 컬러를 철거 없이 바꾸고 싶은 경우',
        solution: '현대L&C 보닥필름 정품 시공으로 철거 먼지 없이 미니멀 화이트·우드 톤으로 통일',
      },
      {
        issue: '울산 구축 아파트 올수리 · 욕실/주방 교체',
        characteristic: '남구·중구·동구 구축 아파트의 단열 창호, 욕실 방수, 대면형 주방 리모델링 수요',
        solution: '1층 건자재 직영 공급 기반 항목별 확정 견적 + 현대리바트 주방·바스 정품 시공',
      },
    ],
    faqs: [
      {
        question: '울산 신축 아파트 입주 전 도배·맞춤가구·조명·필름을 한 번에 맡길 수 있나요?',
        answer:
          '네, 울산 다운2우미린더시그니처 34평 실제 준공 사례처럼 신축 입주 기간에 맞춰 필름 → 도배(LX 디아망) → 조명/실링팬 → 현대리바트 맞춤가구·중문까지 공정 간섭 없이 원스톱으로 진행합니다.',
      },
      {
        question: '울산에서 아이방 현대리바트 맞춤가구(더 룸 솔루션)만 단독 시공도 가능한가요?',
        answer:
          '네, 전체 리모델링 없이도 좁은 아이방·학생방 맞춤가구와 붙박이장, 드레스룸 시스템장 단독 실측·설계가 가능합니다.',
      },
      {
        question: '부산 사상구 업체인데 울산 현장 A/S나 일정 관리에 문제없나요?',
        answer:
          '우진토탈하우징은 부산·울산·경남 전역을 하나의 직영 공정표로 관리하며, 현대리바트 시공제품은 완공 후 3년 공식 A/S, 일반 시공은 1년 책임 A/S를 보장합니다.',
      },
    ],
    inquiryScope: '부분 시공',
  },
];

export function getAreaHubBySlug(slug: string): AreaHubItem | undefined {
  return AREA_HUBS.find((area) => area.slug === slug);
}
