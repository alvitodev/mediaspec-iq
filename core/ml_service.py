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
    row = pd.DataFrame(
        [
            {
                "megapixels": megapixels,
                "bit_depth": int(spec.get("bit_depth") or 8),
                "content_type": str(spec.get("content_type") or "Live-Action"),
                "video_codec": str(spec.get("video_codec") or "H.264"),
                "audio_codec": str(spec.get("audio_codec") or "AAC"),
                "container": str(spec.get("container") or "mp4"),
            }
        ]
    )
    pred_log = float(size_model.predict(row)[0])
    return round(float(np.expm1(pred_log)), 2)


def analyze_ml(spec: dict[str, Any]) -> dict[str, Any]:
    _, cluster_bundle = _load_models()
    pred_kbps = predict_bitrate_kbps(spec)
    actual_kbps = spec.get("bitrate_kbps")
    dur_sec = spec.get("duration_sec")
    actual_mb = spec.get("size_mb")

    expected_mb = None
    expected_range_mb = None
    efficiency_label = "Estimasi Bitrate Saja"

    if pred_kbps and dur_sec and dur_sec > 0:
        expected_mb = round((pred_kbps * float(dur_sec)) / 8192.0, 2)
        expected_range_mb = [round(expected_mb * 0.7, 1), round(expected_mb * 1.35, 1)]
        if actual_mb and actual_mb > 0:
            ratio = float(actual_mb) / expected_mb
            if ratio > 1.45:
                efficiency_label = "Boros / High-Bitrate (Bloated)"
            elif ratio < 0.6:
                efficiency_label = "Sangat Terkompresi (Cek Kualitas)"
            else:
                efficiency_label = "Efisiensi Wajar"

    cluster_label = None
    pca_point = None
    used_kbps = float(actual_kbps or pred_kbps or 2500.0)
    if cluster_bundle is not None:
        w = int(spec.get("width") or 1920)
        h = int(spec.get("height") or 1080)
        megapixels = (w * h) / 1_000_000.0
        bit_depth = int(spec.get("bit_depth") or 8)
        is_modern = 1 if str(spec.get("video_codec")) in {"HEVC", "AV1", "VP9"} else 0
        feats = np.array([[np.log1p(used_kbps), megapixels, bit_depth, is_modern]])
        scaled = cluster_bundle["scaler"].transform(feats)
        cid = int(cluster_bundle["kmeans"].predict(scaled)[0])
        pca_xy = cluster_bundle["pca"].transform(scaled)[0]
        cluster_label = cluster_bundle["cluster_labels"].get(cid, f"Cluster {cid}")
        pca_point = [round(float(pca_xy[0]), 3), round(float(pca_xy[1]), 3)]

    return {
        "predicted_bitrate_kbps": pred_kbps,
        "expected_size_mb": expected_mb,
        "expected_range_mb": expected_range_mb,
        "efficiency_label": efficiency_label,
        "cluster_label": cluster_label,
        "pca_point": pca_point,
    }
