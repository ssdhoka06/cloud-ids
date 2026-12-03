"""Standalone 1D CNN for the cloud IDS. Owner: Person 1.

Treats each traffic record as a 1D signal of 122 encoded features and slides convolution
filters along it, so the network learns local combinations of neighbouring features
(for example the error-rate columns that sit next to each other) that signal an attack.

Input (data/processed/, written by data/preprocess.py):
  X_train.npy, y_train.npy, X_val.npy, y_val.npy, X_test.npy, y_test.npy
  label_classes.json    class names, list index = integer label
  class_weights.json    smoothed inverse frequency weights for the rare classes

Usage
  python models/cnn/train_cnn.py --demo --epochs 3    # random data, quick check
  python models/cnn/train_cnn.py                      # real data
  python models/cnn/train_cnn.py --upload             # also push model + results to S3

Output (same names and metric keys as the other models, so the comparison chart can
read them all):
  saved_models/cnn.keras
  results/results_cnn.json
  results/plots/cnn_confusion_matrix.png, cnn_training_curves.png, cnn_roc_curve.png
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
SEED = 42


def load_data(demo: bool):
    """Returns X_train, y_train, X_val, y_val, X_test, y_test, classes, class_weight."""
    if demo:
        rng = np.random.default_rng(SEED)
        classes = ["normal", "dos", "probe", "r2l", "u2r"]

        def make(n):
            y = rng.integers(0, len(classes), n)
            X = rng.normal(size=(n, 122)).astype("float32")
            X[:, :5] += y[:, None]  # give the random data a learnable pattern
            return X, y

        return (*make(4000), *make(1000), *make(1000), classes, None)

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
    weights = {int(k): v for k, v in json.loads(weights_file.read_text()).items()} if weights_file.exists() else None
    return (*arrays, classes, weights)


def build_model(n_features: int, n_classes: int):
    from tensorflow.keras import layers, models, optimizers

    model = models.Sequential([
        layers.Input(shape=(n_features, 1)),
        layers.Conv1D(64, 3, padding="same"),
        layers.BatchNormalization(),
        layers.Activation("relu"),
        layers.MaxPooling1D(2),
        layers.Conv1D(128, 3, padding="same"),
        layers.BatchNormalization(),
        layers.Activation("relu"),
        layers.MaxPooling1D(2),
        layers.Conv1D(128, 3, padding="same", activation="relu"),
        layers.Flatten(),  # keep feature positions: they mean something here
        layers.Dense(128, activation="relu"),
        layers.Dropout(0.4),
        layers.Dense(n_classes, activation="softmax"),
    ], name="cnn_ids")
    model.compile(
        optimizer=optimizers.Adam(learning_rate=1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def evaluate_local(model_name, y_true, y_prob, class_names, train_seconds):
    """Used only until Person 2's common/evaluate.py exists. Same metric keys as train_lstm.py."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,
                                 confusion_matrix, precision_recall_fscore_support, roc_auc_score,
                                 roc_curve)
    from sklearn.preprocessing import label_binarize

    y_pred = y_prob.argmax(axis=1)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0)
    labels = list(range(len(class_names)))
    try:
        if y_prob.shape[1] == 2:
            auc = roc_auc_score(y_true, y_prob[:, 1])
        else:
            auc = roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted", labels=labels)
    except ValueError:
        auc = None  # a class is missing from the test set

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

    cm = confusion_matrix(y_true, y_pred, labels=labels)
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(cm, display_labels=class_names).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(f"Confusion matrix: {model_name.upper()}")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"{model_name}_confusion_matrix.png", dpi=150)
    plt.close(fig)

    # One-vs-rest ROC curve per class
    y_bin = label_binarize(y_true, classes=labels)
    fig, ax = plt.subplots(figsize=(6, 5))
    for i, name in enumerate(class_names):
        if y_bin[:, i].sum() == 0:
            continue
        fpr, tpr, _ = roc_curve(y_bin[:, i], y_prob[:, i])
        ax.plot(fpr, tpr, label=name)
    ax.plot([0, 1], [0, 1], "k--", linewidth=0.8)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title(f"ROC curve: {model_name.upper()} (one vs rest)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"{model_name}_roc_curve.png", dpi=150)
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
    parser = argparse.ArgumentParser(description="Train the standalone CNN IDS model")
    parser.add_argument("--demo", action="store_true", help="use random data for a quick test")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--no-class-weights", action="store_true",
                        help="train without the imbalance weights from class_weights.json")
    parser.add_argument("--upload", action="store_true", help="push the model and results to S3")
    args = parser.parse_args()

    import tensorflow as tf
    from tensorflow.keras import callbacks

    tf.keras.utils.set_random_seed(SEED)
    model_name = "cnn_demo" if args.demo else "cnn"
    for d in (MODEL_DIR, RESULTS_DIR, PLOTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    X_train, y_train, X_val, y_val, X_test, y_test, classes, class_weight = load_data(args.demo)
    n_features = X_train.shape[1]
    X_train, X_val, X_test = (x.reshape(-1, n_features, 1).astype("float32") for x in (X_train, X_val, X_test))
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
            callbacks.EarlyStopping(monitor="val_loss", patience=5, restore_best_weights=True),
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
        metrics = evaluate_model(model_name, y_test, y_prob, classes, train_seconds=train_seconds)
    except ImportError:
        metrics = evaluate_local(model_name, y_test, y_prob, classes, train_seconds)

    print(f"\nSaved model to {model_path}")
    print(json.dumps(metrics, indent=2))

    if args.upload and not args.demo:
        from data.s3_utils import upload_file, upload_model
        prefix = upload_model("cnn", model_path)
        upload_file(RESULTS_DIR / f"results_{model_name}.json", f"{prefix}/results_{model_name}.json")
        print(f"Uploaded to s3://<bucket>/{prefix}/")


if __name__ == "__main__":
    main()
