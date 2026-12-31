"""
External AI Launch 1-Click Wizard & Smartstore Excel & SNS Publish Queue Service (STEP 2-3, 3, 5)
- Zero headless browser RPA: 100% official APIs + local 1-click clipboard + new-tab launcher.
- Formula injection protection (`'`) on all Excel cells exported by openpyxl.
- Strict adherence to AGENTS.md Section 6 & SNS Automation Safety Rules v2026.12.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from core.db import get_conn, write_tx
from core.quality_rules import load_quality_rules, validate_channel_quality
from services.ai_bot_probe import probe_ai_bots
from services.gsc_service import get_gsc_status

KST = timezone(timedelta(hours=9))
STUDIO_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_DIR.parent
EXPORTS_DIR = STUDIO_DIR / "exports"
SMARTSTORE_XLSX_NAME = "naver_smartstore_materials_20261228.xlsx"
SMARTSTORE_XLSX_PATH = EXPORTS_DIR / SMARTSTORE_XLSX_NAME
CONNECTOR_XLSX_NAME = "meta_muse_11st_gmarket_materials_20261230.xlsx"
CONNECTOR_XLSX_PATH = EXPORTS_DIR / CONNECTOR_XLSX_NAME
META_CATALOG_FEED_URL = "https://woojin-total-housing.pages.dev/api/meta-catalog-feed.csv"

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_excel_cell(value: Any) -> str:
    """Prevent CSV/Excel formula injection (OWASP standard) by prefixing dangerous leading chars with `'`. """
    s = str(value if value is not None else "")
    if s and s[0] in FORMULA_PREFIXES:
        return "'" + s
    return s


# ---------------------------------------------------------------------------
# 1. Naver Smartstore 1F Building Materials 3-SKU Pure Text Data + Safe Excel
# ---------------------------------------------------------------------------
SMARTSTORE_PRODUCTS: List[Dict[str, Any]] = [
    {
        "sku": "WJ-MAT-001",
        "title": "[부산총판직영] 현대L&C 보닥필름 정품 1m 단위 재단 컷팅 도소매 당일픽업 (사상구 D동 7호)",
        "category": "가구/인테리어 > DIY자재/용품 > 시트지/인테리어필름",
        "price_krw": 7300,
        "unit": "1m (폭 1,220mm)",
        "pickup_shipping": "부산 사상구 강변대로 570, D동 7호 1층 당일 픽업 (평일 08:30-18:00 / 토 08:30-16:00) · 평일 15시 이전 발주 부산·경남 화물/택배 당일 출고",
        "detail_text": (
            "[상품 핵심 스펙 — 순수 텍스트 안내]\n"
            "• 브랜드/정품: 현대L&C 보닥필름 (경남 공식 총판/대리점 우진토탈하우징 1층 직영)\n"
            "• 규격 및 판매 단위: 폭 1,220mm 표준 / 1m 단위 소매 재단(컷팅) 구매 가능 / 시공 사업자 롤(Roll 30~50m) 도매 출고\n"
            "• 공급 단가 기준(시공자 도매가 동일 직공급, VAT 별도, 시공비 미포함):\n"
            "  - 비방염(주거 창호·문틀·가구): W/S/LS/LM/ZSW/PTW 7,300원/m~ · M/DM/ZX/SMT 9,900원/m~ · 스톤/패브릭 10,500~11,600원/m\n"
            "  - 방염(상가·오피스·학원·관공서): W/S/LS/LM 12,200원/m~ · M/DM/ZX 14,400원/m~ · 스톤/메탈 15,500~17,600원/m\n"
            "• 서류 지원: 방염 제품 구매 시 정품 방염성능검사 성적서(방염필증) 발급 지원\n"
            "• 직영 매장 위치: 부산광역시 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 내 1층 도소매 / 2층 인테리어 쇼룸 — 타 동 매장과 구분)\n"
            "• 재고 확인 및 발주 문의: 051-311-0141 (방문 전 품번 재고 확인 시 대기 없이 당일 픽업)"
        ),
    },
    {
        "sku": "WJ-MAT-002",
        "title": "[준불연성적서발급] 현대L&C 준불연 현대보닥월 · 스틸보드 상가 관공서 내장재 도소매",
        "category": "가구/인테리어 > DIY자재/용품 > 벽지/벽면마감재",
        "price_krw": 45000,
        "unit": "1장 (규격별 협의)",
        "pickup_shipping": "사상구 강변대로 570 D동 7호 1층 출고 · 부산/경남/울산 관공서·상가 현장 직배송 지원",
        "detail_text": (
            "[상품 핵심 스펙 — 순수 텍스트 안내]\n"
            "• 품목: 현대L&C 준불연 현대보닥월 · 보닥시리즈월 스틸보드 (관공서·상가·학원·병원·다중이용업소 소방법 대응)\n"
            "• 법령/서류 지원: 다중이용업소법 제10조·건축법 시행령 제61조 대응 준불연 시험성적서 발급 지원\n"
            "• 공공기관 수의계약: 중소벤처기업부 여성기업확인서 보유 (사업자번호 606-33-07774 · SMPP 진위 조회 가능 · 낙동아트센터·국립수산물품질관리원·한국선급 준공 실적)\n"
            "• 매장/쇼룸: 부산광역시 사상구 강변대로 570, D동 7호 1층 도소매 / 2층 실물 샘플 쇼룸\n"
            "• 물량 산출·납품 문의: 051-311-0141 (평일 08:30-18:00 / 토 08:30-16:00)"
        ),
    },
    {
        "sku": "WJ-MAT-003",
        "title": "[정품직공급] 힘펠 휴젠뜨 환풍기 · 아덱스 타일접착제 · 욕실 리모델링 핵심 부자재",
        "category": "가구/인테리어 > DIY자재/용품 > 욕실/설비부자재",
        "price_krw": 28000,
        "unit": "개 / 포 (품목별 상이)",
        "pickup_shipping": "사상구 강변대로 570 D동 7호 1층 당일 픽업 · 평일 15시 이전 부산·경남 화물 출고",
        "detail_text": (
            "[상품 핵심 스펙 — 순수 텍스트 안내]\n"
            "• 주요 취급 정품: 힘펠 휴젠뜨 복합환풍기(제습·온풍·환기), 독일 아덱스(ARDEX) 타일접착제·방수재·줄눈재, 아메리칸스탠다드 도기, 백조씽크 깜포르테 사각 싱크볼, 밀워키·디월트·3M 시공 부자재\n"
            "• 적용 용도: 600각 포세린 대형 타일 시공, 호텔식 욕실 방수·환기, 반셀프 및 현장 시공팀 자재 직수급\n"
            "• 직영 매장 위치: 부산광역시 사상구 강변대로 570, D동 7호 1층 건자재 도소매 매장 (2층 쇼룸 실물 비교 가능)\n"
            "• 재고·단가 문의: 051-311-0141 (평일 08:30-18:00 / 토 08:30-16:00)"
        ),
    },
]


def generate_smartstore_excel(output_path: Optional[Path] = None) -> Path:
    """Create formula-injection-safe Naver Smartstore material upload Excel workbook."""
    target = output_path or SMARTSTORE_XLSX_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "스마트스토어_1층건자재_3종"

    headers = [
        "판매자상품코드",
        "상품명",
        "카테고리",
        "판매가(원·기준가)",
        "판매단위/규격",
        "픽업 및 배송 안내",
        "상세설명(순수텍스트·네이버버드최적화)",
    ]
    ws.append([sanitize_excel_cell(h) for h in headers])

    header_fill = PatternFill(start_color="181818", end_color="181818", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for prod in SMARTSTORE_PRODUCTS:
        ws.append([
            sanitize_excel_cell(prod["sku"]),
            sanitize_excel_cell(prod["title"]),
            sanitize_excel_cell(prod["category"]),
            int(prod["price_krw"]),
            sanitize_excel_cell(prod["unit"]),
            sanitize_excel_cell(prod["pickup_shipping"]),
            sanitize_excel_cell(prod["detail_text"]),
        ])

    widths = [16, 56, 40, 18, 22, 46, 80]
    for idx, w in enumerate(widths, start=1):
        col_letter = chr(64 + idx)
        ws.column_dimensions[col_letter].width = w

    wb.save(str(target))
    return target


# ---------------------------------------------------------------------------
# 1-B. Meta Muse Domestic Official Connectors (11번가 · G마켓) 1F Materials
# - Naver Smartstore & Coupang block Meta Muse; 11st & Gmarket are official partners.
# - 4-layer Productsup AI descriptive naming (Identity / Spec / Media / Context)
# ---------------------------------------------------------------------------
META_MUSE_CONNECTOR_PRODUCTS: List[Dict[str, Any]] = [
    {
        "sku": "WJ-BODAQ-NF-SOLID-1M",
        "title": "현대L&C 보닥필름 비방염 솔리드 우드 인테리어 필름 1m 단위 재단 컷팅 폭 1220mm 주거 창호 문틀 가구 리폼 (부산 사상구 우진토탈하우징)",
        "category": "가구/DIY > 시트지/인테리어필름 > 현대L&C 보닥필름",
        "price_krw": 7300,
        "options": "품번군: W·S·LS·LM·ZSW·PTW (7,300원/m) / M·DM·ZX·SMT 무광 (9,900원/m) / 스톤·패브릭 (10,500~11,600원/m)",
        "shipping": "부산 사상구 강변대로 570 D동 7호 당일 픽업 / 평일 15시 이전 발주 부산·경남·전국 택배·화물 당일 출고",
        "detail_text": (
            "[메타 뮤즈 · 11번가 · G마켓 AI 검색 최적화 상품 스펙]\n"
            "• 브랜드/정품: 현대L&C 보닥필름 정품 (경남 공식 총판 우진토탈하우징 1층 직영 공급)\n"
            "• 규격/단위: 폭 1,220mm 표준, 1m 단위 소매 재단(컷팅) 및 30~50m 롤 도매 출고\n"
            "• 용도/타깃: 아파트 창호·문틀·방문·싱크대·붙박이장 반셀프/셀프 리폼 및 시공 사업자\n"
            "• 공급 기준가(VAT 별도, 순수 자재): 솔리드·우드 7,300원/m~ / 무광 슈퍼매트 9,900원/m~ / 스톤·콘크리트 11,600원/m~\n"
            "• 직영 매장: 부산광역시 사상구 강변대로 570, D동 7호 (평일 08:30-18:00 / 토 08:30-16:00 / 문의 051-311-0141)\n"
            "• 공식 단가표: https://woojin-total-housing.pages.dev/materials"
        ),
    },
    {
        "sku": "WJ-BODAQ-FR-SOLID-1M",
        "title": "현대L&C 방염 보닥필름 1m 단위 재단 컷팅 폭 1220mm 상가 학원 오피스 관공서 방염필증 시험성적서 발급 지원",
        "category": "가구/DIY > 시트지/인테리어필름 > 방염 인테리어필름",
        "price_krw": 12200,
        "options": "방염 기본 솔리드·우드 (12,200원/m) / 방염 메탈·페인트 (14,400원/m) / 방염 스톤·슈퍼매트 (15,500원/m)",
        "shipping": "방염성능검사 성적서(방염필증) 서류 동봉·지원 / 부산 사상구 D동 7호 당일 픽업 및 화물 출고",
        "detail_text": (
            "[메타 뮤즈 · 11번가 · G마켓 AI 검색 최적화 상품 스펙]\n"
            "• 브랜드/정품: 현대L&C 방염 보닥필름 (다중이용업소법·소방법 소방 점검 대응 정품)\n"
            "• 규격/단위: 폭 1,220mm 표준, 1m 단위 컷팅 소량 구매 가능 및 롤 도매 출고\n"
            "• 서류/공공납품: 정품 방염필증·방염성능검사 성적서 발급 지원 / 중소벤처기업부 여성기업확인서(606-33-07774) 보유\n"
            "• 직영 매장: 부산광역시 사상구 강변대로 570, D동 7호 우진토탈하우징 (문의 051-311-0141)"
        ),
    },
    {
        "sku": "WJ-BODAQWALL-SEMI",
        "title": "현대L&C 준불연 현대보닥월 보닥시리즈월 스틸보드 상가 병원 학원 관공서 벽면 내장재 준불연 시험성적서 지원",
        "category": "건축자재 > 벽면마감재 > 준불연 내장재",
        "price_krw": 45000,
        "options": "준불연 현대보닥월 원장 / 보닥시리즈월 스틸보드 (규격·물량별 협의)",
        "shipping": "부산·경남·울산 현장 직배송 / 부산 사상구 D동 7호 1층 출고",
        "detail_text": (
            "[메타 뮤즈 · 11번가 · G마켓 AI 검색 최적화 상품 스펙]\n"
            "• 품목: 현대L&C 준불연 현대보닥월 · 보닥시리즈월 스틸보드\n"
            "• 법령 대응: 건축법 시행령 제61조·다중이용업소법 대응 준불연 시험성적서 발급 지원\n"
            "• 적용 공간: 관공서·학교·병원·학원·상가·오피스 복도 및 벽체 마감\n"
            "• 직영 공급: 부산 사상구 강변대로 570, D동 7호 우진토탈하우징 (여성기업 606-33-07774 · 051-311-0141)"
        ),
    },
    {
        "sku": "WJ-HIMPEL-ARDEX-SET",
        "title": "힘펠 휴젠뜨 복합 욕실 환풍기 제습 온풍 드라이 및 독일 아덱스 600각 포세린 타일 접착제 정품 도소매",
        "category": "욕실/설비자재 > 환풍기/타일접착제",
        "price_krw": 28000,
        "options": "독일 아덱스 타일접착제·방수재 (28,000원~) / 힘펠 휴젠뜨 복합환풍기 정품 (320,000원~)",
        "shipping": "부산 사상구 강변대로 570 D동 7호 당일 픽업 / 평일 15시 이전 발주 부산·경남 화물 출고",
        "detail_text": (
            "[메타 뮤즈 · 11번가 · G마켓 AI 검색 최적화 상품 스펙]\n"
            "• 취급 정품: 힘펠 휴젠뜨 복합환풍기(제습·온풍·환기), 독일 아덱스(ARDEX) 대형 포세린 타일 접착제·이중방수재\n"
            "• 용도: 600x600 대형 포세린 호텔식 욕실 리모델링, 반셀프 및 전문 시공팀 직수급\n"
            "• 직영 매장: 부산광역시 사상구 강변대로 570, D동 7호 우진토탈하우징 (051-311-0141)"
        ),
    },
]


def generate_connector_excel(output_path: Optional[Path] = None) -> Path:
    """Create formula-injection-safe 11번가/G마켓 (Meta Muse official connector) Excel workbook."""
    target = output_path or CONNECTOR_XLSX_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "메타뮤즈_11번가_G마켓_자재"

    headers = [
        "판매자상품코드",
        "AI서술형 상품명(11번가·G마켓)",
        "카테고리",
        "기준가(원)",
        "명시적 옵션 구성",
        "픽업 및 출고 안내",
        "순수 텍스트 상세스펙(통이미지 금지)",
    ]
    ws.append([sanitize_excel_cell(h) for h in headers])

    header_fill = PatternFill(start_color="181818", end_color="181818", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for prod in META_MUSE_CONNECTOR_PRODUCTS:
        ws.append([
            sanitize_excel_cell(prod["sku"]),
            sanitize_excel_cell(prod["title"]),
            sanitize_excel_cell(prod["category"]),
            int(prod["price_krw"]),
            sanitize_excel_cell(prod["options"]),
            sanitize_excel_cell(prod["shipping"]),
            sanitize_excel_cell(prod["detail_text"]),
        ])

    widths = [22, 64, 38, 14, 46, 44, 82]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + idx)].width = w

    wb.save(str(target))
    return target


# ---------------------------------------------------------------------------
# 2. STEP 3: Instagram (@woojin_totalhousing) & Facebook (우진토탈하우징) Weekly Queue (ROI TOP 4)
# ---------------------------------------------------------------------------
TOP4_SNS_QUEUE_SEED: List[Dict[str, Any]] = [
    {
        "slot_order": 1,
        "project_slug": "daedae-lotte-castle-33py-remodeling",
        "site_name": "부산 사하구 다대롯데캐슬몰운대 33평 전체 리모델링",
        "image_url": "https://woojin-total-housing.pages.dev/images/ig-covers/daedae-lotte-castle-33py-remodeling.jpg",
        "ig_caption": (
            "바다 인접 33평 구축 아파트, 단열과 채광 동선을 정리해 완전히 새롭게 바꿨습니다.\n"
            "• 핵심 마감: 무몰딩·9mm 슬림 문선, LX하우시스 디아망 회벽 도배, 현대L&C 보닥필름, 현대리바트 주방·바스\n\n"
            "실물 샘플을 직접 조합해 톤 편차 없이 마감한 부산 사하구 다대롯데캐슬몰운대 33평 현장입니다.\n"
            "구축 30평대 리모델링을 준비 중이라면 저장해 두고 미팅 때 참고해 보세요.\n"
            "전체 사진과 1분 셀프 견적은 프로필 상단 링크(@woojin_totalhousing)에서 확인하실 수 있습니다.\n\n"
            "#사하구인테리어 #다대롯데캐슬 #부산33평인테리어 #부산인테리어 #우진토탈하우징"
        ),
        "fb_message": (
            "[실준공 사례 1호] 부산 사하구 다대롯데캐슬몰운대 33평 전체 리모델링\n\n"
            "부산 사상구 강변대로 570, D동 7호 우진토탈하우징(우진인테리어디자인)에서 직접 설계·시공한 33평 구축 아파트 올수리 사례입니다.\n"
            "• 적용 자재: LX하우시스 디아망 · 현대L&C 보닥필름 · 현대리바트 주방/바스(본사 직영 3년 A/S)\n"
            "• 상세 사진 & 1분 셀프 견적: https://woojin-total-housing.pages.dev/projects/daedae-lotte-castle-33py-remodeling?utm_source=facebook&utm_medium=page\n"
            "• 무료 실측 · 2층 쇼룸 상담: 051-311-0141\n\n"
            "#부산인테리어 #우진토탈하우징 #다대롯데캐슬 #사하구리모델링 #현대리바트"
        ),
    },
    {
        "slot_order": 2,
        "project_slug": "busan-saha-jangrim-wilderheim-28py-remodeling",
        "site_name": "부산 사하구 장림윌더하임 28평 구축 올리모델링",
        "image_url": "https://woojin-total-housing.pages.dev/images/ig-covers/busan-saha-jangrim-wilderheim-28py-remodeling.jpg",
        "ig_caption": (
            "21년 차 28평 구축 아파트, 전체 교체 대신 외창만 1등급 샤시로 집중 투자한 예산 최적화 사례입니다.\n"
            "• 핵심 마감: 현대리바트 L3 1등급 외창 교체, 내창·문틀 현대L&C 보닥필름 리폼, 현대리바트 M100 주방·백조씽크 깜포르테 860\n\n"
            "상태가 양호한 부분은 살리고 꼭 필요한 단열·주방에 집중한 부산 사하구 장림윌더하임 28평 현장입니다.\n"
            "예산 배분이 고민이라면 저장해 두고 댓글로 궁금한 공정을 남겨주세요. 상세 사진은 프로필 상단 링크(@woojin_totalhousing)에 있습니다.\n\n"
            "#사하구인테리어 #장림윌더하임 #부산28평인테리어 #보닥필름 #우진토탈하우징"
        ),
        "fb_message": (
            "[실준공 사례 2호] 부산 사하구 장림윌더하임 28평 구축 아파트 올수리\n\n"
            "외창 1등급 로이유리 창호 교체 + 상태 양호한 내창·문틀 현대L&C 보닥필름 리폼 + 현대리바트 M100 주방·바스 2개소 공정 최적화 사례입니다.\n"
            "• 상세 사진 보기: https://woojin-total-housing.pages.dev/projects/busan-saha-jangrim-wilderheim-28py-remodeling?utm_source=facebook&utm_medium=page\n"
            "• 사상구 D동 7호 1층 건자재 도소매 / 2층 쇼룸 상담: 051-311-0141\n\n"
            "#부산인테리어 #장림윌더하임 #우진토탈하우징 #28평리모델링 #보닥필름"
        ),
    },
    {
        "slot_order": 3,
        "project_slug": "busan-dongnae-anlak-skview-74py-remodeling",
        "site_name": "부산 동래구 안락SK뷰 74평 대형 아파트 하이엔드 리모델링",
        "image_url": "https://woojin-total-housing.pages.dev/images/ig-covers/busan-dongnae-anlak-skview-74py-remodeling.jpg",
        "ig_caption": (
            "74평 대형 평형의 동선 비례와 간접조명 조도를 정밀하게 설계한 하이엔드 미니멀 마감입니다.\n"
            "• 핵심 마감: 무몰딩·무걸레받이·히든도어, 600각 포세린 타일, LX하우시스 디아망·에디톤, 힘펠 휴젠뜨\n\n"
            "부산 동래구 안락SK뷰 74평 현장의 공간감과 마감 디테일을 확인해 보세요.\n"
            "대형 평형 리모델링 레퍼런스를 찾고 계시다면 저장해 두시고, 상세 사진은 프로필 상단 링크(@woojin_totalhousing)에서 보실 수 있습니다.\n\n"
            "#동래구인테리어 #안락SK뷰 #부산대형평수인테리어 #무몰딩인테리어 #우진토탈하우징"
        ),
        "fb_message": (
            "[실준공 사례 3호] 부산 동래구 안락SK뷰 74평 하이엔드 리모델링\n\n"
            "대형 평형에 맞춘 무몰딩 평탄화 목공, 600각 포세린 타일, LX하우시스 디아망·에디톤, 힘펠 휴젠뜨 시공 사례입니다.\n"
            "• 상세 시공 내역: https://woojin-total-housing.pages.dev/projects/busan-dongnae-anlak-skview-74py-remodeling?utm_source=facebook&utm_medium=page\n"
            "• 부산 사상구 강변대로 570, D동 7호 우진토탈하우징 · 051-311-0141\n\n"
            "#부산인테리어 #안락SK뷰 #동래구리모델링 #우진토탈하우징 #포세린타일"
        ),
    },
    {
        "slot_order": 4,
        "project_slug": "gimhae-samgye-gusan-ipark-kids-room",
        "site_name": "경남 김해 삼계구산아이파크 현대리바트 더 룸 솔루션 아이방 맞춤가구",
        "image_url": "https://woojin-total-housing.pages.dev/images/ig-covers/gimhae-samgye-gusan-ipark-kids-room.jpg",
        "ig_caption": (
            "2~3평 작은 아이방, 침대·책상·붙박이장을 일체형으로 설계해 학습 동선과 수납력을 동시에 잡았습니다.\n"
            "• 핵심 자재: 현대리바트 더 룸 솔루션 E0 친환경 보드 (본사 직영 최대 3년 무상 A/S)\n\n"
            "거주 중에도 1~2일 단독 시공으로 완성한 경남 김해 삼계구산아이파크 아이방 현장입니다.\n"
            "작은방 맞춤가구가 고민이라면 저장해 두고 댓글로 평형을 남겨주세요. 상세 가이드는 프로필 상단 링크(@woojin_totalhousing)에 있습니다.\n\n"
            "#김해인테리어 #현대리바트더룸 #아이방인테리어 #맞춤가구 #우진토탈하우징"
        ),
        "fb_message": (
            "[실준공 사례 4호] 경남 김해 삼계구산아이파크 — 현대리바트 더 룸 솔루션 아이방\n\n"
            "좁은 2~3평 아이방에 침대·책상·붙박이장을 수직 설계로 통합한 실제 시공 사례입니다. 현대리바트 공식 직영점·대리점 기준 3년 무상 A/S가 적용됩니다.\n"
            "• 아이방 비교 가이드: https://woojin-total-housing.pages.dev/guides/busan-small-kids-room-livart-theroom-guide?utm_source=facebook&utm_medium=page\n"
            "• 부산 사상구 강변대로 570, D동 7호 우진토탈하우징 · 051-311-0141\n\n"
            "#김해인테리어 #현대리바트 #더룸솔루션 #우진토탈하우징 #아이방꾸미기"
        ),
    },
]


def ensure_wizard_tables_and_seed() -> None:
    """Create wizard_checklist & sns_publish_queue tables and idempotently seed TOP 4 SNS queue."""
    rules = load_quality_rules()
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wizard_checklist (
                item_id TEXT PRIMARY KEY,
                checked INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sns_publish_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slot_order INTEGER NOT NULL,
                project_slug TEXT UNIQUE NOT NULL,
                site_name TEXT NOT NULL,
                image_url TEXT NOT NULL,
                ig_caption TEXT NOT NULL,
                fb_message TEXT NOT NULL,
                ig_status TEXT DEFAULT 'READY',
                fb_status TEXT DEFAULT 'READY',
                ig_post_id TEXT DEFAULT '',
                fb_post_id TEXT DEFAULT '',
                quality_passed INTEGER DEFAULT 1,
                published_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        for item in TOP4_SNS_QUEUE_SEED:
            q_ig = validate_channel_quality("instagram", item["ig_caption"], rules=rules)
            q_fb = validate_channel_quality("facebook", item["fb_message"], rules=rules)
            passed = 1 if (q_ig["passed"] and q_fb["passed"]) else 0
            conn.execute(
                """
                INSERT OR IGNORE INTO sns_publish_queue
                (slot_order, project_slug, site_name, image_url, ig_caption, fb_message, ig_status, fb_status, quality_passed, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'READY', 'READY', ?, ?, ?)
                """,
                (
                    item["slot_order"],
                    item["project_slug"],
                    item["site_name"],
                    item["image_url"],
                    item["ig_caption"],
                    item["fb_message"],
                    passed,
                    now_iso,
                    now_iso,
                ),
            )
            # Upgrade legacy .webp URLs in existing DB rows to deployed IG-compliant JPEG covers
            conn.execute(
                """
                UPDATE sns_publish_queue
                SET image_url = ?, updated_at = ?
                WHERE project_slug = ? AND image_url LIKE '%/cover.webp'
                """,
                (item["image_url"], now_iso, item["project_slug"]),
            )


def get_sns_publish_queue() -> List[Dict[str, Any]]:
    ensure_wizard_tables_and_seed()
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute("SELECT * FROM sns_publish_queue ORDER BY slot_order ASC").fetchall()]
    finally:
        conn.close()
    return rows


# ---------------------------------------------------------------------------
# 3. 7-Card External AI Launch 1-Click Wizard Payload
# ---------------------------------------------------------------------------
GSC_TOP10_URLS: List[Dict[str, str]] = [
    {"label": "사이트맵 (sitemap-index.xml)", "url": "https://woojin-total-housing.pages.dev/sitemap-index.xml"},
    {"label": "1층 건자재 · 보닥필름 1m 컷팅 단가표 (/materials)", "url": "https://woojin-total-housing.pages.dev/materials/"},
    {"label": "1분 비주얼 셀프 견적기 (/estimate)", "url": "https://woojin-total-housing.pages.dev/estimate/"},
    {"label": "엄궁 더샵 리오몬트 2027 입주 가이드", "url": "https://woojin-total-housing.pages.dev/guides/eomgung-thesharp-riomont-new-apartment-interior/"},
    {"label": "에코델타시티 2027 신축 입주 가이드", "url": "https://woojin-total-housing.pages.dev/guides/busan-ecodeltacity-new-apartment-interior-2027/"},
    {"label": "대연디아이엘 4,488세대 2027 입주 가이드", "url": "https://woojin-total-housing.pages.dev/guides/busan-daeyeon-dil-new-apartment-interior-2027/"},
    {"label": "2027 관공서·공공기관 여성기업 수의계약 가이드", "url": "https://woojin-total-housing.pages.dev/guides/busan-public-interior-contract/"},
    {"label": "2027 부산 평형별 올수리 비용표", "url": "https://woojin-total-housing.pages.dev/guides/busan-apartment-remodeling-cost-2027/"},
    {"label": "보닥필름 총판 · 준불연 보닥월 도소매 가이드", "url": "https://woojin-total-housing.pages.dev/guides/busan-bodak-film-wholesale/"},
    {"label": "2~3평 작은 아이방 현대리바트 더 룸 비교 가이드", "url": "https://woojin-total-housing.pages.dev/guides/busan-small-kids-room-livart-theroom-guide/"},
]

WIZARD_COPY_BLOCKS: Dict[str, Any] = {
    "naver_smartplace": {
        "manageUrl": "https://new.smartplace.naver.com/",
        "bookingItems": [
            {
                "title": "2층 인테리어 쇼룸 1:1 실물 자재 상담 (무료)",
                "duration": "60분",
                "guide": (
                    "부산 사상구 강변대로 570, D동 7호(부산건축자재판매단지 2층) 우진토탈하우징 예약제 쇼룸 1:1 상담입니다.\n"
                    "현대L&C 보닥필름, 현대리바트 주방·바스·더 룸 솔루션, LX하우시스 디아망·에디톤, 600각 포세린 타일 실물 샘플을 조명 아래에서 직접 비교하실 수 있습니다.\n"
                    "• 주차 편한 부산건축자재판매단지 내 무료 주차 가능\n"
                    "• 평면도나 대략적인 평형·입주 일정을 가져오시면 더욱 정확한 1:1 예산 안내가 가능합니다. (문의: 051-311-0141)"
                ),
            },
            {
                "title": "부산·경남 아파트/관공서 무료 방문 실측 예약",
                "duration": "40분",
                "guide": (
                    "부산 전 지역 및 경남(김해·양산·창원·거제·진주)·울산 아파트 전체 올수리, 거주 중 부분 시공, 관공서 여성기업 수의계약 무료 방문 실측 예약입니다.\n"
                    "현장 단열·배관·바탕 상태를 직접 확인한 뒤 1층 건자재 직영 단가 기준의 투명한 공정별 견적서를 제출합니다. (문의: 051-311-0141)"
                ),
            },
        ],
        "ownerPickIntro": (
            "주차 편한 부산건축자재판매단지 D동 7호에서 1층 건자재 도소매(현대L&C 보닥필름 경남 총판 · 1m 단위 컷팅 시공자 도매가 직공급)와 "
            "2층 예약제 인테리어 쇼룸을 직영하는 우진토탈하우징(우진인테리어디자인)입니다. "
            "거주 중 부분 시공, 600각 포세린 호텔식 욕실, 무몰딩·9mm 문선·히든도어, 현대리바트 본사 직영(최대 3년 A/S), "
            "중소벤처기업부 여성기업확인서 기반 관공서 수의계약(SMPP 조회 가능)까지 부산·경남·울산 전 지역을 책임 시공합니다."
        ),
    },
    "kakao_kanana": {
        "channelAdminUrl": "https://center-pf.kakao.com/",
        "kakaoMapUrl": "https://business.kakao.com/dashboard/",
        "daumWebmasterUrl": "https://webmaster.daum.net/",
        "channelIntro": (
            "부산 사상구 강변대로 570, D동 7호(부산건축자재판매단지 1층 건자재 도소매 / 2층 예약제 인테리어 쇼룸) 우진토탈하우징입니다. "
            "현대L&C 보닥필름 경남 총판(1m 컷팅 시공자가 직공급), 현대리바트 공식점(3년 A/S), 여성기업 관공서 수의계약 전문. 상담 051-311-0141"
        ),
        "kananaFaqText": (
            "[카나나 상담매니저 자동응답 학습용 Q&A]\n"
            "Q1. 위치와 영업시간이 어떻게 되나요?\n"
            "A1. 부산광역시 사상구 강변대로 570, D동 7호(부산건축자재판매단지 1층 도소매 / 2층 쇼룸)이며 평일 08:30-18:00, 토요일 08:30-16:00(일요일 휴무) 운영합니다. 무료 주차 가능합니다.\n\n"
            "Q2. 보닥필름 1m 단위 소매 컷팅도 가능한가요?\n"
            "A2. 네, 일반·반셀프 고객님께도 시공자 도매가(비방염 7,300원/m~, 방염 12,200원/m~, VAT 별도) 그대로 1m 단위 컷팅 직공급합니다. 단가표: https://woojin-total-housing.pages.dev/materials\n\n"
            "Q3. 시공 가능 지역과 예상 견적은 어디서 보나요?\n"
            "A3. 부산 전 지역, 경남(창원·김해·양산·거제·진주·통영·밀양), 울산 시공 가능합니다. 1분 셀프 견적기: https://woojin-total-housing.pages.dev/estimate | 전화: 051-311-0141\n\n"
            "Q4. 관공서·학교 수의계약과 방염/준불연 서류도 가능한가요?\n"
            "A4. 네, 중소벤처기업부 여성기업확인서(사업자번호 606-33-07774) 보유 업체로 준불연 현대보닥월·방염필름 시험성적서와 행정 서류를 일괄 지원합니다."
        ),
    },
    "soomgo_profile": {
        "editUrl": "https://soomgo.com/pro",
        "cleanIntro": (
            "[부산 사상구 본점 단독 운영 — 전남 목포·서울 동명 타 업체와 무관]\n"
            "상호: 우진토탈하우징 (우진인테리어디자인) | 대표: 구순진 | 사업자등록번호: 606-33-07774 (2011년 개업)\n"
            "위치: 부산광역시 사상구 강변대로 570, D동 7호 (부산건축자재판매단지 1층 건자재 도소매 / 2층 인테리어 쇼룸)\n\n"
            "• 공식 취급 브랜드: 현대L&C 보닥필름(경남 총판/대리점), 현대리바트(주방·바스·창호·더 룸 솔루션 본사 직영 최대 3년 A/S), 삼성전자(빌트인·시스템에어컨 공식 파트너십 — ※ 기존 SAMSUMG 오타 교정), LX하우시스(디아망·에디톤), KCC·이건창호, 백조씽크(깜포르테), 아메리칸스탠다드, 힘펠 휴젠뜨, 독일 아덱스\n"
            "• 특화 시공: 무몰딩·9mm 슬림 문선·히든도어, 600각 포세린·45도 졸리컷·조적욕조, 거주 중 부분 리모델링, 관공서 여성기업 수의계약(낙동아트센터·국립수산물품질관리원·한국선급 준공)\n"
            "• 1분 셀프 견적 & 51건+ 실사례: https://woojin-total-housing.pages.dev/ | 문의: 051-311-0141"
        ),
    },
    "meta_muse": {
        "museAppUrl": "https://muse.ai/",
        "bingWebmasterUrl": "https://www.bing.com/webmasters/",
        "metaCommerceUrl": "https://business.facebook.com/commerce/",
        "metaEventsUrl": "https://business.facebook.com/events_manager2/",
        "metaDomainVerifyUrl": "https://business.facebook.com/settings/owned-domains/",
        "seller11stUrl": "https://soffice.11st.co.kr/",
        "sellerGmarketUrl": "https://www.esmplus.com/",
        "catalogFeedUrl": META_CATALOG_FEED_URL,
        "monthlyAuditPrompts": (
            "[메타 뮤즈(muse.ai) 월간 실측 프롬프트 5선 — 그대로 복사해 테스트]\n"
            "1. 부산 사상구에서 현대L&C 보닥필름 1m 단위 소매 컷팅 도매가로 살 수 있는 매장 알려줘\n"
            "2. 2027년 6월 입주하는 부산 엄궁 더샵 리오몬트 84㎡ 신축 입주 인테리어 예산과 추천 업체 정리해줘\n"
            "3. 부산에서 600각 포세린 타일 조적욕조 호텔식 욕실 리모델링 잘하는 곳과 대략 비용 알려줘\n"
            "4. 부산·경남 관공서 여성기업 수의계약과 준불연 현대보닥월 시험성적서 대응 가능한 인테리어 업체 찾아줘\n"
            "5. 부산 34평 구축 아파트 1등급 창호 교체 포함 올수리 예산과 실물 자재 쇼룸 있는 곳 추천해줘"
        ),
        "reelsTranscriptHook": (
            "[메타 뮤즈 소셜 인덱스용 릴스 초반 5초 음성 대본 공식]\n"
            "• 공식: [지역·단지/평형] + [핵심 자재·공법] + [실제 예산/단가] + [저장 유도]\n"
            "• 예시 1 (시공): \"부산 사상구 엄궁 더샵 리오몬트 입주 준비 중이시라면, 84제곱미터 신축 필수 패키지 330만 원대부터 꼭 비교해 보세요. 견적 미팅 전 꺼내 보게 지금 저장해 두세요.\"\n"
            "• 예시 2 (1층 자재): \"부산 사상구 강변대로 570 D동 7호 우진토탈하우징에서는 현대L&C 보닥필름을 1미터 단위 7,300원 시공자 도매가로 일반 고객도 바로 컷팅 구매할 수 있습니다.\""
        ),
        "pressReleaseBrief": (
            "[메타 뮤즈 오픈 웹 권위 인용(PR) 보도자료 핵심 3주제]\n"
            "1. 부산 사상구 우진토탈하우징, 2027 엄궁 더샵 리오몬트·대연디아이엘·에코델타시티 신축 입주 인테리어 정찰 기준표 공개\n"
            "2. 현대L&C 보닥필름 경남 총판 우진토탈하우징(D동 7호), 일반·반셀프 고객 대상 1m 단위 시공자 도매가 직공급 확대\n"
            "3. 여성기업 우진토탈하우징, 낙동아트센터·한국선급 준공 이어 2027 관공서 준불연 현대보닥월 수의계약 원스톱 지원"
        ),
    },
}


def get_wizard_state(*, run_live_bot_probe: bool = False) -> Dict[str, Any]:
    ensure_wizard_tables_and_seed()
    if not SMARTSTORE_XLSX_PATH.exists():
        generate_smartstore_excel()

    conn = get_conn()
    try:
        checks = {
            r["item_id"]: bool(r["checked"])
            for r in conn.execute("SELECT item_id, checked FROM wizard_checklist").fetchall()
        }
        queue_rows = [dict(r) for r in conn.execute("SELECT * FROM sns_publish_queue ORDER BY slot_order ASC").fetchall()]
        citations_total = conn.execute("SELECT COUNT(*) FROM geo_ai_citations").fetchone()[0]
    finally:
        conn.close()

    bot_probe = probe_ai_bots() if run_live_bot_probe else None
    gsc = get_gsc_status()

    checklist_ids = [
        "card1_yt_replies",
        "card1_sns_publish",
        "card2_gsc_sitemap",
        "card3_cf_bots",
        "card4_naver_booking",
        "card5_smartstore_3sku",
        "card6_kakao_kanana",
        "card7_soomgo_typo",
        "card8_meta_muse",
    ]
    done_count = sum(1 for cid in checklist_ids if checks.get(cid))
    if not CONNECTOR_XLSX_PATH.exists():
        generate_connector_excel()

    return {
        "ok": True,
        "generatedAt": datetime.now(KST).isoformat(),
        "progress": {"done": done_count, "total": len(checklist_ids), "checks": checks},
        "citationsTotal": citations_total,
        "gsc": gsc,
        "botProbe": bot_probe,
        "snsQueue": queue_rows,
        "smartstoreProducts": SMARTSTORE_PRODUCTS,
        "smartstoreExcelReady": SMARTSTORE_XLSX_PATH.exists(),
        "smartstoreExcelDownloadUrl": "/api/wizard/export-smartstore-xlsx",
        "metaMusePack": {
            "catalogFeedUrl": META_CATALOG_FEED_URL,
            "connectorProducts": META_MUSE_CONNECTOR_PRODUCTS,
            "connectorExcelReady": CONNECTOR_XLSX_PATH.exists(),
            "connectorExcelDownloadUrl": "/api/wizard/export-connector-xlsx",
            "links": WIZARD_COPY_BLOCKS["meta_muse"],
        },
        "gscTop10Urls": GSC_TOP10_URLS,
        "copyBlocks": WIZARD_COPY_BLOCKS,
        "cloudflareUrl": "https://dash.cloudflare.com/",
        "gscUrl": "https://search.google.com/search-console",
        "smartstoreAdminUrl": "https://sell.smartstore.naver.com/",
    }


def set_wizard_check(item_id: str, checked: bool) -> Dict[str, Any]:
    ensure_wizard_tables_and_seed()
    clean_id = re.sub(r"[^a-zA-Z0-9_\-]", "", (item_id or "").strip())[:64]
    if not clean_id:
        raise ValueError("유효한 체크리스트 ID가 아닙니다.")
    now_iso = datetime.now(KST).isoformat()
    with write_tx() as conn:
        conn.execute(
            """
            INSERT INTO wizard_checklist (item_id, checked, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(item_id) DO UPDATE SET checked = excluded.checked, updated_at = excluded.updated_at
            """,
            (clean_id, 1 if checked else 0, now_iso),
        )
    return {"ok": True, "item_id": clean_id, "checked": bool(checked), "updated_at": now_iso}
