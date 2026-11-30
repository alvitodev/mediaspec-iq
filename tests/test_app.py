"""End-to-end tests for MediaSpec IQ parsers, compatibility engine, ML service, and Flask routes."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import create_app  # noqa: E402
from core import ml_service, parser  # noqa: E402


class MediaSpecIQTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    def test_pages_return_200_with_svg_icons_and_no_em_dash(self) -> None:
        for route in ("/", "/benchmarks", "/simulator", "/history"):
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} failed")
            html = resp.get_data(as_text=True)
            self.assertIn("<svg", html, f"Expected inline SVG icons on {route}")
            self.assertNotIn("—", html, f"Em dash found in rendered {route}")

        fav = self.client.get("/favicon.ico")
        self.assertEqual(fav.status_code, 204)

    def test_parse_mediainfo_text(self) -> None:
        sample = """
        General
        Complete name : Sample_Doc.mkv
        Format : Matroska
        File size : 3.20 GiB
        Duration : 1 h 45 min

        Video
        Format : HEVC
        Bit depth : 10 bits
        Width : 1 920 pixels
        Height : 1 080 pixels
        Bit rate : 3 850 kb/s

        Audio
        Format : DTS-HD MA

        Text
        Format : PGS
        """
        parsed = parser.parse_mediainfo_text(sample)
        self.assertEqual(parsed["video_codec"], "HEVC")
        self.assertEqual(parsed["bit_depth"], 10)
        self.assertEqual(parsed["audio_codec"], "DTS")
        self.assertEqual(parsed["subtitle_format"], "PGS")
        self.assertEqual(parsed["container"], "mkv")
        self.assertEqual(parsed["resolution_label"], "1080p")
        self.assertAlmostEqual(parsed["duration_sec"], 6300.0)

    def test_parse_ffprobe_dolby_vision_profile7_atmos_and_subs(self) -> None:
        probe = json.dumps(
            {
                "format": {"filename": "uhd_remux.mkv", "duration": "1708.0", "size": "2400000000", "bit_rate": "11240000"},
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "hevc",
                        "profile": "Main 10",
                        "width": 3840,
                        "height": 2160,
                        "pix_fmt": "yuv420p10le",
                        "color_transfer": "smpte2084",
                        "avg_frame_rate": "24000/1001",
                        "side_data_list": [
                            {
                                "side_data_type": "DOVI configuration record",
                                "dv_profile": 7,
                                "el_present_flag": 1,
                                "dv_bl_signal_compatibility_id": 1,
                            }
                        ],
                    },
                    {
                        "codec_type": "audio",
                        "codec_name": "eac3",
                        "profile": "Dolby Digital Plus + Dolby Atmos",
                        "channels": 6,
                        "channel_layout": "5.1(side)",
                    },
                    {"codec_type": "subtitle", "codec_name": "subrip"},
                    {"codec_type": "subtitle", "codec_name": "ass"},
                ],
            }
        )
        pr = parser.parse_ffprobe_json(probe)
        self.assertEqual(pr["video_codec"], "HEVC")
        self.assertEqual(pr["bit_depth"], 10)
        self.assertTrue(pr["hdr"])
        self.assertIn("Profile 7 FEL", pr["hdr_format"])
        self.assertEqual(pr["audio_codec"], "EAC3")
        self.assertIn("Atmos", pr["audio_profile"])
        self.assertEqual(pr["audio_channels"], "5.1")
        self.assertEqual(pr["subtitle_format"], "ASS")
        self.assertEqual(pr["subtitle_tracks"], ["SRT", "ASS"])

    def test_local_file_mode_with_real_sample_clip(self) -> None:
        sample_path = str(BASE_DIR / "static" / "samples" / "sample_hevc.mp4")
        resp = self.client.post(
            "/api/analyze",
            json={"mode": "local_file", "target_profile": "smart_tv_modern", "content": sample_path},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["primary"]["spec"]["video_codec"], "HEVC")
        self.assertEqual(data["primary"]["evaluation"]["verdict_code"], "DIRECT_PLAY")
        self.assertIn("household_matrix", data)
        self.assertGreaterEqual(len(data["household_matrix"]), 6)

        with patch.dict("os.environ", {"ALLOW_LOCAL_PROBE": "0"}):
            blocked = self.client.post(
                "/api/analyze",
                json={"mode": "local_file", "target_profile": "smart_tv_modern", "content": sample_path},
            )
            self.assertEqual(blocked.status_code, 403)

    def test_audio_subtitle_cascade_and_dual_audio_ffmpeg(self) -> None:
        resp = self.client.post(
            "/api/analyze",
            json={
                "mode": "manual",
                "target_profile": "smart_tv_modern",
                "title": "Movie_TrueHD_SRT",
                "resolution_label": "2160p",
                "video_codec": "HEVC",
                "bit_depth": 10,
                "hdr": True,
                "audio_codec": "TrueHD",
                "subtitle_format": "SRT",
                "container": "mkv",
                "duration_min": 120,
                "size_mb": 12000,
            },
        )
        self.assertEqual(resp.status_code, 200)
        primary = resp.get_json()["primary"]
        ev = primary["evaluation"]
        ml = primary["ml"]
        self.assertEqual(ev["verdict_code"], "LIGHT_FIX")
        self.assertTrue(ev["checks"]["cascade_risk"])
        self.assertFalse(ev["checks"]["bandwidth_tested"])
        self.assertIsInstance(ev["plain_summary"], str)
        self.assertTrue(len(ev["plain_summary"]) > 0)
        self.assertIn(ml["efficiency_code"], {"normal", "high", "low", "estimate"})
        self.assertIn("-map 0:v", ev["ffmpeg_dual_audio_command"])
        self.assertIn("-c:a:0 copy", ev["ffmpeg_dual_audio_command"])

    def test_physical_ml_codec_ordering(self) -> None:
        h264_kbps = ml_service.predict_bitrate_kbps(
            {"width": 1920, "height": 1080, "bit_depth": 8, "video_codec": "H.264", "content_type": "Live-Action"}
        )
        hevc_kbps = ml_service.predict_bitrate_kbps(
            {"width": 1920, "height": 1080, "bit_depth": 10, "video_codec": "HEVC", "content_type": "Live-Action"}
        )
        av1_kbps = ml_service.predict_bitrate_kbps(
            {"width": 1920, "height": 1080, "bit_depth": 10, "video_codec": "AV1", "content_type": "Live-Action"}
        )
        self.assertIsNotNone(h264_kbps)
        self.assertIsNotNone(hevc_kbps)
        self.assertIsNotNone(av1_kbps)
        self.assertGreaterEqual(h264_kbps, hevc_kbps)
        self.assertGreater(hevc_kbps, av1_kbps)

    def test_speedtest_and_other_endpoints(self) -> None:
        mock_head = MagicMock()
        mock_head.raise_for_status.return_value = None
        mock_dl = MagicMock()
        mock_dl.__enter__.return_value = mock_dl
        mock_dl.raise_for_status.return_value = None
        mock_dl.iter_content.return_value = [b"x" * 500000, b"x" * 500000]

        with patch("app.requests.head", return_value=mock_head), patch("app.requests.get", return_value=mock_dl):
            sp = self.client.post("/api/speedtest")
            self.assertEqual(sp.status_code, 200)
            body = sp.get_json()
            self.assertEqual(body["provider"], "Cloudflare Edge")
            self.assertGreater(body["download_mbps"], 0)

        self.assertEqual(self.client.get("/api/profiles").status_code, 200)
        self.assertEqual(self.client.get("/api/local-check").status_code, 200)
        self.assertEqual(self.client.get("/api/benchmarks-data").status_code, 200)
        self.assertEqual(self.client.get("/api/history").status_code, 200)

        pr = self.client.post(
            "/api/predict-size",
            json={"duration_min": 60, "resolution_label": "1080p", "content_type": "Live-Action", "audio_codec": "AAC"},
        )
        self.assertEqual(pr.status_code, 200)
        self.assertEqual(len(pr.get_json()["predictions"]), 4)


if __name__ == "__main__":
    unittest.main()
