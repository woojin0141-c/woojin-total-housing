r"""
우진토탈하우징 6번 스타일 (BhJAuH1wpOw 동일 형식) 픽셀 고정 15초 비포→애프터 루프 시리즈 빌더
=============================================================================================
- EP.02 (거실 리모델링 4선: 무몰딩 천장·9mm 문선/무걸레받이·포세린 스톤 아트월·매립 커튼박스 LED)
- EP.03 (주방 리모델링 4선: 상부장 하부 라인 LED·키큰장 히든 수납·사각 싱크볼/거위목 수전·대면형 아일랜드)

규격 (BhJAuH1wpOw 1:1 동일 + 무흔들림 -bf 0 -crf 15 강화):
- 100% 픽셀 고정 고화질 스튜디오 사진 (4단계 스튜디오 사진 보정: 잡티 제거 + S-커브 톤 + 선명도 + 은은한 비네팅)
- 화면 중앙 미니멀 BEFORE / AFTER 1단어 + 우상단 공식 3캐릭터 우진인테리어디자인 로고 뱃지
- 하단 브랜드 서명만 깔끔하게 (`WOOJIN INTERIOR DESIGN · 051-311-0141`, AI 연출 문구 ZERO)
- 4쌍 x (BEFORE 1.75s -> 0.45s 실키 디졸브 -> AFTER 2.55s) = 약 15.4초 무한 루프 + 오르골/칼림바 BGM
- 유튜브 쇼츠 메타파일(제목/설명/태그/고정댓글) + 인스타그램 릴스 캡션 자동 생성 + Google Drive 동기화
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_ai_before_after_short import build_style6_frame
from universal_style_builder import FPS, H, W, probe_duration, run_cmd, synth_style_bgm

ASSET_DIR = Path(r"C:\Users\wooji\.gemini\antigravity\brain\85540198-5c61-43a0-9712-d9c4f654c633")
DRIVE_HANDOFF = Path(r"G:\내 드라이브\woojinhome\_shorts_handoff")

EPISODES: list[dict[str, Any]] = [
    {
        "ep_id": "ep02_living_regrets",
        "filename": "ep02_6번_고화질_거실_비포애프터루프.mp4",
        "drive_folder": "ai_ep02_living_room_loop",
        "pairs": [
            {
                "id": "p01",
                "before": ASSET_DIR / "ep02_p01_before_ceiling_jpg_1798111236316.jpg",
                "after": ASSET_DIR / "ep02_p01_after_ceiling_1798111316756.jpg",
            },
            {
                "id": "p02",
                "before": ASSET_DIR / "ep02_p02_before_door_jpg_1798111239339.jpg",
                "after": ASSET_DIR / "ep02_p02_after_door_1798111316133.jpg",
            },
            {
                "id": "p03",
                "before": ASSET_DIR / "ep02_p03_before_artwall_1798111255118.jpg",
                "after": ASSET_DIR / "ep02_p03_after_artwall_1798111349663.jpg",
            },
            {
                "id": "p04",
                "before": ASSET_DIR / "ep02_p04_before_curtain_1798111238150.jpg",
                "after": ASSET_DIR / "ep02_p04_after_curtain_jpg_1798111325598.jpg",
            },
        ],
        "yt_meta": """[유튜브 쇼츠 제목]
거실 인테리어 딱 이렇게만 바꾸세요 ✨ BEFORE → AFTER 🛋️ #거실인테리어 #shorts

[유튜브 쇼츠 설명란]
말 없이 눈으로 바로 비교하는 하이엔드 미니멀 거실 마감 디테일 4가지 (BEFORE → AFTER) 🛋️✨

✔️ 15초 만에 보는 거실 업그레이드 4선
1. 체리 갈매기 몰딩·형광등 → 무몰딩 평탄화 천장 + 3000K 간접등·2인치 다운라이트
2. 두꺼운 체리 문틀·걸레받이 → 9mm 슬림 문선 히든 도어 + 무걸레받이 마감
3. 유광 아트월·노출 전선 → 대형 600×1200 포세린 스톤 아트월 + 반매립 TV·수직 라인조명
4. 노출 커튼봉·갈색 샷시 → 매립 커튼박스 3000K 간접등 + 화이트 보닥필름 창호

🔔 구독해 두시면 15초로 끝나는 인테리어 비포·애프터 디테일 시리즈를 매주 가장 먼저 보실 수 있습니다!
👇 1~4번 중 우리 집 거실에 제일 먼저 바꾸고 싶은 디테일은 몇 번인가요? 댓글로 알려주세요! 💬

📌 우진인테리어디자인 · 우진토탈하우징 (부산 사상구 강변대로 570, D동 7호)
• 무료 방문 실측 & 2F 쇼룸 상담: 051-311-0141
• 공식 포트폴리오: https://woojin-total-housing.pages.dev/
• 인스타그램: https://www.instagram.com/insil_van

#shorts #거실인테리어 #거실리모델링 #무몰딩 #9mm문선 #무걸레받이 #LivingRoomDesign #InteriorDesign #BeforeAfter #부산인테리어 #인실반

[유튜브 태그]
거실인테리어, 거실리모델링, 무몰딩, 무걸레받이, 9mm문선, 히든도어, 포세린아트월, 반매립TV, 매립커튼박스, 간접조명, 인테리어꿀팁, 비포애프터, 부산인테리어, 우진인테리어디자인, 우진토탈하우징, 인실반, LivingRoomDesign, InteriorDesign, BeforeAfter, MinimalistInterior

[게시 직후 고정 댓글]
👇 저장해 두고 거실 리모델링 미팅 때 그대로 보여주세요! 📌
1️⃣ 무몰딩 천장 + 3000K 간접등·다운라이트
2️⃣ 9mm 슬림 문선 + 무걸레받이 마감
3️⃣ 대형 포세린 아트월 + 반매립 TV·수직 라인조명
4️⃣ 매립 커튼박스 간접등 + 화이트 창호 필름

가장 마음에 드는 번호를 댓글로 남겨주시고, 자재·시공 문의는 댓글에 '궁금해요' 남겨주세요! 💬
🔔 구독해 두시면 다음 15초 비포애프터(주방 하부 라인LED·키큰장·대면형 아일랜드!)도 바로 보실 수 있어요 ✨
""",
        "ig_caption": """거실 인테리어 끝나고 가장 많이 후회하는 마감 4가지, 딱 이렇게만 바꾸면 집이 10평은 넓어 보입니다 🛋️✨ (저장 필수 📌)

공사 전에는 몰랐는데 살다 보면 매일 눈에 밟히는 거실 마감 4곳, 전/후 디테일 차이 한 번 비교해 보세요!

✔️ 거실 후회 0% 업그레이드 4선
1️⃣ 두꺼운 체리 갈매기 몰딩·형광등 → 무몰딩 천장 + 3000K 간접등·2인치 다운라이트
2️⃣ 두꺼운 문틀·체리 걸레받이 → 9mm 슬림 문선 + 무걸레받이 미니멀 마감
3️⃣ 유광 대리석 아트월·노출 전선 → 대형 포세린 스톤 아트월 + 반매립 TV·수직 라인조명
4️⃣ 노출 커튼봉·갈색 샷시 → 매립 커튼박스 간접등 + 화이트 보닥필름 창호 마감

👇 이 4가지 중 우리 집 거실에 제일 넣고 싶은 번호를 댓글로 남겨줘! (1~4번) 🙌
💬 시공 단가나 정확한 자재 스펙이 궁금하면 댓글에 '궁금해요' 남겨줘! DM으로 바로 보내줄게 💌

👉 @insil_van 팔로우해 두면 다음 편 〈주방 인테리어 딱 이렇게만 바꾸세요〉 + 부산 실제 현장 실무 꿀팁까지 가장 먼저 받아볼 수 있어! 🤍

📌 우진인테리어디자인 · 우진토탈하우징
• 부산 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 1F 도소매 · 2F 쇼룸)
• 무료 실측·쇼룸 예약: 051-311-0141
• 포트폴리오: 프로필 링크 (woojin-total-housing.pages.dev)

#거실인테리어 #거실리모델링 #무몰딩 #무걸레받이 #9mm문선 #포세린아트월 #매립커튼박스 #인테리어꿀팁 #인테리어후회 #부산인테리어 #우진인테리어디자인 #우진토탈하우징 #인실반""",
    },
    {
        "ep_id": "ep03_kitchen_regrets",
        "filename": "ep03_6번_고화질_주방_비포애프터루프.mp4",
        "drive_folder": "ai_ep03_kitchen_loop",
        "pairs": [
            {
                "id": "p01",
                "before": ASSET_DIR / "ep03_p01_before_underled_jpg_1798111244798.jpg",
                "after": ASSET_DIR / "ep03_p01_after_underled_jpg_1798111385076.jpg",
            },
            {
                "id": "p02",
                "before": ASSET_DIR / "ep03_p02_before_appliances_jpg_1798111239090.jpg",
                "after": ASSET_DIR / "ep03_p02_after_appliances_v2_1798111336348.jpg",
            },
            {
                "id": "p03",
                "before": ASSET_DIR / "ep03_p03_before_sink_1798111240951.jpg",
                "after": ASSET_DIR / "ep03_p03_after_sink_1798111320133.jpg",
            },
            {
                "id": "p04",
                "before": ASSET_DIR / "ep03_p04_before_island_jpg_1798111380943.jpg",
                "after": ASSET_DIR / "ep03_p04_after_island_1798111438696.jpg",
            },
        ],
        "yt_meta": """[유튜브 쇼츠 제목]
주방 인테리어 딱 이렇게만 바꾸세요 ✨ BEFORE → AFTER 🍽️ #주방인테리어 #shorts

[유튜브 쇼츠 설명란]
말 없이 눈으로 바로 비교하는 호텔식 미니멀 주방 디테일 4가지 (BEFORE → AFTER) 🍽️✨

✔️ 15초 만에 보는 주방 업그레이드 4선
1. 어두운 상부장 그림자·작은 타일 → 상부장 하부 3000K 매립 라인 LED + 600각 미드웨이 포세린
2. 조리대 노출 밥솥·전자레인지·전선 → 매트 아이보리 키큰장 히든 가전 수납장
3. 둥근 일반 싱크볼·투박한 크롬 수전 → 대형 사각 언더싱크볼 + 무광 니켈 거위목 수전
4. 시야 막는 ㄷ자 상부장·박스 후드 → 개방형 대면 아일랜드 주방 + 슬림 후드·펜던트 조명

🔔 구독해 두시면 15초로 끝나는 인테리어 비포·애프터 디테일 시리즈를 매주 가장 먼저 보실 수 있습니다!
👇 1~4번 중 우리 집 주방에 제일 탐나는 업그레이드는 몇 번인가요? 댓글로 알려주세요! 💬

📌 우진인테리어디자인 · 우진토탈하우징 (부산 사상구 강변대로 570, D동 7호)
• 무료 방문 실측 & 2F 쇼룸 상담: 051-311-0141
• 공식 포트폴리오: https://woojin-total-housing.pages.dev/
• 인스타그램: https://www.instagram.com/insil_van

#shorts #주방인테리어 #주방리모델링 #아일랜드주방 #사각싱크볼 #거위목수전 #KitchenDesign #KitchenRenovation #BeforeAfter #부산인테리어 #인실반

[유튜브 태그]
주방인테리어, 주방리모델링, 대면형주방, 아일랜드주방, 키큰장, 히든수납, 상부장간접등, 사각싱크볼, 거위목수전, 현대리바트주방, 인테리어꿀팁, 비포애프터, 부산인테리어, 우진인테리어디자인, 우진토탈하우징, 인실반, KitchenDesign, KitchenRenovation, BeforeAfter

[게시 직후 고정 댓글]
👇 저장해 두고 주방 리모델링 미팅 때 그대로 보여주세요! 📌
1️⃣ 상부장 하부 3000K 매립 라인 LED + 600각 타일
2️⃣ 매트 아이보리 키큰장 히든 가전 수납장
3️⃣ 대형 사각 언더싱크볼 + 무광 니켈 거위목 수전
4️⃣ 상부장 철거 대면형 아일랜드 주방

가장 마음에 드는 번호를 댓글로 남겨주시고, 리바트 주방·시공 문의는 댓글에 '궁금해요' 남겨주세요! 💬
🔔 구독해 두시면 매주 15초 비포애프터 시리즈가 가장 먼저 올라옵니다 ✨
""",
        "ig_caption": """주방 시공 끝나고 매일 스트레스받는 포인트 4가지, 딱 이렇게만 바꾸면 요리하고 싶은 주방 됩니다 🍽️✨ (저장 필수 📌)

매일 쓰는 공간이라 디테일 하나 차이가 진짜 큰 주방 4곳, 전/후 차이 한 번 비교해 보세요!

✔️ 주방 후회 0% 업그레이드 4선
1️⃣ 어두운 상부장 아래 그림자 → 상부장 하부 3000K 매립 라인 LED + 600각 포세린 타일
2️⃣ 조리대 위 밥솥·전자레인지·전선 노출 → 매트 아이보리 키큰장 히든 가전 수납장
3️⃣ 물때 끼는 둥근 싱크볼·투박한 수전 → 대형 사각 언더싱크볼 + 무광 니켈 거위목 수전
4️⃣ 시야 꽉 막는 ㄷ자 상부장 → 개방감 극대화 대면형 아일랜드 주방 + 펜던트 조명

👇 이 4가지 중 우리 집 주방에 제일 넣고 싶은 번호를 댓글로 남겨줘! (1~4번) 🙌
💬 현대리바트 주방 견적이나 자재 스펙이 궁금하면 댓글에 '궁금해요' 남겨줘! DM으로 바로 보내줄게 💌

👉 @insil_van 팔로우해 두면 부산·경남 실제 시공 사례와 15초 비포애프터 시리즈를 가장 먼저 받아볼 수 있어! 🤍

📌 우진인테리어디자인 · 우진토탈하우징
• 부산 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 1F 도소매 · 2F 쇼룸)
• 무료 실측·쇼룸 예약: 051-311-0141
• 포트폴리오: 프로필 링크 (woojin-total-housing.pages.dev)

#주방인테리어 #주방리모델링 #대면형주방 #아일랜드주방 #키큰장 #사각싱크볼 #거위목수전 #상부장조명 #현대리바트주방 #인테리어꿀팁 #부산인테리어 #우진인테리어디자인 #우진토탈하우징 #인실반""",
    },
]


def render_episode(ep: dict[str, Any]) -> dict[str, Path]:
    out_dir = HERE / "output" / ep["ep_id"]
    work_dir = out_dir / "_work"
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Rendering {ep['ep_id']} (BhJAuH1wpOw exact 15.4s Style #6 Loop) ===")
    pair_clips: list[Path] = []
    d_before, d_after, xf = 1.75, 2.55, 0.45

    for p in ep["pairs"]:
        if not p["before"].exists():
            raise FileNotFoundError(f"Missing BEFORE image: {p['before']}")
        if not p["after"].exists():
            raise FileNotFoundError(f"Missing AFTER image: {p['after']}")

        b_png = work_dir / f"s6_{p['id']}_before.png"
        a_png = work_dir / f"s6_{p['id']}_after.png"
        build_style6_frame(p["before"], "BEFORE", b_png)
        build_style6_frame(p["after"], "AFTER", a_png)
        out_pair = work_dir / f"s6_{p['id']}_morph.mp4"

        fc = (
            f"[0:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{d_before:.2f},setpts=PTS-STARTPTS[v0];"
            f"[1:v]scale={W}:{H},fps={FPS},format=yuv420p,trim=0:{d_after:.2f},setpts=PTS-STARTPTS[v1];"
            f"[v0][v1]xfade=transition=fade:duration={xf:.2f}:offset={d_before - xf:.2f},format=yuv420p[v]"
        )
        run_cmd(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(b_png), "-loop", "1", "-i", str(a_png),
                "-filter_complex", fc, "-map", "[v]", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-bf", "0",
                "-x264-params", "aq-mode=2:ipratio=1.1:pbratio=1.0:deblock=-1,-1",
                "-pix_fmt", "yuv420p", str(out_pair),
            ],
            f"{ep['ep_id']}_{p['id']}",
        )
        pair_clips.append(out_pair)

    concat_txt = work_dir / "s6_concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in pair_clips), encoding="utf-8")
    vid_only = work_dir / "s6_vid.mp4"
    run_cmd(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vid_only)], "s6_concat")

    total_dur = probe_duration(vid_only)
    bgm_wav = work_dir / "s6_musicbox.wav"
    synth_style_bgm("musicbox_dreamy", bgm_wav, total_dur)

    final_mp4 = out_dir / ep["filename"]
    run_cmd(
        [
            "ffmpeg", "-y", "-i", str(vid_only), "-i", str(bgm_wav),
            "-filter_complex", f"[1:a]volume=0.75,afade=t=out:st={max(0.5, total_dur - 0.8):.2f}:d=0.8,atrim=0:{total_dur:.3f}[a]",
            "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest", str(final_mp4),
        ],
        f"{ep['ep_id']}_mux",
    )

    # Generate 4x2 Before/After studio compare preview sheet
    sheet = Image.new("RGB", (360 * 4, 640 * 2), (18, 20, 26))
    for i, p in enumerate(ep["pairs"]):
        b = Image.open(work_dir / f"s6_{p['id']}_before.png").resize((360, 640), Image.Resampling.LANCZOS)
        a = Image.open(work_dir / f"s6_{p['id']}_after.png").resize((360, 640), Image.Resampling.LANCZOS)
        sheet.paste(b, (i * 360, 0))
        sheet.paste(a, (i * 360, 640))
    preview_jpg = out_dir / f"{ep['ep_id']}_studio_preview.jpg"
    sheet.save(preview_jpg, quality=92)

    yt_meta_path = out_dir / f"{ep['ep_id']}_youtube_meta.txt"
    ig_cap_path = out_dir / f"{ep['ep_id']}_instagram_caption.txt"
    yt_meta_path.write_text(ep["yt_meta"].strip() + "\n", encoding="utf-8")
    ig_cap_path.write_text(ep["ig_caption"].strip() + "\n", encoding="utf-8")

    # Sync to Google Drive handoff folder
    drive_ep = DRIVE_HANDOFF / ep["drive_folder"]
    if DRIVE_HANDOFF.exists():
        drive_ep.mkdir(parents=True, exist_ok=True)
        for f in [final_mp4, preview_jpg, yt_meta_path, ig_cap_path]:
            shutil.copy2(f, drive_ep / f.name)

    print(f"  ✓ DONE: {final_mp4} ({total_dur:.2f}s)")
    return {"mp4": final_mp4, "preview": preview_jpg, "yt_meta": yt_meta_path, "ig_cap": ig_cap_path}


def main() -> None:
    for ep in EPISODES:
        render_episode(ep)


if __name__ == "__main__":
    main()
