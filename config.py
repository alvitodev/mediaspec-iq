"""Configuration settings for MediaSpec IQ Flask application."""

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
