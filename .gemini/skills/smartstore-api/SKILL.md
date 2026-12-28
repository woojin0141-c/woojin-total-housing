---
name: smartstore-api
description: 네이버 커머스 API(스마트스토어 1층 건자재 도소매) OAuth 2.0 clientCredentials 서명, 고정 IPv4 제약, 180일 재인증, 리뷰 반자동 규격.
---
# Naver Smartstore Commerce API Rules (Woojin v5.0)
- **인증**: OAuth 2.0 `clientCredentials` (`SELF` 타입), `bcrypt` + Base64(client_id + `_` + 13자리 ms 타임스탬프, 오차 5분 이내), `application/x-www-form-urlencoded`.
- **고정 IPv4 필수**: 스토어당 앱 1개, 최대 3개 고정 IPv4 등록(미등록 IP는 HTTP 403).
- **지원 범위**: 상품·옵션 재고·주문·발송·상품 문의(`/v1/contents/qnas`)·고객 문의.
- **미지원**: 구매 리뷰(구매평) 조회/답글 API 없음 → 크롬 사이드패널 HITL 반자동 처리.
- **운영 가드**: HTTP 429 (`GW.RATE_LIMIT`/`GW.QUOTA_LIMIT`) 백오프, 180일 주기 이메일 재인증 만료 알림.
