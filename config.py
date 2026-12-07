"""Configuration settings for MediaSpec IQ Flask application."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
SAMPLES_DIR = BASE_DIR / "static" / "samples"

DB_PATH = INSTANCE_DIR / "mediaspec.db"
BENCHMARKS_CSV = DATA_DIR / "clustered_benchmarks.csv"
RAW_DATASET_CSV = DATA_DIR / "media_dataset.csv"
METRICS_JSON = MODELS_DIR / "model_metrics.json"
SIZE_MODEL_PATH = MODELS_DIR / "size_estimator.pkl"
CLUSTER_MODEL_PATH = MODELS_DIR / "encoding_clusters.pkl"


def load_env() -> None:
    """Load key=value pairs from local .env without overriding existing environment vars."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)


load_env()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
