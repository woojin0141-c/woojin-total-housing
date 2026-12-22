r"""
회사 직원 음성 학습(등록) 및 Stage 1/2/3 통합 관리 CLI 도구
사용법:
  - Stage 1 등록/테스트: python shorts-pipeline\train_voice.py --input "D:\숏츠\직원음성\직원_녹음목소리.m4a"
  - Stage 3 ElevenLabs 업로드: python shorts-pipeline\train_voice.py --upload-elevenlabs
"""
from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from elevenlabs_voice import create_elevenlabs_voice
from voice_clone import (
    DEFAULT_STAFF_INBOX,
    QwenVoiceCloner,
    VOICES_DIR,
    find_latest_staff_sample,
    register_staff_voice,
)


def main() -> None:
    here = Path(__file__).resolve().parent
    for p in [here / ".env", here.parent / ".env"]:
        if p.exists():
            load_dotenv(p, override=False)

    parser = argparse.ArgumentParser(description="우진토탈하우징 직원 음성 TTS 학습/등록 도구 (Stage 1~3)")
    parser.add_argument("--input", default=None, help="직원 음성 녹음 또는 영상 파일(.wav/.mp3/.m4a/.mp4)")
    parser.add_argument("--name", default="staff_main", help="저장할 직원 프로필 이름 (기본: staff_main)")
    parser.add_argument("--ref-text", default=None, help="녹음 파일의 정확한 대사 (생략 시 Gemini 자동 전사)")
    parser.add_argument("--start", type=float, default=0.0, help="음성 추출 시작 시간(초)")
    parser.add_argument("--max-sec", type=float, default=10.5, help="추출 최대 길이(초, 문장 끝 자동 스냅)")
    parser.add_argument("--model", default=None, help="Qwen3-TTS 모델 ID")
    parser.add_argument("--upload-elevenlabs", action="store_true", help="D:\\숏츠\\직원음성 녹음들을 ElevenLabs에 클론 등록")
    parser.add_argument("--no-test", action="store_true", help="테스트 음성 생성 건너뛰기")
    args = parser.parse_args()

    if args.upload_elevenlabs:
        samples = sorted([p for p in DEFAULT_STAFF_INBOX.iterdir() if p.suffix.lower() in {".m4a", ".mp3", ".wav"}])
        if not samples:
            raise SystemExit(f"업로드할 음성 파일이 {DEFAULT_STAFF_INBOX} 에 없습니다.")
        vid = create_elevenlabs_voice(name=f"Woojin_{args.name}", sample_files=samples)
        print(f"아래 값을 .env 파일에 복사해 넣으시면 즉시 Stage 3 ElevenLabs 음성이 적용됩니다:\nELEVENLABS_VOICE_ID={vid}")
        return

    src = Path(args.input) if args.input else find_latest_staff_sample(DEFAULT_STAFF_INBOX)
    if not src:
        raise SystemExit(f"[안내] '{DEFAULT_STAFF_INBOX}' 폴더에 직원 음성 파일을 넣어주세요.")

    profile = register_staff_voice(src, profile_name=args.name, ref_text=args.ref_text, start_sec=args.start, max_sec=args.max_sec)
    print(f"\n[등록 완료] 직원 음성 프로필 저장됨: {VOICES_DIR / args.name}")

    if not args.no_test:
        test_out = VOICES_DIR / args.name / "test_sample.mp3"
        sample_line = "안녕하세요, 우진토탈하우징입니다. 부산 정관파스텔라 46평 반전 욕실 현장을 소개합니다."
        cloner = QwenVoiceCloner(model_id=args.model)
        dur = cloner.synthesize_to_mp3(sample_line, test_out, profile["ref_wav"], profile["ref_text"], speed_factor=1.0)
        print(f"[테스트 완료] 원속도 1.0x 직원 음성 샘플 ({dur:.2f}초): {test_out}")


if __name__ == "__main__":
    main()
