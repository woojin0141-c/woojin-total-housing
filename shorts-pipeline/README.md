# 우진토탈하우징 유튜브 숏츠(9:16) 자동 제작 파이프라인 (2026 트렌드 + 직원 음성 클로닝)

로컬 영상 폴더(`D:\숏츠`)와 구글 드라이브 사진 폴더(`G:\내 드라이브`), 그리고 **우리 회사 직원의 실제 목소리(Qwen3-TTS RTX GPU 로컬 클로닝)**를 조합해 **2026 유튜브 고조회수 트렌드 포맷 숏츠**를 자동 생성합니다.

## 1. 회사 직원 음성 학습(등록)
1. 조용한 곳에서 직원이 5~15초 내외로 말한 녹음 파일(`.m4a`, `.mp3`, `.wav`, `.mp4`)을 `D:\숏츠\직원음성\` 폴더에 넣습니다.
2. 아래 명령으로 음성을 등록·테스트합니다 (Gemini가 대사를 자동 전사하고 Qwen3-TTS 프로필로 저장):
```powershell
python shorts-pipeline\train_voice.py --input "D:\숏츠\직원음성\직원_녹음목소리.m4a" --name staff_main
```

## 2. 숏츠 자동 생성 실행
```powershell
python shorts-pipeline\pipeline.py --config shorts-pipeline\projects\jeonggwan_pastella.json
```
- 기본값(`--voice-engine auto`): 등록된 직원 음성(`staff_main`)을 RTX GPU `Qwen3-TTS`로 자동 클로닝해 내레이션 생성
- 다른 직원 음성으로 바꾸려면: `--staff-voice "D:\숏츠\직원음성\다른직원.m4a" --voice-profile staff_2`
- 기존 `edge-tts`로 임시 실행하려면: `--voice-engine edge`

## 3. 적용된 2026 유튜브 쇼츠 고조회수 트렌드 요소
- **0초 상하 분할 반전 오프닝**: 시작 첫 프레임부터 3F 옐로우 vs 2F 올블랙 실제 영상을 상하 분할 동시 노출해 이탈률 방어
- **상단 고정 Gmarket Sans 후킹 헤더 + 골드 프로그레스 바**: 0.3초 만에 주제 인지 + 완시율 상승 유도
- **1.0~1.8초 팝인 키워드 컬러 자막**: 무거운 검은 박스 대신 굵은 외곽선 + 핵심 키워드 옐로우 하이라이트 + 팝인 모션
- **14컷 고속 리듬 + 전환 SFX**: `impact` / `whoosh` / `pop` 효과음 + HDR 톤매핑 + Ken Burns + AI 브릿지(`*AI 연출 예시`) + 2.8초 브랜드 아웃트로

## 4. API 키 설정 (`.env`)
프로젝트 루트(`d:\woojin home\.env`)의 `GEMINI_API_KEY`에 Google AI Studio API 키를 입력합니다.
