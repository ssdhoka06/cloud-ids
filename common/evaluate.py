"""Shared evaluation for every model in the cloud IDS. Owner: Person 2.

Every training script calls evaluate_model() on the test set, so all models are scored the
same way and write the same files. results/compare_models.py reads the JSON files.

  from common.evaluate import evaluate_model, plot_history
  metrics = evaluate_model("cnn_lstm", y_test, y_prob, classes, train_seconds=812.4)

Output for a model called <name>:
  results/results_<name>.json                  metrics (keys below), per-class scores, confusion matrix
  results/plots/<name>_confusion_matrix.png
  results/plots/<name>_roc_curve.png           one-vs-rest ROC curve per class
  results/plots/<name>_training_curves.png     only from plot_history()

Top-level metric keys (do not rename, the comparison chart depends on them):
  model, accuracy, precision, recall, f1_score, roc_auc, train_seconds, test_samples
precision, recall and f1_score are weighted by class support. roc_auc is the weighted
one-vs-rest AUC, or null if a class is missing from the test set.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
PLOTS_DIR = RESULTS_DIR / "plots"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def compute_metrics(y_true, y_prob, class_names: list[str]) -> dict:
    """Scores only, no files. y_prob has one column per class, rows sum to 1."""
    from sklearn.metrics import (accuracy_score, confusion_matrix,
                                 precision_recall_fscore_support, roc_auc_score)

    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob, dtype="float64")
    if y_prob.ndim != 2 or y_prob.shape[1] != len(class_names):
        raise ValueError(f"y_prob must have shape (n, {len(class_names)}), got {y_prob.shape}")
    labels = list(range(len(class_names)))
    y_pred = y_prob.argmax(axis=1)

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="weighted", zero_division=0)
    macro_f1 = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="macro", zero_division=0)[2]
    try:
        if len(class_names) == 2:
            auc = roc_auc_score(y_true, y_prob[:, 1])
        else:
            auc = roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted", labels=labels)
    except ValueError:
        auc = None  # a class is missing from the test set

    p_c, r_c, f_c, s_c = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0)
    per_class = {
        name: {"precision": round(float(p_c[i]), 4), "recall": round(float(r_c[i]), 4),
               "f1_score": round(float(f_c[i]), 4), "support": int(s_c[i])}
        for i, name in enumerate(class_names)
    }

    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1_score": round(float(f1), 4),
        "roc_auc": None if auc is None else round(float(auc), 4),
        "macro_f1": round(float(macro_f1), 4),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }


def plot_confusion_matrix(model_name: str, cm, class_names: list[str], out_dir: Path = PLOTS_DIR) -> Path:
    from sklearn.metrics import ConfusionMatrixDisplay

    plt = _plt()
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(np.asarray(cm), display_labels=class_names).plot(
        ax=ax, cmap="Blues", colorbar=False, values_format="d")
    ax.set_title(f"Confusion matrix: {model_name.upper()}")
    fig.tight_layout()
    path = Path(out_dir) / f"{model_name}_confusion_matrix.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_roc(model_name: str, y_true, y_prob, class_names: list[str], out_dir: Path = PLOTS_DIR) -> Path:
    from sklearn.metrics import auc, roc_curve
    from sklearn.preprocessing import label_binarize

    plt = _plt()
    labels = list(range(len(class_names)))
    y_bin = label_binarize(np.asarray(y_true).astype(int), classes=labels)
    if y_bin.shape[1] == 1:  # binary case: label_binarize returns one column
        y_bin = np.hstack([1 - y_bin, y_bin])
    fig, ax = plt.subplots(figsize=(6, 5))
    for i, name in enumerate(class_names):
        if y_bin[:, i].sum() == 0:
            continue  # class not in the test set
        fpr, tpr, _ = roc_curve(y_bin[:, i], y_prob[:, i])
        ax.plot(fpr, tpr, label=f"{name} (AUC {auc(fpr, tpr):.2f})")
    ax.plot([0, 1], [0, 1], "k--", linewidth=0.8)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title(f"ROC curve: {model_name.upper()} (one vs rest)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    path = Path(out_dir) / f"{model_name}_roc_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_history(history, model_name: str, out_dir: Path = PLOTS_DIR) -> Path:
    """Accuracy and loss per epoch, train vs validation. history = return value of model.fit()."""
    plt = _plt()
    h = history.history if hasattr(history, "history") else history
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, key in zip(axes, ["accuracy", "loss"]):
        ax.plot(h[key], label="train")
        if f"val_{key}" in h:
            ax.plot(h[f"val_{key}"], label="validation")
        ax.set_title(f"{model_name.upper()} {key}")
        ax.set_xlabel("epoch")
        ax.legend()
    fig.tight_layout()
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    path = Path(out_dir) / f"{model_name}_training_curves.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def evaluate_model(model_name: str, y_true, y_prob, class_names: list[str],
                   train_seconds: float | None = None, results_dir: Path = RESULTS_DIR,
                   verbose: bool = True) -> dict:
    """Score a model on the test set, save the plots and results_<name>.json, return the metrics."""
    from sklearn.metrics import classification_report

    results_dir = Path(results_dir)
    plots_dir = results_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    scores = compute_metrics(y_true, y_prob, class_names)
    metrics = {
        "model": model_name,
        "accuracy": scores["accuracy"],
        "precision": scores["precision"],
        "recall": scores["recall"],
        "f1_score": scores["f1_score"],
        "roc_auc": scores["roc_auc"],
        "train_seconds": None if train_seconds is None else round(float(train_seconds), 1),
        "test_samples": int(len(y_true)),
        "macro_f1": scores["macro_f1"],
        "per_class": scores["per_class"],
        "confusion_matrix": scores["confusion_matrix"],
        "classes": list(class_names),
    }

    plot_confusion_matrix(model_name, scores["confusion_matrix"], class_names, plots_dir)
    plot_roc(model_name, y_true, np.asarray(y_prob), class_names, plots_dir)
    (results_dir / f"results_{model_name}.json").write_text(json.dumps(metrics, indent=2))

    if verbose:
        labels = list(range(len(class_names)))
        y_pred = np.asarray(y_prob).argmax(axis=1)
        print(classification_report(y_true, y_pred, labels=labels, target_names=class_names,
                                    digits=4, zero_division=0))
    return metrics
