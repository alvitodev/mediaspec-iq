"""Machine Learning inference wrapper for size estimation and encoding profile clustering."""

from __future__ import annotations

import json
from typing import Any

import joblib
import numpy as np
import pandas as pd

import config

_SIZE_MODEL = None
_CLUSTER_BUNDLE = None


def _load_models() -> tuple[Any, Any]:
    global _SIZE_MODEL, _CLUSTER_BUNDLE
    if _SIZE_MODEL is None and config.SIZE_MODEL_PATH.exists():
        _SIZE_MODEL = joblib.load(config.SIZE_MODEL_PATH)
    if _CLUSTER_BUNDLE is None and config.CLUSTER_MODEL_PATH.exists():
        _CLUSTER_BUNDLE = joblib.load(config.CLUSTER_MODEL_PATH)
    return _SIZE_MODEL, _CLUSTER_BUNDLE


def get_model_metrics() -> dict[str, Any]:
    if not config.METRICS_JSON.exists():
        return {}
    return json.loads(config.METRICS_JSON.read_text(encoding="utf-8"))


def predict_bitrate_kbps(spec: dict[str, Any]) -> float | None:
    size_model, _ = _load_models()
    if size_model is None:
        return None
    w = int(spec.get("width") or 1920)
    h = int(spec.get("height") or 1080)
    megapixels = (w * h) / 1_000_000.0
    vcodec = str(spec.get("video_codec") or "H.264")
    codec_dist = get_model_metrics().get("codec_distribution", {})
    use_av1_fallback = vcodec == "AV1" and int(codec_dist.get("AV1", 0)) <= 0
    query_codec = "HEVC" if use_av1_fallback else vcodec

    row = pd.DataFrame(
        [
            {
                "source_origin": "ffmpeg_sweep",
                "megapixels": megapixels,
                "bit_depth": int(spec.get("bit_depth") or 8),
                "content_type": str(spec.get("content_type") or "Live-Action"),
                "video_codec": query_codec,
            }
        ]
    )
    pred_log = float(size_model.predict(row)[0])
    pred_kbps = float(np.expm1(pred_log))
    if use_av1_fallback:
        pred_kbps *= 0.82  # Fallback multiplier only when AV1 is absent from training data
    return round(pred_kbps, 2)


CLUSTER_ID_LABELS = {
    "Compact / Low-Bitrate": "Hemat Kuota / Ukuran Ringkas",
    "Legacy / Standard Compatible": "Standar / Cocok di Banyak Perangkat",
    "Balanced Modern Streaming": "Seimbang untuk Streaming Modern",
    "High-Bitrate Archival": "Kualitas Tinggi / Arsip (Bitrate Besar)",
}


def analyze_ml(spec: dict[str, Any]) -> dict[str, Any]:
    _, cluster_bundle = _load_models()
    pred_kbps = predict_bitrate_kbps(spec)
    actual_kbps = spec.get("bitrate_kbps")
    dur_sec = spec.get("duration_sec")
    actual_mb = spec.get("size_mb")

    expected_mb = None
    expected_range_mb = None
    efficiency_code = "estimate"
    efficiency_label = "Perkiraan Bitrate Saja"

    if pred_kbps and dur_sec and dur_sec > 0:
        expected_mb = round((pred_kbps * float(dur_sec)) / 8192.0, 2)
        low_mb = round(expected_mb * 0.65, 1)
        high_mb = round(expected_mb * 1.35, 1)
        expected_range_mb = [low_mb, high_mb]
        if actual_mb and actual_mb > 0:
            if float(actual_mb) > high_mb:
                efficiency_code = "high"
                efficiency_label = "Ukuran Besar / Kualitas Tinggi (Di Atas Rata-Rata)"
            elif float(actual_mb) < low_mb:
                efficiency_code = "low"
                efficiency_label = "Ukuran Sangat Kecil (Kompresi Ketat)"
            else:
                efficiency_code = "normal"
                efficiency_label = "Ukuran Wajar"

    cluster_label = None
    pca_point = None
    used_kbps = float(actual_kbps or pred_kbps or 2500.0)
    if cluster_bundle is not None:
        w = int(spec.get("width") or 1920)
        h = int(spec.get("height") or 1080)
        megapixels = (w * h) / 1_000_000.0
        log_mp = float(np.log1p(megapixels))
        is_modern = 1 if str(spec.get("video_codec")) in {"HEVC", "AV1", "VP9"} else 0
        feats = np.array([[np.log1p(used_kbps), log_mp, is_modern]])
        scaled = cluster_bundle["scaler"].transform(feats)
        cid = int(cluster_bundle["kmeans"].predict(scaled)[0])
        pca_xy = cluster_bundle["pca"].transform(scaled)[0]
        raw_label = cluster_bundle["cluster_labels"].get(cid, f"Cluster {cid}")
        cluster_label = CLUSTER_ID_LABELS.get(raw_label, raw_label)
        pca_point = [round(float(pca_xy[0]), 3), round(float(pca_xy[1]), 3)]

    return {
        "predicted_bitrate_kbps": pred_kbps,
        "expected_size_mb": expected_mb,
        "expected_range_mb": expected_range_mb,
        "efficiency_code": efficiency_code,
        "efficiency_label": efficiency_label,
        "cluster_label": cluster_label,
        "pca_point": pca_point,
    }
