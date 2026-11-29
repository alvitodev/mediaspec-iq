"""3-layer media compatibility evaluator (Codec/HDR, Subtitle Burn-in, Bandwidth) and ffmpeg command generator."""

from __future__ import annotations

from typing import Any


def build_profile_from_browser_caps(browser_caps: dict[str, Any]) -> dict[str, Any]:
    """Build a dynamic device profile from live browser MediaCapabilities scan."""
    video_codecs = ["H.264"]
    max_bit_depth = 8
    for codec_key, label in [("h264", "H.264"), ("hevc", "HEVC"), ("vp9", "VP9"), ("av1", "AV1")]:
        info = browser_caps.get(codec_key, {})
        if info.get("supported") and label not in video_codecs:
            video_codecs.append(label)
        if codec_key in {"hevc", "vp9", "av1"} and info.get("tenBit"):
            max_bit_depth = 10

    audio_codecs = ["AAC", "MP3"]
    for a_key, label in [("opus", "Opus"), ("flac", "FLAC"), ("vorbis", "Vorbis"), ("ac3", "AC3"), ("eac3", "EAC3")]:
        if browser_caps.get("audio", {}).get(a_key):
            audio_codecs.append(label)

    ua = str(browser_caps.get("userAgent") or "").lower()
    is_safari = "safari" in ua and "chrome" not in ua and "edg" not in ua
    containers = ["mp4", "mov"] if is_safari else ["mp4", "webm"]

    return {
        "profile_key": "browser_auto",
        "name": "Perangkat Ini (Auto-Scan Browser)",
        "category": "Live Scan",
        "video_codecs": video_codecs,
        "max_bit_depth": max_bit_depth,
        "hdr_supported": bool(browser_caps.get("hdr")),
        "audio_codecs": audio_codecs,
        "containers": containers,
        "subtitle_formats": ["None", "SRT"],
        "notes": "Profil diukur langsung dari kemampuan decoding browser yang sedang kamu pakai.",
    }


def evaluate_media(
    spec: dict[str, Any],
    profile: dict[str, Any],
    bandwidth_mbps: float | None = None,
    estimated_bitrate_kbps: float | None = None,
) -> dict[str, Any]:
    """Evaluate 3 layers: Codec/HDR/Container, Subtitle Burn-in Risk, and Network Bandwidth Headroom."""
    vcodec = spec.get("video_codec", "H.264")
    bit_depth = int(spec.get("bit_depth", 8))
    hdr = bool(spec.get("hdr", False))
    hdr_format = str(spec.get("hdr_format") or ("HDR10" if hdr else "SDR"))
    dv_profile = spec.get("dv_profile")
    dv_fallback = bool(spec.get("dv_has_hdr10_fallback", False))

    acodec = spec.get("audio_codec", "AAC")
    container = spec.get("container", "mp4")
    sub_fmt = spec.get("subtitle_format", "None")
    title = spec.get("title", "video")

    video_ok = vcodec in profile["video_codecs"] and bit_depth <= int(profile["max_bit_depth"])
    audio_ok = acodec in profile["audio_codecs"]
    container_ok = container in profile["containers"]
    subtitle_ok = sub_fmt in profile["subtitle_formats"]
    hdr_ok = (not hdr) or bool(profile.get("hdr_supported", False))

    # Layer 3: Bandwidth check with 1.35x safety headroom
    effective_kbps = spec.get("bitrate_kbps") or estimated_bitrate_kbps
    video_mbps = round(float(effective_kbps) / 1000.0, 2) if effective_kbps else None
    required_mbps = round(video_mbps * 1.35, 2) if video_mbps else None

    bandwidth_ok = True
    bandwidth_note = "Bandwidth tidak diuji (opsional untuk pemutaran file lokal)."
    if bandwidth_mbps and bandwidth_mbps > 0 and required_mbps:
        if bandwidth_mbps >= required_mbps:
            bandwidth_note = (
                f"Koneksi nyata {bandwidth_mbps:.1f} Mbps mencukupi untuk bitrate {video_mbps:.1f} Mbps "
                f"(margin aman {required_mbps:.1f} Mbps)."
            )
        else:
            bandwidth_ok = False
            bandwidth_note = (
                f"Risiko buffering saat streaming: bitrate {video_mbps:.1f} Mbps membutuhkan minimal "
                f"{required_mbps:.1f} Mbps, sedangkan koneksi kamu {bandwidth_mbps:.1f} Mbps."
            )

    score = 100
    issues: list[str] = []
    if vcodec not in profile["video_codecs"]:
        score -= 45
        issues.append(f"Video codec {vcodec} tidak didukung oleh {profile['name']}.")
    if bit_depth > int(profile["max_bit_depth"]):
        score -= 30
        issues.append(f"Kedalaman warna {bit_depth}-bit melebihi batas {profile['max_bit_depth']}-bit perangkat.")
    if hdr and not hdr_ok:
        if dv_profile == 5 and not dv_fallback:
            score -= 25
            issues.append("Dolby Vision Profile 5 tanpa fallback HDR10 akan tampil ungu/hijau pada layar SDR/non-DV.")
        else:
            score -= 10
            issues.append(f"Konten {hdr_format} pada target SDR berisiko tampil kusam tanpa HDR tone-mapping.")
    if not audio_ok:
        score -= 20
        issues.append(f"Audio {spec.get('audio_profile', acodec)} tidak didukung secara native.")
    if not container_ok:
        score -= 10
        issues.append(f"Kontainer .{container} tidak didukung langsung (perlu remux ke .mp4).")
    if not subtitle_ok:
        score -= 15
        issues.append(f"Subtitle {sub_fmt} berisiko memicu burn-in video transcoding pada server/TV.")
    if not bandwidth_ok:
        score -= 25
        issues.append(bandwidth_note)
    score = max(0, score)

    safe_base = "".join(c if c.isalnum() or c in "-_." else "_" for c in title.rsplit(".", 1)[0])[:40] or "output"
    in_name = spec.get("local_path") or f"input.{container}"
    out_ext = "mp4" if "mp4" in profile["containers"] else profile["containers"][0]

    player_tips: list[str] = []
    if not video_ok or not bandwidth_ok:
        verdict_code = "FULL_TRANSCODE"
        verdict_label = "Full Transcode / Buffering Risk"
        player_tips.append(
            "Putar secara lokal dengan mpv, VLC, atau PotPlayer yang mendukung dekoder lintas codec tanpa beban server."
        )
        if hdr and not hdr_ok:
            player_tips.append("Aktifkan HDR-to-SDR tone-mapping (misalnya mpv --tone-mapping=bt.2446a) agar warna tidak pucat.")
        if not bandwidth_ok and video_mbps:
            target_kbps = max(800, int((bandwidth_mbps / 1.35) * 850))
            ffmpeg_cmd = (
                f'ffmpeg -i "{in_name}" -c:v libx264 -pix_fmt yuv420p -b:v {target_kbps}k '
                f'-maxrate {target_kbps}k -bufsize {target_kbps * 2}k -c:a aac -b:a 192k '
                f'-movflags +faststart "{safe_base}_compat.{out_ext}"'
            )
            ffmpeg_reason = "Video perlu di-encode ulang ke H.264 8-bit dengan batas bitrate sesuai kecepatan jaringan agar tidak buffering."
        else:
            ffmpeg_cmd = (
                f'ffmpeg -i "{in_name}" -c:v libx264 -pix_fmt yuv420p -crf 20 -preset medium '
                f'-c:a aac -b:a 256k -movflags +faststart "{safe_base}_compat.{out_ext}"'
            )
            ffmpeg_reason = "Video perlu dikonversi ke H.264 8-bit dan audio AAC agar kompatibel luas pada perangkat target."
    elif not audio_ok or not container_ok or not subtitle_ok or (hdr and not hdr_ok):
        verdict_code = "LIGHT_FIX"
        verdict_label = "Audio / Remux / Subtitle Fix"
        if not subtitle_ok:
            player_tips.append(
                f"Subtitle {sub_fmt} sering memicu burn-in di TV/Plex. Gunakan subtitle eksternal .SRT atau putar lokal memakai mpv/VLC."
            )
        if not audio_ok or not container_ok:
            player_tips.append(
                "Untuk pemutaran lokal di desktop tanpa konversi, gunakan mpv atau VLC dengan Hardware Decoding aktif (D3D11VA/DXVA2)."
            )
        if hdr and not hdr_ok:
            player_tips.append(f"Layar target bersifat SDR; pastikan player mendukung HDR tone-mapping untuk {hdr_format}.")

        v_flag = "-c:v copy"
        a_flag = "-c:a copy" if audio_ok else "-c:a aac -b:a 256k"
        s_flag = " -sn" if not subtitle_ok else ""
        ffmpeg_cmd = f'ffmpeg -i "{in_name}" {v_flag} {a_flag}{s_flag} -movflags +faststart "{safe_base}_fixed.{out_ext}"'
        ffmpeg_reason = "Video asli TIDAK di-encode ulang (-c:v copy), sehingga kualitas gambar tetap 100% utuh dan proses selesai dalam hitungan detik."
    else:
        verdict_code = "DIRECT_PLAY"
        verdict_label = "Direct Play Ready"
        player_tips.append("File sudah memenuhi seluruh syarat codec, kontainer, HDR, dan subtitle untuk diputar langsung tanpa konversi.")
        ffmpeg_cmd = f"# Tidak diperlukan konversi. File siap Direct Play pada {profile['name']}."
        ffmpeg_reason = "Seluruh stream video, audio, dan kontainer kompatibel langsung."

    return {
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "compat_score": score,
        "checks": {
            "video_ok": video_ok,
            "audio_ok": audio_ok,
            "container_ok": container_ok,
            "subtitle_ok": subtitle_ok,
            "hdr_ok": hdr_ok,
            "bandwidth_ok": bandwidth_ok,
        },
        "video_mbps": video_mbps,
        "required_mbps": required_mbps,
        "bandwidth_note": bandwidth_note,
        "issues": issues,
        "player_tips": player_tips,
        "ffmpeg_command": ffmpeg_cmd,
        "ffmpeg_reason": ffmpeg_reason,
    }
