# 우진토탈하우징 유튜브 숏츠(9:16) 자동 제작 파이프라인 (1·2·3단계 음성 고도화 + 트렌드 자동 학습 + 브랜드 캐릭터)

## 1. 3단계 직원 음성 엔진
| 단계 | 엔진 | 사용 방법 |
| :--- | :--- | :--- |
| **1단계 (기본·무료·로컬 GPU)** | **Qwen3-TTS 고도화** (문단 통합 생성 · 원속도 `1.0x` · 한글 발음 정규화 · 완결 문장 참조) | `--voice-engine clone` (또는 기본값 `auto`) |
| **2단계 (무료·로컬 파인튜닝)** | **GPT-SoVITS v4** & **Qwen3-TTS LoRA** (RTX 3060 Ti 학습용 12클립 92.7초 데이터셋 준비 완료) | `voice_finetune\setup_gptsovits_v4.ps1` 실행 후 `--voice-engine gptsovits` |
| **3단계 (방송급·클라우드 API)** | **ElevenLabs Multilingual v2** | `.env`에 `ELEVENLABS_API_KEY` 입력 → `python shorts-pipeline\train_voice.py --upload-elevenlabs` → `.env`에 `ELEVENLABS_VOICE_ID` 입력 후 자동 적용 |

### 새 직원 음성 추가 / 데이터셋 재구축
1. `D:\숏츠\직원음성\` 폴더에 녹음 파일(`.m4a`/`.wav`/`.mp3`)을 추가합니다.
2. `python shorts-pipeline\voice_finetune\prepare_dataset.py` 실행 → 전체 문장 자동 분리·전사 + Stage 1/2 데이터셋 자동 갱신!

## 2. 최근 트렌드 쇼츠 자동 학습 (`trend_learner.py`)
```powershell
python shorts-pipeline\trend_learner.py --max-videos 4
```
- `D:\숏츠\트렌드_레퍼런스.txt`에 벤치마킹할 유튜브 쇼츠 URL이나 키워드를 추가하면 `yt-dlp` + **Gemini 멀티모달 영상 분석**으로 `trend_playbook.json`과 `D:\숏츠\트렌드_분석리포트.md`를 자동 갱신하고, 다음 쇼츠 제작 시 대본·자막·편집에 자동 반영됩니다.

## 3. 브랜드 로고 & 감정 캐릭터 에셋 (`shorts-pipeline/brand_assets/`)
- 공식 로고(`logo.png`) → 엔딩 브랜드 아웃트로 카드에 자동 적용
- 캐릭터 리액션(`char_point.png`, `char_happy.png`, `char_sad.png`, `char_idea.png`, `host_real.png`) → `projects/*.json` 각 씬의 `"character"` 필드로 자동 배치

## 4. 쇼츠 제작 실행
```powershell
python shorts-pipeline\pipeline.py --config shorts-pipeline\projects\jeonggwan_pastella.json
```
