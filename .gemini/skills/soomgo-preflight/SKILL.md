---
name: soomgo-preflight
description: 숨고 이용약관 제12조(외부 연락 수단·URL·전화·주소·이메일·QR코드 노출 금지) 발송 전 기계적 15규칙 하드 차단기 규격.
---
# Soomgo Article 12 Hard Blocker (Woojin v5.0)
- **절대 금지 항목 (제12조 자격 상실 사유)**: 채팅·견적 본문 및 첨부 이미지·PDF 내 웹사이트 URL, 전화번호(`051-311-0141`, `010-...`), 도로명 주소(`강변대로 570`, `D동 7호`), 이메일 주소, SNS 아이디/링크(`@insil_van`, `woojin0141`), 카카오톡 ID/오픈채팅, QR코드 문구.
- **차단 방식**: AI 프롬프트에만 의존하지 않고 `services/domestic_platforms_guard.py`의 `validate_soomgo_outbound()` 15규칙 정규식 필터를 복사/전송 직전에 기계적 강제 실행. 1건이라도 적발 시 복사·전송 잠금.
- **견적 자동화**: 외부 매크로 금지, 숨고 내장 스마트견적(서비스당 최대 20캠페인·일예산 상한) + IMAP 알림 메일 수집 활용.
