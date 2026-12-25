# 우진토탈하우징(@인실반) 숏폼 오토파일럿 품질 개선 기준표 (Living Playbook)

대표님 피드백을 반영해 지속적으로 고도화하고 확정된 숏폼 자동 생성 파이프라인의 영구 품질 기준입니다.

## 1. 일일 자동 생성 편성 규칙 (제1 최우선: 안전 운영 규칙 v2026.12 · 매일 09:13 · 스튜디오 랜덤 3편)
- **제1 최우선 규칙**: 모든 생성·예약·업로드는 `.agents/rules/sns-upload-safety.md`(**SNS Automation Safety Rules v2026.12**)을 예외 없이 최우선 준수한다.
- 기본 실행 명령: `daily_shorts_autopilot.py --mode full --count 3 --selection-mode studio_random --voice-engine auto --auto-upload --upload-engine api`
- 매일 **숏츠 제작 스튜디오(`shorts_studio_app.py`)**의 자동 생산 가능 7대 포맷 풀에서 **서로 다른 3개 현장 × 서로 다른 3개 포맷**을 랜덤으로 추첨해 총 **3편**을 자동 생성한다. (스튜디오 Web GUI에서도 `[🚀 랜덤 3편 자동 생산]` 원클릭 실행 가능)
- 각 포맷에 스튜디오 최적 감정·속도 및 듀얼 음성(B안 Gemini 3.8 + C-1안 대표님 목소리 `ceo_main` / 비주얼 포맷은 전용 BGM)이 자동 매칭된다.
- 8대 오토파일럿 포맷 풀: `viral_story_letterbox`(3번 썰·레터박스), `kinetic_whip_cinema`(7번 키네틱 휩팬 시네마), `hiroom_empathy_story`(8번 히로움형 소비자 공감·문제제기 스토리), `formatB_3d_hybrid`(9번 3D 시공 단면 하이브리드), `fast_list_tips`(4번 초고속 꿀템 리스트), `insilvan_vlog`(1번 인실반 브이로그), `material_lookbook`(자재 룩북), `luxury_hometour`(5번 무자막 홈투어).
- **플랫폼별 업로드 분배 & 안전 운영 규칙 (`SNS Automation Safety Rules v2026.12`, `.agents/rules/sns-upload-safety.md`)**:
  - **공식 API 전용 (브라우저 RPA 영구 금지)**: 유튜브는 공식 `YouTube Data API v3` (`videos.insert`), 인스타그램은 공식 `Instagram Graph API` (`media_publish`)만 사용한다. (Playwright/Selenium/CDP/비밀번호 로그인 금지)
  - **유튜브 쇼츠 (`@인실반`)**: **전체 포맷 100% 공식 API 업로드** — 매일 오전 `09:13 KST`(정각 `:00` 회피) 실행, 모든 영상은 `privacyStatus='private'` + `publishAt`(6~24시간 뒤 예약, ±7~23분 지터, 새벽 `01:00~05:00` 금지), `hasPaidProductPlacement=False`, `containsSyntheticMedia=True` 강제, 해시태그 3~5개(5개 이하) 제한.
  - **인스타그램 릴스 (`@insil_van`)**: **1번(`insilvan_vlog`) · 5번(`luxury_hometour`) · 6번(`before_after_detail_loop`) · 9번(`formatB_3d_hybrid`) 4종 선별** — 유튜브와 동시 발행 금지(**+2~4시간 교차 시차 예약 큐**), 일 1~2회(연속 4~5시간 간격), 발행 전 `content_publishing_limit` 동적 조회 및 해시태그 3~5개·레터박스/음소거/워터마크 차단 강제.
  - **Circuit Breaker & 조기 경보**: API 한도·스팸·계정 정지 오류 시 즉시 일시정지/Kill Switch 전환(`D:\숏츠\_daily_reports\sns_safety_state.json`), 48시간 경과 쇼츠 피드 노출 0건 2회 연속 시 자동 일시정지.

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

## 6. 채널별 업로드 스타일 분리 원칙 (2026-12-25 대표님 확정)
- **인스타그램 (`@insil_van`)**: 양산형 느낌을 피하고 채널 감성·고급 기술 이미지를 유지하기 위해 **`1번(인실반 브이로그)` · `5번(무자막 홈투어)` · `6번(15초 비포애프터 루프)` · `9번(3D 시공 단면 하이브리드)`** 4개 스타일만 엄선 업로드한다.
- **유튜브 쇼츠 (`@인실반`)**: 위 4개 스타일 + 알고리즘·정보·공감 확장용(`3번 썰·레터박스`, `4번 꿀템 리스트`, `7번 키네틱 휩팬`, `8번 히로움형 소비자 공감 스토리`, `자재 룩북`) 전체 포맷 운용.

## 7. 3D 시공 단면 하이브리드 렌더링 5대 불변 법칙 (2026-12-25 심층 연구 확정)
- 상세 가이드: `render3d/3D_HYBRID_RENDER_MASTER_GUIDE.md`
1. **실제 피스 체결 역학**: 납작한 캡형 원판 금지 — `32mm 나사산 + 접시머리 + 음각 나사 구멍` 풀 3D 모델링 + 프레임 착석 후 순차 진입 + 720° 회전 완전 매립.
2. **표면처리 Z-축 점진 리빌**: 퍼티·도장 통판이 헤라를 관통하지 않도록 헤라 하단을 따라 아래→위 점진 전개(메시 관통 0%) + 12.0s Part 1→Part 2 분할은 반드시 의도된 카메라 앵글 전환 경계에 배치.
3. **안티 드리프트 무광 도장**: 얼룩 유발 키워드(`limewash`, `mottled`) 금지 → 균일 무광 에그쉘 도장 프롬프트 + 미세 알베도 앵커로 엔딩 질감 튐 0%.
4. **자막 비중첩 하드 가드**: 모든 3D 빌더에 `prev_end + 0.05 <= next_start` 자동 검증 필수.
5. **무인 CGI 도구 프레이밍**: 손잡이 화면 테두리 걸침 차단으로 AI 사람 손 오생성 0%.

## 8. 안전 운영 규칙 (SNS Automation Safety Rules v2026.12 — 최우선 영구 규칙)
- 원문 규칙: `.agents/rules/sns-upload-safety.md` / 강제 가드 모듈: `sns_safety_guard.py`
- **공식 API 전용**: 유튜브는 `YouTube Data API v3`, 인스타그램은 `Instagram Graph API`만 사용 (브라우저 RPA·CDP 자동화 영구 금지).
- **비공개 검수 예약 & 지터**: 유튜브는 반드시 `private` + `publishAt`(**6~24시간 뒤**, `±7~23분` 랜덤 지터, 정각 `:00` 및 새벽 `01:00~05:00` 차단, `containsSyntheticMedia=true`).
- **교차 시차 & 해시태그 위생**: 유튜브·인스타 동시 발행 금지(**+2~4시간 시차**), 인스타는 60초 이하·해시태그 **최대 3~5개**·AI 라벨 고지·14일 워밍업/2FA 게이트 준수.
- **Circuit Breaker**: 할당량 초과·스팸 의심·노출 0건 조기 경보 시 즉시 일시정지/Kill Switch 발동.
- **스튜디오 제어**: `shorts_studio_app.py`에서 **영상 속도(0.90×~1.22×) · 목소리 감정 7종** 선택 및 실시간 안전 운영 대시보드(`/api/safety`) 확인 가능.
