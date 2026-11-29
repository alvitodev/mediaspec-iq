"""Flask application entry point for MediaSpec IQ."""

from __future__ import annotations

import os
import platform
import shutil
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

import config
from core import compatibility, database, ml_service, parser


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024
    database.init_db()

    @app.route("/")
    def index():
        profiles = database.get_device_profiles()
        return render_template("index.html", profiles=profiles, active_page="analyzer")

    @app.route("/benchmarks")
    def benchmarks():
        metrics = ml_service.get_model_metrics()
        return render_template("benchmarks.html", metrics=metrics, active_page="benchmarks")

    @app.route("/simulator")
    def simulator():
        profiles = database.get_device_profiles()
        return render_template("simulator.html", profiles=profiles, active_page="simulator")

    @app.route("/history")
    def history():
        return render_template("history.html", active_page="history")

    @app.route("/api/profiles", methods=["GET"])
    def api_profiles():
        return jsonify({"profiles": database.get_device_profiles()})

    @app.route("/api/speedtest-payload", methods=["GET"])
    def api_speedtest_payload():
        # 2 MB deterministic payload for real-time download throughput measurement
        chunk = b"M" * (2 * 1024 * 1024)
        return Response(
            chunk,
            mimetype="application/octet-stream",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Content-Length": str(len(chunk)),
            },
        )

    @app.route("/api/local-check", methods=["GET"])
    def api_local_check():
        ffmpeg_path = shutil.which("ffmpeg")
        ffprobe_path = shutil.which("ffprobe")
        return jsonify(
            {
                "os": f"{platform.system()} {platform.release()}",
                "python_version": platform.python_version(),
                "ffmpeg_installed": bool(ffmpeg_path),
                "ffmpeg_path": ffmpeg_path or "",
                "ffprobe_installed": bool(ffprobe_path),
                "ffprobe_path": ffprobe_path or "",
            }
        )

    @app.route("/api/analyze", methods=["POST"])
    def api_analyze():
        payload = request.get_json(silent=True) or {}
        mode = str(payload.get("mode") or "mediainfo").strip().lower()
        target_key = str(payload.get("target_profile") or "browser_auto").strip()
        browser_caps = payload.get("browser_caps") or {}
        bandwidth_raw = payload.get("bandwidth_mbps")
        bandwidth_mbps = float(bandwidth_raw) if bandwidth_raw not in (None, "", 0, "0") else None

        if target_key == "browser_auto":
            profile = compatibility.build_profile_from_browser_caps(browser_caps)
        else:
            profile = database.get_profile_by_key(target_key)
            if profile is None:
                return jsonify({"error": f"Profil target '{target_key}' tidak ditemukan."}), 400

        specs: list[dict[str, Any]] = []
        try:
            if mode == "mediainfo":
                raw_text = str(payload.get("content") or "").strip()
                if not raw_text:
                    return jsonify({"error": "Teks MediaInfo atau isi berkas .nfo tidak boleh kosong."}), 400
                specs.append(parser.parse_mediainfo_text(raw_text))
            elif mode == "filename":
                raw_text = str(payload.get("content") or "").strip()
                if not raw_text:
                    return jsonify({"error": "Masukkan minimal satu nama berkas video."}), 400
                lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()][:25]
                for ln in lines:
                    sp = parser.parse_filename(ln)
                    if payload.get("duration_min"):
                        sp["duration_sec"] = float(payload["duration_min"]) * 60.0
                    if payload.get("size_mb"):
                        sp["size_mb"] = float(payload["size_mb"])
                    if sp.get("duration_sec") and sp.get("size_mb") and not sp.get("bitrate_kbps"):
                        sp["bitrate_kbps"] = round((sp["size_mb"] * 8192.0) / sp["duration_sec"], 2)
                    specs.append(sp)
            elif mode == "ffprobe":
                raw_json = str(payload.get("content") or "").strip()
                if not raw_json:
                    return jsonify({"error": "Output JSON ffprobe tidak boleh kosong."}), 400
                specs.append(parser.parse_ffprobe_json(raw_json))
            elif mode == "manual":
                res_label = str(payload.get("resolution_label") or "1080p")
                w, h, res_norm = parser.resolution_dims(res_label)
                dur_min = float(payload.get("duration_min") or 45)
                size_mb = float(payload.get("size_mb") or 0) or None
                dur_sec = dur_min * 60.0
                bitrate_kbps = round((size_mb * 8192.0) / dur_sec, 2) if size_mb and dur_sec > 0 else None
                specs.append(
                    {
                        "input_mode": "manual",
                        "title": str(payload.get("title") or f"Simulasi {res_norm}"),
                        "width": w,
                        "height": h,
                        "resolution_label": res_norm,
                        "video_codec": parser.normalize_video_codec(str(payload.get("video_codec") or "H.264")),
                        "bit_depth": int(payload.get("bit_depth") or 8),
                        "hdr": bool(payload.get("hdr")),
                        "audio_codec": parser.normalize_audio_codec(str(payload.get("audio_codec") or "AAC")),
                        "subtitle_format": parser.normalize_subtitle(str(payload.get("subtitle_format") or "None")),
                        "container": parser.normalize_container(str(payload.get("container") or "mp4")),
                        "duration_sec": dur_sec,
                        "size_mb": size_mb,
                        "bitrate_kbps": bitrate_kbps,
                        "content_type": str(payload.get("content_type") or "Live-Action"),
                    }
                )
            else:
                return jsonify({"error": f"Mode input '{mode}' tidak dikenal."}), 400
        except Exception as exc:
            return jsonify({"error": f"Gagal memproses input: {exc}"}), 400

        results: list[dict[str, Any]] = []
        for sp in specs:
            ml_res = ml_service.analyze_ml(sp)
            eval_res = compatibility.evaluate_media(
                sp,
                profile,
                bandwidth_mbps=bandwidth_mbps,
                estimated_bitrate_kbps=ml_res.get("predicted_bitrate_kbps"),
            )
            item = {"spec": sp, "evaluation": eval_res, "ml": ml_res, "profile": profile["name"]}
            results.append(item)

        # Save primary (first) or best-ranked item to SQLite audit_history
        results_sorted = sorted(results, key=lambda r: r["evaluation"]["compat_score"], reverse=True)
        top = results_sorted[0]
        database.save_audit(
            {
                "input_mode": top["spec"].get("input_mode", mode),
                "media_title": top["spec"].get("title", "Untitled"),
                "target_profile": profile["name"],
                "video_codec": top["spec"].get("video_codec", "H.264"),
                "bit_depth": top["spec"].get("bit_depth", 8),
                "audio_codec": top["spec"].get("audio_codec", "AAC"),
                "subtitle_format": top["spec"].get("subtitle_format", "None"),
                "container": top["spec"].get("container", "mp4"),
                "resolution_label": top["spec"].get("resolution_label", "1080p"),
                "verdict_code": top["evaluation"]["verdict_code"],
                "verdict_label": top["evaluation"]["verdict_label"],
                "compat_score": top["evaluation"]["compat_score"],
                "bandwidth_mbps": bandwidth_mbps,
                "bitrate_kbps": top["spec"].get("bitrate_kbps") or top["ml"].get("predicted_bitrate_kbps"),
                "ffmpeg_command": top["evaluation"]["ffmpeg_command"],
                "ml_cluster": top["ml"].get("cluster_label"),
            }
        )

        return jsonify({"primary": top, "items": results_sorted, "is_batch": len(results_sorted) > 1})

    @app.route("/api/predict-size", methods=["POST"])
    def api_predict_size():
        payload = request.get_json(silent=True) or {}
        dur_min = max(1.0, float(payload.get("duration_min") or 60))
        res_label = str(payload.get("resolution_label") or "1080p")
        content_type = str(payload.get("content_type") or "Live-Action")
        audio_codec = parser.normalize_audio_codec(str(payload.get("audio_codec") or "AAC"))
        w, h, _ = parser.resolution_dims(res_label)

        codecs = [
            ("H.264", 8, "mp4"),
            ("HEVC", 10, "mkv"),
            ("VP9", 8, "webm"),
            ("AV1", 10, "mkv"),
        ]
        predictions = []
        for vcodec, bdepth, cont in codecs:
            kbps = ml_service.predict_bitrate_kbps(
                {
                    "width": w,
                    "height": h,
                    "bit_depth": bdepth,
                    "content_type": content_type,
                    "video_codec": vcodec,
                    "audio_codec": audio_codec,
                    "container": cont,
                }
            )
            if kbps is None:
                kbps = 2500.0
            size_mb = round((kbps * (dur_min * 60.0)) / 8192.0, 1)
            predictions.append(
                {
                    "video_codec": vcodec,
                    "bit_depth": bdepth,
                    "bitrate_kbps": round(kbps, 1),
                    "bitrate_mbps": round(kbps / 1000.0, 2),
                    "size_mb": size_mb,
                }
            )
        return jsonify({"predictions": predictions})

    @app.route("/api/benchmarks-data", methods=["GET"])
    def api_benchmarks_data():
        rows = database.get_benchmarks_rows(limit=500)
        metrics = ml_service.get_model_metrics()
        return jsonify({"rows": rows, "metrics": metrics})

    @app.route("/api/history", methods=["GET"])
    def api_history():
        status_filter = request.args.get("status", "ALL")
        search = request.args.get("q", "").strip()
        rows = database.get_audit_history(status_filter=status_filter, search=search)
        return jsonify({"items": rows})

    @app.route("/api/history/<int:audit_id>", methods=["DELETE"])
    def api_delete_history(audit_id: int):
        ok = database.delete_audit(audit_id)
        if not ok:
            return jsonify({"error": "Data riwayat tidak ditemukan."}), 404
        return jsonify({"deleted": True, "id": audit_id})

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
