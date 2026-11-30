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
from core import parser  # noqa: E402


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

    def test_parse_ffprobe_dolby_vision_atmos_and_subs(self) -> None:
        probe = json.dumps(
            {
                "format": {"filename": "ep01.mkv", "duration": "1708.0", "size": "2400000000", "bit_rate": "11240000"},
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
                            {"side_data_type": "DOVI configuration record", "dv_profile": 8, "dv_bl_signal_compatibility_id": 1}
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
        self.assertIn("Dolby Vision Profile 8.1", pr["hdr_format"])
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

        with patch.dict("os.environ", {"ALLOW_LOCAL_PROBE": "0"}):
            blocked = self.client.post(
                "/api/analyze",
                json={"mode": "local_file", "target_profile": "smart_tv_modern", "content": sample_path},
            )
            self.assertEqual(blocked.status_code, 403)

    def test_api_analyze_3_layer_verdicts(self) -> None:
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
        self.assertEqual(r1.get_json()["primary"]["evaluation"]["verdict_code"], "DIRECT_PLAY")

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
        self.assertEqual(r3.get_json()["primary"]["evaluation"]["verdict_code"], "FULL_TRANSCODE")

    def test_speedtest_and_other_endpoints(self) -> None:
        mock_ping = MagicMock()
        mock_ping.raise_for_status.return_value = None
        mock_dl = MagicMock()
        mock_dl.__enter__.return_value = mock_dl
        mock_dl.raise_for_status.return_value = None
        mock_dl.iter_content.return_value = [b"x" * 500000, b"x" * 500000]

        with patch("app.requests.get", side_effect=[mock_ping, mock_dl]):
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
