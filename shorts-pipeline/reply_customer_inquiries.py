r"""
우진토탈하우징(@인실반) 실제 시청자 문의 댓글 7건 공식 API 추가 회신 도구
==========================================================================
- 안전 원칙:
  1) 기존 댓글·답글을 절대 삭제하거나 수정하지 않습니다(오직 `comments.insert` 추가 대댓글만 수행).
  2) 기본값은 `--dry-run`이며, 담당자가 초안을 확인한 뒤 `--execute`를 명시할 때만 발송합니다.
  3) 발송 전 모든 문구에 공통 품질 게이트(7대 오타·구 동래점 문구 차단)를 자동 검증합니다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from sns_safety_guard import normalize_woojin_text
from youtube_uploader import find_secrets_path, get_credentials

REPLIES = [
    {
        "who": "@톤초이",
        "video_id": "fnYeyPI65E8",
        "parent_id": "Ugx_aK72HZlAI3IXVOh4AaABAg",
        "text": (
            "@톤초이 안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다! 바로 참고하실 수 있도록 안내 링크와 대표전화 함께 남겨드립니다 😊\n"
            "해운대 좌동 SK뷰 24평 구축 올수리 기준, 창호(샤시) 포함 여부와 마감 사양에 따라 보통 3,000만~4,500만 원대(평당 약 130~180만 원대)로 설계됩니다.\n\n"
            "▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화 상담: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 2층 무료 상담 쇼룸: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
    {
        "who": "@앨리스-sks",
        "video_id": "KCXxRJU7uxI",
        "parent_id": "UgwMmI0ULdpbS7Eh5th4AaABAg",
        "text": (
            "@앨리스-sks 안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다! 연락처와 안내 링크도 함께 남겨드립니다 😊\n"
            "저희는 명지 대방노블랜드·호반베르디움·엘크루블루오션·퀸덤 등 명지권역 시공 실적이 가장 많으며, 욕실·주방·현대L&C 보닥필름·도배·맞춤가구 등 부분 시공도 전담팀이 직접 진행합니다.\n"
            "부산 사상구 엄궁동 1층 건자재 매장·2층 쇼룸이 명지에서 차량 15분 거리라 실물 자재 보시며 편하게 상담받으실 수 있습니다.\n\n"
            "▶ 1분 셀프 견적(부분 시공 가능): https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 위치: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
    {
        "who": "@김김kimkim11",
        "video_id": "_-FgSgO3ACc",
        "parent_id": "UgyLXsx08HpxM2dlpNB4AaABAg",
        "text": (
            "@김김kimkim11 안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다! 바로 확인하실 수 있는 공식 링크 남겨드립니다 😊\n"
            "아래 홈페이지에서 현대리바트 더룸 아이방 실사례와 1분 셀프 견적을 바로 보실 수 있으며, 채널 프로필 상단 첫 번째 링크로도 언제든 접속 가능합니다.\n\n"
            "▶ 공식 홈페이지 & 1분 셀프 견적: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 2층 상담 쇼룸: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
    {
        "who": "@flower_vely",
        "video_id": "UnNxgWlikIc",
        "parent_id": "UgwqzQ_0hvI5l3Zo1Qt4AaABAg",
        "text": (
            "@flower_vely 추가로 동탄에서 업체 알아보실 때 도움 되시도록 핵심 기준만 짧게 정리해 드립니다 😊\n"
            "거실 벽면은 기존 벽체 평탄도가 고르지 않으면 도배만으로는 요철이 드러나기 쉬워, 목공 평탄화 후 현대L&C 보닥필름으로 마감하면 무몰딩·무걸레받이 라인이 훨씬 깔끔하게 유지됩니다. 반대로 예산 효율이 우선이라면 LX하우시스 실크/디아망 도배 + 문틀·샷시 포인트 필름 조합이 가장 안정적입니다.\n"
            "저희 본점은 부산 사상구(부산·경남·울산 직영 시공)에 위치해 있으며, 아래 자재 비교 가이드도 참고해 보세요!\n\n"
            "▶ 자재·공정 가이드 보기: https://woojin-total-housing.pages.dev/guides?utm_source=youtube&utm_medium=comment"
        ),
    },
    {
        "who": "@굴-l4f",
        "video_id": "UnNxgWlikIc",
        "parent_id": "Ugy2qTa24HhrLeuI7294AaABAg",
        "text": (
            "@굴-l4f 안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다! 다른 시청자분들도 함께 참고하실 수 있도록 기준 범위와 바로가기 링크 남겨드립니다 😊\n"
            "30평대 기준 LX하우시스 실크 도배·현대L&C 보닥필름·목공 평탄화 조합 등 부분 공정과 전체 올수리에 따라 예산 폭이 달라지며, 아래 1분 셀프 견적기에서 평형과 공정을 고르시면 대략적인 기준 금액을 바로 확인하실 수 있습니다.\n\n"
            "▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 1층 건자재 도소매 · 2층 쇼룸: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
    {
        "who": "@이영희-u3g",
        "video_id": "nV_3phOIK0g",
        "parent_id": "UgwUkfqD-Wob3zjYPoh4AaABAg",
        "text": (
            "@이영희-u3g 추가로 모델 선택 기준을 정리해 드립니다 😊\n"
            "백조씽크 깜포르테 시리즈 중 8535(850×515×230mm, 날개 3.5T)는 기존 대리석 상판을 뜯지 않고 위에서 얹어 교체하는 '리폼 전용(인셋)' 프리미엄 모델이며, 주방 상판을 새로 교체하실 때는 상판 아래로 깔끔하게 붙이는 850(언더마운트) 계열이나 폭이 슬림한 830 모델을 구조에 맞춰 선택하시면 됩니다.\n"
            "부산 사상구 2층 쇼룸에서 실물 마감 확인 및 주방 리폼 상담도 가능하니 편하게 문의해 주세요!\n\n"
            "▶ 1분 셀프 견적 & 쇼룸 예약: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 위치: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
    {
        "who": "@흰털이",
        "video_id": "UPj7sFFg-ho",
        "parent_id": "UgxiFggNXZCAt7m7fEt4AaABAg",
        "text": (
            "@흰털이 안녕하세요, 우진토탈하우징(우진인테리어디자인)입니다! 대략적인 예산 기준과 바로가기 링크 함께 남겨드립니다 😊\n"
            "부산 20~30평대 구축 아파트 올수리 기준, 1등급 로이유리 창호(샤시) 포함 여부와 주방·욕실 사양에 따라 보통 3,000만~4,500만 원대(평당 약 110~160만 원대)로 구성됩니다.\n"
            "아래 1분 셀프 견적기에서 평형과 원하시는 공정을 체크해 보시면 바로 확인 가능하며, 부산·경남·울산 무료 방문 실측도 진행하고 있습니다.\n\n"
            "▶ 1분 셀프 견적 확인: https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=comment\n"
            "▶ 대표전화 무료 실측 예약: 051-311-0141 (평일 08:30~18:00 / 토 08:30~16:00)\n"
            "▶ 2층 상담 쇼룸: 부산 사상구 강변대로 570, D동 7호"
        ),
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(description="실제 시청자 문의 댓글 7건 추가 전환 대댓글 발송")
    parser.add_argument("--dry-run", action="store_true", help="실제 발송 없이 품질 게이트 검수만 수행 (기본 동작)")
    parser.add_argument("--execute", action="store_true", help="실제 YouTube Data API v3로 대댓글 발송 (미지정 시 dry-run)")
    parser.add_argument("--only", default="", help="특정 작성자만 선택 발송 (예: @톤초이)")
    args = parser.parse_args()

    targets = [r for r in REPLIES if not args.only or args.only in r["who"]]
    print(f"[모드] {'EXECUTE (실제 발송)' if args.execute else 'DRY-RUN (검수 미리보기)'} | 대상 {len(targets)}건\n")

    yt = None
    if args.execute:
        from googleapiclient.discovery import build
        creds = get_credentials(find_secrets_path())
        yt = build("youtube", "v3", credentials=creds)

    for idx, item in enumerate(targets, 1):
        cleaned, typos, legacy = normalize_woojin_text(item["text"])
        assert not typos and not legacy, f"품질 게이트 위반: typos={typos}, legacy={legacy}"
        print(f"[{idx}/{len(targets)}] {item['who']} (video={item['video_id']}, parent={item['parent_id']})")
        print(cleaned)
        if args.execute and yt is not None:
            resp = yt.comments().insert(
                part="snippet",
                body={
                    "snippet": {
                        "parentId": item["parent_id"],
                        "textOriginal": cleaned,
                    }
                },
            ).execute()
            print(f"  -> [발송 완료] commentId={resp.get('id')}\n")
        else:
            print("  -> [DRY-RUN PASS] 7대 오타 0건 · 구 동래점 0건\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
