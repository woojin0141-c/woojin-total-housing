# 노트북 · 사무실 PC 역할 분담 & 원클릭 동기화 가이드 (2026-12-24 확정)

> 최종 업데이트: 2026-12-24 (KST)

## 1. PC별 역할 분담 (중복 실행 0건 원칙)

| PC | 자동 쇼츠 스케줄 | 역할 |
| :--- | :---: | :--- |
| **노트북 PC (메인 오토파일럿)** | **Windows 작업 스케줄러 `WoojinDailyShortsAutopilot` 매일 09:00 활성** *(Antigravity Automations는 DISABLED 유지)* | 매일 09:00 3편 자동 생성(B안 Gemini 3.8 + C-1안 대표님 목소리 + 비주얼) → 유튜브 `10:00 / 14:00 / 19:00` 시간차 예약 발행 + 인스타 1·5·6번 자동 발행 + Google Drive 미러링 |
| **사무실 PC (작업·검수용)** | **모두 비활성화 (DISABLED)** | 홈페이지·계약 포털 작업, 수동 숏폼 제작·검수 (Drive 미러링된 일일 리포트 및 영상 바로 확인 가능) |

## 2. 사무실 PC 접속 시 1클릭 최신화 & 중복 방지 실행
사무실 PC에서 아래 파일 중 하나를 **더블클릭**하면 최신 코드(`woojin-total-housing` + `woojin-contract-portal`) 동기화, 중복 Windows 스케줄 제거, Google Drive 음성 프로필 동기화가 한 번에 끝납니다.
- Google Drive 공용 바로가기: `G:\내 드라이브\woojinhome\_shorts_handoff\사무실PC_최신화_및_중복방지.bat`
- 저장소 내 파일: `shorts-pipeline\setup_office_pc.bat`

> 실행 후 사무실 PC의 **Antigravity → Automations**에서 `Daily YouTube Shorts Autopilot`이 **DISABLED** 상태인지만 한 번 확인해 주세요.

## 3. 공용 자산 Google Drive 동기화 경로
- `G:\내 드라이브\woojinhome\_shorts_handoff\`
  - `직원음성\`: `ceo_main`(C-1안 대표님), `sister_songseokri`(C-2안 동생), `staff_main`
  - `인실반_시그니처음성\`: `insil_van_sig`
  - `_daily_reports\`: 매일 리포트·영상·커버·메타 + `produced_history.json` / `youtube_stats_history.json`
  - `WOOJIN_SHORTS_AUTOPILOT_MASTER_2026-12-24.md` · `QUALITY_RULES.md`
