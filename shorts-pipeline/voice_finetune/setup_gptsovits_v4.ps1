# ==============================================================================
# Stage 2: GPT-SoVITS v4 로컬 파인튜닝 원클릭 설치·학습 가이드 스크립트 (RTX 3060 Ti 8GB)
# ==============================================================================
# 1) 데이터셋 준비 완료 위치:
#    d:\woojin home\shorts-pipeline\voice_finetune\dataset\gpt_sovits\train.list
#    d:\woojin home\shorts-pipeline\voice_finetune\dataset\wavs\staff_*.wav
# 2) 실행: powershell -ExecutionPolicy Bypass -File shorts-pipeline\voice_finetune\setup_gptsovits_v4.ps1
# ==============================================================================

$ErrorActionPreference = "Stop"
$TargetDir = "D:\AI_Tools\GPT-SoVITS"

Write-Host "=== [Stage 2] GPT-SoVITS v4 설치 확인 ===" -ForegroundColor Cyan
if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Force -Path "D:\AI_Tools" | Out-Null
    git clone --depth 1 https://github.com/RVC-Boss/GPT-SoVITS.git $TargetDir
} else {
    Write-Host "이미 설치 폴더가 존재합니다: $TargetDir"
}

Write-Host "`n=== 데이터셋 확인 ===" -ForegroundColor Cyan
$ListFile = "d:\woojin home\shorts-pipeline\voice_finetune\dataset\gpt_sovits\train.list"
if (Test-Path $ListFile) {
    $cnt = (Get-Content $ListFile).Count
    Write-Host "준비된 직원 학습 데이터: $cnt 문장 ($ListFile)" -ForegroundColor Green
} else {
    Write-Host "먼저 prepare_dataset.py 를 실행하세요." -ForegroundColor Yellow
}

Write-Host @"

=== 다음 실행 단계 (RTX 3060 Ti 8GB 권장 세팅) ===
1) GPT-SoVITS WebUI 실행:
   cd $TargetDir
   python webui.py
2) WebUI [1-GPT-SoVITS-TTS -> 1A 데이터셋 포맷팅]에서:
   - 텍스트 라벨 파일: $ListFile
   - 오디오 폴더: d:\woojin home\shorts-pipeline\voice_finetune\dataset\wavs
   - 추천 모델 조합: GPT v4 (batch_size=4, epochs=15) + SoVITS v2ProPlus (batch_size=4, epochs=8)
3) 학습 완료 후 API 서버 실행:
   python api_v2.py -a 127.0.0.1 -p 9880
4) 우진 쇼츠 파이프라인에서 바로 직원 파인튜닝 모델 사용:
   python shorts-pipeline\pipeline.py --config shorts-pipeline\projects\jeonggwan_pastella.json --voice-engine gptsovits
"@
