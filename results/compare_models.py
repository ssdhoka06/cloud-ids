"""Final comparison chart of all seven models. Owner: Person 4.

Reads results/results_<model>.json (written by every training script, same metric keys) and
draws one grouped bar chart plus a table, so deep learning and classical models can be
compared on the same test set.

Usage
  python results/compare_models.py
Output
  results/plots/model_comparison.png
  results/model_comparison.csv
  results/model_comparison.md      (markdown table for the report, section 6.5)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
PLOTS_DIR = RESULTS_DIR / "plots"

# Display order and label: deep learning first, then classical
MODELS = [
    ("cnn_lstm", "CNN-LSTM", "deep"),
    ("cnn", "CNN", "deep"),
    ("lstm", "LSTM", "deep"),
    ("dnn", "DNN", "deep"),
    ("rf", "Random Forest", "classical"),
    ("svm", "SVM", "classical"),
    ("nb", "Naive Bayes", "classical"),
]
METRICS = [("accuracy", "Accuracy"), ("precision", "Precision"),
           ("recall", "Recall"), ("f1_score", "F1-score"), ("roc_auc", "ROC-AUC")]
COLORS = ["#1f3a5f", "#3d7ab5", "#8cb8dc", "#e0a030", "#c0504d"]


def load_results():
    rows = []
    for key, label, kind in MODELS:
        path = RESULTS_DIR / f"results_{key}.json"
        if not path.exists():
            print(f"  missing {path.name}, skipped", file=sys.stderr)
            continue
        data = json.loads(path.read_text())
        rows.append({"key": key, "label": label, "kind": kind, **data})
    return rows


def write_tables(rows):
    header = ["Model", "Type"] + [m[1] for m in METRICS] + ["Train time (s)"]

    def cell(r, k):
        v = r.get(k)
        return "n/a" if v is None else f"{v:.4f}"

    lines = [[r["label"], "Deep learning" if r["kind"] == "deep" else "Classical"]
             + [cell(r, k) for k, _ in METRICS] + [str(r.get("train_seconds", "n/a"))] for r in rows]
    (RESULTS_DIR / "model_comparison.csv").write_text(
        "\n".join(",".join(l) for l in [header] + lines) + "\n")
    md = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(l) + " |" for l in lines]
    (RESULTS_DIR / "model_comparison.md").write_text("\n".join(md) + "\n")


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    n_models, n_metrics = len(rows), len(METRICS)
    width = 0.8 / n_metrics
    x = np.arange(n_models)

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, (key, label) in enumerate(METRICS):
        vals = [r.get(key) or 0 for r in rows]
        bars = ax.bar(x + (i - (n_metrics - 1) / 2) * width, vals, width, label=label, color=COLORS[i])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.005, f"{v:.2f}", ha="center",
                    va="bottom", fontsize=6.5, rotation=90)

    n_deep = sum(r["kind"] == "deep" for r in rows)
    if 0 < n_deep < n_models:
        ax.axvline(n_deep - 0.5, color="grey", linestyle="--", linewidth=0.9)
        ax.text(n_deep / 2 - 0.5, 1.12, "Deep learning", ha="center", fontsize=10, color="#1f3a5f")
        ax.text((n_deep + n_models) / 2 - 0.5, 1.12, "Classical ML", ha="center", fontsize=10,
                color="#555555")

    ax.set_xticks(x)
    ax.set_xticklabels([r["label"] for r in rows])
    ax.set_ylim(0, 1.2)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Score on KDDTest+")
    ax.set_title("Intrusion detection: deep learning vs classical models (NSL-KDD)", pad=22)
    ax.legend(ncol=n_metrics, loc="upper center", bbox_to_anchor=(0.5, -0.07), frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    out = PLOTS_DIR / "model_comparison.png"
    fig.savefig(out, dpi=170)
    plt.close(fig)
    return out


def main():
    rows = load_results()
    if not rows:
        raise SystemExit("No results_*.json files found in results/. Train the models first.")
    write_tables(rows)
    out = plot(rows)
    print(f"Compared {len(rows)} models -> results/plots/{out.name}")
    print((RESULTS_DIR / "model_comparison.md").read_text())


if __name__ == "__main__":
    main()
