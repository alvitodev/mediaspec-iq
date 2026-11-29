"""End-to-end tests for MediaSpec IQ parsers, compatibility engine, ML service, and Flask routes."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import create_app  # noqa: E402
from core import parser  # noqa: E402


class MediaSpecIQTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    def test_pages_return_200_and_no_em_dash(self) -> None:
        for route in ("/", "/benchmarks", "/simulator", "/history"):
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} failed")
            html = resp.get_data(as_text=True)
            self.assertNotIn("—", html, f"Em dash found in rendered {route}")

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

    def test_parse_filename_and_ffprobe_json(self) -> None:
        fn = parser.parse_filename("Open.Documentary.2024.1080p.BluRay.HEVC.10bit.FLAC.mkv")
        self.assertEqual(fn["video_codec"], "HEVC")
        self.assertEqual(fn["bit_depth"], 10)
        self.assertEqual(fn["audio_codec"], "FLAC")
        self.assertEqual(fn["container"], "mkv")

        probe = json.dumps(
            {
                "format": {"filename": "clip.mp4", "duration": "120.0", "size": "30000000", "bit_rate": "2000000"},
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "pix_fmt": "yuv420p"},
                    {"codec_type": "audio", "codec_name": "aac"},
                ],
            }
        )
        pr = parser.parse_ffprobe_json(probe)
        self.assertEqual(pr["video_codec"], "H.264")
        self.assertEqual(pr["audio_codec"], "AAC")
        self.assertEqual(pr["bit_depth"], 8)

    def test_api_analyze_3_layer_verdicts(self) -> None:
        # 1. Direct Play on Chrome
        r1 = self.client.post(
            "/api/analyze",
            json={
                "mode": "manual",
                "target_profile": "browser_chrome",
                "title": "Test_DirectPlay",
                "resolution_label": "1080p",
                "video_codec": "H.264",
                "bit_depth": 8,
                "audio_codec": "AAC",
                "subtitle_format": "SRT",
                "container": "mp4",
                "duration_min": 30,
                "size_mb": 450,
                "bandwidth_mbps": 25.0,
            },
        )
        self.assertEqual(r1.status_code, 200)
        d1 = r1.get_json()
        self.assertEqual(d1["primary"]["evaluation"]["verdict_code"], "DIRECT_PLAY")

        # 2. Light Fix (audio/sub/remux) on Smart TV Modern
        r2 = self.client.post(
            "/api/analyze",
            json={
                "mode": "manual",
                "target_profile": "smart_tv_modern",
                "title": "Test_LightFix",
                "resolution_label": "1080p",
                "video_codec": "HEVC",
                "bit_depth": 10,
                "audio_codec": "DTS",
                "subtitle_format": "PGS",
                "container": "mkv",
                "duration_min": 90,
                "size_mb": 2500,
                "bandwidth_mbps": 30.0,
            },
        )
        self.assertEqual(r2.status_code, 200)
        d2 = r2.get_json()
        self.assertEqual(d2["primary"]["evaluation"]["verdict_code"], "LIGHT_FIX")
        self.assertIn("-c:v copy", d2["primary"]["evaluation"]["ffmpeg_command"])

        # 3. Full Transcode on Smart TV Legacy
        r3 = self.client.post(
            "/api/analyze",
            json={
                "mode": "manual",
                "target_profile": "smart_tv_legacy",
                "title": "Test_FullTranscode",
                "resolution_label": "1080p",
                "video_codec": "HEVC",
                "bit_depth": 10,
                "audio_codec": "AAC",
                "subtitle_format": "None",
                "container": "mp4",
                "duration_min": 60,
                "size_mb": 1200,
            },
        )
        self.assertEqual(r3.status_code, 200)
        d3 = r3.get_json()
        self.assertEqual(d3["primary"]["evaluation"]["verdict_code"], "FULL_TRANSCODE")

    def test_other_api_endpoints(self) -> None:
        self.assertEqual(self.client.get("/api/profiles").status_code, 200)
        self.assertEqual(self.client.get("/api/local-check").status_code, 200)
        self.assertEqual(self.client.get("/api/benchmarks-data").status_code, 200)
        self.assertEqual(self.client.get("/api/history").status_code, 200)

        sp = self.client.get("/api/speedtest-payload")
        self.assertEqual(sp.status_code, 200)
        self.assertEqual(len(sp.data), 2 * 1024 * 1024)

        pr = self.client.post(
            "/api/predict-size",
            json={"duration_min": 60, "resolution_label": "1080p", "content_type": "Live-Action", "audio_codec": "AAC"},
        )
        self.assertEqual(pr.status_code, 200)
        self.assertEqual(len(pr.get_json()["predictions"]), 4)


if __name__ == "__main__":
    unittest.main()
