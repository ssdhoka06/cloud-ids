"""Classical machine learning baselines for the cloud IDS. Owner: Person 4.

Trains SVM, Random Forest and Naive Bayes on exactly the same processed NSL-KDD files as the
four deep learning models, and scores them with the same metric keys, so the comparison chart
(results/compare_models.py) can put all seven models side by side.

Usage
  python baselines/train_baselines.py --demo        # random data, quick check
  python baselines/train_baselines.py               # real data, all three baselines
  python baselines/train_baselines.py --models rf nb
  python baselines/train_baselines.py --upload      # also push results to S3

Output
  results/results_svm.json, results_rf.json, results_nb.json
  results/plots/<name>_confusion_matrix.png, <name>_roc_curve.png
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data" / "processed"
RESULTS_DIR = ROOT / "results"
PLOTS_DIR = RESULTS_DIR / "plots"
SEED = 42

# SVC is O(n^2) to O(n^3) in the number of samples. A stratified subsample keeps training to
# minutes instead of hours; the subsample size is stored in the results file for the report.
SVM_MAX_TRAIN = 30000


def load_data(demo: bool):
    """Returns X_train, y_train, X_val, y_val, X_test, y_test, classes, class_weight."""
    if demo:
        rng = np.random.default_rng(SEED)
        classes = ["normal", "dos", "probe", "r2l", "u2r"]

        def make(n):
            y = rng.integers(0, len(classes), n)
            X = rng.normal(size=(n, 122)).astype("float32")
            X[:, :5] += y[:, None]
            return X, y

        return (*make(3000), *make(500), *make(1000), classes, None)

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


def build_model(key: str, class_weight):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.naive_bayes import GaussianNB
    from sklearn.svm import SVC

    if key == "svm":
        return SVC(kernel="rbf", C=10, gamma="scale", probability=True,
                   class_weight=class_weight, random_state=SEED)
    if key == "rf":
        return RandomForestClassifier(n_estimators=200, n_jobs=-1, class_weight=class_weight,
                                      random_state=SEED)
    if key == "nb":
        return GaussianNB()  # no class weights in Naive Bayes
    raise ValueError(key)


def stratified_subsample(X, y, n, seed=SEED):
    if len(X) <= n:
        return X, y
    from sklearn.model_selection import train_test_split
    classes, counts = np.unique(y, return_counts=True)
    # train_test_split cannot stratify a class that has a single sample
    if counts.min() < 2:
        idx = np.random.default_rng(seed).choice(len(X), n, replace=False)
        return X[idx], y[idx]
    X_sub, _, y_sub, _ = train_test_split(X, y, train_size=n, stratify=y, random_state=seed)
    return X_sub, y_sub


def evaluate(model_name, y_true, y_prob, class_names, train_seconds, extra=None):
    """Uses Person 2's common.evaluate if it exists, otherwise a local copy with identical keys."""
    try:
        from common.evaluate import evaluate_model
        metrics = evaluate_model(model_name, y_true, y_prob, class_names, train_seconds=train_seconds)
        if extra:
            metrics.update(extra)
            (RESULTS_DIR / f"results_{model_name}.json").write_text(json.dumps(metrics, indent=2))
        return metrics
    except ImportError:
        return evaluate_local(model_name, y_true, y_prob, class_names, train_seconds, extra)


def evaluate_local(model_name, y_true, y_prob, class_names, train_seconds, extra=None):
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
        auc = roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted", labels=labels)
    except ValueError:
        auc = None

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
    if extra:
        metrics.update(extra)

    cm = confusion_matrix(y_true, y_pred, labels=labels)
    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(cm, display_labels=class_names).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(f"Confusion matrix: {model_name.upper()}")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"{model_name}_confusion_matrix.png", dpi=150)
    plt.close(fig)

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


def main():
    parser = argparse.ArgumentParser(description="Train SVM, Random Forest and Naive Bayes baselines")
    parser.add_argument("--demo", action="store_true", help="use random data for a quick test")
    parser.add_argument("--models", nargs="+", default=["svm", "rf", "nb"], choices=["svm", "rf", "nb"])
    parser.add_argument("--svm-max-train", type=int, default=SVM_MAX_TRAIN,
                        help="stratified subsample size for the SVM (default %(default)s)")
    parser.add_argument("--upload", action="store_true", help="push results to S3")
    args = parser.parse_args()

    for d in (RESULTS_DIR, PLOTS_DIR):
        d.mkdir(parents=True, exist_ok=True)

    X_train, y_train, _, _, X_test, y_test, classes, class_weight = load_data(args.demo)
    print(f"Train {X_train.shape}, test {X_test.shape}, classes {classes}")

    for key in args.models:
        name = f"{key}_demo" if args.demo else key
        X_fit, y_fit, extra = X_train, y_train, None
        if key == "svm":
            X_fit, y_fit = stratified_subsample(X_train, y_train, args.svm_max_train)
            extra = {"train_samples": int(len(X_fit))}
        print(f"\n=== {key.upper()} on {len(X_fit)} training samples ===")
        model = build_model(key, class_weight)
        start = time.time()
        model.fit(X_fit, y_fit)
        train_seconds = time.time() - start

        y_prob = np.zeros((len(X_test), len(classes)))
        y_prob[:, model.classes_] = model.predict_proba(X_test)  # a class absent from training stays 0
        y_prob /= y_prob.sum(axis=1, keepdims=True)  # NB rounding can break the sum-to-1 check in roc_auc
        metrics = evaluate(name, y_test, y_prob, classes, train_seconds, extra)
        print(json.dumps(metrics, indent=2))

        if args.upload and not args.demo:
            from data.s3_utils import upload_file
            upload_file(RESULTS_DIR / f"results_{name}.json", f"results/results_{name}.json")


if __name__ == "__main__":
    main()
