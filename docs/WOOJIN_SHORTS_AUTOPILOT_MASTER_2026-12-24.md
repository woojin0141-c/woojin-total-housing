# 우진토탈하우징 AI 숏폼 자동 생성 신규쇼츠 통합 마스터 문서 (2026-12-24 확정판)

- **문서 목적**: 우진토탈하우징(우진인테리어디자인)의 유튜브 쇼츠(`@인실반`)·인스타그램 릴스(`@insil_van`) 자동 생성 파이프라인(`shorts-pipeline`)에 축적된 모든 설계·스타일·음성 클로닝·품질 검수 기준·일일 3편 자동화 운영 규격을 1권으로 통합한 마스터 문서.
- **최종 기준일**: 2026-12-24 (KST)
- **GitHub 저장소**: `woojin0141-c/woojin-total-housing` → `shorts-pipeline/`
- **Google Drive 공용 동기화 루트**: `G:\내 드라이브\woojinhome\_shorts_handoff\`
- **공식 채널**:
  - 유튜브 (`@인실반`): https://www.youtube.com/@인실반
  - 인스타그램 (`@insil_van`): https://www.instagram.com/insil_van
  - 공식 홈페이지: https://woojin-total-housing.pages.dev/
  - 매장/쇼룸: 부산 사상구 강변대로 570 (1층 건자재 도소매 / 2층 인테리어 쇼룸, 051-311-0141)

---

## 1. 일일 자동 생성 운영 규격 (확정)

- **제1 최우선 규칙**: `.agents/rules/sns-upload-safety.md`(**SNS Automation Safety Rules v2026.12**) — 모든 생성·스케줄·자동 업로드에서 예외 없이 1순위 강제 준수.
- **실행 주기**: 매일 오전 `09:13` (`Asia/Seoul`, 정각 `:00` 회피) — 노트북 PC(`GTX 1660 Ti`) 자동 스케줄 실행 (사무실 PC는 중복 방지 비활성화)
- **생성 편수 및 선정 방식**: **하루 3편 · 숏츠 제작 스튜디오 랜덤 추첨** (`--mode full --count 3 --selection-mode studio_random --voice-engine auto --auto-upload --upload-engine api`) — 매 실행마다 **서로 다른 3개 현장 × 서로 다른 3개 스튜디오 포맷**을 랜덤 생성 (스튜디오 Web GUI에서도 `[🚀 랜덤 3편 자동 생산]` 지원)
- **플랫폼별 업로드 분배 & 안전 규칙 (SNS Automation Safety Rules v2026.12 확정)**:
  - **공식 API 전용 (브라우저 RPA 영구 금지)**: Playwright/Selenium/CDP 원격 제어 및 비밀번호 로그인 영구 차단.
  - **유튜브 쇼츠 (`@인실반`)**: **전체 포맷 100% 공식 `YouTube Data API v3` 업로드** (`privacyStatus='private'` + `publishAt` 6~24시간 뒤 지터 예약, `hasPaidProductPlacement=False`, `containsSyntheticMedia=True`, 해시태그 3~5개 엄격 제한, PT 자정 할당량 & Circuit Breaker 적용)
  - **인스타그램 릴스 (`@insil_van`)**: **1번(`insilvan_vlog`) · 5번(`luxury_hometour`) · 6번(`before_after_detail_loop`) · 9번(`formatB_3d_hybrid`) 선별** — 공식 `Instagram Graph API`(`media_publish`), 유튜브 대비 **+2~4시간 교차 시차 예약 큐**, 발행 전 `content_publishing_limit` 동적 조회, 일 1~2회(최소 4~5시간 간격), 해시태그 3~5개 및 레터박스/음소거/워터마크 차단 강제.
- **포맷 다양화 전략 (5대 자동 포맷 순환)**:
  - 하루 3편 모두 **서로 다른 현장 × 서로 다른 3개 포맷**으로 자동 생성
  - **슬롯 1 (음성형 · B안)**: 실시간 유튜브 조회수·반응 1위 음성 포맷 + **Gemini 3.8 Flash TTS (`Kore`, 원패스 화자 고정)**
  - **슬롯 2 (음성형 · C-1안)**: 차순위/순환 음성 포맷 + **대표님 실제 목소리 (`ceo_main`, 로컬 GPU Qwen3-TTS 원패스 화자 고정)**
  - **슬롯 3 (비주얼/다양성)**: `material_lookbook`(12초 어반 재즈 자재 모음) · `luxury_hometour`(무자막 홈투어) · 3번째 음성 포맷을 누적 빈도 기준으로 순환 배치
- **Google Drive 자동 미러링**: 매일 생성된 3편의 `.mp4`, 커버 `.png`, 복붙 메타 `upload_info*.txt`, 일일 성과 리포트 `daily_report.md`가 `D:\숏츠\_daily_reports\YYYY-MM-DD\`와 `G:\내 드라이브\woojinhome\_shorts_handoff\_daily_reports\YYYY-MM-DD\` 양쪽에 동시 저장됨.

---

## 2. 확정 듀얼 음성 시스템 (B안 + C-1안) & 원패스 화자 고정 엔진

| 구분 | 엔진 / 프로필 | 화자 특성 | 합성 방식 | 실측 음역대(F0) | 특징 및 활용 |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **B안 (확정)** | `gemini_tts.py` (`gemini-3.8-flash-tts`, `Kore`) | 밝고 또렷한 30대 여성 쇼츠 진행자 | 7문장 1회 원패스(single-pass) + 무음 정밀 분할 | 182~229Hz (이탈 0건) | 33초 내외 고속 리텐션, 방송급 억양·발음 |
| **C-1안 (확정)** | `Qwen3-TTS-12Hz-0.6B-Base` (`ceo_main`, 파트1~4) | 대표님 실제 육성 (신뢰감 있는 남성 현장 톤) | 7문장 1회 원패스(single-pass, `temp=0.52`) + 무음 정밀 분할 | 139~178Hz (기준 149.5Hz, 이탈 0건) | 32.5초 빠릿한 호흡, API 과금 0원(로컬 GPU), 100% 대표님 목소리 |
| **C-2안 (보조 백업)** | `Qwen3-TTS-12Hz-0.6B-Base` (`sister_songseokri`, 송석리) | 동생 실제 육성 (차분하고 맑은 여성 톤) | 원패스 화자 고정 | 182~235Hz (기준 228.6Hz, 이탈 0건) | 차분한 설명형 콘텐츠·쇼룸 안내용 백업 보관 |
| **기존 시그니처** | `insil_van_sig` / `staff_main` | `@insil_van` 기존 릴스 / 직원 육성 | 로컬 GPU 클로닝 | Drive 공용 백업 | 필요 시 `--voice-profile`로 즉시 전환 가능 |

### 핵심 음성 품질 안전장치
1. **원패스(Single-Pass) 연속 합성**: 컷마다 따로 호출할 때 생기던 여성↔남성 급변·억양 단절을 100% 제거.
2. **전 컷 F0 음역대 + Gemini ASR 검수**: 모든 컷의 F0 음역대를 실측해 화자 이탈을 차단하고, ASR로 핵심어(`24년`, `현대 리바트`, `AS`, `고기밀 창호`, `터닝 도어`, `안전 손잡이`) 단어 잘림 0건을 자동 검증.
3. **한글 발음 정규화(`normalize_korean_for_tts`)**: 숫자·평수·영문 약어·브랜드 복합어를 자연스러운 한글 띄어쓰기로 변환 후 합성.
4. **무왜곡 원속도(`1.00x`) + 고속 쇼츠 호흡**: FFmpeg `atempo` 생략 + `-54dB/-58dB` 완화 트림 + `28ms` 꼬리 페이드아웃 + `lead 0.06s / tail 0.16s` 호흡 여백.
5. *(향후 선택 업그레이드)* Google **Gemini 3.8 Voice Replication** 공식 API에 대표님/동생 목소리를 직접 등록하려면 본인 음성으로 공식 동의 1문장(*"나는 이 음성의 소유자이며 구글이 이 음성을 사용하여 음성 합성 모델을 생성할 것을 허용합니다."*) 5초 녹음만 추가하면 바로 `voice_...` ID로 연동 가능.

---

## 3. 우진토탈하우징 6대 스타일 + 5대 일일 오토파일럿 포맷

| 번호 | 스타일 ID | 한글명 | 화면·자막·BGM 구성 | 오토파일럿 지원 |
| :---: | :--- | :--- | :--- | :---: |
| **1번** | `insilvan_vlog` | 인실반 브이로그 | 손글씨(`GamjaFlower`) 1~2줄 + 스탬프 + 마림바 BGM + 핑거스냅 | O |
| **2번** | `magazine_editorial` | 매거진 쇼룸 | `Pretendard` 2줄 + 자재 스펙 고정 필 + 재즈 라운지 + 명함 엔딩 | 수동 런처 |
| **3번** | `viral_story_letterbox` | 썰·레터박스 | 상하 블랙 레터박스 + 동적 현장 태그 + `BlackHanSans` 2줄 대형 헤드라인 + 118BPM 펀치 비트 | O |
| **4번** | `fast_list_tips` | 초고속 꿀템 리스트 | 풀스크린 + 파스텔 블루 번호 배지 + `HiMelody` 1줄 + 공식 3캐릭터 로고 + 로파이·클릭음 | O |
| **5번** | `luxury_hometour` | 무자막 홈투어 | 자막·나레이션 0% + `HOME TOUR by Woojin Design` + 로파이 호텔 라운지 + 크로스페이드 | O |
| **6번** | `before_after_detail_loop` | 15초 비포애프터 루프 | `BEFORE/AFTER` 픽셀 고정 매직 디졸브 + 공식 3캐릭터 로고 + 오르골 루프 | AI 시리즈 빌더 |
| **룩북** | `material_lookbook` | 12초 자재 모음 룩북 | 1.0초 초고속 컷 + 자재 스펙 오버레이 + 120BPM 어반 재즈 비트 | O |

---

## 4. 4대 핵심 품질 기술 (실전 검증 완료)

1. **Zero-Jitter GPU 서브픽셀 줌 (`media_utils.py` → `render_subpixel_motion_clip`)**:
   - 기존 FFmpeg `zoompan`의 정수 픽셀 미세 떨림을 완전 제거하고 PyTorch CUDA float32 `F.grid_sample`(CPU `PIL AFFINE` 폴백)로 매 프레임 서브픽셀 보간 (`frame_diffs CV 1.9%`).
2. **3중 화면-대사 정합성 엔진 (`daily_shorts_autopilot.py`)**:
   - 홈페이지 34개 현장 `.md`의 `coverImage`, `gallery`(`alt` 5배 가중치 우선 + `section` 보조), `beforeImages`를 7대 공간(`욕실`, `주방`, `현관·중문`, `발코니·터닝도어`, `거실·창호`, `방·맞춤가구`, `상업·관공서`)으로 분류.
   - 타 공간 충돌(예: 욕실 안전손잡이 대사에 주방 사진 매칭)을 `-240점` 하드 페널티로 자동 교정하며, `upload_info*.txt`에 `[컷별 화면-대사 정합성 검수]` 로그 기록.
3. **브랜드·AS 신뢰 중심 카피 규칙**:
   - `PET 마감` 등 공업용 소재 약어 배제 → `현대리바트` 주방/가구, `현대L&C`·`LX` 창호 등 **본사 정품 브랜드 시공 및 사후 AS 신뢰** 강조.
4. **현장 메타데이터 동적 바인딩**:
   - 레터박스 상단 태그·헤드라인이 타 현장 문구로 하드코딩되지 않고 각 프로젝트 `.md`의 실제 지역·평형·구축/신축 정보를 동적 출력.

---

## 5. 누적 라이브 발행 및 금일 업로드 현황

| 날짜 | 플랫폼 | 현장 / 에피소드 | 스타일 / 음성 | URL / 상태 |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-22 | 유튜브 (`@인실반`) | 정관파스텔라 33평 욕실 리모델링 | 2번 매거진형 | https://www.youtube.com/shorts/YntcOl6JxHI |
| 2026-12-22 | 유튜브 (`@인실반`) | 정관파스텔라 33평 `@insil_van` 감성 복제 v2 | 1번 인실반 브이로그 | https://www.youtube.com/shorts/vBHouuC8EXY |
| 2026-12-22 | 유튜브 (`@인실반`) | EP.01 욕실 인테리어 후회 디테일 4선 | 4번 초고속 꿀템 리스트 | https://www.youtube.com/shorts/lkNAcT2jTA0 |
| 2026-12-22 | 유튜브 (`@인실반`) | EP.01 욕실 비포→애프터 15초 무한 루프 | 6번 15초 루프 | https://www.youtube.com/shorts/BhJAuH1wpOw |
| 2026-12-22 | 인스타 (`@insil_van`) | 정관파스텔라 33평 감성 복제 v2 | 1번 인실반 브이로그 | https://www.instagram.com/insil_van/reel/DhQAPxmM6gv/ |
| 2026-12-22 | 인스타 (`@insil_van`) | EP.01 욕실 비포→애프터 15초 루프 | 6번 15초 루프 | https://www.instagram.com/insil_van/reel/DhQNKnpJfwG/ |
| **2026-12-24** | **유튜브 (`@인실반`)** | **장림신세대지큐빌 24평 구축 부모님 댁 리모델링** | **3번 썰·레터박스 · B안(Gemini 3.8 원패스)** | **금일 업로드 진행** |

---

## 6. 실무 실행 명령어 (노트북 · 사무실 PC 공용)

```powershell
# 매일 3편 자동 생성 수동 실행 (B안 Gemini 3.8 + C-1안 대표님 목소리 + 비주얼 포맷 3종)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\daily_shorts_autopilot.py --mode full --count 3 --voice-engine auto

# 노트북 9시 자동화 스케줄 설치/갱신 (음성 프로필 Drive 동기화 포함)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\install_laptop_schedule.py

# 특정 음성만 지정 테스트 (B안 또는 C-1안)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\daily_shorts_autopilot.py --mode full --count 1 --voice-engine gemini --gemini-voice Kore
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\daily_shorts_autopilot.py --mode full --count 1 --voice-engine qwen --voice-profile ceo_main
```
