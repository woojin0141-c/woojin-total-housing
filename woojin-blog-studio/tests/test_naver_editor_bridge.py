import io
import json
import os
import sys
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from app import app
from core.analyzer import BlogStudioAnalyzer
from core.db import get_conn, init_schema
from services.naver_editor_bridge import (
    BridgeLockedPostError,
    BridgeSafetyLimitError,
    build_extension_zip_bytes,
    cancel_patch,
    create_or_update_patch,
    get_active_patch_for_logno,
    get_bridge_status,
    init_editor_bridge_schema,
    list_editor_patches,
    mark_patch_applied,
    mark_patch_published,
)

KST = timezone(timedelta(hours=9))


class _StubAnalyzer:
    """Lightweight stub matching BlogStudioAnalyzer.analyze_draft() output contract."""

    def analyze_draft(
        self,
        title,
        body,
        image_count=25,
        target_keyword="",
        editing_log_no="",
        cta_rotation=None,
    ):
        rot = cta_rotation or "A"
        return {
            "ctaSuggestion": {
                "rotationId": rot,
                "ctaBody": f"[{rot}형] 우진토탈하우징 부산 사상구 강변대로 570, D동 7호 / 051-311-0141",
                "deepLink": {
                    "label": "우진토탈하우징 공식 시공 사례",
                    "url": "https://woojin-total-housing.pages.dev/projects/",
                },
                "tags332": {
                    "allTags": [
                        "명지인테리어",
                        "명지국제신도시인테리어",
                        "강서구인테리어",
                        "부산욕실리모델링",
                        "600각포세린욕실",
                        "화장실방수시공",
                        "우진토탈하우징",
                        "부산건축자재판매단지",
                    ]
                },
            }
        }


def _setup_test_db(tmp_path) -> str:
    db_file = str(tmp_path / "bridge_test.db")
    conn = get_conn(db_file)
    init_schema(conn)
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('next_cta_rotation', 'A')")
    conn.execute(
        """
        INSERT INTO posts (
            log_no, seq_index, add_date, title, url, body_text,
            image_count, target_keyword, is_locked, lock_reason
        ) VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        (
            "224999000001",
            1,
            "2026-10-01",
            "명지 34평  펜트리 및 실링펜 시공 후기",
            "https://blog.naver.com/woojin0141/224999000001",
            "안녕하세요 우진토탈하우징입니다.\n거실에 실링펜과 주방 펜트리장을 시공했습니다.\n욕실은 아메리칸스텐다드 도기를 썼어요.\n↓ 동래점 쇼룸 구경가기 ↓\n#명지아파트인테리 #부산욕실",
            28,
            "명지 욕실 리모델링",
            0,
            "",
        ),
    )
    conn.execute(
        """
        INSERT INTO posts (
            log_no, seq_index, add_date, title, url, body_text,
            image_count, target_keyword, is_locked, lock_reason
        ) VALUES (?,?,?,?,?,?,?,?,?,?)
        """,
        (
            "224999000002",
            2,
            "2026-10-02",
            "해운대 센텀 인기글 보호 대상",
            "https://blog.naver.com/woojin0141/224999000002",
            "상위 노출 인기글 본문입니다.",
            30,
            "해운대 인테리어",
            1,
            "검색 상위 1위 · 조회수 TOP30 영구 보호",
        ),
    )
    conn.commit()
    conn.close()
    init_editor_bridge_schema(db_file)
    return db_file


def test_locked_post_hard_blocked(tmp_path):
    db_file = _setup_test_db(tmp_path)
    az = _StubAnalyzer()

    with pytest.raises(BridgeLockedPostError):
        create_or_update_patch("224999000002", analyzer=az, db_path=db_file)

    assert list_editor_patches(db_path=db_file) == []

    ext_resp = get_active_patch_for_logno("224999000002", db_path=db_file)
    assert ext_resp["ok"] is False
    assert ext_resp["blocked"] is True
    assert ext_resp["hasPatch"] is False


def test_cooldown_14d_and_weekly_3_limit_enforced(tmp_path):
    db_file = _setup_test_db(tmp_path)
    az = _StubAnalyzer()
    now = datetime.now(KST)
    d14 = (now + timedelta(days=14)).strftime("%Y-%m-%d")

    # 1) 14-day cooldown blocks same post
    conn = get_conn(db_file)
    conn.execute(
        """
        INSERT INTO edit_logs (log_no, edited_at, edit_summary, next_check_7d, next_check_14d, lock_until_14d, before_rank)
        VALUES (?,?,?,?,?,?,?)
        """,
        ("224999000001", now.isoformat(), "이전 수정", d14, d14, d14, "15위"),
    )
    conn.commit()
    conn.close()

    with pytest.raises(BridgeSafetyLimitError, match="14일"):
        create_or_update_patch("224999000001", analyzer=az, db_path=db_file)

    # 2) Weekly 3-post limit blocks even a brand-new unlocked post
    conn = get_conn(db_file)
    conn.execute("DELETE FROM edit_logs")
    for idx in range(3):
        other_no = f"22488800000{idx}"
        conn.execute(
            """
            INSERT INTO edit_logs (log_no, edited_at, edit_summary, next_check_7d, next_check_14d, lock_until_14d, before_rank)
            VALUES (?,?,?,?,?,?,?)
            """,
            (other_no, now.isoformat(), f"주간 수정 {idx+1}", d14, d14, d14, ""),
        )
    conn.commit()
    conn.close()

    with pytest.raises(BridgeSafetyLimitError, match="주 3편"):
        create_or_update_patch("224999000001", analyzer=az, db_path=db_file)

    ext_resp = get_active_patch_for_logno("224999000001", db_path=db_file)
    assert ext_resp["blocked"] is True
    assert ext_resp["hasPatch"] is False


def test_patch_generation_apply_publish_and_cooldown_flow(tmp_path):
    db_file = _setup_test_db(tmp_path)
    az = _StubAnalyzer()

    res = create_or_update_patch("224999000001", analyzer=az, db_path=db_file)
    assert res["ok"] is True
    patch = res["patch"]
    assert patch["status"] == "READY"
    assert patch["newTitle"] == "명지 34평 팬트리 및 실링팬 시공 후기"
    assert patch["titleChanged"] is True
    assert patch["naverEditUrl"] == "https://blog.naver.com/PostUpdateForm.naver?blogId=woojin0141&logNo=224999000001"
    assert patch["safetyPolicy"]["preserveAllPhotos"] is True
    assert patch["safetyPolicy"]["humanMustClickPublish"] is True
    assert patch["safetyPolicy"]["autoPublishForbidden"] is True

    finds = {r["find"]: r["replace"] for r in patch["replacements"]}
    assert finds.get("실링펜") == "실링팬"
    assert finds.get("펜트리장") == "팬트리장"
    assert finds.get("아메리칸스텐다드") == "아메리칸스탠다드"
    assert any("동래점" in ln for ln in patch["removeLines"])
    assert len(patch["newTags"]) == 8
    assert all(not t.startswith("#") for t in patch["newTags"])
    assert "명지아파트인테리" not in patch["newTags"]

    # Extension polls active patch
    polled = get_active_patch_for_logno("224999000001", db_path=db_file)
    assert polled["ok"] is True
    assert polled["hasPatch"] is True
    assert polled["patch"]["id"] == patch["id"]

    # Extension marks applied (photos 28 -> 28 preserved)
    app_res = mark_patch_applied(
        patch["id"],
        report={"photosBefore": 28, "photosAfter": 28, "titleUpdated": True},
        db_path=db_file,
    )
    assert app_res["patch"]["status"] == "APPLIED"
    assert app_res["patch"]["appliedReport"]["photosBefore"] == 28
    assert app_res["patch"]["appliedReport"]["photosAfter"] == 28

    # Human clicks Naver Publish -> confirms published -> logs cooldown & rotates CTA A -> B
    pub_res = mark_patch_published(patch["id"], before_rank="18위", db_path=db_file)
    assert pub_res["ok"] is True
    assert pub_res["patch"]["status"] == "PUBLISHED"
    assert pub_res["nextCtaRotation"] == "B"

    conn = get_conn(db_file)
    el = conn.execute("SELECT * FROM edit_logs WHERE log_no = '224999000001'").fetchone()
    rot = conn.execute("SELECT value FROM settings WHERE key='next_cta_rotation'").fetchone()["value"]
    conn.close()
    assert el is not None
    assert el["before_rank"] == "18위"
    assert rot == "B"

    # Published patch cannot be cancelled
    with pytest.raises(ValueError):
        cancel_patch(patch["id"], db_path=db_file)


def test_cancel_pending_patch(tmp_path):
    db_file = _setup_test_db(tmp_path)
    az = _StubAnalyzer()
    res = create_or_update_patch("224999000001", analyzer=az, db_path=db_file)
    pid = res["patch"]["id"]

    c_res = cancel_patch(pid, db_path=db_file)
    assert c_res["ok"] is True
    assert get_active_patch_for_logno("224999000001", db_path=db_file)["hasPatch"] is False


def test_extension_zip_manifest_and_safety_invariants():
    zip_bytes = build_extension_zip_bytes()
    assert zip_bytes.startswith(b"PK\x03\x04")

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = set(zf.namelist())
        for req in (
            "woojin-editor-bridge/manifest.json",
            "woojin-editor-bridge/background.js",
            "woojin-editor-bridge/content_script.js",
            "woojin-editor-bridge/popup.html",
            "woojin-editor-bridge/popup.js",
            "woojin-editor-bridge/INSTALL_GUIDE.md",
        ):
            assert req in names, f"Missing extension file in zip: {req}"

        manifest = json.loads(zf.read("woojin-editor-bridge/manifest.json").decode("utf-8"))
        assert manifest["manifest_version"] == 3
        assert manifest["content_scripts"][0]["all_frames"] is True
        assert "https://blog.naver.com/*" in manifest["content_scripts"][0]["matches"]

        cs = zf.read("woojin-editor-bridge/content_script.js").decode("utf-8")
        # Must protect image/media blocks and must NOT auto-click publish buttons
        assert ".se-image" in cs
        assert "isInsideProtectedMedia" in cs
        assert "confirm_btn" not in cs
        assert ".publish_btn" not in cs


def test_editor_bridge_api_endpoints_live_client():
    client = TestClient(app)

    st = client.get("/api/editor-bridge/status")
    assert st.status_code == 200
    body = st.json()
    assert body["ok"] is True
    assert body["extensionAvailable"] is True
    assert body["guardrails"]["lockedPostsBlocked"] is True
    assert body["guardrails"]["humanFinalPublishRequired"] is True

    z = client.get("/api/editor-bridge/download-zip")
    assert z.status_code == 200
    assert z.headers["content-type"] == "application/zip"
    assert z.content.startswith(b"PK\x03\x04")

    # Pick one real locked post from DB if present and assert HTTP 403 block
    conn = get_conn()
    locked_row = conn.execute("SELECT log_no FROM posts WHERE is_locked = 1 LIMIT 1").fetchone()
    conn.close()
    if locked_row:
        resp = client.post("/api/editor-bridge/patches", json={"log_no": locked_row["log_no"]})
        assert resp.status_code == 403
