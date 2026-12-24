# 우진토탈하우징 AI 숏폼·영상 자동 생성 시스템 통합 마스터 문서 (2026-12-23)

- **문서 목적**: 우진토탈하우징(우진인테리어디자인)에 현재 구축·실전 운용 중인 **유튜브 쇼츠(`@인실반`) · 인스타그램 릴스(`@insil_van`) · 홈페이지/구글 프로필용 숏폼 영상 자동 생성 시스템(`shorts-pipeline`)**의 아키텍처, 6대 스타일 프리셋, 음성 클로닝, 스튜디오 보정, AI 비포→애프터 빌더, 자동 업로드 및 라이브 발행 현황을 총정리한 공식 기준 문서.
- **최종 기준일**: 2026-12-23 (KST)
- **GitHub 저장소 위치**: `woojin0141-c/woojin-total-housing` → `shorts-pipeline/` (최신 반영 커밋: `d09f9d2`, `815afcf`)
- **공식 채널**:
  - 유튜브 (`@인실반` / 인테리어실무반): https://www.youtube.com/@인실반
  - 인스타그램 (`@insil_van`): https://www.instagram.com/insil_van
  - 공식 홈페이지: https://woojin-total-housing.pages.dev/
  - 구글 드라이브 공용 백업 폴더 (사무실 PC·노트북 공유): `G:\내 드라이브\woojinhome\_shorts_handoff\`

---

## 1. 시스템 전체 아키텍처 및 핵심 구성 파일

우진토탈하우징 영상 생성 시스템은 **로컬 Python + FFmpeg + Pillow + 로컬 GPU TTS(`Qwen3-TTS`) + Gemini 멀티모달 학습** 기반으로, 현장 사진/영상 또는 AI 스튜디오 컷을 입력하면 **음성 합성 · 자막 렌더링 · 스튜디오 사진 보정 · BGM/SFX 자동 작곡 · 브랜드 로고/커버 합성 · 멀티포맷(BGM본/무BGM본) 인코딩 · 메타데이터/고정댓글 생성 · 유튜브 API 업로드**까지 일괄 처리합니다.

### 핵심 스크립트 및 디렉터리 구조 (`shorts-pipeline/`)

| 파일 / 폴더 | 역할 |
|---|---|
| `style_manager.py` | 6대 스타일 프리셋(`1번`~`6번`) 조회, 기본 스타일 전환(`--set-default`), 한글 별명/번호 매핑, 커스텀 파생 스타일 생성(`--create`) |
| `render_with_style.py` | 스타일 번호(`1`~`6`) 또는 ID만 지정해 원클릭 렌더링하는 통합 런처 (`--voice-profile`, `--speed`, `--reuse-voices`, `--dry-run` 지원) |
| `build_instagram_reel_v2.py` | **1번 스타일(`insilvan_vlog`)** 전용 빌더 — `@insil_van` 인기 릴스(`DITNbemhHSA` 56.9만, `DIcw8SrhHRQ` 16.4만, `DIxcgzVhTM_` 3만) 1:1 DNA 클론 |
| `pipeline.py` | **2번 스타일(`magazine_editorial`)** 및 표준 9:16 쇼츠 파이프라인 — HDR HLG→SDR 톤매핑, Ken Burns 줌/팬, 0초 상하 분할 오프닝, 자재 스펙 필, 감정 캐릭터 스티커, 엔딩 명함 카드 |
| `universal_style_builder.py` | **3·4·5·6번 벤치마크 스타일** 통합 멀티-스타일 렌더 엔진 + 4종 전용 BGM 프로시저럴 신디사이저 내장 |
| `build_ai_before_after_short.py` | **픽셀 고정 AI 비포→애프터 매직 디졸브 빌더 v2** — 4단계 스튜디오 사진 보정, 공식 3캐릭터 로고 뱃지, 연속 무절단 직원 육성 합성, **6번(15초 루프) + 4번(꿀팁 육성)** 동시 출력 |
| `youtube_uploader.py` | **YouTube Data API v3** 공식 CLI 자동 업로드 도구 (메타 파일 자동 파싱, 제목·설명·태그 등록, 고정 댓글 자동 작성, 사무실 PC·노트북 공용 OAuth 탐색) |
| `instagram_learner.py` / `trend_learner.py` | `@insil_van` 기존 릴스 및 벤치마크 인기 쇼츠 URL을 `yt-dlp` + Gemini 멀티모달로 자동 분석해 `instagram_playbook.json` / `trend_playbook.json` 갱신 |
| `extract_insil_van_voice.py` / `voice_clone.py` / `train_voice.py` / `elevenlabs_voice.py` | Demucs 보컬 분리, Qwen3-TTS 로컬 GPU 클로닝, GPT-SoVITS v4 / Qwen3 LoRA 데이터셋 구축, ElevenLabs API 연동 |
| `bgm_synth.py` / `sfx_synth.py` / `media_utils.py` / `gemini_assets.py` | 저작권 걱정 없는 자체 BGM/효과음(핑거스냅, 클릭음, 오르골, 로파이, 재즈) 합성 및 미디어 유틸리티 |
| `styles/` | 6대 스타일 JSON 프리셋 + `active_style.json`(기본값: `insilvan_vlog`) + `우진_6대_스타일_도감.md` / `우진_6대_스타일_도감.jpg` |
| `brand_assets/` | **공식 3캐릭터 우진인테리어디자인 로고(`logo.png`)**, 감정 캐릭터 5종(`char_happy.png`, `char_idea.png`, `char_point.png`, `char_point2.png`, `char_sad.png`), `host_real.png`, `avatar_cap.png` |
| `fonts/` | 10종 한글 폰트 내장 (`GamjaFlower`, `Gaegu`, `Cafe24Ssurround`, `BlackHanSans`, `HiMelody`, `Dongle`, `Jua`, `PoorStory`, `SingleDay` + Windows `Pretendard`) |
| `voices/` & `voice_finetune/` | `insil_van_sig`, `staff_main` 공식 음성 프로필 및 파인튜닝 학습 데이터셋(`manifest.json`, GPT-SoVITS / Qwen3 LoRA) |

---

## 2. 우진토탈하우징 숏폼 6대 스타일 프리셋 도감 (`1번` ~ `6번`)

복잡한 영문 ID 대신 **번호(`1번`~`6번`) 또는 한글 이름**만으로 모든 편집 스타일·자막·폰트·목소리·배경음을 자동 적용합니다.

| 번호 | 스타일 ID | 한글 이름 | 벤치마크 출처 | 자막 · 화면 구성 | 목소리 · BGM | 컷 호흡 · 총 길이 | 최적 활용 용도 |
|---|---|---|---|---|---|---|---|
| **1번** *(기본값)* | `insilvan_vlog` | **인실반 브이로그** | `@insil_van` 56.9만·16.4만·3만 릴스 | 박스·워터마크 0%, 귀여운 손글씨(`GamjaFlower`) 하단 중앙 1~2줄, `Gaegu-Bold` 핵심 스탬프, `Cafe24Ssurround` 옐로우 둥근 커버 | `@insil_van` 복제 하이톤(`Qwen3-TTS`) + 마림바 BGM + **인스타 원곡 입히기용 무BGM본 동시 출력** + 핑거스냅 | 2.0~3.0초 / 35~42초 | 인스타 `@insil_van` 메인 릴스, 유튜브 구독자 확장 |
| **2번** | `magazine_editorial` | **매거진 쇼룸** | 우진 공식 포트폴리오 기준 | 모던 고딕(`Pretendard`) 2줄 + **컷마다 하단 자재 스펙 고정 필** + 상단 `woojin vlog` + 엔딩 회사 명함 카드 | 차분한 프리미엄 나레이션(또는 직원 육성) + 따뜻한 재즈 라운지 BGM | 4.5~5.5초 / 45~58초 | 홈페이지 포트폴리오 임베드, 자재 스펙 저장 유도, 고객 상담 |
| **3번** | `viral_story_letterbox` | **썰·레터박스** | 유튜브 쇼츠 **105만 조회** (`QVIbI84_TMY`) | 상하 블랙 레터박스 + 상단 초대형 2줄 고정 제목(흰색+형광노랑 `BlackHanSans`) + 중앙 1:1 화면 + 하단 굵은 1줄 초단문 자막 | 힘 있고 빠른 중저음 남성 썰 보이스(`InJoon` / `staff_main`) + 118 BPM 펀치 리듬 비트 | 1.5~2.0초 / 22~30초 | 현장 비하인드 썰, 견적 비교, 댓글 토론·알고리즘 폭발 |
| **4번** | `fast_list_tips` | **초고속 꿀템 리스트** | 유튜브 쇼츠 **58만 조회** (`yORh9I2nln8`) | 밝은 풀스크린 + 상단 파스텔 블루 번호 배지(`1. 45° 졸리컷 매립 니치`) + 얇은 손글씨(`HiMelody`) 1줄 + 우상단 공식 3캐릭터 로고 | 속사포 친근 여성 또는 **실제 직원 육성(`staff_main` 무절단 연속 합성)** + 잔잔한 로파이·클릭음 | **1.0~1.4초** / 25~45초 | 후회 없는 자재 TOP 4~5, 시공 체크리스트, 저장률 극대화 |
| **5번** | `luxury_hometour_silent` | **무자막 홈투어** | 한성아이디 (`Hn2W5tCKfAU`) | **자막 0%!** 오프닝 2.8초 영문(`HOME TOUR by Woojin Design`) + 상단 초미니 반투명 연락처(`시공문의 051-311-0141`)만 표시 | **무나레이션(0%)** + 감성 로파이/R&B 로즈 피아노 100% | **4.5~5.0초** / 24~28초 | 30~50평대 프리미엄 올수리 완공작, 쇼룸 TV 재생, 고단가 고객 |
| **6번** | `before_after_detail_loop` | **15초 비포애프터 루프** | 유튜브 쇼츠 **588만 조회** (`VL0VGHDQdOo`) | **자막 0%!** 중앙 미니멀 `BEFORE` / `AFTER` 1단어 + 우상단 **공식 3캐릭터 로고 뱃지** + 하단 `WOOJIN INTERIOR DESIGN · 051-311-0141` | **무나레이션(0%)** + 맑은 오르골/칼림바 무한 루프 멜로디 | 1.6~2.2초 / **15~18초** | 시공 전/후 디테일 반전 비교, 시청 완료율 150%+ 글로벌 루프 |

---

## 3. 3단계 음성 엔진 및 공식 클로닝 보이스 프로필

기계적인 TTS 느낌을 완전히 없애기 위해 **로컬 GPU 음성 클로닝 + 3단계 확장 구조**를 구축했습니다.

### 공식 등록 보이스 프로필 (`shorts-pipeline/voices/`)
1. **`insil_van_sig` (`@insil_van` 시그니처 보이스)**
   - 출처: 기존 인기 인스타 릴스(`DIcw8SrhHRQ`, 16.4만 조회)에서 `Demucs`로 BGM을 제거해 순수 보컬만 추출한 10.2초 참조 클립(`ref.wav`)
   - 특징: 반말 친근 톤(`"안녕 인실반 친구들!"`), 1번 스타일 기본 음성
2. **`staff_main` (실제 우진토탈하우징 직원 육성)**
   - 출처: `직원_파트1_쇼츠훅.m4a`에서 추출한 6.82초 클린 문장 참조 클립(`ref.wav`)
   - 특징: 신뢰감 있는 실제 한국인 현장 억양, 2·3·4번 스타일 및 AI 비포→애프터 4번 스타일에 적용

### 3단계 음성 엔진 아키텍처
- **1단계 (기본·무료·로컬 GPU — 실전 운용 중)**: `Qwen3-TTS` (노트북 GTX 1660 Ti / 사무실 RTX 3060 Ti 로컬 GPU 구동)
  - **핵심 고도화(v2)**: 기계음 `edge-tts` 제거 → `BEFORE + AFTER` 한 쌍의 대사를 **문단 단위로 통째로 1회 연속 합성(`1.0x` 원속도, 무절단)**한 뒤, 음성 절(clause) 자연 휴지점에 맞춰 화면 디졸브 전환만 부드럽게 걸어 **화면 전환 시 음성이 끊기거나 짤리는 현상을 0%로 해결**.
- **2단계 (무료·로컬 파인튜닝 준비 완료)**: `GPT-SoVITS v4` 및 `Qwen3-TTS LoRA` 학습용 직원 음성 데이터셋 구축 완료 (`voice_finetune/dataset/`, `setup_gptsovits_v4.ps1`, `train_qwen_lora.py`).
- **3단계 (방송급 클라우드 API 옵션)**: `ElevenLabs Multilingual v2` (`elevenlabs_voice.py`, `.env`에 `ELEVENLABS_API_KEY`·`ELEVENLABS_VOICE_ID` 등록 시 자동 활성화, 156.4초 클린 통합 WAV 백업 완료).

---

## 4. 스튜디오급 사진 보정 & AI 비포→애프터 12편 시리즈 시스템

### 4단계 스튜디오 건축 사진 보정 파이프라인 (`retouch_studio_photo` in `build_ai_before_after_short.py`)
저화질 현장/카톡 컷 대신 고해상도 9:16 화보 컷에 아래 4단계 보정을 자동 적용합니다.
1. **잡티·미세 노이즈 클린업**: `MedianFilter(3)` 22% 블렌드로 타일 질감은 유지하면서 먼지·잡티 제거
2. **음영·하이라이트 S-커브 톤 보정 + 웜 건축 화이트밸런스**: 어두운 차콜 타일 암부 디테일 살림 + 하이라이트 번짐 억제 + 미세 웜톤(`R +1.5%`, `B -1.5%`)
3. **에디토리얼 선명도(Clarity)**: 채도 `+6%`, 대비 `+3%`, `UnsharpMask(radius=1.5, percent=72)`
4. **스튜디오 엣지 음영(Vignette)**: 외곽 35% 영역에 최대 14% 부드러운 방사형 음영으로 중앙 시공 디테일에 시선 집중

### 브랜드 일관성 및 디자인 확정 규칙
- **공식 로고 통일**: 모든 4번·6번 스타일 우상단에 **우진인테리어디자인 공식 3캐릭터 로고(`brand_assets/logo.png`)**를 흰색 반투명 라운드 필(`frosted white pill`)에 자동 크롭·배치.
- **'AI 연출 예시' 안내 문구 전면 삭제**: 화면 몰입감을 깨는 AI 면책 문구를 제거하고, 하단에 깔끔하게 `WOOJIN INTERIOR DESIGN · 051-311-0141` 브랜드 서명만 표기.
- **1편 제작 → 2종 동시 출력**: 한 번 실행으로 **6번(15초 무음성 오르골 루프)**과 **4번(직원 육성 보강 한글 꿀팁)** 2편을 동시에 뽑아 유튜브·인스타 양쪽 알고리즘을 공략.

### AI 비포→애프터 12편 시리즈 로드맵 (`AI_BEFORE_AFTER_PLAN.md`)
- **카테고리 1. 인테리어 후 가장 후회하는 것 (4편)**
  - **EP.01 *(제작·업로드 완료)***: 욕실 인테리어 후 무조건 후회하는 디테일 4가지 (철제 코너선반→45° 졸리컷 매립 니치 / 사각 스텐 유가→타일 매립 트렌치 유가 / 돌출 휴지걸이→벽체 매립 니치 / 노출 샤워 수전→블랙 매립 수전)
  - **EP.02**: 거실 리모델링 후 100% 후회하는 마감 4가지 (갈매기 몰딩→무몰딩 / 체리 걸레받이→무걸레받이 / 형광등 박스→2인치 다운라이트 / 두꺼운 문틀→9mm 문선+보닥필름)
  - **EP.03**: 주방 시공 후 매일 스트레스받는 4가지 (상부장 그림자→하부 라인 LED / 노출 가전→키큰장 히든 수납 / 벽 콘센트→매립 팝업 콘센트 / ㄷ자 상부장→대면형 아일랜드)
  - **EP.04**: 현관·복도 후회 포인트 4가지 (노출 두꺼비집→히든 매립 도어 / 막힌 신발장→하부 띄움 간접등 / 300각 어두운 타일→600각 밝은 포세린 / 센서 직부등→세로 라인 간접조명)
- **카테고리 2. 알아두면 500만 원 아끼는 인테리어 꿀팁 (4편)**: EP.05(30평→40평 착시 팁), EP.06(물때·곰팡이 90% 줄이는 호텔 욕실 팁), EP.07(살면서 7일 보닥필름 변신), EP.08(조명 색온도 3000K/4000K 마법)
- **카테고리 3. 25년 현장 소장의 시공방법 (4편)**: EP.09(코너비드 vs 45° 졸리컷), EP.10(기성 욕조 vs 600각 조적욕조), EP.11(목공 무몰딩·히든도어 원리), EP.12(욕실 방수·구배와 매립 트렌치 유가)

---

## 5. 라이브 발행 완료 영상 목록 (2026-12-22 기준)

| 플랫폼 | 영상 제목 / 에피소드 | 적용 스타일 | 라이브 URL |
|---|---|---|---|
| **유튜브 쇼츠 (`@인실반`)** | 정관파스텔라 33평 욕실 리모델링 (초기 2번 매거진형) | 2번 (`magazine_editorial`) | https://www.youtube.com/shorts/YntcOl6JxHI |
| **유튜브 쇼츠 (`@인실반`)** | 정관파스텔라 33평 `@insil_van` 감성 복제 v2 | 1번 (`insilvan_vlog`) | https://www.youtube.com/shorts/vBHouuC8EXY |
| **유튜브 쇼츠 (`@인실반`)** | EP.01 욕실 인테리어 후회 디테일 4선 (직원 육성 꿀팁) | 4번 (`fast_list_tips`) | https://www.youtube.com/shorts/lkNAcT2jTA0 |
| **유튜브 쇼츠 (`@인실반`)** | EP.01 욕실 비포→애프터 15초 무한 루프 | 6번 (`before_after_detail_loop`) | https://www.youtube.com/shorts/BhJAuH1wpOw |
| **인스타그램 릴스 (`@insil_van`)** | 정관파스텔라 33평 `@insil_van` 감성 복제 v2 | 1번 (`insilvan_vlog`) | https://www.instagram.com/insil_van/reel/DhQAPxmM6gv/ |
| **인스타그램 릴스 (`@insil_van`)** | EP.01 욕실 비포→애프터 15초 무한 루프 | 6번 (`before_after_detail_loop`) | https://www.instagram.com/insil_van/reel/DhQNKnpJfwG/ |

- 모든 유튜브 쇼츠에는 댓글 참여·구독 유도 고정 댓글 및 홈페이지/전화 문의 링크가 등록 완료되었으며, 정관파스텔라 쇼츠는 공식 홈페이지 포트폴리오 페이지(`VideoObject` JSON-LD 포함)에도 임베드되어 있습니다.

---

## 6. 실무 실행 명령어 요약 (사무실 PC · 노트북 공통)

```powershell
# 1) 저장된 6대 스타일 도감 목록 확인
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --list

# 2) 기본 스타일 변경 (1~6 번호 또는 스타일 ID)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\style_manager.py --set-default 1

# 3) 원하는 번호(1~6)로 바로 영상 제작 (예: 1번 인실반 브이로그 / 4번 꿀템 리스트 / 6번 15초 루프)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style 1
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\render_with_style.py --style 4 --voice-profile staff_main

# 4) AI 비포→애프터 스튜디오 숏폼 빌더 실행 (6번 루프 + 4번 직원 육성 2종 동시 출력)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\build_ai_before_after_short.py

# 5) YouTube Data API v3 무인 자동 업로드 (메타 + 고정 댓글 자동 반영)
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\youtube_uploader.py --video "<영상.mp4>" --meta-file "<메타.txt>" --privacy public

# 6) 신규 트렌드 쇼츠 자동 학습
shorts-pipeline\.venv\Scripts\python.exe shorts-pipeline\trend_learner.py --max-videos 4
```
