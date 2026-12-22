"""
Generate a crisp 28-second Google Business Profile highlight video (strictly <= 30s limit!)
from the rendered 33py Shorts master + a ready-to-paste Google Business Update text file.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT_DIR = Path(r"D:\숏츠\_output\정관파스텔라")


def main() -> None:
    sb = json.loads((OUT_DIR / "storyboard.json").read_text(encoding="utf-8"))
    src = OUT_DIR / "shorts_완성본.mp4"
    dst = OUT_DIR / "google_business_28s.mp4"

    # Build a crisp 28.0s highlight:
    # 0.00 ~ 7.3s (split contrast opening + 2F reveal)
    # + 33.2 ~ 46.0s (45° Jolly-cut + 2F AI transition + 600mm black porcelain masonry bathtub)
    # + last 7.8s (2F black auto-open toilet + triangular cabinet + official WOOJIN logo outro)
    # Use storyboard timestamps dynamically so total is strictly ~27.8s (<= 30s Google Business Profile cap!)
    scenes = {s["id"]: s for s in sb["scenes"]}
    tot = float(sb["total_duration_sec"])

    seg1_s, seg1_e = 0.0, scenes["s02"]["end_sec"]                          # ~7.3s: Split 3F vs 2F opening
    seg2_s, seg2_e = scenes["s08"]["start_sec"], scenes["s10"]["end_sec"]   # ~12.5s: Jolly-cut + 2F reversal + Masonry tub
    seg3_s, seg3_e = max(seg2_e + 0.1, tot - 8.2), tot                      # ~8.2s: Black toilet + Triangular cabinet + Brand Outro

    # Cap middle segment so total duration is guaranteed <= 28.5s
    d1 = seg1_e - seg1_s
    d3 = seg3_e - seg3_s
    max_d2 = max(4.0, 28.2 - d1 - d3)
    if (seg2_e - seg2_s) > max_d2:
        seg2_e = seg2_s + max_d2

    fc = (
        f"[0:v]trim=start={seg1_s:.3f}:end={seg1_e:.3f},setpts=PTS-STARTPTS[v1];"
        f"[0:a]atrim=start={seg1_s:.3f}:end={seg1_e:.3f},asetpts=PTS-STARTPTS[a1];"
        f"[0:v]trim=start={seg2_s:.3f}:end={seg2_e:.3f},setpts=PTS-STARTPTS[v2];"
        f"[0:a]atrim=start={seg2_s:.3f}:end={seg2_e:.3f},asetpts=PTS-STARTPTS[a2];"
        f"[0:v]trim=start={seg3_s:.3f}:end={seg3_e:.3f},setpts=PTS-STARTPTS[v3];"
        f"[0:a]atrim=start={seg3_s:.3f}:end={seg3_e:.3f},asetpts=PTS-STARTPTS[a3];"
        "[v1][a1][v2][a2][v3][a3]concat=n=3:v=1:a=1[v][a]"
    )
    cmd = [
        FF, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-filter_complex", fc,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        str(dst),
    ]
    subprocess.run(cmd, check=True)
    dur_est = d1 + (seg2_e - seg2_s) + d3
    print(f"[Google Business 28s] Created: {dst} (~{dur_est:.1f}s, {dst.stat().st_size / 1024 / 1024:.1f} MB)")

    post_txt = OUT_DIR / "google_business_post.txt"
    post_txt.write_text(
        "부산 기장 정관파스텔라 타운하우스 33평 욕실 리모델링 완료!\n\n"
        "엘리베이터 없는 4개 층 구조에서 600각 포세린 타일을 전량 인력 양중해 완성한 반전 욕실 현장입니다.\n"
        "- 3층 자녀 욕실: 600각 포세린 + 노랑 모자이크 투톤, 아치형 거울, 라우체 코인 수전, 하늘색 맞춤장, 아메리칸 스탠다드 자동 개폐 변기\n"
        "- 2층 호텔 욕실: 600각 포세린 조적 욕조, 동일 타일 세면대, 벽체 매립 블랙 수전·샤워기, 3색 LED 거울, 힘펠 휴젠트, 삼각형 맞춤 수납장\n"
        "- 전 구간 45도 졸리컷 & 퍼플렉스 견고 마감\n\n"
        "우진토탈하우징 (우진인테리어디자인)\n"
        "1층 건자재 도소매 · 2층 인테리어 상담 쇼룸 (부산 사상구 강변대로 570)\n"
        "상담 문의: 051-311-0141\n"
        "상세 포트폴리오: https://woojin-total-housing.pages.dev/projects/gijang-jeonggwan-pastella-bathroom-remodeling\n",
        encoding="utf-8",
    )
    print(f"[Google Business Post] Saved: {post_txt}")


if __name__ == "__main__":
    main()
