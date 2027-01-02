"""Automated stdlib unittest suite for STUDIO-01 backend & UI contracts."""

from __future__ import annotations

import io
import py_compile
import re
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import audio_engine
import audio_studio
import generators
import main as app_main
from media_server import LocalMediaServer
import photo_tools
import projects_store
import timeline_studio
import usage_tracker
import video_generators
import video_tools


class Studio01Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._created_files: list[Path] = []
        # Isolate usage_tracker and projects_store into temp directory per test
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="s01_test_")
        self._tmp_root = Path(self._tmp_dir.name)
        self._orig_usage_root = usage_tracker.PROJECTS_ROOT
        self._orig_usage_file = usage_tracker.USAGE_FILE
        usage_tracker.PROJECTS_ROOT = self._tmp_root / ".projects"
        usage_tracker.USAGE_FILE = usage_tracker.PROJECTS_ROOT / "usage_log.json"

        self._orig_proj_root = projects_store.PROJECTS_ROOT
        self._orig_proj_dir = projects_store.PROJECTS_DIR
        self._orig_prompts_file = projects_store.PROMPTS_FILE
        projects_store.PROJECTS_ROOT = self._tmp_root / ".projects"
        projects_store.PROJECTS_DIR = projects_store.PROJECTS_ROOT / "projects"
        projects_store.PROMPTS_FILE = projects_store.PROJECTS_ROOT / "prompts.json"

    def tearDown(self) -> None:
        usage_tracker.PROJECTS_ROOT = self._orig_usage_root
        usage_tracker.USAGE_FILE = self._orig_usage_file
        projects_store.PROJECTS_ROOT = self._orig_proj_root
        projects_store.PROJECTS_DIR = self._orig_proj_dir
        projects_store.PROMPTS_FILE = self._orig_prompts_file
        for fp in self._created_files:
            try:
                fp.unlink(missing_ok=True)
                thumb = video_generators.THUMBS_DIR / f"{fp.stem}.jpg"
                thumb.unlink(missing_ok=True)
            except OSError:
                pass
        self._tmp_dir.cleanup()

    def _make_sample_image(self, name: str, bg=(255, 255, 255), fg=(255, 79, 0)) -> Path:
        generators.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        path = generators.IMAGES_DIR / name
        im = Image.new("RGB", (320, 240), bg)
        draw = ImageDraw.Draw(im)
        draw.ellipse((100, 60, 220, 180), fill=fg)
        draw.rectangle((140, 100, 180, 140), fill=(20, 20, 20))
        im.save(path, format="PNG")
        self._created_files.append(path)
        return path

    def _make_sample_video(self, name: str, bg=(30, 30, 40), duration: int = 2) -> Path:
        video_generators.VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        im = Image.new("RGB", (320, 180), bg)
        draw = ImageDraw.Draw(im)
        draw.rectangle((110, 40, 210, 140), fill=(255, 79, 0))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        out_path = video_generators.VIDEOS_DIR / name
        thumb_path = video_generators.THUMBS_DIR / f"{Path(name).stem}.jpg"
        video_generators.THUMBS_DIR.mkdir(parents=True, exist_ok=True)
        video_generators._render_motion_mp4(
            buf.getvalue(),
            None,
            out_path,
            thumb_path,
            width=320,
            height=180,
            duration=duration,
            motion_id="zoom_in",
        )
        self._created_files.append(out_path)
        return out_path

    def test_py_compile_all(self) -> None:
        modules = [
            "audio_engine.py",
            "audio_studio.py",
            "characters.py",
            "generators.py",
            "main.py",
            "media_server.py",
            "photo_tools.py",
            "projects_store.py",
            "timeline_fx.py",
            "timeline_studio.py",
            "usage_tracker.py",
            "vault.py",
            "video_generators.py",
            "video_tools.py",
            "youtube_session.py",
            "youtube_studio.py",
        ]
        for m in modules:
            py_compile.compile(str(ROOT / m), doraise=True)

    def test_usage_tracker_roundtrip(self) -> None:
        usage_tracker.record_usage("cloudflare", "cloudflare_flux", "generate")
        usage_tracker.record_usage("cloudflare", "cloudflare_flux", "edit")
        usage_tracker.record_usage("gemini", "gemini_nb3", "generate")
        usage_tracker.record_usage("openai", "openai_sora2_pro", "t2v")
        s = usage_tracker.get_usage_summary()
        self.assertEqual(s["cf_neurons_today"], 173 + 126)
        self.assertEqual(s["cf_neurons_limit"], 10000)
        self.assertAlmostEqual(s["today_usd"], 0.54, places=3)
        self.assertEqual(s["total_ops"], 4)
        self.assertIn("cloudflare", s["by_provider"])
        reset = usage_tracker.reset_usage()
        self.assertEqual(reset["total_ops"], 0)
        self.assertEqual(reset["cf_neurons_today"], 0)

    def test_projects_and_prompts_store(self) -> None:
        p1 = projects_store.save_project("Test YT", "youtube", {"scenes": [{"id": 1}]})
        self.assertTrue(p1["ok"])
        p2 = projects_store.save_project("Test TL", "timeline", {"clips": [{"video_path": "x.mp4"}]})
        self.assertTrue(p2["ok"])
        listed = projects_store.list_projects()
        self.assertEqual(len(listed), 2)
        loaded = projects_store.load_project(p1["id"])
        self.assertTrue(loaded["ok"])
        self.assertEqual(loaded["project"]["name"], "Test YT")
        # Path traversal must be rejected
        bad = projects_store.load_project("../../etc/passwd")
        self.assertFalse(bad["ok"])
        self.assertTrue(projects_store.delete_project(p1["id"])["ok"])
        self.assertTrue(projects_store.delete_project(p2["id"])["ok"])

        starters = projects_store.list_prompt_presets("photo")
        self.assertGreaterEqual(len(starters), 4)
        saved = projects_store.save_prompt_preset("My Fav", "matte black studio desk", "photo", "product")
        self.assertTrue(saved["ok"])
        pid = saved["preset"]["id"]
        self.assertFalse(projects_store.delete_prompt_preset("starter_photo_product")["ok"])
        self.assertTrue(projects_store.delete_prompt_preset(pid)["ok"])

    def test_photo_tools_offline(self) -> None:
        src = self._make_sample_image("_unittest_photo_src.png")
        rm = photo_tools.remove_background(str(src), prefer_ai=False)
        self.assertTrue(rm["ok"], rm)
        rm_path = Path(rm["abs_path"])
        self._created_files.append(rm_path)
        with Image.open(rm_path) as out_im:
            self.assertEqual(out_im.mode, "RGBA")
            # Corner pixel should now be transparent (alpha == 0)
            self.assertEqual(out_im.getpixel((0, 0))[3], 0)
            # Center foreground pixel should remain opaque
            self.assertGreater(out_im.getpixel((160, 120))[3], 200)

        up = photo_tools.upscale_image(str(src), scale=2, mode="studio")
        self.assertTrue(up["ok"], up)
        up_path = Path(up["abs_path"])
        self._created_files.append(up_path)
        self.assertEqual((up["width"], up["height"]), (640, 480))

        pose = photo_tools.extract_pose_map(str(src))
        self.assertTrue(pose["ok"], pose)
        self.assertTrue(pose["preview_data_url"].startswith("data:image/png;base64,"))

        # Test studio backdrop application on transparent cutout
        bg_out = photo_tools.apply_background_color(str(rm_path), bg_mode="studio_grad")
        self.assertTrue(bg_out["ok"], bg_out)
        self.assertFalse(bg_out.get("has_alpha", True))
        self._created_files.append(Path(bg_out["abs_path"]))

    def test_timeline_studio_render_and_waveform(self) -> None:
        c1 = self._make_sample_video("_unittest_tl1.mp4", bg=(20, 40, 60), duration=2)
        c2 = self._make_sample_video("_unittest_tl2.mp4", bg=(60, 20, 20), duration=2)

        res = timeline_studio.render_timeline(
            clips=[
                {"video_path": str(c1), "start_sec": 0, "end_sec": 2, "speed": 1.0, "volume": 1.0, "transition": "dissolve", "transition_dur": 0.4},
                {"video_path": str(c2), "start_sec": 0, "end_sec": 2, "speed": 1.0, "volume": 1.0, "transition": "cut", "transition_dur": 0.4},
            ],
            captions=[{"start_sec": 0.2, "end_sec": 2.5, "text": "Şehirde Gece Işıkları — ÇĞİÖŞÜ", "position": "bottom"}],
            audio_cfg={"clip_volume": 0.5, "ambient_id": "cinematic_drone", "music_volume": 0.35},
            aspect_ratio="16:9",
            resolution="720p",
            title="unittest_tl",
        )
        self.assertTrue(res["ok"], res)
        out_p = Path(res["abs_path"])
        self._created_files.append(out_p)
        info = audio_engine.probe_media_info(out_p)
        self.assertTrue(info["has_audio"])
        self.assertGreater(info["duration"], 2.5)
        self.assertEqual((info["width"], info["height"]), (1280, 720))

        wf = timeline_studio.generate_audio_waveform(str(out_p))
        self.assertTrue(wf["ok"], wf)
        self.assertTrue(wf["has_audio"])
        self.assertTrue(wf["data_url"].startswith("data:image/png;base64,"))

        api = app_main.StudioAPI()
        try:
            vids = api.list_videos()
            match = [v for v in vids if v["filename"] == out_p.name]
            self.assertEqual(len(match), 1)
            self.assertEqual(match[0]["media_type"], "video")
            self.assertEqual((match[0]["width"], match[0]["height"]), (1280, 720))
            self.assertGreater(match[0]["duration"], 2.5)
            self.assertTrue(match[0]["video_url"].startswith("http://127.0.0.1:"))
            self.assertTrue(match[0]["thumb_data_url"].startswith("data:image/jpeg;base64,"))
        finally:
            api.shutdown()

    def test_video_upscale_local(self) -> None:
        src = self._make_sample_video("_unittest_up_src.mp4", duration=1)
        res = video_tools.upscale_video(str(src), target="1080p", fps_mode="keep")
        self.assertTrue(res["ok"], res)
        out_p = Path(res["abs_path"])
        self._created_files.append(out_p)
        info = audio_engine.probe_media_info(out_p)
        self.assertEqual((info["width"], info["height"]), (1920, 1080))

    def test_timeline_multi_audio_tracks_speed_and_drop(self) -> None:
        import base64

        vid = self._make_sample_video("_unittest_tl_aud_v.mp4", duration=3)
        mus = audio_studio.generate_music(engine_id="local_music", ambient_id="lofi_pulse", duration=5)
        self.assertTrue(mus["ok"], mus)
        mus_p = Path(mus["abs_path"])
        self._created_files.append(mus_p)

        sfx = audio_studio.generate_sfx(engine_id="local_sfx", sfx_id="whoosh", duration=2)
        self.assertTrue(sfx["ok"], sfx)
        sfx_p = Path(sfx["abs_path"])
        self._created_files.append(sfx_p)

        api = app_main.StudioAPI()
        try:
            b64 = base64.b64encode(sfx_p.read_bytes()).decode("ascii")
            dropped = api.import_dropped_audio("dropped_sfx.mp3", f"data:audio/mpeg;base64,{b64}")
            self.assertTrue(dropped["ok"], dropped)
            drop_p = Path(dropped["abs_path"])
            self._created_files.append(drop_p)
            self.assertTrue(dropped["audio_url"].startswith("http://127.0.0.1:"))
            self.assertTrue(dropped["waveform_data_url"].startswith("data:image/png;base64,"))

            res = api.render_timeline(
                clips=[
                    {
                        "video_path": str(vid),
                        "start_sec": 0,
                        "end_sec": 3,
                        "speed": 1.0,
                        "volume": 0.5,
                        "transition": "cut",
                        "transition_dur": 0.4,
                    }
                ],
                captions=[],
                audio_cfg={
                    "clip_volume": 0.6,
                    "ambient_id": "cinematic_drone",
                    "music_volume": 0.2,
                    "music_speed": 1.25,
                    "master_loudnorm": True,
                },
                aspect_ratio="16:9",
                resolution="720p",
                title="unittest_aud_mix",
                audio_tracks=[
                    {
                        "audio_path": str(mus_p),
                        "start_sec": 0.2,
                        "end_sec": 2.4,
                        "offset_sec": 0.4,
                        "speed": 1.5,
                        "volume": 0.8,
                        "fade_in": 0.2,
                        "fade_out": 0.2,
                        "loop": False,
                        "muted": False,
                    },
                    {
                        "audio_path": str(drop_p),
                        "start_sec": 0.0,
                        "end_sec": 1.5,
                        "offset_sec": 0.0,
                        "speed": 1.0,
                        "volume": 1.0,
                        "muted": True,
                    },
                ],
            )
            self.assertTrue(res["ok"], res)
            out_p = Path(res["abs_path"])
            self._created_files.append(out_p)
            self.assertEqual(res.get("audio_track_count"), 1)
            info = audio_engine.probe_media_info(out_p)
            self.assertTrue(info["has_audio"])
            self.assertGreater(info["duration"], 2.0)
        finally:
            api.shutdown()

    def test_media_server_audio_range(self) -> None:
        audio_sample = self._tmp_root / "sample.mp3"
        audio_sample.write_bytes(b"ID3" + (b"\x00\x55\xAA" * 400))
        srv = LocalMediaServer(self._tmp_root)
        try:
            import urllib.request

            url = srv.url_for(audio_sample)
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("Content-Type"), "audio/mpeg")
                body = resp.read()
                self.assertEqual(len(body), audio_sample.stat().st_size)

            req = urllib.request.Request(url, headers={"Range": "bytes=0-15"})
            with urllib.request.urlopen(req, timeout=5) as resp2:
                self.assertEqual(resp2.status, 206)
                self.assertEqual(resp2.headers.get("Content-Type"), "audio/mpeg")
                self.assertEqual(len(resp2.read()), 16)
        finally:
            srv.close()

    def test_audio_studio_end_to_end(self) -> None:
        eng = audio_studio.get_audio_engines()
        self.assertGreaterEqual(len(eng["tts"]), 5)
        self.assertGreaterEqual(len(eng["music"]), 3)
        self.assertGreaterEqual(len(eng["sfx"]), 2)
        presets = audio_studio.get_sfx_presets()
        self.assertEqual(len(presets), 8)

        mus = audio_studio.generate_music(engine_id="local_music", ambient_id="warm_piano_pad", duration=5)
        self.assertTrue(mus["ok"], mus)
        mus_p = Path(mus["abs_path"])
        self._created_files.append(mus_p)
        self.assertTrue(mus["waveform_data_url"].startswith("data:image/png;base64,"))
        self.assertGreater(mus["duration"], 3.0)

        sfx = audio_studio.generate_sfx(engine_id="local_sfx", sfx_id="whoosh", duration=3)
        self.assertTrue(sfx["ok"], sfx)
        sfx_p = Path(sfx["abs_path"])
        self._created_files.append(sfx_p)
        self.assertGreater(sfx_p.stat().st_size, 1024)

        enh = audio_studio.enhance_audio(str(mus_p), denoise=True, normalize=True)
        self.assertTrue(enh["ok"], enh)
        enh_p = Path(enh["abs_path"])
        self._created_files.append(enh_p)
        self.assertGreater(enh_p.stat().st_size, 1024)

        tts = audio_studio.synthesize_speech(
            "Merhaba, bu bir test kaydıdır.",
            engine_id="edge_tts",
            voice_id="tr-TR-AhmetNeural",
            rate="+10%",
            pitch="+2Hz",
        )
        self.assertTrue(tts["ok"], tts)
        tts_p = Path(tts["abs_path"])
        self._created_files.append(tts_p)
        self.assertTrue(tts["waveform_data_url"].startswith("data:image/png;base64,"))

        lib = audio_studio.list_audio_library()
        names = {x["filename"] for x in lib}
        self.assertIn(tts_p.name, names)
        del_res = audio_studio.delete_audio(str(tts_p))
        self.assertTrue(del_res["ok"], del_res)

    def test_audio_studio_speed_duration_and_loudness(self) -> None:
        import subprocess
        import audio_engine
        import audio_studio

        ffmpeg_exe = audio_engine._get_ffmpeg_exe()

        def _mean_db(p: Path) -> float:
            proc = subprocess.run(
                [ffmpeg_exe, "-i", str(p), "-af", "volumedetect", "-f", "null", "-"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=30,
                creationflags=audio_engine._subprocess_flags(),
            )
            txt = proc.stderr.decode("utf-8", errors="ignore")
            m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", txt)
            self.assertIsNotNone(m, f"mean_volume not found in volumedetect output for {p}")
            return float(m.group(1))

        # 1. Custom music duration (4s) + strong loudness (150%) + fades
        mus = audio_studio.generate_music(
            engine_id="local_music",
            ambient_id="lofi_pulse",
            duration=4.0,
            volume_pct=150,
            intensity="strong",
            fade_in=0.4,
            fade_out=0.6,
        )
        self.assertTrue(mus["ok"], mus)
        mus_p = Path(mus["abs_path"])
        self._created_files.append(mus_p)
        self.assertAlmostEqual(mus["duration"], 4.0, delta=0.5)
        self.assertEqual(mus["volume_pct"], 150)
        self.assertEqual(mus["intensity"], "strong")

        # 2. Custom SFX durations honored (whoosh 1.5s, ui_click 1.0s)
        sfx_w = audio_studio.generate_sfx(engine_id="local_sfx", sfx_id="whoosh", duration=1.5)
        self.assertTrue(sfx_w["ok"], sfx_w)
        sfx_w_p = Path(sfx_w["abs_path"])
        self._created_files.append(sfx_w_p)
        self.assertAlmostEqual(sfx_w["duration"], 1.5, delta=0.4)

        sfx_c = audio_studio.generate_sfx(engine_id="local_sfx", sfx_id="ui_click", duration=1.0)
        self.assertTrue(sfx_c["ok"], sfx_c)
        sfx_c_p = Path(sfx_c["abs_path"])
        self._created_files.append(sfx_c_p)
        self.assertAlmostEqual(sfx_c["duration"], 1.0, delta=0.4)

        # 3. Objective loudness check: volume_pct=180 + strong vs volume_pct=40 + soft
        soft = audio_studio.generate_music(
            engine_id="local_music",
            ambient_id="cinematic_drone",
            duration=3.0,
            volume_pct=40,
            intensity="soft",
        )
        loud = audio_studio.generate_music(
            engine_id="local_music",
            ambient_id="cinematic_drone",
            duration=3.0,
            volume_pct=180,
            intensity="strong",
        )
        self.assertTrue(soft["ok"], soft)
        self.assertTrue(loud["ok"], loud)
        soft_p = Path(soft["abs_path"])
        loud_p = Path(loud["abs_path"])
        self._created_files.extend([soft_p, loud_p])
        db_soft = _mean_db(soft_p)
        db_loud = _mean_db(loud_p)
        self.assertGreater(db_loud - db_soft, 5.0, f"Expected loud ({db_loud} dB) > soft ({db_soft} dB) + 5 dB")

        # 4. TTS slow (0.75x) vs fast (1.45x) speaking speed
        phrase = "Prometheus yerel yapay zeka stüdyosunda konuşma hızı ve ses şiddeti artık tamamen sizin kontrolünüzde."
        tts_slow = audio_studio.synthesize_speech(
            phrase,
            engine_id="edge_tts",
            voice_id="tr-TR-AhmetNeural",
            speed=0.75,
            volume_pct=110,
            intensity="normal",
        )
        tts_fast = audio_studio.synthesize_speech(
            phrase,
            engine_id="edge_tts",
            voice_id="tr-TR-AhmetNeural",
            speed=1.45,
            volume_pct=110,
            intensity="normal",
        )
        self.assertTrue(tts_slow["ok"], tts_slow)
        self.assertTrue(tts_fast["ok"], tts_fast)
        self._created_files.extend([Path(tts_slow["abs_path"]), Path(tts_fast["abs_path"])])
        self.assertGreater(tts_slow["duration"], tts_fast["duration"] * 1.4, f"slow={tts_slow['duration']} fast={tts_fast['duration']}")
        self.assertEqual(tts_slow["speed"], 0.75)
        self.assertEqual(tts_fast["speed"], 1.45)

        # 5. TTS target_duration=4.0 exact fit
        tts_fit = audio_studio.synthesize_speech(
            "Merhaba dünya, bu kısa bir hedef süre testidir.",
            engine_id="edge_tts",
            voice_id="tr-TR-AhmetNeural",
            target_duration=4.0,
        )
        self.assertTrue(tts_fit["ok"], tts_fit)
        self._created_files.append(Path(tts_fit["abs_path"]))
        self.assertGreaterEqual(tts_fit["duration"], 3.4)
        self.assertLessEqual(tts_fit["duration"], 4.6)

    def test_cloudflare_wizard_and_url_security(self) -> None:
        from unittest.mock import MagicMock, patch
        import generators
        import vault as vault_mod

        # 1. extract_cloudflare_account_id
        sample_acct = "0123456789abcdef0123456789ABCDEF"
        self.assertEqual(generators.extract_cloudflare_account_id(sample_acct), sample_acct.lower())
        self.assertEqual(
            generators.extract_cloudflare_account_id(f"https://dash.cloudflare.com/{sample_acct}/ai/workers-ai"),
            sample_acct.lower(),
        )
        self.assertEqual(generators.extract_cloudflare_account_id("not-an-account-id"), "")

        # 2. Isolated in-memory fake vault so real user keyring is never touched
        store: dict[str, str] = {}

        class FakeVault:
            def get_raw_key(self, provider: str) -> str | None:
                return store.get(provider)

            def set_key(self, provider: str, val: str) -> dict:
                store[provider] = val
                return {"ok": True}

            def list_masked_keys(self) -> dict:
                return {
                    p: {"configured": p in store, "masked": "••••" if p in store else ""}
                    for p in vault_mod.PROVIDERS
                }

            def get_backend_info(self) -> dict:
                return {"backend": "keyring", "label": "Fake"}

        api = app_main.StudioAPI(vault=FakeVault())  # type: ignore[arg-type]
        self.addCleanup(api.shutdown)

        # 3. URL opener security allowlist
        with patch("main.webbrowser.open") as mock_open:
            self.assertFalse(api.open_external_url("http://dash.cloudflare.com/")["ok"])
            self.assertFalse(api.open_external_url("javascript:alert(1)")["ok"])
            self.assertFalse(api.open_external_url("https://evil.example.com/phish")["ok"])
            mock_open.assert_not_called()
            ok_res = api.open_external_url("https://dash.cloudflare.com/profile/api-tokens")
            self.assertTrue(ok_res["ok"])
            mock_open.assert_called_once()

        # 4. Initial status reports shared_pool
        st0 = api.get_status()
        self.assertEqual(st0["cloudflare_mode"], "shared_pool")
        self.assertFalse(st0["cloudflare_personal"])

        # 5. Format validations reject bad input before touching network
        self.assertEqual(api.connect_cloudflare_wizard("bad", "tok_" + "x" * 24)["error_code"], "ACCOUNT_FORMAT")
        self.assertEqual(api.connect_cloudflare_wizard(sample_acct, "https://example.com")["error_code"], "TOKEN_FORMAT")
        self.assertEqual(api.connect_cloudflare_wizard(sample_acct, "short")["error_code"], "TOKEN_FORMAT")

        def _fake_resp(code: int, payload: dict):
            r = MagicMock()
            r.status_code = code
            r.json.return_value = payload
            return r

        # 6. Valid token + missing Workers AI perm -> fails without saving
        with patch(
            "generators.requests.get",
            side_effect=[
                _fake_resp(200, {"success": True}),
                _fake_resp(403, {"success": False}),
            ],
        ):
            fail_perm = api.connect_cloudflare_wizard(sample_acct, "cfut_" + "a" * 30)
        self.assertFalse(fail_perm["ok"])
        self.assertEqual(fail_perm["error_code"], "ACCOUNT_OR_PERM_ERROR")
        self.assertNotIn("cloudflare", store)

        # 7. Valid token + valid AI check -> saves and switches to personal_direct
        full_url = f"https://dash.cloudflare.com/{sample_acct}/ai/workers-ai"
        with patch(
            "generators.requests.get",
            side_effect=[
                _fake_resp(200, {"success": True}),
                _fake_resp(200, {"success": True, "result": []}),
            ],
        ):
            ok_conn = api.connect_cloudflare_wizard(full_url, "cfut_" + "b" * 30)
        self.assertTrue(ok_conn["ok"], ok_conn)
        self.assertEqual(store["cloudflare"], f"{sample_acct.lower()}:{'cfut_' + 'b' * 30}")
        self.assertEqual(ok_conn["status"]["cloudflare_mode"], "personal_direct")
        self.assertTrue(ok_conn["status"]["cloudflare_personal"])

    def test_youtube_single_scene_rerender_and_reassemble(self) -> None:
        import shutil
        import youtube_session
        import youtube_studio

        img1 = self._make_sample_image("_unittest_yt_s1.png", bg=(20, 35, 65), fg=(234, 90, 28))
        img2 = self._make_sample_image("_unittest_yt_s2.png", bg=(45, 25, 45), fg=(59, 178, 115))
        orig_sessions_dir = youtube_session.YT_SESSIONS_DIR
        youtube_session.YT_SESSIONS_DIR = self._tmp_root / ".projects" / "yt_sessions"
        try:
            res = youtube_studio.render_youtube_video(
                scenes=[
                    {"visual_prompt": "Opening scene", "narration": "", "duration": 4, "motion": "zoom_in", "image_path": str(img1)},
                    {"visual_prompt": "Second scene", "narration": "", "duration": 4, "motion": "pan_right", "image_path": str(img2)},
                ],
                title="unittest_yt_session",
                model_id="local_motion",
                aspect_ratio="16:9",
                resolution="720p",
                voice_id="none",
                ambient_id="none",
                burn_subtitles=False,
                auto_translate=False,
                chain_prev_frame=False,
            )
            self.assertTrue(res["ok"], res)
            out1 = Path(res["abs_path"])
            self._created_files.append(out1)
            sid = res["session_id"]
            self.assertTrue(sid.startswith("yt_"))
            self.assertEqual(len(res["scene_clips"]), 2)
            s0_path_before = res["scene_clips"][0]["clip_path"]
            s1_path_before = res["scene_clips"][1]["clip_path"]
            self.assertEqual(res["scene_clips"][0]["version"], 1)
            self.assertEqual(res["scene_clips"][1]["version"], 1)

            # Regenerate ONLY scene 1 (index 1)
            re_res = youtube_session.rerender_youtube_scene(
                session_id=sid,
                scene_index=1,
                scene_override={"visual_prompt": "Updated second scene", "motion": "zoom_out"},
                new_seed=True,
                auto_reassemble=True,
            )
            self.assertTrue(re_res["ok"], re_res)
            self.assertEqual(re_res["scene_clips"][0]["version"], 1)
            self.assertEqual(re_res["scene_clips"][0]["clip_path"], s0_path_before)
            self.assertEqual(re_res["scene_clips"][1]["version"], 2)
            self.assertNotEqual(re_res["scene_clips"][1]["clip_path"], s1_path_before)
            self.assertTrue(Path(re_res["scene_clips"][1]["clip_path"]).is_file())
            out2 = Path(re_res["video"]["abs_path"])
            self._created_files.append(out2)
            info2 = audio_engine.probe_media_info(out2)
            self.assertTrue(info2["has_audio"])
            self.assertGreater(info2["duration"], 6.0)
        finally:
            shutil.rmtree(youtube_session.YT_SESSIONS_DIR, ignore_errors=True)
            youtube_session.YT_SESSIONS_DIR = orig_sessions_dir

    def test_cloudflare_daily_10_photo_limit(self) -> None:
        for _ in range(10):
            usage_tracker.record_usage("cloudflare", "cloudflare_flux", "generate")
        s = usage_tracker.get_usage_summary()
        self.assertEqual(s["cf_images_today"], 10)
        self.assertEqual(s["cf_images_limit"], 10)
        self.assertEqual(s["cf_images_remaining"], 0)
        allowed, used, lim = usage_tracker.check_cf_free_photo_limit(is_personal=False)
        self.assertFalse(allowed)
        self.assertEqual((used, lim), (10, 10))
        allowed_personal, _, _ = usage_tracker.check_cf_free_photo_limit(is_personal=True)
        self.assertTrue(allowed_personal)

        class EmptyVault:
            def get_raw_key(self, provider: str) -> str | None:
                return None

        blocked = generators.generate_image(
            prompt="minimal matte black desk lamp",
            aspect_ratio="1:1",
            model_id="cloudflare_flux",
            vault=EmptyVault(),  # type: ignore[arg-type]
            auto_translate=False,
        )
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["error_code"], "CF_DAILY_LIMIT")

    def test_timeline_capcut_fx_and_dsp(self) -> None:
        c1 = self._make_sample_video("_unittest_cc1.mp4", bg=(25, 45, 70), duration=2)
        c2 = self._make_sample_video("_unittest_cc2.mp4", bg=(70, 30, 30), duration=2)
        mus = audio_studio.generate_music(engine_id="local_music", ambient_id="lofi_pulse", duration=4)
        self.assertTrue(mus["ok"], mus)
        mus_p = Path(mus["abs_path"])
        self._created_files.append(mus_p)

        res = timeline_studio.render_timeline(
            clips=[
                {
                    "video_path": str(c1),
                    "start_sec": 0,
                    "end_sec": 2,
                    "speed": 1.0,
                    "volume": 1.0,
                    "transition": "fadeblack",
                    "transition_dur": 0.35,
                    "filter_preset": "cinematic",
                    "brightness": 0.05,
                    "contrast": 1.15,
                    "saturation": 1.2,
                    "temperature": 20,
                    "sharpen": 0.5,
                    "vignette": 0.35,
                    "zoom": 1.2,
                    "pan_x": 15,
                    "flip_h": True,
                    "fade_in": 0.2,
                    "fade_out": 0.2,
                    "pitch_semitones": 2,
                    "eq_bass": 4,
                    "eq_mid": -2,
                    "eq_treble": 3,
                    "denoise": True,
                    "voice_enhance": True,
                    "reverb": "room",
                    "pan": -0.25,
                },
                {
                    "video_path": str(c2),
                    "start_sec": 0,
                    "end_sec": 2,
                    "speed": 1.25,
                    "volume": 0.9,
                    "transition": "cut",
                    "filter_preset": "bw",
                    "rotation": 90,
                },
            ],
            captions=[
                {"start_sec": 0.1, "end_sec": 1.0, "text": "Kalın Çerçeve — ÇĞİÖŞÜ", "position": "bottom", "style": "bold_outline", "font_scale": 1.2, "text_color": "#FACC15"},
                {"start_sec": 1.1, "end_sec": 2.0, "text": "Turuncu Etiket", "position": "center", "style": "neon_accent"},
                {"start_sec": 2.1, "end_sec": 3.0, "text": "Minimal Altyazı", "position": "top", "style": "minimal"},
            ],
            audio_cfg={"clip_volume": 0.9, "ambient_id": "cinematic_drone", "music_volume": 0.3, "duck_music": True},
            audio_tracks=[
                {
                    "audio_path": str(mus_p),
                    "start_sec": 0.0,
                    "end_sec": 2.5,
                    "offset_sec": 0.2,
                    "speed": 1.1,
                    "volume": 0.8,
                    "pitch_semitones": -2,
                    "eq_bass": 3,
                    "eq_treble": 2,
                    "reverb": "hall",
                    "pan": 0.3,
                    "fade_in": 0.2,
                    "fade_out": 0.2,
                }
            ],
            aspect_ratio="16:9",
            resolution="720p",
            title="unittest_capcut",
        )
        self.assertTrue(res["ok"], res)
        out_p = Path(res["abs_path"])
        self._created_files.append(out_p)
        info = audio_engine.probe_media_info(out_p)
        self.assertTrue(info["has_audio"])
        self.assertEqual((info["width"], info["height"]), (1280, 720))
        self.assertGreater(info["duration"], 2.4)

    def test_new_video_providers_and_pollinations_key(self) -> None:
        from unittest.mock import MagicMock, patch
        import vault as vault_mod
        import video_providers

        self.assertIn("pollinations", vault_mod.PROVIDERS)
        store: dict[str, str] = {}

        class FakeVault:
            def get_raw_key(self, provider: str) -> str | None:
                return store.get(provider)

        fv = FakeVault()
        models_before = {m["id"]: m for m in video_generators.get_video_models(fv)}  # type: ignore[arg-type]
        for expected in (
            "hf_ltx25_free",
            "hf_hunyuan15_free",
            "hf_minimax_h3_free",
            "hf_wan_free",
            "pol_wan22_fast",
            "pol_happywan",
            "pol_ltx25_fast",
            "pol_seedance_fast",
            "pol_veo31_fast",
        ):
            self.assertIn(expected, models_before)
        self.assertFalse(models_before["pol_wan22_fast"]["enabled"])

        store["pollinations"] = "sk_test_123456"
        models_after = {m["id"]: m for m in video_generators.get_video_models(fv)}  # type: ignore[arg-type]
        self.assertTrue(models_after["pol_wan22_fast"]["enabled"])
        self.assertTrue(models_after["pol_happywan"]["has_audio"])

        # Pollinations video 402 -> BALANCE_EXHAUSTED, 200 -> MP4 bytes
        r402 = MagicMock()
        r402.status_code = 402
        r402.text = '{"error":"insufficient pollen"}'
        r402.headers = {"Content-Type": "application/json"}
        with patch("video_providers.requests.get", return_value=r402):
            with self.assertRaises(generators.APIError) as ctx:
                video_providers.call_pollinations_video(
                    "pol_wan22_fast", "red car", "16:9", 5, "720p", "sk_test_123456"
                )
        self.assertEqual(ctx.exception.code, "BALANCE_EXHAUSTED")

        r200 = MagicMock()
        r200.status_code = 200
        r200.headers = {"Content-Type": "video/mp4"}
        r200.content = b"\x00\x00\x00\x18ftypmp42" + b"x" * 2048
        with patch("video_providers.requests.get", return_value=r200) as mock_get:
            vid = video_providers.call_pollinations_video(
                "pol_happywan", "ocean sunset", "9:16", 5, "720p", "sk_test_123456", generate_audio=True, seed=7
            )
        self.assertGreater(len(vid), 1024)
        called_url = mock_get.call_args.args[0]
        called_kw = mock_get.call_args.kwargs
        self.assertTrue(called_url.startswith("https://gen.pollinations.ai/video/"))
        self.assertEqual(called_kw["headers"]["Authorization"], "Bearer sk_test_123456")
        self.assertEqual(called_kw["params"]["model"], "alibaba/happywan")
        self.assertEqual(called_kw["params"]["audio"], "true")

        # test_provider_connection("pollinations") checks /account/key + /account/balance
        rk = MagicMock(status_code=200)
        rk.json.return_value = {"valid": True}
        rb = MagicMock(status_code=200)
        rb.json.return_value = {"balance": 12.5}
        with patch("generators.requests.get", side_effect=[rk, rb]):
            ok_t = generators.test_provider_connection("pollinations", fv)  # type: ignore[arg-type]
        self.assertTrue(ok_t["ok"])
        self.assertIn("12.50 Pollen", ok_t["message"])

        # Gradio v5 JSON ZeroGPU error extraction -> HF_ZEROGPU_LIMIT
        fake_sse = MagicMock()
        fake_sse.iter_lines.return_value = [
            "event: error",
            'data: {"error": "You have exceeded your ZeroGPU runs limit.", "title": "ZeroGPU quota exceeded"}',
        ]
        with self.assertRaises(generators.RateLimitError) as rctx:
            video_generators._parse_gradio_sse_video(fake_sse, "https://lightricks-ltx-2-5.hf.space")
        self.assertEqual(rctx.exception.code, "HF_ZEROGPU_LIMIT")

    def test_timeline_photo_clips_custom_sizing_and_extracted_audio(self) -> None:
        img = self._make_sample_image("_unittest_tl_photo.png", bg=(18, 42, 72), fg=(56, 189, 248))
        vid_silent = self._make_sample_video("_unittest_tl_silent.mp4", bg=(60, 28, 28), duration=2)
        mus = audio_studio.generate_music(engine_id="local_music", ambient_id="lofi_pulse", duration=3)
        self.assertTrue(mus["ok"], mus)
        mus_p = Path(mus["abs_path"])
        self._created_files.append(mus_p)

        # Build a video WITH real audio track inside outputs/videos/ to simulate extracted video audio
        vid_with_audio = video_generators.VIDEOS_DIR / "_unittest_tl_av.mp4"
        video_generators.VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        self._created_files.append(vid_with_audio)
        audio_engine.mix_audio_into_video(vid_silent, vid_with_audio, music_path=mus_p)
        self.assertTrue(audio_engine.probe_media_info(vid_with_audio)["has_audio"])

        res = timeline_studio.render_timeline(
            clips=[
                {
                    "media_type": "image",
                    "video_path": str(img),
                    "start_sec": 0,
                    "end_sec": 2.0,
                    "fit_mode": "custom",
                    "scale_x": 65,
                    "scale_y": 55,
                    "pos_x": 20,
                    "pos_y": -15,
                    "bg_color": "#0F172A",
                    "opacity": 85,
                    "photo_motion": "zoom_in",
                    "filter_preset": "cinematic",
                    "transition": "dissolve",
                    "transition_dur": 0.3,
                },
                {
                    "video_path": str(vid_with_audio),
                    "start_sec": 0,
                    "end_sec": 2.0,
                    "volume": 0.0,
                    "muted": True,
                    "transition": "cut",
                },
            ],
            audio_tracks=[
                {
                    "audio_path": str(vid_with_audio),
                    "start_sec": 0.0,
                    "end_sec": 2.0,
                    "offset_sec": 0.0,
                    "volume": 1.0,
                    "speed": 1.0,
                },
                {
                    "audio_path": str(vid_silent),
                    "start_sec": 0.0,
                    "end_sec": 2.0,
                    "offset_sec": 1.0,
                    "volume": 1.0,
                    "speed": 1.0,
                },
            ],
            aspect_ratio="16:9",
            resolution="720p",
            title="unittest_photo_ext_audio",
        )
        self.assertTrue(res["ok"], res)
        out_p = Path(res["abs_path"])
        self._created_files.append(out_p)
        info = audio_engine.probe_media_info(out_p)
        self.assertTrue(info["has_audio"])
        self.assertEqual((info["width"], info["height"]), (1280, 720))
        self.assertGreater(info["duration"], 3.0)
        # Silent .mp4 extracted track must be skipped gracefully
        self.assertEqual(res["audio_track_count"], 1)

    def test_timeline_effects_catalog_and_video_photo_transitions(self) -> None:
        import subprocess
        import timeline_effects_catalog as fxcat
        import timeline_fx

        transitions = fxcat.get_timeline_transitions()
        effects = fxcat.get_effect_presets()
        self.assertGreaterEqual(len(transitions), 30)
        self.assertGreaterEqual(len(effects), 16)
        presets = timeline_fx.get_fx_presets()
        self.assertIn("effects", presets)
        self.assertEqual(len(presets["effects"]), len(effects))
        self.assertIn("transition_categories", presets)
        self.assertIn("effect_categories", presets)

        # Verify remaining dynamic/stylized FFmpeg effect filters execute cleanly
        ff = video_generators._get_ffmpeg_exe()
        for fx_id in ("camera_shake", "flash_pulse", "beat_pulse", "breath_vignette", "pixel_art", "sketch_edge", "cyber_neon", "thermal", "negative", "sepia_old", "dream_glow", "soft_vignette", "film_grain"):
            flts = fxcat.build_clip_effect_filters({"effect_preset": fx_id, "effect_intensity": 0.75}, 320, 180, 1.0)
            self.assertTrue(flts, fx_id)
            proc = subprocess.run(
                [ff, "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=0.6", "-vf", ",".join(flts), "-f", "null", "-"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, f"{fx_id} failed: {proc.stderr.decode('utf-8', 'ignore')[-200:]}")

        # End-to-end Video -> Photo -> Video timeline with transitions + effects
        vid1 = self._make_sample_video("_unittest_fx_v1.mp4", bg=(24, 30, 52), duration=2)
        img2 = self._make_sample_image("_unittest_fx_p2.png", bg=(18, 42, 72), fg=(234, 90, 28))
        vid3 = self._make_sample_video("_unittest_fx_v3.mp4", bg=(40, 26, 20), duration=2)
        res = timeline_studio.render_timeline(
            clips=[
                {
                    "video_path": str(vid1),
                    "start_sec": 0,
                    "end_sec": 1.6,
                    "effect_preset": "rgb_split",
                    "effect_intensity": 0.7,
                    "transition": "circleopen",
                    "transition_dur": 0.4,
                },
                {
                    "media_type": "image",
                    "video_path": str(img2),
                    "start_sec": 0,
                    "end_sec": 1.6,
                    "photo_motion": "zoom_in",
                    "effect_preset": "vhs_retro",
                    "effect_intensity": 0.65,
                    "transition": "hblur",
                    "transition_dur": 0.4,
                },
                {
                    "video_path": str(vid3),
                    "start_sec": 0,
                    "end_sec": 1.6,
                    "effect_preset": "letterbox",
                    "effect_intensity": 0.8,
                    "transition": "cut",
                },
            ],
            aspect_ratio="16:9",
            resolution="720p",
            title="unittest_fx_v2p2v",
        )
        self.assertTrue(res["ok"], res)
        out_p = Path(res["abs_path"])
        self._created_files.append(out_p)
        self.assertTrue(out_p.is_file())
        info = audio_engine.probe_media_info(out_p)
        self.assertEqual((info["width"], info["height"]), (1280, 720))
        self.assertGreater(info["duration"], 2.0)

    def test_ui_contracts_and_i18n(self) -> None:
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        pro_js = (ROOT / "ui" / "pro_studio.js").read_text(encoding="utf-8")
        audio_js = (ROOT / "ui" / "audio_studio.js").read_text(encoding="utf-8")
        cf_js = (ROOT / "ui" / "cf_wizard.js").read_text(encoding="utf-8")
        yt_js = (ROOT / "ui" / "youtube_scenes.js").read_text(encoding="utf-8")
        insp_js = (ROOT / "ui" / "timeline_inspector.js").read_text(encoding="utf-8")
        cap_js = (ROOT / "ui" / "timeline_capcut.js").read_text(encoding="utf-8")
        lay_js = (ROOT / "ui" / "timeline_layout.js").read_text(encoding="utf-8")
        dir_js = (ROOT / "ui" / "timeline_direct.js").read_text(encoding="utf-8")
        amix_js = (ROOT / "ui" / "timeline_audio_mix.js").read_text(encoding="utf-8")
        tph_js = (ROOT / "ui" / "timeline_photos.js").read_text(encoding="utf-8")
        tfx_js = (ROOT / "ui" / "timeline_effects.js").read_text(encoding="utf-8")
        sc_js = (ROOT / "ui" / "timeline_shortcuts.js").read_text(encoding="utf-8")

        # 0. Welcome v2, quality disclaimer, removed 3D/Game tabs, and modular layout/direct/shortcuts/photo IDs
        self.assertIn("studio01_welcome_dismissed_v2", html)
        self.assertIn("notice.qualityDesc", html)
        for removed in ('id="tab-3d"', 'id="tab-game"', 'data-tab="3d"', 'data-tab="game"'):
            self.assertNotIn(removed, html)
        for required_id in (
            'id="tl-split-left"',
            'id="tl-split-inspector"',
            'id="tl-split-board"',
            'id="tl-layout-menu"',
            'id="tl-direct-stage"',
            'id="tl-direct-v1"',
            'id="tl-direct-t1"',
            'id="tl-direct-audio"',
            'id="btn-tl-shortcuts"',
            'id="tl-shortcuts-modal"',
            'id="tl-preview-image"',
            'id="btn-tl-bin-photos"',
            'id="tl-photo-bin-body"',
            'id="tl-photo-bin"',
        ):
            self.assertIn(required_id, html)

        # 1. TR / EN i18n parity
        m_tr = re.search(r"tr:\s*\{(.*?)\n\s*\},\s*\n\s*en:\s*\{", html, re.S)
        m_en = re.search(r"en:\s*\{(.*?)\n\s*\},\s*\n\s*\};", html, re.S)
        self.assertIsNotNone(m_tr)
        self.assertIsNotNone(m_en)
        key_re = re.compile(r"^\s*'([^']+)':", re.M)
        tr_keys = set(key_re.findall(m_tr.group(1)))
        en_keys = set(key_re.findall(m_en.group(1)))
        self.assertEqual(tr_keys - en_keys, set(), f"Missing in EN: {tr_keys - en_keys}")
        self.assertEqual(en_keys - tr_keys, set(), f"Missing in TR: {en_keys - tr_keys}")

        # 2. All StudioAPI bridge methods called by JS exist on StudioAPI
        api_methods = {n for n in dir(app_main.StudioAPI) if not n.startswith("_")}
        called_index = set(re.findall(r"state\.api\.([a-zA-Z0-9_]+)\s*\(", html))
        all_called = set(called_index)
        for src in (pro_js, audio_js, cf_js, yt_js, insp_js, cap_js, lay_js, dir_js, amix_js, tph_js, tfx_js, sc_js):
            all_called |= set(re.findall(r"bridge\.([a-zA-Z0-9_]+)\s*\(", src))
        missing_api = all_called - api_methods
        self.assertEqual(missing_api, set(), f"Missing StudioAPI methods: {missing_api}")

        # 3. All static $('id') referenced in HTML and JS files exist in DOM
        dom_ids = set(re.findall(r'\bid="([^"]+)"', html))
        ref_ids = set(re.findall(r"\$\('([^']+)'\)", html))
        for src in (pro_js, audio_js, cf_js, yt_js, insp_js, cap_js, lay_js, dir_js, amix_js, tph_js, tfx_js, sc_js):
            ref_ids |= set(re.findall(r"\$\('([^']+)'\)", src))
        missing_ids = ref_ids - dom_ids
        self.assertEqual(missing_ids, set(), f"Missing DOM IDs: {missing_ids}")

        # 4. Balanced braces/parens in pro_studio.js via real token scanner
        def _strip_js(src: str) -> str:
            out: list[str] = []
            i = 0
            n = len(src)
            while i < n:
                ch = src[i]
                nxt = src[i + 1] if i + 1 < n else ""
                if ch == "/" and nxt == "/":
                    while i < n and src[i] != "\n":
                        i += 1
                    continue
                if ch == "/" and nxt == "*":
                    i += 2
                    while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                        i += 1
                    i += 2
                    continue
                if ch in ("'", '"', "`"):
                    q = ch
                    i += 1
                    while i < n:
                        if src[i] == "\\":
                            i += 2
                            continue
                        if q == "`" and src[i] == "$" and i + 1 < n and src[i + 1] == "{":
                            out.append("${")
                            i += 2
                            # Let inner expression braces balance naturally until closing }
                            depth = 1
                            while i < n and depth > 0:
                                c2 = src[i]
                                if c2 == "{":
                                    depth += 1
                                elif c2 == "}":
                                    depth -= 1
                                out.append(c2)
                                i += 1
                            continue
                        if src[i] == q:
                            i += 1
                            break
                        i += 1
                    continue
                out.append(ch)
                i += 1
            return "".join(out)

        for fname, src in (
            ("pro_studio.js", pro_js),
            ("audio_studio.js", audio_js),
            ("cf_wizard.js", cf_js),
            ("youtube_scenes.js", yt_js),
            ("timeline_inspector.js", insp_js),
            ("timeline_capcut.js", cap_js),
            ("timeline_layout.js", lay_js),
            ("timeline_direct.js", dir_js),
            ("timeline_audio_mix.js", amix_js),
            ("timeline_photos.js", tph_js),
            ("timeline_effects.js", tfx_js),
            ("timeline_shortcuts.js", sc_js),
        ):
            stripped = _strip_js(src)
            self.assertEqual(stripped.count("{"), stripped.count("}"), f"Unbalanced {{}} in {fname}")
            self.assertEqual(stripped.count("("), stripped.count(")"), f"Unbalanced () in {fname}")


if __name__ == "__main__":
    unittest.main()
