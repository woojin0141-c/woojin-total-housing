---
name: sns-publishing
description: 우진토탈하우징 공식 SNS(유튜브·인스타·페이스북·블로그) 안전 발행 규칙, recovery_1perday, 품질 게이트, 다중 사진 캐러셀/앨범 규격.
---
# SNS Publishing Rules (Woojin v5.0)
- **공식 API 전용**: YouTube Data API v3 (`videos.insert`, `privacyStatus=private`, `hasPaidProductPlacement=false`), Meta Graph API v26.0 (Instagram Carousel 2~6장 / Facebook `attached_media` 2~6장). 브라우저 RPA·계정 비밀번호 입력 금지.
- **네이버 블로그 (`woojin0141`)**: 영구 보호 잠금 49편(`is_locked=1`) 절대 수정·해제·삭제 금지. 신규 글은 크롬 사이드패널 CF_HTML + `.webp` 표 이미지 복사 후 수동 발행.
- **품질 게이트 (`woojin_quality_rules.json`)**: 7대 필수 표기(`팬트리`, `휴젠뜨`, `깜포르테`, `실링팬`, `아메리칸스탠다드`, `LX하우시스`, `현대L&C`), 구 `동래점` 차단, 인스타/쇼츠 해시태그 5개 이하, 인스타 캡션 내 클릭 불가 URL 금지(`프로필 상단 링크` 안내), 문단 줄바꿈(`\n\n`) 2회 이상 필수.
- **발행 빈도 (`recovery_1perday`)**: 채널당 일 1편 상한, 초과 시 에러 대신 `SCHEDULED_NEXT_SLOT` 자동 예약. 기존 영상·게시물·댓글 삭제 0건.
