# 우진토탈하우징(@인실반) 숏폼 오토파일럿 품질 개선 기준표 (Living Playbook)

대표님 피드백을 반영해 지속적으로 고도화하고 확정된 숏폼 자동 생성 파이프라인의 영구 품질 기준입니다.

## 1. 일일 자동 생성 편성 규칙 (매일 오전 9시 · 하루 3편 · 다양한 포맷)
- 기본 실행 명령: `daily_shorts_autopilot.py --mode full --count 3 --voice-engine auto`
- 매일 **서로 다른 3개 현장 × 서로 다른 3개 포맷**으로 총 **3편**을 자동 생성한다.
  - **슬롯 1 (음성형 · B안)**: 실시간 반응 상위 음성 포맷 × **Gemini 3.8 Flash TTS (`Kore`, 원패스 화자 고정)**
  - **슬롯 2 (음성형 · C-1안)**: 타 음성 포맷 순환 × **대표님 실제 목소리 (`ceo_main`, 로컬 GPU Qwen3-TTS 원패스 화자 고정)**
  - **슬롯 3 (비주얼/다양성 확장)**: `material_lookbook`(12초 어반 재즈 자재 모음) · `luxury_hometour`(무자막 홈투어) · 잔여 음성 포맷 순환 배치
- 6대 오토파일럿 포맷 풀: `viral_story_letterbox`(3번 썰·레터박스), `before_after_split_reveal`(7번 비포·애프터 스플릿 리빌), `fast_list_tips`(4번 초고속 꿀템 리스트), `insilvan_vlog`(1번 인실반 브이로그), `material_lookbook`(자재 룩북), `luxury_hometour`(5번 무자막 홈투어).

## 2. 확정 듀얼 음성 엔진 & 원패스 화자 고정 (화자 이탈 0건 · 단어 잘림 0건)
- **확정 메인 음성 2종**:
  1. **B안 (`gemini-3.8-flash-tts`, `Kore`)**: `gemini_tts.py`에서 7문장 전체를 **1회 연속 원패스(single-pass)** 합성 후 FFmpeg 무음 경계로 정밀 분할 → 100% 동일 여성 화자 고정 (`182~229Hz`).
  2. **C-1안 (`Qwen3-TTS-12Hz-0.6B-Base`, `ceo_main` 대표님 목소리)**: `build_ulsan_extra_styles.py`의 `synth_qwen_single_pass_voices()`로 7문장 전체를 **1회 연속 원패스(single-pass, `non_streaming_mode=True`, `temp=0.52`)** 합성 후 무음 경계 정밀 분할 → 100% 동일 대표님 남성 화자 고정 (`139~178Hz`, 기준 `149.5Hz`).
  - *(보조 백업 프로필)* `sister_songseokri` (동생 송석리 목소리, `228.6Hz`), `insil_van_sig`, `staff_main` — Google Drive `G:\내 드라이브\woojinhome\_shorts_handoff\직원음성\`에 공용 동기화.
- **전 컷 F0 음역대 + ASR 발음 자동 검수**: 모든 생성 컷의 기본주파수(F0)를 측정해 성별/화자 이탈을 원천 차단하고, `normalize_korean_for_tts()`로 숫자·단위·브랜드(`24년 차 → 이십사 년 차`, `현대리바트 → 현대 리바트`, `AS → 에이에스`, `3연동 → 삼연동`)를 한글 발음 정규화한 뒤 Gemini ASR로 단어 잘림 0건을 검증한다.
- **고속 쇼츠 호흡 템포**: 원속도 `1.00x` (`atempo` 미사용) · `-54dB/-58dB` 완화 트림 · 끝단 `28ms` 페이드아웃 · `lead 0.06s + tail 0.16s` 적용으로 이탈률을 낮춘 28~34초 속도감을 유지한다.

## 3. 영상 모션 품질 (Zero-Jitter 2x SSAA Bicubic + `-bf 0` Engine)
- FFmpeg `zoompan`의 정수 픽셀 반올림 떨림(미세 지터)을 전 코드베이스에서 100% 영구 제거했다 (`zoompan= 0건`).
- `media_utils.py`의 `render_subpixel_motion_clip`은 **1.60× 광학 안티앨리어싱 캔버스 + 2× SSAA Bicubic GPU 리샘플링(`avg_pool2d` 면적 축소) + 정확한 `align_corners=False` 픽셀 중심 + `-bf 0 -crf 15` (4프레임 주기 B-프레임 펌핑 차단)** 으로만 사진 모션을 렌더링한다.
- 모든 생성 완료 영상은 자동으로 `verify_zero_jitter()` 수학적 프레임 진동 검수(`max_osc <= 0.12`)를 통과하고 결과를 `upload_info*.txt`에 기록한다.
- 7번 신규 포맷(`before_after_split_reveal`)은 시공 전·후 비교 컷에 **정지 초선명 화질 + 샴페인 골드 수직 스캐너 커튼(`BEFORE ◀ | ▶ AFTER`) 물리 이징 리빌**을 적용해 흔들림 0.0%를 달성한다.

## 4. 화면-대사 정밀 매칭 (3-Layer Semantic Sync)
- 모든 현장의 `coverImage`, `gallery`(`alt` 우선, `section` 보조), `beforeImages`를 7대 공간(`욕실`, `주방`, `현관·중문`, `발코니·터닝도어`, `거실·창호`, `방·맞춤가구`, `상업·관공서`)으로 자동 분류한다.
- Gemini는 실제 보유 사진 ID(`P00`~`P10`)를 컷마다 지정하고, 후처리 `verify_and_bind_cut_photos()`가 타 공간 충돌(예: 욕실 안전손잡이 대사에 주방 사진 배정)을 `-240점` 하드 페널티로 원천 차단·자동 교정한다.
- `upload_info*.txt`에 매번 `[컷별 화면-대사 정합성 검수]` 표를 남긴다.

## 5. 브랜드·AS 신뢰 중심 카피라이팅 & 동적 레터박스 정확성
- **금지**: 일반 고객이 체감하기 어려운 공업용 소재 약어(`PET 마감`, `PP`, `PB`, `E0` 등) 나열.
- **필수 강조**: `현대리바트` 주방/가구, `현대L&C`·`LX` 창호/자재 등 **정품 브랜드 시공** 및 **"추후 AS 걱정 없는 본사 정품 브랜드 선호"** 포인트.
- **동적 헤더**: 레터박스 상단 현장 태그와 2줄 헤드라인은 프로젝트 `.md`의 실제 지역·평형·구축/신축 정보를 동적 반영하며 타 현장 문구 하드코딩을 금지한다.
