# 노트북 · 사무실 PC 역할 분담 & 원클릭 동기화 가이드 (2026-12-24 확정)

> 최종 업데이트: 2026-12-25 (KST · SNS Automation Safety Rules v2026.12 반영)

## 1. PC별 역할 분담 (중복 실행 0건 원칙)

| PC | 자동 쇼츠 스케줄 | 역할 |
| :--- | :---: | :--- |
| **노트북 PC (메인 오토파일럿)** | **Windows 작업 스케줄러 `WoojinDailyShortsAutopilot` 매일 `09:13` 활성** *(정각 `:00` 회피 · Antigravity Automations는 DISABLED 유지)* | **[제1 최우선] 안전 운영 규칙 v2026.12** 준수 하에 매일 09:13 **숏츠 제작 스튜디오 랜덤 3편(서로 다른 3개 현장 × 3개 포맷)** 자동 생성 → 공식 YouTube Data API v3 비공개 예약(`6~24h` 지터) + 공식 Instagram Graph API 교차 시차 큐(`+2~4h`, 1·5·6·9번 선별) + Google Drive 미러링 |
| **사무실 PC (작업·검수용)** | **모두 비활성화 (DISABLED)** | 홈페이지·계약 포털 작업, 수동 숏폼 제작·검수 (Drive 미러링된 일일 리포트 및 영상 바로 확인 가능) |

## 2. 사무실 PC 접속 시 1클릭 통합관리센터 설치 · 최신화 & 중복 방지 실행
사무실 PC에서 아래 파일 중 하나를 **더블클릭**하면 최신 코드(`woojin-total-housing`), **우진토탈하우징 통합관리센터 v4.1 (`http://localhost:8766`, DB 287편·보호 49편·API 키·바탕화면 바로가기 포함)** 설치, 중복 Windows 스케줄 제거, Google Drive 음성 프로필 동기화가 한 번에 끝납니다.
- **통합관리센터 v4.1 원클릭 설치기 (추천)**: `G:\내 드라이브\woojinhome\_shorts_handoff\사무실PC_통합관리센터_원클릭설치.bat` (`woojin-blog-studio\install_office_control_center.bat`)
- 쇼츠·저장소 빠른 동기화: `G:\내 드라이브\woojinhome\_shorts_handoff\사무실PC_최신화_및_중복방지.bat` (`shorts-pipeline\setup_office_pc.bat`)

> 실행 후 사무실 PC의 **Antigravity → Automations**에서 `Daily YouTube Shorts Autopilot`이 **DISABLED** 상태인지만 한 번 확인해 주세요.

## 3. 공용 자산 Google Drive 동기화 경로
- `G:\내 드라이브\woojinhome\_shorts_handoff\`
  - `직원음성\`: `ceo_main`(C-1안 대표님), `sister_songseokri`(C-2안 동생), `staff_main`
  - `인실반_시그니처음성\`: `insil_van_sig`
  - `_daily_reports\`: 매일 리포트·영상·커버·메타 + `produced_history.json` / `youtube_stats_history.json` / `sns_safety_state.json` / `ig_publish_queue.json`
  - `WOOJIN_SHORTS_AUTOPILOT_MASTER_2026-12-24.md` · `QUALITY_RULES.md`
