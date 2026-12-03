"""Inference for the CNN-LSTM model, used by the FastAPI service. Owner: Person 2.

Contract with api/main.py:
  predict(df: pandas.DataFrame) -> list[{"label": str, "confidence": float}]
  one result per row, in the same order as the input.

df holds raw NSL-KDD records (the 41 columns in data/feature_schema.json). The fitted
preprocessor from data/preprocessor.json turns them into the 122 features the model was
trained on, exactly as in training.

The model is loaded once, when this module is imported. If the model file is missing the
import fails on purpose, so the API falls back to its dummy predictor and /health reports
"model": "dummy" instead of crashing.

Model file: $CNN_LSTM_MODEL, or $MODEL_DIR/cnn_lstm.keras (MODEL_DIR defaults to saved_models/).
On the cloud VM the deploy job downloads it from S3 into saved_models/ before starting.

Quick check from the repo root:
  python models/cnn_lstm/inference.py data/demo_traffic.csv
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.preprocess import load_classes, load_preprocessor  # noqa: E402

MODEL_DIR = Path(os.getenv("MODEL_DIR", str(ROOT / "saved_models")))
MODEL_PATH = Path(os.getenv("CNN_LSTM_MODEL", str(MODEL_DIR / "cnn_lstm.keras")))
BATCH_SIZE = 1024

if not MODEL_PATH.exists():
    raise ImportError(
        f"CNN-LSTM model not found at {MODEL_PATH}. Train it with "
        "`python models/cnn_lstm/train_cnn_lstm.py` or pull it with "
        "`python data/s3_utils.py pull-model cnn_lstm saved_models`."
    )

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import tensorflow as tf  # noqa: E402

PREPROCESSOR = load_preprocessor()
CLASSES = load_classes()
MODEL = tf.keras.models.load_model(MODEL_PATH, compile=False)

_n_inputs = MODEL.input_shape[1]
_n_outputs = MODEL.output_shape[-1]
if _n_inputs != PREPROCESSOR.n_outputs:
    raise ImportError(f"Model expects {_n_inputs} features but the preprocessor makes "
                      f"{PREPROCESSOR.n_outputs}. Retrain the model after re-running preprocessing.")
if _n_outputs != len(CLASSES):
    raise ImportError(f"Model has {_n_outputs} outputs but there are {len(CLASSES)} classes.")

_lock = threading.Lock()  # one prediction at a time per container; Nginx spreads load across replicas


def predict_proba(df: pd.DataFrame) -> np.ndarray:
    """Class probabilities, shape (rows, classes). Columns follow CLASSES."""
    X = PREPROCESSOR.transform(df)
    X = X.reshape(len(X), X.shape[1], 1)
    with _lock:
        return MODEL.predict(X, batch_size=BATCH_SIZE, verbose=0)


def predict(df: pd.DataFrame) -> list[dict]:
    if len(df) == 0:
        return []
    probs = predict_proba(df)
    best = probs.argmax(axis=1)
    return [{"label": CLASSES[i], "confidence": float(probs[row, i])} for row, i in enumerate(best)]


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "demo_traffic.csv")
    frame = pd.read_csv(path)
    results = predict(frame)
    for row, r in enumerate(results[:15]):
        true = f"  (true: {frame['label'].iloc[row]})" if "label" in frame.columns else ""
        print(f"{row:>3}  {r['label']:<7} {r['confidence']:.3f}{true}")
    if "label" in frame.columns:
        correct = sum(r["label"] == t for r, t in zip(results, frame["label"].astype(str)))
        print(f"\n{correct}/{len(frame)} correct on {Path(path).name}")
