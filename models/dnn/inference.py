"""Numpy inference for the DNN. Owner: Person 4.

Used by the API as the working model until Person 2's CNN-LSTM is ready
(models/cnn_lstm/inference.py takes priority when it exists). It runs the real trained
network on the real NSL-KDD preprocessing, so predictions are genuine, not random.

Contract (same as the CNN-LSTM):
    predict(df: pandas.DataFrame) -> list[{"label": str, "confidence": float}]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.preprocess import CLASSES, load_preprocessor  # noqa: E402

_W = np.load(Path(__file__).with_name("dnn_weights.npz"))
_PRE = load_preprocessor()


def _forward(x: np.ndarray) -> np.ndarray:
    h = x.astype("float32")
    n_dense = len([k for k in _W.files if k.startswith("dense") and k.endswith("_w")])
    for i in range(n_dense):
        h = h @ _W[f"dense{i}_w"] + _W[f"dense{i}_b"]
        if f"bn{i}_gamma" in _W.files:
            h = (h - _W[f"bn{i}_mean"]) / np.sqrt(_W[f"bn{i}_var"] + float(_W[f"bn{i}_eps"]))
            h = h * _W[f"bn{i}_gamma"] + _W[f"bn{i}_beta"]
        act = str(_W[f"dense{i}_act"])
        if act == "relu":
            h = np.maximum(h, 0.0)
        elif act == "softmax":
            h = np.exp(h - h.max(axis=1, keepdims=True))
            h = h / h.sum(axis=1, keepdims=True)
    return h


def predict(df: pd.DataFrame) -> list[dict]:
    probs = _forward(_PRE.transform(df))
    idx = probs.argmax(axis=1)
    return [{"label": CLASSES[i], "confidence": float(probs[r, i])} for r, i in enumerate(idx)]


def predict_proba(df: pd.DataFrame) -> np.ndarray:
    return _forward(_PRE.transform(df))
