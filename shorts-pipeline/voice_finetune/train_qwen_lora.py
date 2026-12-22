"""
Stage 2-B: Qwen3-TTS LoRA 파인튜닝 준비 및 검증 스크립트 (RTX 3060 Ti 8GB bf16)
- prepare_dataset.py 가 생성한 `dataset/qwen3_lora/train.jsonl` 을 검증하고,
  공식 Qwen3-TTS sft_12hz.py 스타일 하이퍼파라미터(lr=2e-6, lora_rank=16, lora_scale=0.35)로
  LoRA 학습 설정 파일(`lora_config.json`)을 생성합니다.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JSONL = ROOT / "dataset" / "qwen3_lora" / "train.jsonl"
OUT_CFG = ROOT / "qwen3_lora_config.json"


def main() -> None:
    if not JSONL.exists():
        raise SystemExit("먼저 prepare_dataset.py를 실행해 학습 데이터셋을 생성해 주세요.")
    rows = [json.loads(line) for line in JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    tot_sec = sum(r["duration"] for r in rows)

    cfg = {
        "base_model": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        "fallback_model": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        "train_jsonl": str(JSONL),
        "num_samples": len(rows),
        "total_duration_sec": round(tot_sec, 2),
        "recommended_rtx3060ti_8gb": {
            "dtype": "bfloat16",
            "lora_rank": 16,
            "lora_alpha": 32,
            "inference_lora_scale": 0.35,
            "learning_rate": 2e-6,
            "batch_size": 1,
            "gradient_accumulation_steps": 4,
            "num_epochs": 10,
            "note": "추가 직원 쇼츠 톤 녹음을 D:\\숏츠\\직원음성 에 2~3분 더 넣고 prepare_dataset.py 재실행 시 LoRA 품질이 극대화됩니다.",
        },
    }
    OUT_CFG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Qwen3-TTS LoRA 준비 완료] {len(rows)}개 클립 ({tot_sec:.1f}초) -> {OUT_CFG}")


if __name__ == "__main__":
    main()
