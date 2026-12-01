"""Standalone LSTM for the cloud IDS. Owner: Person 3.

Input from Person 1 (data/processed/):
  X_train.npy, y_train.npy, X_val.npy, y_val.npy, X_test.npy, y_test.npy
  label_classes.json   list of class names, where list index = encoded label

Usage
  python models/lstm/train_lstm.py --demo --epochs 3   # random data, quick test
  python models/lstm/train_lstm.py                     # real data

Output
  saved_models/lstm.keras
  results/results_lstm.json      (used by Person 4 for the comparison chart)
  results/plots/lstm_*.png
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data" / "processed"
MODEL_DIR = ROOT / "saved_models"
RESULTS_DIR = ROOT / "results"
PLOTS_DIR = RESULTS_DIR / "plots"


def load_data(demo: bool):
    if demo:
        rng = np.random.default_rng(42)
        n_features = 41
        classes = ["normal", "dos", "probe", "r2l", "u2r"]

        def make(n):
            y = rng.integers(0, len(classes), n)
            X = rng.normal(size=(n, n_features)).astype("float32")
            X[:, :5] += y[:, None]  # give the random data a learnable pattern
            return X, y

        return (*make(4000), *make(1000), *make(1000), classes)

    names = ["X_train", "y_train", "X_val", "y_val", "X_test", "y_test"]
    missing = [n for n in names if not (DATA_DIR / f"{n}.npy").exists()]
    if missing or not (DATA_DIR / "label_classes.json").exists():
        raise SystemExit(
            f"Processed data not found in {DATA_DIR}. Missing: {missing or ['label_classes.json']}.\n"
            "Ask Person 1 for the processed files, or run with --demo."
        )
    arrays = [np.load(DATA_DIR / f"{n}.npy", allow_pickle=False) for n in names]
    classes = json.loads((DATA_DIR / "label_classes.json").read_text())
    return (*arrays, classes)


def build_model(n_features: int, n_classes: int):
    from tensorflow.keras import layers, models, optimizers

    # Each record is treated as a sequence of n_features steps with 1 value each,
    # so the LSTM reads the features in order and learns dependencies between them.
    model = models.Sequential([
        layers.Input(shape=(n_features, 1)),
        layers.LSTM(64, return_sequences=True),
        layers.Dropout(0.3),
        layers.LSTM(32),
        layers.Dropout(0.3),
        layers.Dense(32, activation="relu"),
        layers.Dense(n_classes, activation="softmax"),
    ], name="lstm_ids")
    model.compile(
        optimizer=optimizers.Adam(learning_rate=1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def evaluate_local(model_name, y_true, y_prob, class_names, train_seconds):
    """Used only until Person 2's common/evaluate.py is ready."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,
                                 confusion_matrix, precision_recall_fscore_support, roc_auc_score)

    y_pred = y_prob.argmax(axis=1)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0)
    try:
        if y_prob.shape[1] == 2:
            auc = roc_auc_score(y_true, y_prob[:, 1])
        else:
            auc = roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted",
                                labels=list(range(y_prob.shape[1])))
    except ValueError:
        auc = None  # happens if a class is missing from the test set

    metrics = {
        "model": model_name,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1_score": round(float(f1), 4),
        "roc_auc": None if auc is None else round(float(auc), 4),
        "train_seconds": round(train_seconds, 1),
        "test_samples": int(len(y_true)),
    }

    labels = list(range(len(class_names)))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(cm, display_labels=class_names).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(f"Confusion matrix: {model_name.upper()}")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"{model_name}_confusion_matrix.png", dpi=150)
    plt.close(fig)

    print(classification_report(y_true, y_pred, labels=labels, target_names=class_names, zero_division=0))
    (RESULTS_DIR / f"results_{model_name}.json").write_text(json.dumps(metrics, indent=2))
    return metrics


def plot_history(history, model_name):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, key in zip(axes, ["accuracy", "loss"]):
        ax.plot(history.history[key], label="train")
        ax.plot(history.history[f"val_{key}"], label="validation")
        ax.set_title(f"{model_name.upper()} {key}")
        ax.set_xlabel("epoch")
        ax.legend()
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"{model_name}_training_curves.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Train the standalone LSTM IDS model")
    parser.add_argument("--demo", action="store_true", help="use random data for a quick test")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=256)
    args = parser.parse_args()

    import tensorflow as tf
    from tensorflow.keras import callbacks

    tf.random.set_seed(42)
    model_name = "lstm_demo" if args.demo else "lstm"
    for d in (MODEL_DIR, RESULTS_DIR, PLOTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    X_train, y_train, X_val, y_val, X_test, y_test, classes = load_data(args.demo)
    n_features = X_train.shape[1]
    X_train, X_val, X_test = (x.reshape(-1, n_features, 1).astype("float32") for x in (X_train, X_val, X_test))
    print(f"Train {X_train.shape}, val {X_val.shape}, test {X_test.shape}, classes {classes}")

    model = build_model(n_features, len(classes))
    model.summary()

    start = time.time()
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=args.epochs,
        batch_size=args.batch_size,
        callbacks=[
            callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True),
            callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2),
        ],
        verbose=2,
    )
    train_seconds = time.time() - start

    model_path = MODEL_DIR / f"{model_name}.keras"
    model.save(model_path)
    plot_history(history, model_name)

    y_prob = model.predict(X_test, batch_size=1024, verbose=0)

    try:
        from common.evaluate import evaluate_model  # Person 2's shared evaluation
        metrics = evaluate_model(model_name, y_test, y_prob, classes)
    except ImportError:
        metrics = evaluate_local(model_name, y_test, y_prob, classes, train_seconds)

    print(f"\nSaved model to {model_path}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
