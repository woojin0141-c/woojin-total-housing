# 우진토탈하우징 릴스·쇼츠 6대 스타일 프리셋 가이드

기존 2가지 스타일 + 벤치마크 인기 쇼츠 4편 학습 스타일을 합쳐 **총 6가지 완성 스타일**을 JSON 프리셋으로 저장했습니다. 앞으로 어떤 현장이든 **스타일 ID 하나만 고르면** 구성·자막·폰트·목소리·배경음이 자동으로 적용됩니다.

## 1. 저장된 6가지 스타일 한눈에 비교

| # | 스타일 ID | 이름 | 자막·화면 스타일 | 목소리 · BGM | 컷 호흡 · 길이 | 추천 용도 |
|---|---|---|---|---|---|---|
| 1 | **`insilvan_vlog`** ★ 기본값 | 인실반 오리지널 브이로그 | `GamjaFlower` 손글씨 · 박스 0% · `Cafe24Ssurround` 노랑 커버 | `@insil_van` 복제 하이톤(`Qwen3-TTS`) + 마림바 BGM(+무BGM본) · 핑거스냅 | 2.5~3.0초 / 35~42초 | 인스타 릴스, 유튜브 쇼츠 바이럴·구독자 확장 |
| 2 | **`magazine_editorial`** | 매거진 쇼룸 브리핑 | `Pretendard` 고딕 2줄 + 하단 자재 스펙 필 + 상단 태그 + 엔딩 명함 카드 | 차분한 프리미엄 나레이션(`edge` / 직원 음성) + 재즈 라운지 | 4.5~5.5초 / 45~58초 | 홈페이지 임베드, 고급 포트폴리오 홍보 |
| 3 | **`viral_story_letterbox`** | 썰·스토리 레터박스 *(105만 벤치마크)* | 상하 블랙 레터박스 + 상단 초대형 2줄(흰/형광노랑 `BlackHanSans`) + 하단 1줄 초단문 | 힘 있는 빠른 중저음 남성(`InJoon` / `staff_main`) + 펀치 리듬 비트 | 1.5~2.0초 / 22~30초 | 쇼츠 알고리즘 폭발, 현장 비하인드 썰, 댓글 토론 |
| 4 | **`fast_list_tips`** | 초고속 자재·꿀템 TOP 리스트 *(58만 벤치마크)* | 풀스크린 + 상단 파스텔 블루 번호 배지(`1. 600각 포세린`) + 얇은 손글씨(`HiMelody`) | 속사포 친근 여성 나레이션(`+26%`) + 잔잔한 로파이·클릭음 | **1.0~1.4초** / 30~45초 | 자재 추천 TOP 5~10, 저장·공유 폭발 리스트 |
| 5 | **`luxury_hometour_silent`** | 무자막 하이엔드 랜선홈투어 *(한성아이디)* | **자막 0%!** 오프닝 영문 타이틀(`HOME TOUR`) + 상단 초미니 반투명 연락처만 | **무나레이션(0%)** + 감성 로파이/R&B 피아노 100% | **4.5~5.0초** / 24~28초 | 30~50평대 프리미엄 올수리, 쇼룸 TV·고단가 고객 |
| 6 | **`before_after_detail_loop`** | 무음성 비포애프터 디테일 루프 *(588만 벤치마크)* | **자막 0%!** 중앙 초미니 `BEFORE / AFTER` + 우상단 원형 우진 로고 뱃지 | **무나레이션(0%)** + 맑은 오르골/칼림바 무한 루프 | 1.6~2.2초 / **15~18초** | 디테일 전후 비교, 시청 완료율 150%+ 글로벌 루프 |

## 2. 한 줄 명령으로 전환·실행하기

```powershell
# 1) 6가지 스타일 전체 목록 보기
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --list

# 2) 기본 스타일 바꾸기
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --set-default viral_story_letterbox

# 3) 원하는 스타일로 바로 렌더링하기
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style insilvan_vlog
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style magazine_editorial
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style viral_story_letterbox
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style fast_list_tips
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style luxury_hometour_silent
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style before_after_detail_loop
```
