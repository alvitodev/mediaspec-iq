"""Multi-mode media metadata parser: local ffprobe, MediaInfo/.nfo text, filename (guessit/anitopy), ffprobe JSON, and manual."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import anitopy
from guessit import guessit

VIDEO_EXTENSIONS = {".mkv", ".mp4", ".webm", ".mov", ".avi", ".m2ts", ".ts"}
SUBTITLE_RISK_ORDER = {"PGS": 4, "VobSub": 3, "ASS": 2, "SRT": 1, "None": 0}


def normalize_video_codec(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if any(k in val for k in ("hevc", "h265", "h.265", "x265", "hev1", "hvc1")):
        return "HEVC"
    if any(k in val for k in ("av1", "av01", "svtav1")):
        return "AV1"
    if "vp9" in val:
        return "VP9"
    if any(k in val for k in ("h264", "h.264", "avc", "x264")):
        return "H.264"
    if any(k in val for k in ("mpeg4", "mpeg-4", "xvid", "divx", "mp4v")):
        return "MPEG4"
    if "vp8" in val:
        return "VP8"
    return raw.strip().upper() if raw and raw.strip() else "H.264"


def normalize_audio_codec(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if "truehd" in val or "mlp" in val:
        return "TrueHD"
    if "dts" in val:
        return "DTS"
    if "eac3" in val or "e-ac-3" in val or "ddp" in val or "dolby digital plus" in val:
        return "EAC3"
    if "ac3" in val or "ac-3" in val or "dolby digital" in val:
        return "AC3"
    if "flac" in val:
        return "FLAC"
    if "opus" in val:
        return "Opus"
    if "vorbis" in val:
        return "Vorbis"
    if "aac" in val or "mp4a" in val:
        return "AAC"
    if "mp3" in val:
        return "MP3"
    if "pcm" in val or "lpcm" in val:
        return "PCM"
    return raw.strip().upper() if raw and raw.strip() else "AAC"


def normalize_container(raw: str | None) -> str:
    val = (raw or "").strip().lower().lstrip(".")
    if "matroska" in val or val == "mkv":
        return "mkv"
    if "mpeg-4" in val or "mp4" in val or "isom" in val:
        return "mp4"
    if "webm" in val:
        return "webm"
    if "avi" in val:
        return "avi"
    if "mov" in val or "quicktime" in val:
        return "mov"
    if "mpegts" in val or val in {"ts", "m2ts"}:
        return "ts"
    return val or "mp4"


def normalize_subtitle(raw: str | None) -> str:
    val = (raw or "").strip().lower()
    if not val or val in {"none", "tidak ada", "-"}:
        return "None"
    if "pgs" in val or "hdmv" in val:
        return "PGS"
    if "ass" in val or "ssa" in val:
        return "ASS"
    if "vobsub" in val or "dvd_subtitle" in val:
        return "VobSub"
    if "srt" in val or "utf-8" in val or "subrip" in val or "webvtt" in val or "vtt" in val:
        return "SRT"
    return raw.strip().upper()


def _format_channels(channels: int | None, layout: str | None) -> str:
    if layout:
        if "5.1" in layout:
            return "5.1"
        if "7.1" in layout:
            return "7.1"
        if "stereo" in layout.lower():
            return "2.0"
        if "mono" in layout.lower():
            return "1.0"
    if channels == 8:
        return "7.1"
    if channels == 6:
        return "5.1"
    if channels == 2:
        return "2.0"
    if channels == 1:
        return "1.0"
    return f"{channels}ch" if channels else "2.0"


def _parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or "/" not in rate_str:
        return None
    try:
        num, den = rate_str.split("/", 1)
        d = float(den)
        if d <= 0:
            return None
        return round(float(num) / d, 3)
    except (ValueError, ZeroDivisionError):
        return None


def resolution_dims(label: str | None, width: int = 0, height: int = 0) -> tuple[int, int, str]:
    if width > 0 and height > 0:
        if height >= 2000 or width >= 3800:
            return width, height, "2160p"
        if height >= 1000 or width >= 1900:
            return width, height, "1080p"
        if height >= 700 or width >= 1200:
            return width, height, "720p"
        if height >= 460:
            return width, height, "480p"
        return width, height, "360p"

    lbl = (label or "1080p").lower()
    mapping = {
        "2160p": (3840, 2160, "2160p"),
        "4k": (3840, 2160, "2160p"),
        "1080p": (1920, 1080, "1080p"),
        "720p": (1280, 720, "720p"),
        "480p": (854, 480, "480p"),
        "360p": (640, 360, "360p"),
    }
    return mapping.get(lbl, (1920, 1080, "1080p"))


def _parse_size_to_mb(text: str) -> float | None:
    m = re.search(r"([\d.,]+)\s*(GiB|GB|MiB|MB|KiB|KB)", text, re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    unit = m.group(2).lower()
    if unit == "gib":
        return round(val * 1024, 2)
    if unit == "gb":
        return round(val * 953.674, 2)
    if unit in {"mib", "mb"}:
        return round(val, 2)
    if unit in {"kib", "kb"}:
        return round(val / 1024, 3)
    return None


def _parse_duration_to_sec(text: str) -> float | None:
    hms = re.search(r"\b(\d{1,2}):(\d{2}):(\d{2})\b", text)
    if hms:
        return float(int(hms.group(1)) * 3600 + int(hms.group(2)) * 60 + int(hms.group(3)))
    total = 0.0
    matched = False
    for unit_pattern, mult in [(r"(\d+)\s*h", 3600), (r"(\d+)\s*min", 60), (r"(\d+)\s*s\b", 1)]:
        m = re.search(unit_pattern, text, re.IGNORECASE)
        if m:
            total += int(m.group(1)) * mult
            matched = True
    return total if matched and total > 0 else None


def _parse_bitrate_to_kbps(text: str) -> float | None:
    m = re.search(r"([\d\s.,]+)\s*(kb/s|kbps|mb/s|mbps)", text, re.IGNORECASE)
    if not m:
        return None
    raw_num = m.group(1).replace(" ", "").replace(",", ".")
    try:
        val = float(raw_num)
    except ValueError:
        return None
    unit = m.group(2).lower()
    if "mb" in unit:
        return round(val * 1000.0, 2)
    return round(val, 2)


def parse_mediainfo_text(text: str) -> dict[str, Any]:
    """Parse MediaInfo / .nfo text blocks (General, Video, Audio, Text)."""
    sections: dict[str, list[str]] = {"general": [], "video": [], "audio": [], "text": []}
    current = "general"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        low = stripped.lower()
        if low.startswith("general"):
            current = "general"
        elif low.startswith("video"):
            current = "video"
        elif low.startswith("audio"):
            current = "audio"
        elif low.startswith("text") or low.startswith("subtitle"):
            current = "text"
        sections[current].append(stripped)

    gen_blob = "\n".join(sections["general"])
    vid_blob = "\n".join(sections["video"]) or text
    aud_blob = "\n".join(sections["audio"]) or text
    sub_blob = "\n".join(sections["text"])

    title_match = re.search(r"Complete name\s*:\s*(.+)", gen_blob, re.IGNORECASE)
    title = Path(title_match.group(1).strip()).name if title_match else "MediaInfo Input"

    container_match = re.search(r"Format\s*:\s*([^\r\n|]+)", gen_blob, re.IGNORECASE)
    container = normalize_container(container_match.group(1) if container_match else text)

    size_mb = _parse_size_to_mb(gen_blob) or _parse_size_to_mb(text)
    duration_sec = _parse_duration_to_sec(gen_blob) or _parse_duration_to_sec(text)

    vcodec = "H.264"
    for candidate in ("HEVC", "H.265", "x265", "AV1", "VP9", "AVC", "H.264", "x264", "MPEG-4"):
        if re.search(rf"\b{re.escape(candidate)}\b", vid_blob, re.IGNORECASE):
            vcodec = normalize_video_codec(candidate)
            break

    bit_depth = 10 if re.search(r"\b10\s*bits?\b|\b10bit\b", vid_blob, re.IGNORECASE) else 8
    has_dv = bool(re.search(r"Dolby Vision|\bDV\b", vid_blob, re.IGNORECASE))
    has_hdr10 = bool(re.search(r"HDR10|SMPTE ST 2086|PQ|BT\.2020", vid_blob, re.IGNORECASE))
    hdr = has_dv or has_hdr10
    hdr_format = "Dolby Vision + HDR10" if (has_dv and has_hdr10) else ("Dolby Vision" if has_dv else ("HDR10" if has_hdr10 else "SDR"))

    dim_match = re.search(r"(\d{3,4})\s*[x×]\s*(\d{3,4})", vid_blob)
    w_match = re.search(r"Width\s*:\s*([\d\s]+)\s*pixels", vid_blob, re.IGNORECASE)
    h_match = re.search(r"Height\s*:\s*([\d\s]+)\s*pixels", vid_blob, re.IGNORECASE)
    if dim_match:
        w, h = int(dim_match.group(1)), int(dim_match.group(2))
    elif w_match and h_match:
        w = int(w_match.group(1).replace(" ", ""))
        h = int(h_match.group(1).replace(" ", ""))
    else:
        res_hint = re.search(r"\b(2160p|1080p|720p|480p|360p)\b", vid_blob, re.IGNORECASE)
        w, h, _ = resolution_dims(res_hint.group(1) if res_hint else "1080p")
    w, h, res_label = resolution_dims(None, w, h)

    bitrate_kbps = _parse_bitrate_to_kbps(vid_blob) or _parse_bitrate_to_kbps(gen_blob)
    if not bitrate_kbps and size_mb and duration_sec:
        bitrate_kbps = round((size_mb * 8192) / duration_sec, 2)

    acodec = "AAC"
    for candidate in ("TrueHD", "DTS-HD", "DTS", "E-AC-3", "EAC3", "DDP", "AC-3", "AC3", "FLAC", "Opus", "AAC", "MP3"):
        if re.search(rf"\b{re.escape(candidate)}\b", aud_blob, re.IGNORECASE):
            acodec = normalize_audio_codec(candidate)
            break

    has_atmos = bool(re.search(r"Atmos|JOC", aud_blob, re.IGNORECASE))
    ch_match = re.search(r"(\d)\s*channels|5\.1|7\.1|2\.0", aud_blob, re.IGNORECASE)
    audio_channels = "5.1" if (ch_match and ("6" in ch_match.group(0) or "5.1" in ch_match.group(0))) else (
        "7.1" if (ch_match and ("8" in ch_match.group(0) or "7.1" in ch_match.group(0))) else "2.0"
    )
    audio_profile = f"{acodec} + Atmos" if has_atmos else acodec

    subtitle_tracks: list[str] = []
    sub_search = sub_blob or text
    for candidate in ("PGS", "HDMV", "ASS", "SSA", "VobSub", "UTF-8", "SRT", "SubRip", "WebVTT"):
        if re.search(rf"\b{re.escape(candidate)}\b", sub_search, re.IGNORECASE):
            norm = normalize_subtitle(candidate)
            if norm not in subtitle_tracks:
                subtitle_tracks.append(norm)
    subtitle_format = max(subtitle_tracks, key=lambda x: SUBTITLE_RISK_ORDER.get(x, 0)) if subtitle_tracks else "None"

    return {
        "input_mode": "mediainfo",
        "title": title,
        "width": w,
        "height": h,
        "resolution_label": res_label,
        "video_codec": vcodec,
        "video_profile": "Main 10" if bit_depth == 10 else "Main",
        "bit_depth": bit_depth,
        "fps": None,
        "hdr": hdr,
        "hdr_format": hdr_format,
        "dv_profile": 8 if has_dv else None,
        "dv_has_hdr10_fallback": has_hdr10 if has_dv else False,
        "audio_codec": acodec,
        "audio_profile": audio_profile,
        "audio_channels": audio_channels,
        "audio_track_count": 1,
        "subtitle_format": subtitle_format,
        "subtitle_tracks": subtitle_tracks,
        "subtitle_count": len(subtitle_tracks),
        "container": container,
        "duration_sec": duration_sec,
        "size_mb": size_mb,
        "bitrate_kbps": bitrate_kbps,
        "content_type": "Animation" if subtitle_format == "ASS" else "Live-Action",
    }


def parse_filename(filename: str) -> dict[str, Any]:
    """Parse a media filename using guessit and anitopy."""
    clean_name = filename.strip()
    g = dict(guessit(clean_name))
    try:
        a = anitopy.parse(clean_name) or {}
    except Exception:
        a = {}

    title = str(g.get("title") or a.get("anime_title") or Path(clean_name).stem)
    res = str(g.get("screen_size") or a.get("video_resolution") or "1080p")
    w, h, res_label = resolution_dims(res)

    vcodec_raw = g.get("video_codec") or (
        "HEVC" if re.search(r"x265|h\.?265|hevc", clean_name, re.IGNORECASE) else
        "AV1" if re.search(r"\bav1\b", clean_name, re.IGNORECASE) else
        "H.264"
    )
    if isinstance(vcodec_raw, list):
        vcodec_raw = vcodec_raw[0]
    vcodec = normalize_video_codec(str(vcodec_raw))

    has_dv = bool(re.search(r"\bDV\b|Dolby\.?Vision", clean_name, re.IGNORECASE))
    has_hdr = bool(re.search(r"\bHDR\b|HDR10", clean_name, re.IGNORECASE))
    hdr = has_dv or has_hdr
    bit_depth = 10 if (hdr or re.search(r"10[- ]?bit|hi10p", clean_name, re.IGNORECASE)) else 8
    hdr_format = "Dolby Vision + HDR10" if (has_dv and has_hdr) else ("Dolby Vision" if has_dv else ("HDR10" if has_hdr else "SDR"))

    acodec_raw = g.get("audio_codec") or (
        "DTS" if re.search(r"dts", clean_name, re.IGNORECASE) else
        "FLAC" if re.search(r"flac", clean_name, re.IGNORECASE) else
        "EAC3" if re.search(r"ddp|eac3|e-ac-3", clean_name, re.IGNORECASE) else
        "AC3" if re.search(r"\bac3\b|\bdd5\.1\b", clean_name, re.IGNORECASE) else
        "AAC"
    )
    if isinstance(acodec_raw, list):
        acodec_raw = acodec_raw[0]
    acodec = normalize_audio_codec(str(acodec_raw))

    has_atmos = bool(re.search(r"Atmos", clean_name, re.IGNORECASE))
    audio_channels = "7.1" if "7.1" in clean_name else ("5.1" if "5.1" in clean_name else "2.0")
    audio_profile = f"{acodec} + Atmos" if has_atmos else acodec

    container = normalize_container(str(g.get("container") or Path(clean_name).suffix or "mkv"))
    is_anime = bool(a.get("release_group") and re.search(r"^\[.+\]", clean_name))
    subtitle_format = "ASS" if is_anime and container == "mkv" else "None"

    return {
        "input_mode": "filename",
        "title": title,
        "raw_filename": clean_name,
        "release_group": str(g.get("release_group") or a.get("release_group") or "-"),
        "source": str(g.get("source") or "-"),
        "width": w,
        "height": h,
        "resolution_label": res_label,
        "video_codec": vcodec,
        "video_profile": "Main 10" if bit_depth == 10 else "Main",
        "bit_depth": bit_depth,
        "fps": None,
        "hdr": hdr,
        "hdr_format": hdr_format,
        "dv_profile": 8 if has_dv else None,
        "dv_has_hdr10_fallback": has_hdr if has_dv else False,
        "audio_codec": acodec,
        "audio_profile": audio_profile,
        "audio_channels": audio_channels,
        "audio_track_count": 1,
        "subtitle_format": subtitle_format,
        "subtitle_tracks": [subtitle_format] if subtitle_format != "None" else [],
        "subtitle_count": 1 if subtitle_format != "None" else 0,
        "container": container,
        "duration_sec": None,
        "size_mb": None,
        "bitrate_kbps": None,
        "content_type": "Animation" if is_anime else "Live-Action",
    }


def parse_ffprobe_json(raw_json: str, input_mode: str = "ffprobe") -> dict[str, Any]:
    """Parse standard ffprobe JSON output (-show_format -show_streams) with DV/HDR/Atmos/Subtitles."""
    data = json.loads(raw_json)
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    sub_streams = [s for s in streams if s.get("codec_type") == "subtitle"]

    a_stream = audio_streams[0] if audio_streams else {}

    w = int(v_stream.get("width") or 1920)
    h = int(v_stream.get("height") or 1080)
    w, h, res_label = resolution_dims(None, w, h)

    pix_fmt = str(v_stream.get("pix_fmt") or "")
    bit_depth = 10 if "10" in pix_fmt or str(v_stream.get("bits_per_raw_sample") or "") == "10" else 8
    fps = _parse_fps(v_stream.get("avg_frame_rate")) or _parse_fps(v_stream.get("r_frame_rate"))

    # Exact Dolby Vision / HDR detection
    color_transfer = str(v_stream.get("color_transfer") or "").lower()
    side_data = v_stream.get("side_data_list") or []
    dovi = next((sd for sd in side_data if "dovi" in str(sd.get("side_data_type", "")).lower()), None)

    dv_profile = None
    dv_has_hdr10_fallback = False
    if dovi:
        dv_profile = dovi.get("dv_profile")
        bl_compat = dovi.get("dv_bl_signal_compatibility_id")
        el_present = dovi.get("el_present_flag")
        dv_has_hdr10_fallback = (bl_compat == 1) or (color_transfer == "smpte2084")
        hdr = True
        if dv_profile == 7:
            hdr_format = "Dolby Vision Profile 7 FEL (UHD Blu-ray Dual-Layer)" if el_present == 1 else "Dolby Vision Profile 7 (UHD Blu-ray)"
        elif dv_profile == 5 and not dv_has_hdr10_fallback:
            hdr_format = "Dolby Vision Profile 5 (Tanpa Fallback HDR10)"
        elif dv_has_hdr10_fallback:
            hdr_format = f"Dolby Vision Profile {dv_profile or 8}.1 (HDR10 Fallback)"
        else:
            hdr_format = f"Dolby Vision Profile {dv_profile or '?'}"
    elif color_transfer == "smpte2084":
        hdr = True
        hdr_format = "HDR10 (SMPTE2084 / BT.2020)"
    elif color_transfer == "arib-std-b67":
        hdr = True
        hdr_format = "HLG HDR"
    else:
        hdr = False
        hdr_format = "SDR"

    dur_sec = float(fmt.get("duration") or v_stream.get("duration") or 0) or None
    size_bytes = int(fmt.get("size") or 0)
    size_mb = round(size_bytes / (1024 * 1024), 2) if size_bytes > 0 else None

    v_tags = v_stream.get("tags") or {}
    raw_br = fmt.get("bit_rate") or v_stream.get("bit_rate") or v_tags.get("BPS")
    bitrate_kbps = round(float(raw_br) / 1000.0, 2) if raw_br else None
    if not bitrate_kbps and size_mb and dur_sec:
        bitrate_kbps = round((size_mb * 8192) / dur_sec, 2)

    acodec = normalize_audio_codec(str(a_stream.get("codec_name") or "aac"))
    audio_profile = str(a_stream.get("profile") or acodec)
    audio_channels = _format_channels(a_stream.get("channels"), a_stream.get("channel_layout"))

    sub_list: list[str] = []
    for ss in sub_streams:
        norm = normalize_subtitle(str(ss.get("codec_name") or ""))
        if norm != "None" and norm not in sub_list:
            sub_list.append(norm)
    subtitle_format = max(sub_list, key=lambda x: SUBTITLE_RISK_ORDER.get(x, 0)) if sub_list else "None"

    fname = str(fmt.get("filename") or "ffprobe_stream.mkv")
    container = normalize_container(Path(fname).suffix or str(fmt.get("format_name") or "mp4").split(",")[0])

    return {
        "input_mode": input_mode,
        "title": Path(fname).name,
        "width": w,
        "height": h,
        "resolution_label": res_label,
        "video_codec": normalize_video_codec(str(v_stream.get("codec_name") or "h264")),
        "video_profile": str(v_stream.get("profile") or ("Main 10" if bit_depth == 10 else "Main")),
        "bit_depth": bit_depth,
        "fps": fps,
        "hdr": hdr,
        "hdr_format": hdr_format,
        "dv_profile": dv_profile,
        "dv_has_hdr10_fallback": dv_has_hdr10_fallback,
        "audio_codec": acodec,
        "audio_profile": audio_profile,
        "audio_channels": audio_channels,
        "audio_track_count": len(audio_streams),
        "subtitle_format": subtitle_format,
        "subtitle_tracks": sub_list,
        "subtitle_count": len(sub_streams),
        "container": container,
        "duration_sec": round(dur_sec, 2) if dur_sec else None,
        "size_mb": size_mb,
        "bitrate_kbps": bitrate_kbps,
        "content_type": "Animation" if subtitle_format == "ASS" else "Live-Action",
    }


def probe_local_path(path_str: str, max_files: int = 15) -> list[dict[str, Any]]:
    """Run real ffprobe on a local video file or directory of video files."""
    if not shutil.which("ffprobe"):
        raise ValueError("ffprobe tidak ditemukan di PATH sistem. Pastikan FFmpeg sudah terpasang.")

    cleaned = path_str.strip().strip('"').strip("'")
    if not cleaned:
        raise ValueError("Masukkan path berkas atau folder video lokal terlebih dahulu.")

    target = Path(cleaned)
    if not target.exists():
        raise ValueError(f"Path tidak ditemukan: {cleaned}")

    files: list[Path] = []
    if target.is_file():
        if target.suffix.lower() not in VIDEO_EXTENSIONS:
            raise ValueError(f"Ekstensi berkas '{target.suffix}' bukan format video yang didukung.")
        files = [target]
    elif target.is_dir():
        files = sorted(
            [p for p in target.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS],
            key=lambda p: p.name.lower(),
        )[:max_files]
        if not files:
            raise ValueError(f"Tidak ditemukan berkas video di dalam folder: {cleaned}")
    else:
        raise ValueError("Path harus berupa berkas video atau folder.")

    results: list[dict[str, Any]] = []
    for f in files:
        proc = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(f)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            continue
        spec = parse_ffprobe_json(proc.stdout, input_mode="local_file")
        spec["local_path"] = str(f)
        results.append(spec)

    if not results:
        raise ValueError("ffprobe gagal membaca stream video dari path tersebut.")
    return results
