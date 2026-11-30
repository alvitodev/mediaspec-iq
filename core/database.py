"""SQLite database initialization and helpers for MediaSpec IQ."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

import config

DEFAULT_PROFILES = [
    {
        "profile_key": "smart_tv_modern",
        "name": "Smart TV Modern 4K HDR (2022+)",
        "category": "TV",
        "video_codecs": ["H.264", "HEVC", "VP9", "AV1"],
        "max_bit_depth": 10,
        "hdr_supported": 1,
        "audio_codecs": ["AAC", "AC3", "EAC3", "FLAC", "MP3", "Opus"],
        "containers": ["mp4", "mkv", "webm"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "TV modern mendukung HEVC 10-bit dan AV1, namun DTS/TrueHD serta subtitle ASS/PGS sering memicu transcoding.",
    },
    {
        "profile_key": "smart_tv_legacy",
        "name": "Smart TV Legacy (2016-2019)",
        "category": "TV",
        "video_codecs": ["H.264", "MPEG4"],
        "max_bit_depth": 8,
        "hdr_supported": 0,
        "audio_codecs": ["AAC", "AC3", "MP3"],
        "containers": ["mp4", "mkv"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "Paling aman menggunakan H.264 8-bit dengan audio AAC atau AC3 dan subtitle eksternal .SRT.",
    },
    {
        "profile_key": "browser_chrome",
        "name": "Web Browser (Chrome / Edge)",
        "category": "Browser",
        "video_codecs": ["H.264", "VP9", "AV1", "HEVC"],
        "max_bit_depth": 10,
        "hdr_supported": 1,
        "audio_codecs": ["AAC", "Opus", "MP3", "FLAC", "Vorbis"],
        "containers": ["mp4", "webm"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "Browser tidak mendukung kontainer MKV atau audio DTS/TrueHD/AC3 secara native.",
    },
    {
        "profile_key": "browser_safari",
        "name": "Web Browser (Safari / iOS)",
        "category": "Browser",
        "video_codecs": ["H.264", "HEVC"],
        "max_bit_depth": 10,
        "hdr_supported": 1,
        "audio_codecs": ["AAC", "AC3", "EAC3", "FLAC", "MP3"],
        "containers": ["mp4", "mov"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "Safari mendukung HEVC (hvc1) dalam kontainer MP4/MOV, tetapi tidak mendukung MKV atau WebM VP9/Opus di versi lama.",
    },
    {
        "profile_key": "plex_web",
        "name": "Plex / Jellyfin Web Client",
        "category": "Media Server",
        "video_codecs": ["H.264", "VP9", "AV1"],
        "max_bit_depth": 8,
        "hdr_supported": 0,
        "audio_codecs": ["AAC", "Opus", "MP3"],
        "containers": ["mp4", "webm"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "Web client Plex/Jellyfin memicu burn-in video transcoding jika menyalakan subtitle ASS atau PGS.",
    },
    {
        "profile_key": "home_theater_avr",
        "name": "Home Theater AVR + Shield / Apple TV",
        "category": "Home Theater",
        "video_codecs": ["H.264", "HEVC", "VP9", "AV1"],
        "max_bit_depth": 10,
        "hdr_supported": 1,
        "audio_codecs": ["AAC", "AC3", "EAC3", "DTS", "TrueHD", "FLAC", "Opus", "PCM"],
        "containers": ["mp4", "mkv", "webm", "mov"],
        "subtitle_formats": ["None", "SRT", "ASS", "PGS", "VobSub"],
        "notes": "Perangkat dedicated home theater mendukung Direct Play hampir semua format lossless dan subtitle.",
    },
    {
        "profile_key": "youtube_upload",
        "name": "YouTube Upload Standard",
        "category": "Platform",
        "video_codecs": ["H.264", "HEVC", "VP9", "AV1"],
        "max_bit_depth": 10,
        "hdr_supported": 1,
        "audio_codecs": ["AAC", "FLAC", "Opus", "PCM"],
        "containers": ["mp4", "mkv", "mov", "webm"],
        "subtitle_formats": ["None", "SRT"],
        "notes": "Rekomendasi resmi YouTube: MP4 + H.264/HEVC + AAC-LC dengan audio terpisah atau -14 LUFS.",
    },
]


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS device_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_key TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                video_codecs TEXT NOT NULL,
                max_bit_depth INTEGER NOT NULL,
                hdr_supported INTEGER NOT NULL,
                audio_codecs TEXT NOT NULL,
                containers TEXT NOT NULL,
                subtitle_formats TEXT NOT NULL,
                notes TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                input_mode TEXT NOT NULL,
                media_title TEXT NOT NULL,
                target_profile TEXT NOT NULL,
                video_codec TEXT NOT NULL,
                bit_depth INTEGER NOT NULL,
                audio_codec TEXT NOT NULL,
                subtitle_format TEXT NOT NULL,
                container TEXT NOT NULL,
                resolution_label TEXT NOT NULL,
                verdict_code TEXT NOT NULL,
                verdict_label TEXT NOT NULL,
                compat_score INTEGER NOT NULL,
                bandwidth_mbps REAL,
                bitrate_kbps REAL,
                ffmpeg_command TEXT NOT NULL,
                ml_cluster TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS media_benchmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                source_origin TEXT NOT NULL,
                content_type TEXT NOT NULL,
                duration_sec REAL NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                resolution_label TEXT NOT NULL,
                video_codec TEXT NOT NULL,
                bit_depth INTEGER NOT NULL,
                audio_codec TEXT NOT NULL,
                container TEXT NOT NULL,
                size_mb REAL NOT NULL,
                bitrate_kbps REAL NOT NULL,
                pca_x REAL,
                pca_y REAL,
                cluster_id INTEGER,
                cluster_label TEXT
            )
            """
        )

        for prof in DEFAULT_PROFILES:
            cur.execute(
                """
                INSERT OR IGNORE INTO device_profiles (
                    profile_key, name, category, video_codecs, max_bit_depth,
                    hdr_supported, audio_codecs, containers, subtitle_formats, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prof["profile_key"],
                    prof["name"],
                    prof["category"],
                    json.dumps(prof["video_codecs"]),
                    prof["max_bit_depth"],
                    prof["hdr_supported"],
                    json.dumps(prof["audio_codecs"]),
                    json.dumps(prof["containers"]),
                    json.dumps(prof["subtitle_formats"]),
                    prof["notes"],
                ),
            )

        if config.BENCHMARKS_CSV.exists():
            df = pd.read_csv(config.BENCHMARKS_CSV)
            count = cur.execute("SELECT COUNT(*) FROM media_benchmarks").fetchone()[0]
            if count != len(df):
                cur.execute("DELETE FROM media_benchmarks")
                cols = [
                    "title", "source_origin", "content_type", "duration_sec", "width", "height",
                    "resolution_label", "video_codec", "bit_depth", "audio_codec", "container",
                    "size_mb", "bitrate_kbps", "pca_x", "pca_y", "cluster_id", "cluster_label",
                ]
                df[cols].to_sql("media_benchmarks", conn, if_exists="append", index=False)

        conn.commit()
    finally:
        conn.close()


def get_device_profiles(db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM device_profiles ORDER BY id ASC").fetchall()
        profiles = []
        for r in rows:
            profiles.append(
                {
                    "profile_key": r["profile_key"],
                    "name": r["name"],
                    "category": r["category"],
                    "video_codecs": json.loads(r["video_codecs"]),
                    "max_bit_depth": r["max_bit_depth"],
                    "hdr_supported": bool(r["hdr_supported"]),
                    "audio_codecs": json.loads(r["audio_codecs"]),
                    "containers": json.loads(r["containers"]),
                    "subtitle_formats": json.loads(r["subtitle_formats"]),
                    "notes": r["notes"],
                }
            )
        return profiles
    finally:
        conn.close()


def get_profile_by_key(profile_key: str, db_path: Path | None = None) -> dict[str, Any] | None:
    for p in get_device_profiles(db_path):
        if p["profile_key"] == profile_key:
            return p
    return None


def save_audit(entry: dict[str, Any], db_path: Path | None = None) -> int:
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO audit_history (
                input_mode, media_title, target_profile, video_codec, bit_depth,
                audio_codec, subtitle_format, container, resolution_label,
                verdict_code, verdict_label, compat_score, bandwidth_mbps,
                bitrate_kbps, ffmpeg_command, ml_cluster
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry.get("input_mode", "manual"),
                entry.get("media_title", "Untitled"),
                entry.get("target_profile", "Browser"),
                entry.get("video_codec", "H.264"),
                int(entry.get("bit_depth", 8)),
                entry.get("audio_codec", "AAC"),
                entry.get("subtitle_format", "None"),
                entry.get("container", "mp4"),
                entry.get("resolution_label", "1080p"),
                entry.get("verdict_code", "DIRECT_PLAY"),
                entry.get("verdict_label", "Direct Play"),
                int(entry.get("compat_score", 100)),
                entry.get("bandwidth_mbps"),
                entry.get("bitrate_kbps"),
                entry.get("ffmpeg_command", ""),
                entry.get("ml_cluster"),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_audit_history(status_filter: str = "ALL", search: str = "", db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        query = "SELECT * FROM audit_history WHERE 1=1"
        params: list[Any] = []
        if status_filter and status_filter != "ALL":
            query += " AND verdict_code = ?"
            params.append(status_filter)
        if search:
            query += " AND (media_title LIKE ? OR target_profile LIKE ? OR video_codec LIKE ?)"
            like = f"%{search}%"
            params.extend([like, like, like])
        query += " ORDER BY id DESC LIMIT 100"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def delete_audit(audit_id: int, db_path: Path | None = None) -> bool:
    conn = get_connection(db_path)
    try:
        cur = conn.execute("DELETE FROM audit_history WHERE id = ?", (audit_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_benchmarks_rows(limit: int = 500, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT title, source_origin, content_type, resolution_label, video_codec, bit_depth, audio_codec, container, size_mb, bitrate_kbps, pca_x, pca_y, cluster_id, cluster_label FROM media_benchmarks LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
