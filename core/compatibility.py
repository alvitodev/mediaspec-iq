"""3-layer media compatibility evaluator (Codec/DV/HDR, Subtitle Burn-in & Cascade, Bandwidth) and ffmpeg builder."""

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
    """Evaluate 3 layers + Audio/Subtitle Cascade + DV Profile 7 + Dual-Audio ffmpeg builder."""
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

    # Reddit r/PleX & r/jellyfin real-world rule: Audio transcoding + active subtitles often forces video burn-in cascade
    cascade_risk = (
        profile.get("category") in {"TV", "Media Server", "Browser", "Live Scan"}
        and (not audio_ok)
        and sub_fmt != "None"
    )
    dv7_risk = (dv_profile == 7) and profile.get("profile_key") not in {"home_theater_avr"}

    effective_kbps = spec.get("bitrate_kbps") or estimated_bitrate_kbps
    video_mbps = round(float(effective_kbps) / 1000.0, 2) if effective_kbps else None
    required_mbps = round(video_mbps * 1.35, 2) if video_mbps else None

    bandwidth_tested = bool(bandwidth_mbps and bandwidth_mbps > 0 and required_mbps)
    bandwidth_ok = True
    bandwidth_note = "Kecepatan internet belum diuji (tidak masalah jika video diputar langsung dari harddisk atau flashdisk)."
    if bandwidth_tested:
        if bandwidth_mbps >= required_mbps:
            bandwidth_note = (
                f"Kecepatan internet kamu ({bandwidth_mbps:.1f} Mbps) cukup untuk video ini ({video_mbps:.1f} Mbps; "
                f"batas aman {required_mbps:.1f} Mbps)."
            )
        else:
            bandwidth_ok = False
            bandwidth_note = (
                f"Berisiko macet saat streaming: video ini butuh minimal {required_mbps:.1f} Mbps, "
                f"sedangkan internetmu {bandwidth_mbps:.1f} Mbps."
            )

    score = 100
    issues: list[str] = []
    if vcodec not in profile["video_codecs"]:
        score -= 45
        issues.append(f"Format video {vcodec} tidak didukung oleh {profile['name']}.")
    if bit_depth > int(profile["max_bit_depth"]):
        score -= 30
        issues.append(
            f"Warna video {bit_depth}-bit terlalu tinggi (perangkat ini hanya mendukung sampai {profile['max_bit_depth']}-bit)."
        )
    if dv7_risk:
        score -= 10
        issues.append(
            "Dolby Vision Profile 7 (dari Blu-ray 4K) sering gagal sinkron di aplikasi TV atau otomatis turun ke HDR10 biasa di Apple TV dan Jellyfin."
        )
    if hdr and not hdr_ok:
        if dv_profile == 5 and not dv_fallback:
            score -= 25
            issues.append("Dolby Vision Profile 5 tanpa cadangan HDR10 akan membuat warna tampak ungu atau hijau di layar biasa.")
        else:
            score -= 10
            issues.append(
                f"Video {hdr_format} di layar biasa (SDR) berisiko tampak pucat jika aplikasi pemutar tidak punya fitur penyesuaian warna (tone-mapping)."
            )
    if not audio_ok:
        score -= 20
        issues.append(
            f"Suara format {spec.get('audio_profile', acodec)} tidak didukung langsung (bisa tidak keluar suara atau memaksa server mengolah ulang)."
        )
    if not container_ok:
        score -= 10
        issues.append(f"Format file .{container} tidak dibaca langsung oleh perangkat ini (cukup ganti bungkus ke .mp4 dalam hitungan detik).")
    if not subtitle_ok:
        score -= 15
        issues.append(f"Subtitle format {sub_fmt} sering membuat TV atau server kerja keras karena teks harus ditempel ulang ke gambar.")
    if cascade_risk:
        score -= 10
        issues.append(
            f"Efek berantai suara + subtitle: karena suara {acodec} harus diubah saat subtitle {sub_fmt} aktif, server (Plex/Jellyfin) sering ikut mengolah ulang seluruh video dan merusak warna HDR."
        )
    if not bandwidth_ok:
        score -= 25
        issues.append(bandwidth_note)
    score = max(0, score)

    safe_base = "".join(c if c.isalnum() or c in "-_." else "_" for c in title.rsplit(".", 1)[0])[:40] or "output"
    in_name = spec.get("local_path") or f"input.{container}"
    out_ext = "mp4" if "mp4" in profile["containers"] else profile["containers"][0]
    hevc_tag = " -tag:v hvc1" if (vcodec == "HEVC" and out_ext == "mp4") else ""

    category = profile.get("category", "")
    if category == "TV":
        playback_tip = (
            "Putar lewat perangkat tambahan seperti NVIDIA Shield, Apple TV, atau Android TV box "
            "(atau pasang Kodi/Nova Player jika TV mendukung) agar tidak perlu mengubah file."
        )
    elif category == "Media Server":
        playback_tip = (
            "Gunakan aplikasi khusus (Plex Desktop, Jellyfin Media Player, Infuse, atau Kodi) "
            "daripada lewat browser agar video diputar langsung tanpa membebani server."
        )
    elif category == "Platform":
        playback_tip = (
            "YouTube tetap menerima file ini dan akan mengolahnya ulang otomatis, "
            "tapi mengubahnya ke H.264/MP4 lebih dulu membuat proses unggah lebih cepat."
        )
    else:
        playback_tip = "Putar langsung file lokalnya memakai aplikasi VLC, mpv, atau PotPlayer di laptop/PC supaya langsung jalan tanpa ubah file."

    player_tips: list[str] = []
    ffmpeg_dual_audio_cmd = ""

    if not video_ok or not bandwidth_ok:
        verdict_code = "FULL_TRANSCODE"
        verdict_label = "Tidak Cocok / Berisiko Macet"
        player_tips.append(playback_tip)
        if hdr and not hdr_ok:
            player_tips.append(
                f"Aktifkan fitur penyesuaian warna HDR ke SDR (tone-mapping) di aplikasi pemutar agar gambar {hdr_format} tidak tampak pucat."
            )
        if not bandwidth_ok and video_mbps:
            target_kbps = max(800, int((bandwidth_mbps / 1.35) * 850))
            ffmpeg_cmd = (
                f'ffmpeg -i "{in_name}" -c:v libx264 -pix_fmt yuv420p -b:v {target_kbps}k '
                f'-maxrate {target_kbps}k -bufsize {target_kbps * 2}k -c:a aac -b:a 192k '
                f'-movflags +faststart "{safe_base}_compat.{out_ext}"'
            )
            ffmpeg_reason = "Video perlu diubah ke format H.264 dengan ukuran data lebih kecil agar lancar di kecepatan internetmu."
        else:
            ffmpeg_cmd = (
                f'ffmpeg -i "{in_name}" -c:v libx264 -pix_fmt yuv420p -crf 20 -preset medium '
                f'-c:a aac -b:a 256k -movflags +faststart "{safe_base}_compat.{out_ext}"'
            )
            ffmpeg_reason = "Video perlu diubah ke format H.264 dan suara AAC agar bisa diputar di hampir semua TV, HP, dan laptop."
        if not video_ok:
            plain_summary = (
                f"{profile['name']} belum bisa memutar format video ini secara langsung. "
                "Cara termudah: tonton di perangkat lain yang mendukung (lihat tabel di bawah) atau ubah formatnya pakai perintah di bawah."
            )
        else:
            plain_summary = (
                f"Format videonya cocok di {profile['name']}, tapi internetmu ({bandwidth_mbps:.1f} Mbps) "
                f"belum cukup untuk streaming lancar (butuh minimal {required_mbps:.1f} Mbps)."
            )
    elif not audio_ok or not container_ok or not subtitle_ok or (hdr and not hdr_ok) or dv7_risk:
        verdict_code = "LIGHT_FIX"
        verdict_label = "Perlu Penyesuaian Ringan"
        if not subtitle_ok or cascade_risk:
            player_tips.append(f"Ganti subtitle {sub_fmt} ke subtitle teks biasa (.SRT) agar video tidak ikut diolah ulang.")
        if not audio_ok or not container_ok:
            player_tips.append(playback_tip)
        if dv7_risk:
            player_tips.append(
                "Untuk film Blu-ray 4K Dolby Vision Profile 7, putar lewat NVIDIA Shield atau CoreELEC, "
                "atau ubah profilnya ke 8.1 agar warna Dolby Vision tetap keluar."
            )
        elif hdr and not hdr_ok:
            player_tips.append(
                f"Aktifkan fitur penyesuaian warna HDR ke SDR (tone-mapping) di aplikasi pemutar agar gambar {hdr_format} tidak tampak pucat."
            )

        v_flag = f"-c:v copy{hevc_tag}"
        a_flag = "-c:a copy" if audio_ok else "-c:a aac -b:a 256k"
        s_flag = " -sn" if not subtitle_ok else ""
        ffmpeg_cmd = f'ffmpeg -i "{in_name}" {v_flag} {a_flag}{s_flag} -movflags +faststart "{safe_base}_fixed.{out_ext}"'
        ffmpeg_reason = "Gambar video asli TIDAK diubah ulang (-c:v copy), jadi kualitas gambar tetap 100% asli dan prosesnya selesai dalam hitungan detik."
        if dv_profile:
            ffmpeg_reason += " Catatan: saat memindahkan video Dolby Vision dari MKV ke MP4, pastikan memakai FFmpeg versi baru atau tetap gunakan format MKV untuk TV."

        if not audio_ok:
            ffmpeg_dual_audio_cmd = (
                f'ffmpeg -i "{in_name}" -map 0:v -map 0:a:0 -map 0:a:0 -map 0:s? '
                f'-c:v copy -c:a:0 copy -c:a:1 aac -ac:1 2 -b:a:1 256k -c:s copy "{safe_base}_dual_audio.mkv"'
            )

        parts: list[str] = []
        if not audio_ok:
            parts.append("suara")
        if not container_ok:
            parts.append("format file")
        if not subtitle_ok:
            parts.append("subtitle")
        if (hdr and not hdr_ok) or dv7_risk:
            parts.append("warna HDR")
        parts_text = " dan ".join(parts) if parts else "bagian pendukung"
        plain_summary = (
            f"Gambarnya cocok di {profile['name']}, hanya bagian {parts_text} yang perlu disesuaikan ringan "
            "(proses cuma beberapa detik, kualitas gambar tetap utuh)."
        )
    else:
        verdict_code = "DIRECT_PLAY"
        verdict_label = "Langsung Lancar Diputar"
        player_tips.append("File ini sudah cocok sepenuhnya. Tinggal putar langsung tanpa perlu ubah pengaturan apa pun.")
        ffmpeg_cmd = f"# Tidak perlu konversi. File langsung lancar diputar di {profile['name']}."
        ffmpeg_reason = "Tidak perlu diubah. Gambar, suara, dan format file sudah langsung cocok."
        plain_summary = f"Aman. Video ini bisa langsung diputar lancar di {profile['name']} tanpa perlu diubah apa-apa."

    return {
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "plain_summary": plain_summary,
        "compat_score": score,
        "checks": {
            "video_ok": video_ok,
            "audio_ok": audio_ok,
            "container_ok": container_ok,
            "subtitle_ok": subtitle_ok,
            "hdr_ok": hdr_ok,
            "bandwidth_ok": bandwidth_ok,
            "bandwidth_tested": bandwidth_tested,
            "cascade_risk": cascade_risk,
        },
        "video_mbps": video_mbps,
        "required_mbps": required_mbps,
        "bandwidth_note": bandwidth_note,
        "issues": issues,
        "player_tips": player_tips,
        "ffmpeg_command": ffmpeg_cmd,
        "ffmpeg_dual_audio_command": ffmpeg_dual_audio_cmd,
        "ffmpeg_reason": ffmpeg_reason,
    }


def evaluate_household_matrix(
    spec: dict[str, Any],
    all_profiles: list[dict[str, Any]],
    bandwidth_mbps: float | None = None,
    estimated_bitrate_kbps: float | None = None,
) -> list[dict[str, Any]]:
    """Evaluate a media file across every profile in the household at once."""
    matrix = []
    for prof in all_profiles:
        ev = evaluate_media(
            spec,
            prof,
            bandwidth_mbps=bandwidth_mbps,
            estimated_bitrate_kbps=estimated_bitrate_kbps,
        )
        matrix.append(
            {
                "profile_key": prof["profile_key"],
                "profile_name": prof["name"],
                "category": prof["category"],
                "verdict_code": ev["verdict_code"],
                "verdict_label": ev["verdict_label"],
                "compat_score": ev["compat_score"],
                "main_issue": ev["issues"][0] if ev["issues"] else "Langsung lancar diputar tanpa perlu diubah.",
            }
        )
    return matrix
