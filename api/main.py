"""FastAPI service for the cloud IDS. Owner: Person 3.

Endpoints
  GET  /health        health check, also returns which container answered
  POST /predict       upload a CSV of traffic records
  POST /predict/json  send a JSON list of traffic records
  GET  /metrics       Prometheus metrics (blocked at Nginx, scraped directly)

Contracts with the rest of the team
  Person 2: models/cnn_lstm/inference.py must define
            predict(df: pandas.DataFrame) -> list[{"label": str, "confidence": float}]
            with one result per row, in the same order.
  Person 1: data/s3_utils.py must define
            log_to_s3(predictions: list[dict], source: str) -> None
  Person 1: data/feature_schema.json lists the input columns, either as
            ["col1", ...], [{"name": "col1", ...}, ...] or {"features": [...]}.
"""
import io
import json
import logging
import os
import socket
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ids-api")

INSTANCE = socket.gethostname()
SCHEMA_PATH = Path(os.getenv("FEATURE_SCHEMA", str(ROOT / "data" / "feature_schema.json")))
MAX_ROWS = int(os.getenv("MAX_ROWS", "10000"))
NORMAL_LABELS = {"normal", "benign"}

try:  # class names from Person 1's preprocessing, same order as the model output
    from data.preprocess import load_classes
    CLASSES = load_classes()
except Exception:
    CLASSES = ["normal", "dos", "probe", "r2l", "u2r"]


def load_schema() -> list[str]:
    """Read the input column list from feature_schema.json. Empty list means no check."""
    try:
        text = SCHEMA_PATH.read_text().strip()
    except FileNotFoundError:
        return []
    if not text:
        return []
    raw = json.loads(text)
    if isinstance(raw, dict):
        raw = raw.get("features", [])
    columns = []
    for item in raw:
        if isinstance(item, str):
            columns.append(item)
        elif isinstance(item, dict) and "name" in item:
            columns.append(item["name"])
    return columns


FEATURES = load_schema()


def _dummy_predict(df: pd.DataFrame) -> list[dict]:
    """Stand-in until Person 2's model is ready. Returns random labels."""
    rng = np.random.default_rng()
    confidences = rng.uniform(0.5, 1.0, len(df))
    labels = rng.choice(CLASSES, size=len(df), p=[0.6, 0.2, 0.1, 0.07, 0.03])
    return [{"label": str(l), "confidence": float(c)} for l, c in zip(labels, confidences)]


# Model priority: Person 2's CNN-LSTM, then Person 4's DNN (real trained network), then random dummy.
try:
    from models.cnn_lstm.inference import predict as model_predict
    MODEL_MODE = "cnn-lstm"
except Exception as exc:  # file empty, model missing, or import error
    log.warning("CNN-LSTM not available (%s). Trying the DNN.", exc)
    try:
        from models.dnn.inference import predict as model_predict
        MODEL_MODE = "dnn"
    except Exception as exc2:
        log.warning("DNN not available (%s). Using dummy predictor.", exc2)
        model_predict = _dummy_predict
        MODEL_MODE = "dummy"

try:
    from data.s3_utils import log_to_s3
except Exception:
    log_to_s3 = None
    log.warning("log_to_s3 not available. Predictions will not be logged to S3.")

PREDICTIONS = Counter("ids_predictions_total", "Predictions made, by label", ["label"])
ATTACKS = Counter("ids_attacks_detected_total", "Records classified as an attack")
INFERENCE_TIME = Histogram("ids_inference_seconds", "Time spent inside the model")

app = FastAPI(title="Cloud IDS API", version="1.0.0")
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


def _safe_log(predictions: list[dict]) -> None:
    try:
        log_to_s3(predictions, source=INSTANCE)
    except Exception as exc:
        log.warning("S3 logging failed: %s", exc)


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        raise HTTPException(status_code=400, detail="No records received.")
    if len(df) > MAX_ROWS:
        raise HTTPException(status_code=413, detail=f"Too many records. Limit is {MAX_ROWS}.")
    if FEATURES:
        missing = [c for c in FEATURES if c not in df.columns]
        if missing:
            raise HTTPException(
                status_code=422,
                detail={"error": "Missing columns", "missing": missing[:20], "missing_count": len(missing)},
            )
        df = df[FEATURES]  # fixed column order, extra columns such as 'label' dropped
    return df


def _run_prediction(df: pd.DataFrame, background: BackgroundTasks) -> dict:
    df = _prepare(df)
    start = time.perf_counter()
    try:
        results = model_predict(df)
    except Exception as exc:
        log.exception("Prediction failed")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}") from exc
    INFERENCE_TIME.observe(time.perf_counter() - start)

    if len(results) != len(df):
        raise HTTPException(status_code=500, detail="Model returned the wrong number of results.")

    predictions = []
    attacks = 0
    for i, r in enumerate(results):
        label = str(r["label"])
        is_attack = label.lower() not in NORMAL_LABELS
        attacks += int(is_attack)
        PREDICTIONS.labels(label=label).inc()
        predictions.append({
            "row": i,
            "label": label,
            "confidence": round(float(r["confidence"]), 4),
            "is_attack": is_attack,
        })
    if attacks:
        ATTACKS.inc(attacks)
    if log_to_s3 is not None:
        background.add_task(_safe_log, predictions)

    return {
        "instance": INSTANCE,
        "model": MODEL_MODE,
        "count": len(predictions),
        "attacks": attacks,
        "predictions": predictions,
    }


@app.get("/")
def root() -> dict:
    return {"service": "Cloud IDS API", "docs": "/docs", "instance": INSTANCE}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "instance": INSTANCE, "model": MODEL_MODE, "features": len(FEATURES)}


@app.post("/predict")
async def predict_csv(background: BackgroundTasks, file: UploadFile = File(...)) -> dict:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Upload a .csv file.")
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {exc}") from exc
    return _run_prediction(df, background)


@app.post("/predict/json")
def predict_json(records: list[dict[str, Any]], background: BackgroundTasks) -> dict:
    return _run_prediction(pd.DataFrame(records), background)


@app.get("/schema")
def schema() -> dict:
    return {"features": FEATURES}


@app.get("/status")
def status() -> dict:
    return {
        "status": "ok",
        "instance": INSTANCE,
        "model": MODEL_MODE,
        "features": len(FEATURES),
        "s3_logging": bool(log_to_s3 is not None and os.getenv("S3_BUCKET")),
        "max_rows": MAX_ROWS,
        "classes": CLASSES,
        "version": app.version,
    }
