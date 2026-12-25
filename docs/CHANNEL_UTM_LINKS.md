# 우진토탈하우징 전 채널 UTM 유입 추적 링크 키트

> **사용 방법**: 아래 완성 URL을 각 채널(유튜브·블로그·인스타·구글/네이버 지도·카카오·맘카페)에 그대로 복사해 붙여넣기만 하면, 방문자가 상담 예약 폼(`#reservation`)을 접수할 때 대표님 수신 이메일 하단의 **`[유입 경로 분석]`** 블록에 **유입 출처 · 첫 랜딩 페이지 · 직전 열람 콘텐츠 · UTM**이 자동으로 기록됩니다.
> *(※ 쿠키 미사용 `sessionStorage` 방식 · 고객 화면 UI 비노출)*

---

## 1. 유튜브 (`@인실반` · 인테리어실무반)

- **문자·외부 발송용 고유 채널 ID URL (한글 깨짐 방지 기본값)**:
  `https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g`
- **핸들 URL (웹 프로필용)**:
  `https://www.youtube.com/@인실반`

### ① 채널 홈 프로필 / 고정 댓글 대표 링크
- **URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=profile&utm_campaign=channel_home`
- **채널 소개 붙여넣기용 문구**:
  ```text
  부산·경남 아파트 리모델링 · 건자재 도소매 · 2층 자재 쇼룸 직영
  ✔ 무료 견적 & 쇼룸 방문 예약: https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=profile&utm_campaign=channel_home
  ✔ 대표전화: 051-311-0141 (부산광역시 사상구 강변대로 570, D동 7호 엄궁동 부산건축자재판매단지)
  ✔ 영업시간: 평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무
  ```

### ② 유튜브 쇼츠(Shorts) 설명란 · 고정 댓글용 주제별 링크
| 영상 주제 | 복사해서 바로 쓰는 완성 UTM URL |
|---|---|
| **메인 / 일반 리모델링 쇼츠** | `https://woojin-total-housing.pages.dev/?utm_source=youtube&utm_medium=shorts&utm_campaign=general_remodeling` |
| **욕실·포세린·조적욕조 쇼츠** | `https://woojin-total-housing.pages.dev/guides/busan-myeongji-bathroom-remodeling?utm_source=youtube&utm_medium=shorts&utm_campaign=bathroom_guide` |
| **무몰딩·9mm 문선·히든도어 쇼츠** | `https://woojin-total-housing.pages.dev/guides/busan-minimal-interior-molding?utm_source=youtube&utm_medium=shorts&utm_campaign=minimal_molding` |
| **관공서·공공기관 수의계약·방염 쇼츠** | `https://woojin-total-housing.pages.dev/guides/busan-public-interior-contract?utm_source=youtube&utm_medium=shorts&utm_campaign=public_contract` |
| **인테리어 필름 리폼 vs 교체 쇼츠** | `https://woojin-total-housing.pages.dev/guides/busan-interior-film-reform-vs-replace?utm_source=youtube&utm_medium=shorts&utm_campaign=film_reform` |
| **구축 1등급 창호·올수리 쇼츠** | `https://woojin-total-housing.pages.dev/guides/busan-old-apartment-window-remodeling?utm_source=youtube&utm_medium=shorts&utm_campaign=old_apt_window` |
| **1분 비주얼 셀프 견적기 안내** | `https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=shorts&utm_campaign=self_estimator` |

- **쇼츠 고정 댓글 붙여넣기용 템플릿**:
  ```text
  현장에서 바로 확인하는 우진토탈하우징 시공 기준 & 무료 견적 👇
  ▶ 포트폴리오·가이드 보기: https://woojin-total-housing.pages.dev/guides/busan-myeongji-bathroom-remodeling?utm_source=youtube&utm_medium=shorts&utm_campaign=bathroom_guide
  ▶ 전화 상담 / 2층 쇼룸 예약: 051-311-0141
  ```

---

## 2. 네이버 블로그 (`blog.naver.com/woojin0141`)

### ① 블로그 프로필 / 상단 위젯 링크
- **URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=naver_blog&utm_medium=profile&utm_campaign=blog_main`

### ② 포스팅 하단 고정 서명용 링크 & 문구 (매 글 하단에 복붙)
- **URL (상담 예약 직결)**:
  `https://woojin-total-housing.pages.dev/?utm_source=naver_blog&utm_medium=post_footer&utm_campaign=inquiry_cta#reservation`
- **포스팅 하단 고정 서명 문구**:
  ```text
  ──────────────────────────────────
  ■ 우진토탈하우징 (우진인테리어디자인)
  · 부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지 1층 건자재 도소매 / 2층 상담 쇼룸)
  · 중소벤처기업부 여성기업확인서 보유 (관공서·공공기관 수의계약 가능)
  · 현대L&C 보닥필름 경남 총판 / 현대리바트·삼성 공식 파트너십
  · 대표전화: 051-311-0141 (평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무)
  · 유튜브 시공 영상: https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g

  ▶ 무료 현장 실측 · 2층 쇼룸 상담 예약:
  https://woojin-total-housing.pages.dev/?utm_source=naver_blog&utm_medium=post_footer&utm_campaign=inquiry_cta#reservation
  ▶ 전체 시공 사례 & 자재 실무 가이드:
  https://woojin-total-housing.pages.dev/projects?utm_source=naver_blog&utm_medium=post_footer&utm_campaign=portfolio
  ──────────────────────────────────
  ```

---

## 3. 인스타그램 (`@insil_van`)

### ① 프로필 웹사이트 칸 (Bio Link)
- **URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=instagram&utm_medium=bio&utm_campaign=insil_van_profile`
- **프로필 소개글 추천 문구**:
  ```text
  우진인테리어디자인 · 우진토탈하우징 | 부산·경남·울산
  1F 건자재 도소매(보닥필름 경남총판) · 2F 상담 쇼룸 직영
  무몰딩·욕실·주방·관공서 수의계약 | ☎ 051-311-0141
  👇 무료 견적 · 1분 셀프견적 · 시공 포트폴리오
  ```

### ② 릴스(Reels) 스토리 링크 스티커용
- **URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=instagram&utm_medium=reels&utm_campaign=reels_cta#reservation`

---

## 4. 구글 비즈니스 프로필 (Google Business Profile)

- **웹사이트 칸 입력용 완성 URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=google_bp&utm_medium=local&utm_campaign=gbp_website`
- **소식(업데이트) 게시물 [자세히 알아보기] 버튼용 URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=google_bp&utm_medium=local&utm_campaign=gbp_post#reservation`

---

## 5. 네이버 스마트플레이스 (Naver Smartplace)

> ※ 네이버 스마트플레이스 URL 입력란은 **최대 100자 제한**이 있어 79자 단축 UTM 형식을 사용합니다.

- **홈페이지(웹사이트) 칸 입력용 완성 URL (79자)**:
  `https://woojin-total-housing.pages.dev/?utm_source=naver_place&utm_medium=local`
- **새소식 / 쿠폰 안내 링크용 URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=naver_place&utm_medium=local#reservation`

---

## 6. 카카오맵 · 카카오톡 상담 프로필 (채널 / 오픈채팅)

- **카카오맵 매장 홈페이지 칸 URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=kakao_map&utm_medium=local&utm_campaign=kakaomap_home`
- **카카오톡 상담 프로필 · 자동 인사말용 URL**:
  `https://woojin-total-housing.pages.dev/?utm_source=kakaotalk&utm_medium=chat&utm_campaign=kakao_consult#reservation`
- **카카오톡 첫 인사말 복붙 문구**:
  ```text
  안녕하세요, 우진토탈하우징(051-311-0141)입니다!
  빠른 견적 상담을 위해 현장 지역·평형·희망 공사를 편하게 남겨주세요.
  ▶ 시공 사례·무료 실측 예약: https://woojin-total-housing.pages.dev/?utm_source=kakaotalk&utm_medium=chat&utm_campaign=kakao_consult#reservation
  ```

---

## 7. 권역별 맘카페 · 입주자 카페 · 문자 안내용 6개 지역 허브 UTM 링크

> 각 지역 허브 페이지에 접속하면 해당 생활권의 실제 시공 사례·주거 환경 솔루션·지역 FAQ가 바로 표시되며, 하단 버튼을 누르면 지역명이 상담 폼에 자동 채워집니다.

| 대상 권역 | 맘카페 · 입주자 카페 · 문자 안내용 완성 UTM URL |
|---|---|
| **① 부산 강서구 · 명지국제신도시 · 오션시티** | `https://woojin-total-housing.pages.dev/areas/busan-gangseo-myeongji?utm_source=local_cafe&utm_medium=community&utm_campaign=area_myeongji` |
| **② 부산 사상구 · 사하구 (구축 올수리·쇼룸)** | `https://woojin-total-housing.pages.dev/areas/busan-sasang-saha?utm_source=local_cafe&utm_medium=community&utm_campaign=area_sasang_saha` |
| **③ 부산 해운대구 · 수영구 · 기장 정관** | `https://woojin-total-housing.pages.dev/areas/busan-haeundae-suyeong-gijang?utm_source=local_cafe&utm_medium=community&utm_campaign=area_haeundae_gijang` |
| **④ 부산진구 · 동래구 · 금정구** | `https://woojin-total-housing.pages.dev/areas/busan-busanjin-dongnae?utm_source=local_cafe&utm_medium=community&utm_campaign=area_busanjin_dongnae` |
| **⑤ 경남 창원 · 김해 · 양산 (주거·관공서·보닥필름)** | `https://woojin-total-housing.pages.dev/areas/gyeongnam-changwon-gimhae-yangsan?utm_source=local_cafe&utm_medium=community&utm_campaign=area_gyeongnam` |
| **⑥ 울산광역시 (신축 입주·리모델링·맞춤가구)** | `https://woojin-total-housing.pages.dev/areas/ulsan-remodeling?utm_source=local_cafe&utm_medium=community&utm_campaign=area_ulsan` |

- **문자·카톡 지역 안내 복붙 템플릿 (명지 예시)**:
  ```text
  안녕하세요, 부산광역시 사상구 강변대로 570, D동 7호 (엄궁동, 부산건축자재판매단지) 1·2층 직영 우진토탈하우징(051-311-0141)입니다.
  영업시간: 평일 08:30 ~ 18:00 / 토요일 08:30 ~ 16:00 / 일요일 휴무
  명지국제신도시·오션시티 실제 시공 사례와 욕실·필름·가구 안내 페이지 전달드립니다.
  ▶ 시공 사례·무료 실측: https://woojin-total-housing.pages.dev/areas/busan-gangseo-myeongji?utm_source=sms&utm_medium=direct&utm_campaign=area_myeongji
  ▶ 유튜브 시공 영상: https://www.youtube.com/channel/UCf65LLL4mbrToK67peWgi2g
  ```
