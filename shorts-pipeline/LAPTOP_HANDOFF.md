# 노트북 이어받기(Handoff) 가이드 — 우진토탈하우징 숏폼 파이프라인

> 최종 업데이트: 2026-12-22

## 1. 오늘 완료된 작업 요약
1. **유튜브 쇼츠 자동 제작 로컬 파이프라인 구축** (`shorts-pipeline/`)
   - HDR HLG→SDR 톤매핑, Ken Burns 줌/팬, 나노바나나 AI 연출 브릿지(`*AI 연출 예시`), 0초 상하 분할 오프닝, Gmarket Sans + Pretendard 팝인 키워드 자막, SFX, 연말 라운지 BGM, 공식 로고 아웃트로 카드, 감정 캐릭터 스티커(`brand_assets/`).
2. **직원 음성 학습 1·2·3단계 구축 완료**
   - 1단계(로컬 GPU Qwen3-TTS 문단 통합 · 원속도 1.0x · 발음 정규화) · 2단계(GPT-SoVITS v4 / Qwen3 LoRA 33클립 4분 데이터셋) · 3단계(ElevenLabs API 연동).
3. **정관파스텔라 33평 1·3·4순위 라이브 업로드 완료**
   - 1순위 유튜브 쇼츠(`@인실반`): https://www.youtube.com/shorts/YntcOl6JxHI (공개 게시 완료)
   - 3순위 공식 홈페이지: https://woojin-total-housing.pages.dev/projects/gijang-jeonggwan-pastella-bathroom-remodeling/ (`33평` 교정 + 쇼츠 임베드 + `VideoObject` JSON-LD 라이브 배포 완료)
   - 4순위 구글 비즈니스 프로필(`우진토탈하우징`): 33평 업데이트 게시 완료
4. **인스타그램 `@insil_van` 기존 영상 6편 감성 학습 완료**
   - 결과 저장: `shorts-pipeline/instagram_playbook.json` (리포트: `G:\내 드라이브\woojinhome\_shorts_handoff\인스타그램_감성분석리포트.md`)
   - 핵심 감성 DNA: 반말 스토리텔링(`"안녕 인실반 친구들!"`), 대형 상단 헤더/캐릭터 제거한 미니멀 하단 자막, `Binggrae2-Bold`(빙그레체) 옐로우/스카이블루 교차 커버 + `WOOJIN DESIGN` 워터마크, 25~38초 브이로그 리듬, 댓글 유도 캡션(`"궁금해요"`).

## 2. 노트북에서 바로 이어서 작업하는 법
```powershell
# 1) 최신 코드 받기
git pull origin main

# 2) 파이썬 패키지 설치
python -m pip install -r shorts-pipeline\requirements.txt
# (음성 클로닝 로컬 GPU 사용 시)
# python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
# python -m pip install qwen-tts soundfile yt-dlp

# 3) .env 생성 (보안상 Git 제외됨 — shorts-pipeline\.env.example 참고)
# d:\woojin home\.env 에 GEMINI_API_KEY=... 입력
```

### 직원 음성 & 출력물 백업 위치 (구글 드라이브 동기화)
- `G:\내 드라이브\woojinhome\_shorts_handoff\`
  - 직원 녹음 원본 6개 + `직원_클린통합본_ElevenLabs용.wav` (156.4초)
  - `staff_main_ref.wav` (1단계 즉시 참조 클립)
  - `인스타그램_감성분석리포트.md`, `트렌드_분석리포트.md`, `upload_info.txt`, `thumbnail.png`

## 3. 노트북에서 바로 이어갈 다음 작업
- **`instagram_playbook.json`을 기반으로 정관파스텔라 33평 `@insil_van` 감성 전용 인스타 릴스(30초 반말 스토리텔링 + 빙그레체 커버 + `WOOJIN DESIGN` 워터마크 + 댓글 유도 캡션) 제작 및 업로드**
