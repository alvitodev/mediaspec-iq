"""Build a multi-source, 100% legal video metadata dataset for MediaSpec IQ.

Sources:
1. Internet Archive Public JSON API (archive.org/advancedsearch.php & /metadata/{id})
2. Local ffmpeg + ffprobe controlled encoding sweep across modern codecs (H.264, HEVC 8/10-bit, VP9, AV1)
   Also generates 3-second open-source playback test clips in static/samples/.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLES_DIR = BASE_DIR / "static" / "samples"
DATASET_PATH = DATA_DIR / "media_dataset.csv"

FIELDNAMES = [
    "title",
    "source_origin",
    "content_type",
    "duration_sec",
    "width",
    "height",
    "resolution_label",
    "video_codec",
    "bit_depth",
    "audio_codec",
    "container",
    "size_mb",
    "bitrate_kbps",
]


def resolution_label_from_dims(width: int, height: int) -> str:
    if height >= 2000 or width >= 3800:
        return "2160p"
    if height >= 1000 or width >= 1900:
        return "1080p"
    if height >= 700 or width >= 1200:
        return "720p"
    if height >= 460:
        return "480p"
    return "360p"


def normalize_codec(raw: str) -> str:
    val = (raw or "").strip().lower()
    if any(k in val for k in ("hevc", "h265", "h.265", "x265")):
        return "HEVC"
    if any(k in val for k in ("av1", "av01", "svtav1")):
        return "AV1"
    if "vp9" in val:
        return "VP9"
    if any(k in val for k in ("h264", "h.264", "avc", "x264")):
        return "H.264"
    if any(k in val for k in ("mpeg4", "mpeg-4", "mp4v", "xvid", "divx")):
        return "MPEG4"
    if "vp8" in val:
        return "VP8"
    return raw.upper() if raw else "H.264"


def normalize_audio(raw: str) -> str:
    val = (raw or "").strip().lower()
    if "eac3" in val or "e-ac-3" in val or "ddp" in val:
        return "EAC3"
    if "ac3" in val or "ac-3" in val:
        return "AC3"
    if "opus" in val:
        return "Opus"
    if "flac" in val:
        return "FLAC"
    if "vorbis" in val:
        return "Vorbis"
    if "aac" in val or "mp4a" in val:
        return "AAC"
    if "mp3" in val:
        return "MP3"
    return "AAC"


def fetch_internet_archive_rows(max_items: int = 85, max_rows: int = 420) -> list[dict[str, Any]]:
    """Query public Internet Archive video collections and extract real video file metadata."""
    rows: list[dict[str, Any]] = []
    queries = [
        ("collection:(animationandcartoons) AND mediatype:(movies)", "Animation"),
        ("collection:(opensource_movies) AND mediatype:(movies)", "Live-Action"),
        ("collection:(prelinger) AND mediatype:(movies)", "Live-Action"),
        ("collection:(feature_films) AND mediatype:(movies)", "Live-Action"),
    ]
    session = requests.Session()
    session.headers.update({"User-Agent": "MediaSpecIQ-DatasetBuilder/1.0"})

    seen_ids: set[str] = set()
    candidates: list[tuple[str, str]] = []

    for q, ctype in queries:
        try:
            resp = session.get(
                "https://archive.org/advancedsearch.php",
                params={
                    "q": q,
                    "fl[]": ["identifier", "title"],
                    "rows": max_items // len(queries) + 10,
                    "page": 1,
                    "output": "json",
                },
                timeout=15,
            )
            resp.raise_for_status()
            docs = resp.json().get("response", {}).get("docs", [])
            for d in docs:
                ident = d.get("identifier")
                if ident and ident not in seen_ids:
                    seen_ids.add(ident)
                    candidates.append((ident, ctype))
        except Exception as exc:
            print(f"[IA search warning] {q}: {exc}")

    for ident, ctype in candidates:
        if len(rows) >= max_rows:
            break
        try:
            meta_resp = session.get(f"https://archive.org/metadata/{ident}", timeout=15)
            meta_resp.raise_for_status()
            payload = meta_resp.json()
            item_title = str(payload.get("metadata", {}).get("title") or ident)[:100]
            for f in payload.get("files", []):
                name = str(f.get("name") or "")
                ext = Path(name).suffix.lower().lstrip(".")
                if ext not in {"mp4", "mkv", "webm", "avi", "mov", "ogv"}:
                    continue
                try:
                    size_bytes = int(f.get("size") or 0)
                    dur_sec = float(f.get("length") or 0)
                except (TypeError, ValueError):
                    continue
                if size_bytes <= 100_000 or dur_sec < 10.0:
                    continue

                width = int(float(f.get("width") or 0))
                height = int(float(f.get("height") or 0))
                if width <= 0 or height <= 0:
                    # Fallback common aspect 16:9 if height is hinted in format/name, else skip
                    if "1080" in name:
                        width, height = 1920, 1080
                    elif "720" in name:
                        width, height = 1280, 720
                    elif "480" in name or "512kb" in name.lower():
                        width, height = 640, 480
                    else:
                        continue

                fmt = str(f.get("format") or "")
                vcodec = normalize_codec(fmt or ("vp9" if ext == "webm" else "h264"))
                acodec = "Vorbis" if ext in {"webm", "ogv"} else "AAC"
                size_mb = round(size_bytes / (1024 * 1024), 3)
                bitrate_kbps = round((size_bytes * 8) / (dur_sec * 1000), 2)
                if bitrate_kbps < 40 or bitrate_kbps > 80_000:
                    continue

                rows.append(
                    {
                        "title": f"{item_title} ({Path(name).name[:40]})",
                        "source_origin": "internet_archive",
                        "content_type": ctype,
                        "duration_sec": round(dur_sec, 2),
                        "width": width,
                        "height": height,
                        "resolution_label": resolution_label_from_dims(width, height),
                        "video_codec": vcodec,
                        "bit_depth": 8,
                        "audio_codec": acodec,
                        "container": ext,
                        "size_mb": size_mb,
                        "bitrate_kbps": bitrate_kbps,
                    }
                )
                if len(rows) >= max_rows:
                    break
        except Exception:
            continue

    print(f"[Internet Archive] Collected {len(rows)} real video rows.")
    return rows


def check_ffmpeg_encoders() -> set[str]:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    available = set()
    for enc in ("libx264", "libx265", "libvpx-vp9", "libsvtav1", "aac", "ac3", "libopus", "flac"):
        if enc in res.stdout:
            available.add(enc)
    return available


def probe_file(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    return json.loads(res.stdout)


def run_ffmpeg_sweep_and_samples() -> list[dict[str, Any]]:
    """Run controlled ffmpeg encoding sweep on 4 procedural open clips and build 3-sec sample clips."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("[FFmpeg Sweep] ffmpeg/ffprobe not found in PATH; skipping sweep.")
        return []

    encoders = check_ffmpeg_encoders()
    print(f"[FFmpeg Sweep] Detected encoders: {sorted(encoders)}")
    rows: list[dict[str, Any]] = []
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    sources = [
        ("src_testsrc2", "Live-Action", "testsrc2=size=1920x1080:rate=30"),
        ("src_mandelbrot", "Live-Action", "mandelbrot=size=1920x1080:rate=30"),
        ("src_smptebars", "Animation", "smptebars=size=1920x1080:rate=24"),
        ("src_life", "Animation", "life=size=1280x720:rate=24:ratio=0.15"),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # Generate 3-second browser playback test clips in static/samples/
        sample_specs = [
            ("sample_h264.mp4", "libx264", ["-pix_fmt", "yuv420p", "-crf", "23"], "aac"),
            ("sample_hevc.mp4", "libx265", ["-pix_fmt", "yuv420p", "-crf", "24", "-tag:v", "hvc1"], "aac"),
            ("sample_vp9.webm", "libvpx-vp9", ["-crf", "30", "-b:v", "0"], "libopus"),
        ]
        if "libsvtav1" in encoders:
            sample_specs.append(("sample_av1.mp4", "libsvtav1", ["-crf", "32", "-preset", "8"], "aac"))

        for fname, v_enc, v_args, a_enc in sample_specs:
            if v_enc not in encoders or a_enc not in encoders:
                continue
            out_sample = SAMPLES_DIR / fname
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=3",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-c:v", v_enc, *v_args,
                "-c:a", a_enc, "-b:a", "128k",
                "-movflags", "+faststart",
                str(out_sample),
            ]
            subprocess.run(cmd, check=False)

        # Sweep matrix for ML training data
        profiles: list[tuple[str, str, int, list[str], str, str, str]] = []
        if "libx264" in encoders:
            for res, scale in [("1080p", "1920:1080"), ("720p", "1280:720")]:
                for crf in ("18", "23", "28"):
                    profiles.append(("H.264", "libx264", 8, ["-pix_fmt", "yuv420p", "-crf", crf, "-preset", "veryfast"], "aac", "mp4", scale))
                    if crf == "23" and "ac3" in encoders:
                        profiles.append(("H.264", "libx264", 8, ["-pix_fmt", "yuv420p", "-crf", crf, "-preset", "veryfast"], "ac3", "mkv", scale))
        if "libx265" in encoders:
            for res, scale in [("1080p", "1920:1080"), ("720p", "1280:720")]:
                for crf in ("20", "25", "30"):
                    profiles.append(("HEVC", "libx265", 8, ["-pix_fmt", "yuv420p", "-crf", crf, "-preset", "fast"], "aac", "mp4", scale))
                    profiles.append(("HEVC", "libx265", 10, ["-pix_fmt", "yuv420p10le", "-crf", crf, "-preset", "fast"], "flac" if "flac" in encoders else "aac", "mkv", scale))
        if "libvpx-vp9" in encoders:
            for res, scale in [("1080p", "1920:1080"), ("720p", "1280:720")]:
                for crf in ("24", "32"):
                    profiles.append(("VP9", "libvpx-vp9", 8, ["-crf", crf, "-b:v", "0", "-deadline", "realtime", "-cpu-used", "4"], "libopus", "webm", scale))
        if "libsvtav1" in encoders:
            for res, scale in [("1080p", "1920:1080"), ("720p", "1280:720")]:
                for crf in ("26", "34"):
                    profiles.append(("AV1", "libsvtav1", 10, ["-pix_fmt", "yuv420p10le", "-crf", crf, "-preset", "10"], "libopus" if "libopus" in encoders else "aac", "mkv", scale))

        for src_name, ctype, lavfi_src in sources:
            for idx, (v_label, v_enc, bdepth, v_args, a_enc, cont, scale) in enumerate(profiles):
                if a_enc not in encoders:
                    continue
                out_file = tmp / f"{src_name}_{idx}.{cont}"
                cmd = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"{lavfi_src}:duration=5",
                    "-f", "lavfi", "-i", "sine=frequency=520:duration=5",
                    "-vf", f"scale={scale}",
                    "-c:v", v_enc, *v_args,
                    "-c:a", a_enc,
                    str(out_file),
                ]
                proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
                if proc.returncode != 0 or not out_file.exists():
                    continue
                try:
                    info = probe_file(out_file)
                    fmt = info.get("format", {})
                    v_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
                    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
                    size_bytes = int(fmt.get("size") or out_file.stat().st_size)
                    dur_sec = float(fmt.get("duration") or 5.0)
                    w = int(v_stream.get("width") or 1280)
                    h = int(v_stream.get("height") or 720)
                    bitrate_kbps = round((size_bytes * 8) / (dur_sec * 1000), 2)
                    rows.append(
                        {
                            "title": f"{src_name}_{v_label}_{bdepth}bit_{h}p",
                            "source_origin": "ffmpeg_sweep",
                            "content_type": ctype,
                            "duration_sec": round(dur_sec, 2),
                            "width": w,
                            "height": h,
                            "resolution_label": resolution_label_from_dims(w, h),
                            "video_codec": v_label,
                            "bit_depth": bdepth,
                            "audio_codec": normalize_audio(a_stream.get("codec_name") or a_enc),
                            "container": cont,
                            "size_mb": round(size_bytes / (1024 * 1024), 4),
                            "bitrate_kbps": bitrate_kbps,
                        }
                    )
                except Exception:
                    continue

    print(f"[FFmpeg Sweep] Generated and probed {len(rows)} real encoded rows.")
    return rows


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ia_rows = fetch_internet_archive_rows()
    sweep_rows = run_ffmpeg_sweep_and_samples()
    all_rows = ia_rows + sweep_rows

    if not all_rows:
        raise RuntimeError("No dataset rows collected from any source.")

    with DATASET_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"[Done] Saved {len(all_rows)} total rows to {DATASET_PATH}")


if __name__ == "__main__":
    main()
