r"""
Unit & Compliance Verification Suite for SNS Automation Safety Rules v2026.12
=============================================================================
Verifies all 4 pillars of `.agents/rules/sns-upload-safety.md`:
  1. Official API Only (zero Playwright/Selenium/CDP RPA anywhere in shorts-pipeline)
  2. Hard Caps, Spacing, PT Quota, Dynamic IG Quota, Jitter (!= :00), Overnight Block, Cross-Platform Offset
  3. Private+publishAt (6~24h), Paid Placement, Synthetic Media AI Disclosure, <=5 Hashtags, Duplicate/YMYL/Media Gates
  4. YouTube & Instagram Circuit Breakers + 48h 0-Impression Early Warning + End-to-End Mocked API Flows
"""
from __future__ import annotations

import datetime as dt
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import instagram_graph_uploader as ig_up
import sns_safety_guard as guard
import youtube_studio_uploader as yt_shim
import youtube_uploader as yt_up


def _make_test_mp4(path: Path, *, duration: float = 2.0, muted: bool = False, black: bool = False) -> None:
    from media_utils import get_ffmpeg_exe
    ff = get_ffmpeg_exe()
    color = "black" if black else "0x5588aa"
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"color=c={color}:s=360x640:r=15:d={duration}",
    ]
    if muted:
        cmd += ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    else:
        cmd += [
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
        ]
    subprocess.run(cmd, check=True)


class TestSNSSafetyRules(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="sns_safety_test_"))
        self.state_path = self.tmp / "sns_safety_state.json"

    def tearDown(self) -> None:
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------
    # 1. Official API Only / Zero RPA
    # ------------------------------------------------------------------
    def test_01_rpa_permanently_blocked(self) -> None:
        with self.assertRaises(guard.SafetyBlockError):
            yt_shim.launch_dedicated_chrome()
        with self.assertRaises(guard.SafetyBlockError):
            yt_shim.login_dedicated_profile()
        with self.assertRaises(guard.SafetyBlockError):
            yt_shim.upload_via_studio()
        with self.assertRaises(guard.SafetyBlockError):
            yt_shim.upload_hybrid(self.tmp / "a.mp4", engine="studio")

        # Static codebase audit: ZERO Playwright/CDP upload RPA in any upload/autopilot .py file
        # (render3d/render_frames.py only renders local offline 127.0.0.1 WebGL HTML frames, never SNS!)
        forbidden = ("sync_playwright", "connect_over_cdp", "playwright.sync_api")
        for py in HERE.rglob("*.py"):
            if ".venv" in py.parts or py.name == Path(__file__).name:
                continue
            txt = py.read_text(encoding="utf-8", errors="ignore")
            if "render3d" in py.parts:
                self.assertNotIn("connect_over_cdp", txt, f"CDP RPA forbidden even in {py}")
                self.assertNotIn("studio.youtube.com", txt, f"YouTube Studio RPA forbidden in {py}")
                self.assertNotIn("instagram.com", txt, f"Instagram RPA forbidden in {py}")
                continue
            for tok in forbidden:
                self.assertNotIn(tok, txt, f"Forbidden RPA token '{tok}' found in {py}")

    # ------------------------------------------------------------------
    # 2. Timing Jitter, Overnight Block, Cross-Platform Offset
    # ------------------------------------------------------------------
    def test_02_jitter_and_overnight_safety(self) -> None:
        rng = random.Random(42)
        for hour in range(24):
            base = dt.datetime(2026, 12, 25, hour, 0, tzinfo=guard.KST)
            for slot in range(3):
                pub = guard.compute_safe_youtube_publish_at(slot_index=slot, now_kst=base, rng=rng)
                delay_h = (pub - base).total_seconds() / 3600.0
                self.assertGreaterEqual(delay_h, 6.0)
                self.assertNotEqual(pub.minute, 0, f"Exact :00 forbidden: {pub}")
                self.assertFalse(1 <= pub.hour < 5, f"Overnight forbidden: {pub}")

                ig_t = guard.compute_safe_instagram_cross_time(pub, rng=rng)
                self.assertNotEqual(ig_t.minute, 0)
                self.assertFalse(1 <= ig_t.hour < 5)
                if not (1 <= (pub + dt.timedelta(hours=3)).hour < 5):
                    diff_h = (ig_t - pub).total_seconds() / 3600.0
                    self.assertGreaterEqual(diff_h, 2.0)

    # ------------------------------------------------------------------
    # 3. YouTube Caps, Spacing, Quota, notifySubscribers
    # ------------------------------------------------------------------
    def test_03_youtube_caps_spacing_and_quota(self) -> None:
        now = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.timezone.utc)
        st = guard.load_safety_state(self.state_path)

        # New channel: 1/day cap
        st["youtube"]["channel_maturity"] = "new"
        st["youtube"]["upload_timestamps_utc"] = [guard._iso(now - dt.timedelta(hours=5))]
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_youtube_upload(st, now_utc=now)

        # Stable channel: 3h spacing block
        st["youtube"]["channel_maturity"] = "stable"
        st["youtube"]["upload_timestamps_utc"] = [guard._iso(now - dt.timedelta(hours=2))]
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_youtube_upload(st, now_utc=now)

        # Stable channel: 3/day reached -> blocked unless silent flag -> notify_subscribers=False
        st["youtube"]["upload_timestamps_utc"] = [
            guard._iso(now - dt.timedelta(hours=18)),
            guard._iso(now - dt.timedelta(hours=11)),
            guard._iso(now - dt.timedelta(hours=4)),
        ]
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_youtube_upload(st, now_utc=now, allow_over_three_silent=False)
        res = guard.precheck_youtube_upload(st, now_utc=now, allow_over_three_silent=True)
        self.assertFalse(res["notify_subscribers"])

        # PT videos.insert 100/day bucket block
        st["youtube"]["upload_timestamps_utc"] = []
        st["youtube"]["pt_videos_insert_count"] = 100
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_youtube_upload(st, now_utc=now)

    # ------------------------------------------------------------------
    # 4. Instagram Readiness, Dynamic Limit, Caps, Spacing, Cross-Gap, Overnight
    # ------------------------------------------------------------------
    def test_04_instagram_gates(self) -> None:
        day_utc = dt.datetime(2026, 12, 25, 6, 0, tzinfo=dt.timezone.utc)  # 15:00 KST
        st = guard.load_safety_state(self.state_path)

        # Blocked before warmup/pro/2FA confirmation
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_instagram_publish(st, slug="s1", live_quota_usage=0, live_quota_total=50, now_utc=day_utc)

        st["instagram"]["account_ready"] = {"professional_account": True, "two_fa_enabled": True, "manual_warmup_days": 21}

        # Blocked if dynamic quota not queried
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_instagram_publish(st, slug="s1", live_quota_usage=None, live_quota_total=None, now_utc=day_utc)

        # Blocked if simultaneous with YouTube (<2h)
        st["cross_platform_slugs"]["s1"] = {"youtube_utc": guard._iso(day_utc - dt.timedelta(minutes=45))}
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_instagram_publish(st, slug="s1", live_quota_usage=1, live_quota_total=50, now_utc=day_utc)

        # Passes when YouTube was 3h ago
        st["cross_platform_slugs"]["s1"] = {"youtube_utc": guard._iso(day_utc - dt.timedelta(hours=3))}
        ok = guard.precheck_instagram_publish(st, slug="s1", live_quota_usage=1, live_quota_total=50, now_utc=day_utc)
        self.assertEqual(ok["remaining_api_quota"], 49)

        # Blocked during overnight 03:00 KST (= 18:00 UTC prev day)
        night_utc = dt.datetime(2026, 12, 24, 18, 0, tzinfo=dt.timezone.utc)  # 03:00 KST
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_instagram_publish(st, slug="s2", live_quota_usage=0, live_quota_total=50, now_utc=night_utc)

    # ------------------------------------------------------------------
    # 5. Hashtags <=5, Duplicate Block, YMYL AI Block, Media Gate
    # ------------------------------------------------------------------
    def test_05_hygiene_and_media_gate(self) -> None:
        raw = "부산 구축 아파트 리모델링 실측 사례 안내입니다!\n#a #b #c #d #e #f #g #h"
        clean, tags = guard.enforce_hashtag_hygiene(raw, platform="youtube", max_tags=5, require_shorts_tag=True)
        self.assertLessEqual(len(tags), 5)
        self.assertIn("#shorts", tags)

        # Duplicate caption blocked
        with self.assertRaises(guard.SafetyBlockError):
            guard.check_caption_variation_and_ymyl(clean, tags, [clean], [], platform="instagram")

        # Duplicate hashtag set blocked
        with self.assertRaises(guard.SafetyBlockError):
            guard.check_caption_variation_and_ymyl(
                "완전히 새로운 인테리어 시공 후기 문구입니다 20자 이상",
                ["#부산인테리어", "#욕실리모델링", "#우진토탈하우징"],
                [],
                [["#부산인테리어", "#욕실리모델링", "#우진토탈하우징"]],
                platform="instagram",
            )

        # YMYL AI persona blocked
        with self.assertRaises(guard.SafetyBlockError):
            guard.check_caption_variation_and_ymyl(
                "AI 전문가가 알려드리는 주식 종목 추천 및 수익 보장 비법입니다",
                ["#재테크"], [], [], platform="instagram", is_ai_persona=True,
            )

        # Real FFmpeg media gate tests
        ok_mp4 = self.tmp / "ok_clip.mp4"
        muted_mp4 = self.tmp / "muted_clip.mp4"
        black_mp4 = self.tmp / "letterbox_clip.mp4"
        _make_test_mp4(ok_mp4, duration=2.0, muted=False, black=False)
        _make_test_mp4(muted_mp4, duration=2.0, muted=True, black=False)
        _make_test_mp4(black_mp4, duration=2.0, muted=False, black=True)

        audit_ok = guard.inspect_video_media_safety(ok_mp4, platform="instagram")
        self.assertTrue(audit_ok["has_audio"])
        self.assertFalse(audit_ok["letterbox"])

        with self.assertRaises(guard.SafetyBlockError):
            guard.inspect_video_media_safety(muted_mp4, platform="youtube")
        with self.assertRaises(guard.SafetyBlockError):
            guard.inspect_video_media_safety(black_mp4, platform="instagram")

    # ------------------------------------------------------------------
    # 6. Circuit Breakers & 48h 0-Impression Early Warning
    # ------------------------------------------------------------------
    def test_06_circuit_breakers_and_early_warning(self) -> None:
        now = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.timezone.utc)
        st = guard.load_safety_state(self.state_path)

        # YouTube 403 quotaExceeded -> PT midnight pause
        d1 = guard.handle_youtube_api_error(st, http_status=403, reason="quotaExceeded", now_utc=now)
        self.assertEqual(d1["action"], "pause_until_pt_midnight")
        self.assertEqual(st["youtube"]["status"], "paused_until")

        # YouTube 400 uploadLimitExceeded -> 24h pause
        d2 = guard.handle_youtube_api_error(st, http_status=400, reason="uploadLimitExceeded", now_utc=now)
        self.assertEqual(d2["action"], "pause_24h")

        # YouTube 403 rateLimitExceeded -> retryable backoff
        d3 = guard.handle_youtube_api_error(st, http_status=403, reason="rateLimitExceeded", now_utc=now)
        self.assertTrue(d3["retryable"])

        # YouTube 403 channelSuspended -> permanent kill_switch
        d4 = guard.handle_youtube_api_error(st, http_status=403, reason="channelSuspended", now_utc=now)
        self.assertEqual(d4["action"], "kill_switch")
        with self.assertRaises(guard.SafetyBlockError):
            guard.precheck_youtube_upload(st, now_utc=now + dt.timedelta(days=365))

        # Instagram 9007 / 2207027 -> container poll (NOT paused!)
        st_ig = guard.load_safety_state(self.state_path)
        di0 = guard.handle_instagram_api_error(st_ig, code=9007, subcode=2207027, now_utc=now)
        self.assertEqual(di0["action"], "poll_container_finished")
        self.assertEqual(st_ig["instagram"]["status"], "active")

        # Instagram 4 / 2207051 -> 60h hard pause + 25% recovery
        di1 = guard.handle_instagram_api_error(st_ig, code=4, subcode=2207051, now_utc=now)
        self.assertEqual(di1["action"], "hard_pause_48_72h_then_25pct")
        self.assertEqual(st_ig["instagram"]["recovery_cap_ratio"], 0.25)

        # Instagram 25 / 2207050 -> permanent kill_switch
        di2 = guard.handle_instagram_api_error(st_ig, code=25, subcode=2207050, now_utc=now)
        self.assertEqual(di2["action"], "kill_switch")

        # YouTube 48h 0-impression early warning (2 consecutive -> paused!)
        st_ew = guard.load_safety_state(self.state_path)
        ew = guard.evaluate_youtube_early_warning(
            st_ew,
            [
                {"published_at_utc": guard._iso(now - dt.timedelta(hours=50)), "shorts_feed_impressions": 0},
                {"published_at_utc": guard._iso(now - dt.timedelta(hours=74)), "shorts_feed_impressions": 0},
            ],
            now_utc=now,
        )
        self.assertTrue(ew["triggered"])
        self.assertEqual(st_ew["youtube"]["status"], "paused_until")

    # ------------------------------------------------------------------
    # 7. Mocked End-to-End Official API Uploads (YouTube + Instagram)
    # ------------------------------------------------------------------
    def test_07_youtube_and_instagram_mocked_official_api(self) -> None:
        clip = self.tmp / "valid_short.mp4"
        _make_test_mp4(clip, duration=2.0, muted=False, black=False)

        # Mock YouTube Data API v3 service
        mock_yt = MagicMock()
        mock_req = MagicMock()
        mock_req.next_chunk.return_value = (None, {"id": "TEST_YT_ID_123"})
        mock_yt.videos.return_value.insert.return_value = mock_req

        res_yt = yt_up.upload_video(
            video_file=clip,
            title="부산 사상구 24평 구축 리모델링 #shorts",
            description="부산 사상구 24평 구축 아파트 현대리바트 주방 시공 사례입니다 #부산인테리어 #리모델링 #주방 #욕실 #창호 #초과태그",
            tags=["부산인테리어"],
            privacy="public",  # Must be FORCED to private + publishAt!
            slug="test-slug-01",
            contains_synthetic_media=True,
            has_paid_product_placement=False,
            state_path=self.state_path,
            youtube_service=mock_yt,
        )
        self.assertEqual(res_yt["privacy_status"], "private")
        self.assertTrue(res_yt["contains_synthetic_media"])
        self.assertFalse(res_yt["has_paid_product_placement"])
        self.assertLessEqual(len(res_yt["hashtags"]), 5)
        call_kwargs = mock_yt.videos.return_value.insert.call_args.kwargs
        self.assertEqual(call_kwargs["part"], "snippet,status,paidProductPlacementDetails")
        self.assertEqual(call_kwargs["body"]["status"]["privacyStatus"], "private")
        self.assertTrue(call_kwargs["body"]["status"]["containsSyntheticMedia"])
        self.assertFalse(call_kwargs["body"]["paidProductPlacementDetails"]["hasPaidProductPlacement"])
        self.assertIn("publishAt", call_kwargs["body"]["status"])

        # Prepare Instagram readiness + advance cross-platform timestamp by 3h
        st = guard.load_safety_state(self.state_path)
        st["instagram"]["account_ready"] = {"professional_account": True, "two_fa_enabled": True, "manual_warmup_days": 21}
        st["cross_platform_slugs"]["test-slug-01"] = {
            "youtube_utc": guard._iso(dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3))
        }
        guard.save_safety_state(st, self.state_path)

        # Mock Instagram Graph API HTTP session (limit -> media -> IN_PROGRESS -> FINISHED -> 9007 -> publish OK)
        class _FakeResp:
            def __init__(self, status_code: int, payload: dict):
                self.status_code = status_code
                self._p = payload
            def json(self):
                return self._p

        class _FakeSession:
            def __init__(self):
                self.poll_n = 0
                self.pub_n = 0
                self.create_data = None
            def get(self, url, params=None, timeout=20):
                if "content_publishing_limit" in url:
                    return _FakeResp(200, {"data": [{"quota_usage": 2, "config": {"quota_total": 50}}]})
                self.poll_n += 1
                return _FakeResp(200, {"status_code": "IN_PROGRESS" if self.poll_n == 1 else "FINISHED"})
            def post(self, url, data=None, timeout=30):
                if url.endswith("/media"):
                    self.create_data = data
                    return _FakeResp(200, {"id": "CREATION_999"})
                self.pub_n += 1
                if self.pub_n == 1:
                    return _FakeResp(400, {"error": {"code": 9007, "error_subcode": 2207027, "message": "Media not ready"}})
                return _FakeResp(200, {"id": "IG_MEDIA_777"})

        fake_sess = _FakeSession()
        # Only run IG live-publish test outside 01:00~05:00 KST (now is ~15:55 KST)
        res_ig = ig_up.publish_reel_via_graph_api(
            video_file=clip,
            caption_text="부산 기장 33평 600각 포세린 타일 욕실 시공 디테일 공개! #부산인테리어 #욕실리모델링 #우진토탈하우징 #타일 #호텔욕실 #초과1 #초과2",
            video_public_url="https://cdn.example.com/valid_short.mp4",
            slug="test-slug-01",
            is_ai_generated=True,
            state_path=self.state_path,
            ig_user_id="17841400000000000",
            access_token="TEST_TOKEN",
            session=fake_sess,
            poll_interval_sec=0,
            max_wait_sec=10,
        )
        self.assertEqual(res_ig["media_id"], "IG_MEDIA_777")
        self.assertEqual(fake_sess.create_data["is_ai_generated"], "true")
        self.assertLessEqual(len(res_ig["hashtags"]), 5)

    # ------------------------------------------------------------------
    # 8. Studio Random 3-Pack: Distinct 3 Sites x Distinct 3 Formats
    # ------------------------------------------------------------------
    def test_08_studio_random_three_distinct_sites_and_formats(self) -> None:
        import daily_shorts_autopilot as ap
        import shorts_studio_app as studio

        seen_format_combos: set[tuple[str, ...]] = set()
        seen_site_combos: set[tuple[str, ...]] = set()
        for seed in range(1, 21):
            rng = random.Random(seed)
            slots = ap.pick_studio_random_slots(count=3, produced=[], voice_engine="auto", rng=rng)
            self.assertEqual(len(slots), 3)
            fmts = [s["format"] for s in slots]
            self.assertEqual(len(set(fmts)), 3, f"Formats must be 3 distinct: {fmts}")
            seen_format_combos.add(tuple(sorted(fmts)))

            used_slugs: set[str] = set()
            for s in slots:
                proj = ap.pick_next_project(s["format"], produced=[], exclude_slugs=used_slugs, randomized=True, rng=rng)
                used_slugs.add(proj["slug"])
            self.assertEqual(len(used_slugs), 3, f"Sites must be 3 distinct: {used_slugs}")
            seen_site_combos.add(tuple(sorted(used_slugs)))

            pack = studio.preview_random_pack(count=3, rng=rng)
            self.assertEqual(len(pack), 3)
            self.assertEqual(len({x["format_id"] for x in pack}), 3)
            self.assertEqual(len({x["site_slug"] for x in pack}), 3)

        self.assertGreater(len(seen_format_combos), 3, "Random studio formats should vary across runs")
        self.assertGreater(len(seen_site_combos), 5, "Random studio sites should vary across runs")

    # ------------------------------------------------------------------
    # 9. Mandatory YouTube Conversion Block (Shorts Related-Video Bridge + Longform Clickable /estimate UTM)
    # ------------------------------------------------------------------
    def test_09_youtube_conversion_footer_always_present_and_safe(self) -> None:
        raw = "명지 34평 욕실 조적욕조 리모델링 전후 비교! #부산인테리어 #욕실리모델링 #보닥필름 #우진토탈하우징 #초과1 #초과2"
        clean_desc, kept = guard.enforce_hashtag_hygiene(raw, platform="youtube", max_tags=5, require_shorts_tag=True)
        with_footer = guard.ensure_youtube_conversion_footer(clean_desc, is_longform=False)

        # Shorts: must guide to clickable [▶ 관련 동영상] + NAP/phone without unclickable long Shorts UTM
        self.assertIn("[▶ 관련 동영상]", with_footer)
        self.assertNotIn("utm_medium=shorts#reservation", with_footer)
        self.assertIn("051-311-0141", with_footer)
        self.assertIn("부산 사상구 강변대로 570, D동 7호", with_footer)
        self.assertIn("평일 08:30~18:00 / 토 08:30~16:00", with_footer)
        self.assertLessEqual(len(guard.extract_hashtags(with_footer)), 5)

        # Idempotent re-run on Shorts
        clean2, kept2 = guard.enforce_hashtag_hygiene(with_footer, platform="youtube", max_tags=5, require_shorts_tag=True)
        with_footer2 = guard.ensure_youtube_conversion_footer(clean2, is_longform=False)
        self.assertEqual(with_footer2.count("[▶ 관련 동영상]"), 1)
        self.assertLessEqual(len(kept2), 5)

        # Longform: must guarantee clickable /estimate?utm_source=youtube&utm_medium=longform
        lf_footer = guard.ensure_youtube_conversion_footer("부산 28평 구축 실제 견적 공개", is_longform=True)
        self.assertIn("https://woojin-total-housing.pages.dev/estimate?utm_source=youtube&utm_medium=longform", lf_footer)
        self.assertIn("051-311-0141", lf_footer)

        # build_youtube_insert_body automatically embeds the matching conversion block
        body = yt_up.build_youtube_insert_body(
            title="테스트 쇼츠 제목 #shorts",
            description="짧은 현장 소개",
            tags=["shorts", "부산인테리어"],
            publish_at_iso="2026-12-26T09:17:00Z",
        )
        desc_out = body["snippet"]["description"]
        self.assertIn("[▶ 관련 동영상]", desc_out)
        self.assertIn("051-311-0141", desc_out)
        self.assertIn("평일 08:30~18:00 / 토 08:30~16:00", desc_out)

    # ------------------------------------------------------------------
    # 10. Unified Quality Gate (7 Typos, Legacy Dongnae, SEO Warnings, Audit Log)
    # ------------------------------------------------------------------
    def test_10_unified_quality_gate_typos_dongnae_and_seo_warnings(self) -> None:
        st = guard.load_safety_state(self.state_path)
        raw_title = "명지 34평 펜트리장과 힘펠 휴젠트, 실링펜 시공 #shorts"
        raw_desc = (
            "깜뽀르떼 싱크볼과 아메리칸스텐다드 도기, LG하우시스 벽지, 현대엘엔씨 필름 시공 후기!\n"
            "동래점 쇼룸 방문 시 무료 상담 가능합니다.\n"
            "#명지아파트인테리어 #부산인테리어"
        )
        res = guard.run_youtube_quality_gate(raw_title, raw_desc, state=st, slug="test-myeongji")

        # 1) All 7 standard typos auto-corrected in title & description
        self.assertIn("팬트리장", res["title"])
        self.assertIn("힘펠 휴젠뜨", res["title"])
        self.assertIn("실링팬", res["title"])
        self.assertNotIn("펜트리", res["title"])
        self.assertNotIn("휴젠트", res["title"])
        self.assertNotIn("실링펜", res["title"])

        self.assertIn("깜포르테", res["description"])
        self.assertIn("아메리칸스탠다드", res["description"])
        self.assertIn("LX하우시스", res["description"])
        self.assertIn("현대L&C", res["description"])
        self.assertIn("#명지아파트인테리어", res["description"])
        self.assertNotIn("#명지아파트인테리어어", res["description"])

        # 2) Legacy Dongnae showroom removed
        self.assertNotIn("동래점", res["description"])
        self.assertTrue(len(res["legacy_removed"]) >= 1)

        # 3) Mandatory Shorts bridge block present
        self.assertIn("[▶ 관련 동영상]", res["description"])
        self.assertIn("051-311-0141", res["description"])
        self.assertIn("평일 08:30~18:00 / 토 08:30~16:00", res["description"])

        # 4) Quality gate pass audit entry recorded
        self.assertTrue(any(ev.get("event") == "quality_gate_pass" for ev in st.get("audit_log", [])))

        # 5) Missing region & area keywords trigger structured warnings (despite footer having 부산 사상구)
        res_warn = guard.run_youtube_quality_gate("깔끔한 마감 디테일 공개", "정품 자재로 꼼꼼하게 마감했습니다.")
        self.assertTrue(any("지역 키워드" in w for w in res_warn["warnings"]))
        self.assertTrue(any("평형/공간 키워드" in w for w in res_warn["warnings"]))

    # ------------------------------------------------------------------
    # 12. Unified Duplicate Upload Guard (Studio DB + Queue + SHA-256 + Title)
    # ------------------------------------------------------------------
    def test_unified_duplicate_upload_guard_layers(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as td_str:
            td = Path(td_str)
            tmp_db = td / "test_studio.db"
            con = sqlite3.connect(str(tmp_db))
            con.execute(
                "CREATE TABLE sns_contents (content_id TEXT, platform TEXT, title TEXT, caption TEXT, permalink TEXT, published_at TEXT)"
            )
            con.execute(
                "INSERT INTO sns_contents VALUES (?, ?, ?, ?, ?, ?)",
                (
                    "WqesCcR5czY",
                    "YOUTUBE",
                    "28년차 구축 리모델링! 리바트 주방과 욕실로 바꾼 32평 인테리어 #shorts",
                    "부산 사상구 엄궁대림아파트 32평 거주 중 부분 인테리어 현장입니다.",
                    "https://www.youtube.com/shorts/WqesCcR5czY",
                    "2026-12-25",
                ),
            )
            con.execute(
                "INSERT INTO sns_contents VALUES (?, ?, ?, ?, ?, ?)",
                (
                    "nl7FDqo_FoA",
                    "YOUTUBE",
                    "문틀이 벽 속으로 사라졌다?! 하이엔드 히든도어 벽 속 구조 3D 공개 ✨ #shorts",
                    "무문선 히든도어 3D 단면 해설",
                    "https://www.youtube.com/shorts/nl7FDqo_FoA",
                    "2026-12-25",
                ),
            )
            con.commit()
            con.close()

            st_path = td / "dup_state.json"
            yt_q = td / "yt_q.json"
            ig_q = td / "ig_q.json"
            prod_p = td / "prod.json"
            stats_p = td / "stats.json"
            now = dt.datetime(2026, 12, 26, 12, 0, tzinfo=dt.timezone.utc)

            # A) Same-site uploaded 1 day ago in studio.db -> BLOCKED!
            r_site = guard.check_duplicate_upload(
                platform="youtube",
                slug="busan-sasang-eomgung-daelim-32py-remodeling",
                title="엄궁대림아파트 32평 거주중 부분 인테리어",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now,
            )
            self.assertTrue(r_site["blocked"])
            self.assertEqual(r_site["severity"], "blocked")

            # B) Same-site after 25 days (>21d cooldown) -> warning only, NOT blocked!
            r_old = guard.check_duplicate_upload(
                platform="youtube",
                slug="busan-sasang-eomgung-daelim-32py-remodeling",
                title="엄궁대림아파트 32평 욕실 2차 리뷰",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now + dt.timedelta(days=25),
            )
            self.assertFalse(r_old["blocked"])
            self.assertEqual(r_old["severity"], "warning")

            # C) Exact MP4 SHA-256 fingerprint match -> PERMANENT block even if renamed & 60 days later!
            mp4_a = td / "fresh_site_a.mp4"
            mp4_b = td / "renamed_copy_b.mp4"
            mp4_a.write_bytes(b"WOOJIN_FAKE_MP4_STREAM_0123456789" * 100)
            mp4_b.write_bytes(mp4_a.read_bytes())
            st = guard.load_safety_state(st_path)
            guard.record_youtube_upload_success(
                st,
                slug="busan-bukgu-hwamyeong-kolon-45py",
                caption="화명코오롱하늘채 45평",
                hashtags=["#shorts"],
                video_id="VID_HASH_1",
                video_sha256=guard.compute_file_sha256(mp4_a),
                file_name=mp4_a.name,
                title="화명코오롱하늘채 45평",
                now_utc=now - dt.timedelta(days=60),
            )
            guard.save_safety_state(st, st_path)
            r_hash = guard.check_duplicate_upload(
                platform="youtube",
                video_path=mp4_b,
                title="완전히 다른 새 제목 테스트",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now,
            )
            self.assertTrue(r_hash["blocked"])
            self.assertEqual(r_hash["matches"][0]["matchType"], "exact_file_hash")

            # D) High title similarity for non-slug 3D video -> BLOCKED!
            r_title = guard.check_duplicate_upload(
                platform="youtube",
                title="문틀이 벽 속으로 사라졌다?! 하이엔드 히든도어 벽 속 구조 3D 공개 #shorts",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now,
            )
            self.assertTrue(r_title["blocked"])

            # E) Fresh unused site -> CLEAR!
            r_fresh = guard.check_duplicate_upload(
                platform="youtube",
                slug="busan-gangseo-myeongji-triplaza-office",
                title="부산 강서구 명지 상가 사무실 깔끔한 신축 마감 #shorts",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now,
            )
            self.assertFalse(r_fresh["blocked"])
            self.assertEqual(r_fresh["severity"], "clear")

            # F) Deleted video IDs are ignored by duplicate checker
            guard.record_deleted_video_ids(["WqesCcR5czY"], state_path=st_path)
            r_after_del = guard.check_duplicate_upload(
                platform="youtube",
                slug="busan-sasang-eomgung-daelim-32py-remodeling",
                title="엄궁대림 32평 재제작",
                state_path=st_path,
                db_path=tmp_db,
                yt_queue_path=yt_q,
                ig_queue_path=ig_q,
                produced_path=prod_p,
                stats_history_path=stats_p,
                now_utc=now,
            )
            self.assertFalse(r_after_del["blocked"])

    # ------------------------------------------------------------------
    # 11. Daily 3-Shorts: Views-Ranked + High-Budget Quality Priority + Mandatory 3D Simulation Slot
    # ------------------------------------------------------------------
    def test_11_views_ranked_high_budget_and_pinned_3d_simulation(self) -> None:
        import daily_shorts_autopilot as ap

        fake_ranking = [
            {"format": "viral_story_letterbox", "max_views": 5200, "avg_views": 3100.0, "avg_score": 450.0},
            {"format": "insilvan_vlog", "max_views": 3800, "avg_views": 2200.0, "avg_score": 310.0},
            {"format": "material_lookbook", "max_views": 1400, "avg_views": 900.0, "avg_score": 120.0},
        ]
        orig_ledger = ap.REACTIONS_LEDGER_PATH
        ap.REACTIONS_LEDGER_PATH = self.tmp / "nonexistent_ledger.json"
        try:
            slots = ap.pick_daily_slots(
                fake_ranking,
                count=3,
                produced=[],
                voice_engine="gemini",
                gemini_voice="Kore",
                platform_target="all",
                pin_3d_simulation=True,
            )
        finally:
            ap.REACTIONS_LEDGER_PATH = orig_ledger
        self.assertEqual(len(slots), 3)
        fmts = [s["format"] for s in slots]
        # Mandatory 1 daily slot fixed to 3D simulation construction method
        self.assertEqual(fmts[0], "formatB_3d_hybrid")
        # All 3 formats distinct
        self.assertEqual(len(set(fmts)), 3)
        # Remaining 2 ordered by live views descending
        self.assertEqual(fmts[1], "viral_story_letterbox")
        self.assertEqual(fmts[2], "insilvan_vlog")

        # High-budget full remodeling large-pyeong site scores strictly higher than small partial site
        high_budget_proj = {
            "slug": "busan-dongnae-anlak-skview-74py-remodeling",
            "title": "부산 동래 안락 SK뷰 74평 전체 리모델링 올수리",
            "area": "244㎡ (74평형)",
            "summary": "600각 포세린 조적욕조 무몰딩 히든도어 시스템에어컨 리바트 주방 전체 올수리",
            "highlights": ["600각 포세린", "조적욕조", "무몰딩 히든도어", "LX 창호 샷시"],
            "materials": ["현대리바트 주방", "현대보닥월", "디아망 도배"],
            "images": [f"img_{i}.webp" for i in range(25)],
            "photo_catalog": [{"kind": "before", "path": "before_01.webp"}],
            "body": "대형 평형 프리미엄 전체 리모델링",
        }
        small_partial_proj = {
            "slug": "busan-small-21py-partial",
            "title": "21평 욕실 부분 시공",
            "area": "69㎡ (21평형)",
            "summary": "부분 수리",
            "highlights": ["도기 교체"],
            "materials": ["일반 타일"],
            "images": [f"img_{i}.webp" for i in range(6)],
            "photo_catalog": [],
            "body": "간단 부분 보수",
        }
        hi_score, _ = ap.estimate_project_quality_score(high_budget_proj)
        lo_score, _ = ap.estimate_project_quality_score(small_partial_proj)
        self.assertGreater(hi_score, lo_score + 50)

    def test_13_instagram_graph_resumable_upload_without_public_url(self) -> None:
        """Verify official Meta Resumable Upload works when no public HTTPS video_url is supplied."""
        st = guard.load_safety_state(self.state_path)
        st["instagram"]["account_ready"] = {
            "professional_account": True,
            "two_fa_enabled": True,
            "manual_warmup_days": 21,
        }
        guard.save_safety_state(st, self.state_path)

        fake_mp4 = self.tmp / "resumable_sample.mp4"
        fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 512)

        calls: list[tuple[str, str, dict]] = []

        class _Resp:
            def __init__(self, status_code: int, body: dict):
                self.status_code = status_code
                self._body = body

            def json(self):
                return self._body

        class _FakeSession:
            def get(self, url, params=None, timeout=20):
                calls.append(("GET", url, params or {}))
                if url.endswith("/content_publishing_limit"):
                    return _Resp(200, {"data": [{"quota_usage": 0, "config": {"quota_total": 100}}]})
                return _Resp(200, {"status_code": "FINISHED", "status": "ok"})

            def post(self, url, data=None, headers=None, timeout=30):
                calls.append(("POST", url, {"data_type": type(data).__name__, "headers": headers or {}, "data": data if isinstance(data, dict) else len(data or b"")}))
                if url.endswith("/media"):
                    return _Resp(200, {"id": "CID_RESUMABLE_1", "uri": "https://rupload.facebook.com/ig-api-upload/v22.0/CID_RESUMABLE_1"})
                if "rupload.facebook.com" in url:
                    return _Resp(200, {"success": True})
                if url.endswith("/media_publish"):
                    return _Resp(200, {"id": "IG_PUB_RESUMABLE_99"})
                return _Resp(400, {"error": {"code": 400, "message": "unexpected"}})

        orig_audit = ig_up.inspect_video_media_safety
        ig_up.inspect_video_media_safety = lambda *a, **k: {"duration_sec": 22.0, "has_audio": True, "mean_db": -22.0, "letterbox": False}
        try:
            res = ig_up.publish_reel_via_graph_api(
                fake_mp4,
                "부산 해운대 신축 입주 인테리어 홈투어! #부산인테리어 #해운대인테리어 #우진토탈하우징",
                video_public_url=None,
                slug="test-resumable-unique-site",
                is_ai_generated=False,
                allow_duplicate=True,
                state_path=self.state_path,
                ig_user_id="178414000000",
                access_token="TEST_TOKEN_ONLY",
                session=_FakeSession(),
                poll_interval_sec=0,
            )
        finally:
            ig_up.inspect_video_media_safety = orig_audit

        self.assertEqual(res["upload_mode"], "resumable")
        self.assertEqual(res["media_id"], "IG_PUB_RESUMABLE_99")
        create_call = [c for c in calls if c[0] == "POST" and c[1].endswith("/media")][0]
        self.assertEqual(create_call[2]["data"].get("upload_type"), "resumable")
        self.assertNotIn("video_url", create_call[2]["data"])
        rupload_calls = [c for c in calls if c[0] == "POST" and "rupload.facebook.com" in c[1]]
        self.assertEqual(len(rupload_calls), 1)
        self.assertEqual(rupload_calls[0][2]["headers"].get("offset"), "0")

    def test_14_recovery_1perday_and_longform_day_shorts_block(self) -> None:
        """Verify 2026-12-28 recovery standard: max 1/day and zero Shorts on Longform publish/upload KST days."""
        now_utc = dt.datetime(2026, 12, 28, 3, 0, tzinfo=dt.timezone.utc)  # 2026-12-28 12:00 KST
        st = guard.load_safety_state(self.state_path)
        self.assertEqual(st["youtube"]["channel_maturity"], "recovery_1perday")

        # Record a longform uploaded today KST
        guard.record_youtube_upload_success(
            st,
            slug="jangrim-28py-longform",
            caption="부산 사하구 28평 구축 실제 견적 공개",
            hashtags=["#우진토탈하우징"],
            video_id="LF_TEST_01",
            now_utc=now_utc - dt.timedelta(hours=4),
            is_longform=True,
        )
        # Shorts on the same KST day MUST be blocked!
        with self.assertRaises(guard.SafetyBlockError) as ctx:
            guard.precheck_youtube_upload(st, now_utc=now_utc, is_longform=False)
        self.assertIn("롱폼 발행일 쇼츠 미발행", str(ctx.exception))

        # Next KST day (still within 24h? push +26h so both next KST day & >24h) -> Shorts allowed!
        next_day_utc = now_utc + dt.timedelta(hours=26)
        ok = guard.precheck_youtube_upload(st, now_utc=next_day_utc, is_longform=False)
        self.assertTrue(ok["notify_subscribers"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
