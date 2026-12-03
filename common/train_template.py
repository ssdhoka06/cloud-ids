"""Shared training template for the deep learning models. Owner: Person 2.

A model script only has to define build_model(); this file does the rest the same way for
every model: load the processed data, train with class weights and early stopping, save
the model, plot the training curves, evaluate on the test set and optionally upload to S3.

  from common.train_template import add_common_args, run_training

  def build_model(n_features, n_classes): ...      # returns a compiled Keras model

  parser = add_common_args(argparse.ArgumentParser(), default_epochs=25)
  run_training("cnn_lstm", build_model, parser.parse_args())

Input (data/processed/, written by data/preprocess.py):
  X_train.npy, y_train.npy, X_val.npy, y_val.npy, X_test.npy, y_test.npy
  label_classes.json    class names, list index = integer label
  class_weights.json    smoothed inverse frequency weights for the rare classes
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data" / "processed"
MODEL_DIR = ROOT / "saved_models"
RESULTS_DIR = ROOT / "results"
PLOTS_DIR = RESULTS_DIR / "plots"
SEED = 42
DEMO_CLASSES = ["normal", "dos", "probe", "r2l", "u2r"]


def load_data(demo: bool = False):
    """Returns X_train, y_train, X_val, y_val, X_test, y_test, classes, class_weight.

    demo=True makes small random data with a learnable pattern, for checking that the code
    runs without the real dataset.
    """
    if demo:
        rng = np.random.default_rng(SEED)

        def make(n):
            y = rng.integers(0, len(DEMO_CLASSES), n)
            X = rng.normal(size=(n, 122)).astype("float32")
            X[:, :5] += y[:, None]
            return X, y

        return (*make(4000), *make(1000), *make(1000), list(DEMO_CLASSES), None)

    names = ["X_train", "y_train", "X_val", "y_val", "X_test", "y_test"]
    missing = [n for n in names if not (DATA_DIR / f"{n}.npy").exists()]
    if missing or not (DATA_DIR / "label_classes.json").exists():
        raise SystemExit(
            f"Processed data not found in {DATA_DIR}. Missing: {missing or ['label_classes.json']}.\n"
            "Run `python data/preprocess.py`, or `python data/s3_utils.py pull-data`, or use --demo."
        )
    arrays = [np.load(DATA_DIR / f"{n}.npy", allow_pickle=False) for n in names]
    classes = json.loads((DATA_DIR / "label_classes.json").read_text())
    weights_file = DATA_DIR / "class_weights.json"
    weights = ({int(k): float(v) for k, v in json.loads(weights_file.read_text()).items()}
               if weights_file.exists() else None)
    return (*arrays, classes, weights)


def as_sequence(X: np.ndarray) -> np.ndarray:
    """(n, features) -> (n, features, 1), the input shape for Conv1D and LSTM layers."""
    return X.reshape(len(X), X.shape[1], 1).astype("float32")


def add_common_args(parser: argparse.ArgumentParser, default_epochs: int = 20) -> argparse.ArgumentParser:
    parser.add_argument("--demo", action="store_true", help="use random data for a quick test")
    parser.add_argument("--epochs", type=int, default=default_epochs)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--patience", type=int, default=5, help="early stopping patience (epochs)")
    parser.add_argument("--no-class-weights", action="store_true",
                        help="train without the imbalance weights from class_weights.json")
    parser.add_argument("--upload", action="store_true", help="push the model and results to S3")
    return parser


def run_training(model_name: str, build_model: Callable[[int, int], "object"], args: argparse.Namespace,
                 sequence_input: bool = True) -> dict:
    """Train, save, evaluate and (optionally) upload one model. Returns the test metrics."""
    import tensorflow as tf
    from tensorflow.keras import callbacks

    from common.evaluate import evaluate_model, plot_history

    tf.keras.utils.set_random_seed(SEED)
    name = f"{model_name}_demo" if args.demo else model_name
    for d in (MODEL_DIR, RESULTS_DIR, PLOTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    X_train, y_train, X_val, y_val, X_test, y_test, classes, class_weight = load_data(args.demo)
    n_features = X_train.shape[1]
    if sequence_input:
        X_train, X_val, X_test = (as_sequence(x) for x in (X_train, X_val, X_test))
    if args.no_class_weights:
        class_weight = None
    print(f"Train {X_train.shape}, val {X_val.shape}, test {X_test.shape}, classes {classes}")
    print(f"Class weights: {class_weight}")

    model = build_model(n_features, len(classes))
    model.summary()

    start = time.time()
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=args.epochs,
        batch_size=args.batch_size,
        class_weight=class_weight,
        callbacks=[
            callbacks.EarlyStopping(monitor="val_loss", patience=args.patience, restore_best_weights=True),
            callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2, min_lr=1e-5),
        ],
        verbose=2,
    )
    train_seconds = time.time() - start

    model_path = MODEL_DIR / f"{name}.keras"
    model.save(model_path)
    plot_history(history, name, PLOTS_DIR)

    y_prob = model.predict(X_test, batch_size=1024, verbose=0)
    metrics = evaluate_model(name, y_test, y_prob, classes, train_seconds=train_seconds)
    metrics_short = {k: v for k, v in metrics.items() if k not in ("per_class", "confusion_matrix")}

    print(f"\nSaved model to {model_path}")
    print(f"Parameters: {model.count_params():,}  Best val accuracy: {max(history.history['val_accuracy']):.4f}")
    print(json.dumps(metrics_short, indent=2))

    if args.upload and not args.demo:
        from data.s3_utils import upload_file, upload_model
        prefix = upload_model(model_name, model_path)
        upload_file(RESULTS_DIR / f"results_{name}.json", f"{prefix}/results_{name}.json")
        print(f"Uploaded to s3://<bucket>/{prefix}/ and models/{model_name}/latest/")
    return metrics
