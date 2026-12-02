"""Dataset preparation for the cloud IDS. Owner: Person 1.

Dataset: NSL-KDD (41 features, 5 classes: normal, dos, probe, r2l, u2r).

Two things live in this file:

1. IDSPreprocessor, the class that turns raw traffic records into the numeric
   matrix the models read. It is used in training (this script) and in the API
   (models/cnn_lstm/inference.py), so training and serving see identical inputs.
   It only needs numpy and pandas, and it is saved as plain JSON (no pickle), so
   it loads the same on any machine, Python version or CPU architecture.

2. main(), the command line pipeline that downloads NSL-KDD, cleans it, splits it,
   fits the preprocessor on the training split only, and writes everything the
   other models need.

Usage
  python data/preprocess.py                  # download if needed, preprocess
  python data/preprocess.py --split random   # 70/15/15 random split instead of the official test file
  python data/preprocess.py --upload         # also push raw and processed data to S3

How other code uses it
  from data.preprocess import IDSPreprocessor, load_preprocessor
  pre = load_preprocessor()            # reads data/preprocessor.json
  X = pre.transform(raw_df)            # float32 array, shape (n_rows, 122)

Outputs
  data/processed/X_train.npy X_val.npy X_test.npy   float32, shape (n, 122)
  data/processed/y_train.npy y_val.npy y_test.npy   int64, index into label_classes.json
  data/processed/label_classes.json                 ["normal", "dos", "probe", "r2l", "u2r"]
  data/processed/feature_names.json                 names of the 122 encoded columns
  data/processed/class_weights.json                 {"0": w0, "1": w1, ...} for imbalance
  data/processed/metadata.json                      sizes, class counts, split mode
  data/preprocessor.json                            fitted preprocessor (committed to git)
  data/feature_schema.json                          the 41 raw input columns (committed to git)
  data/demo_traffic.csv                             40 raw records for demos (committed to git)
  report/figures/class_distribution.png             figure for the report
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
PREPROCESSOR_PATH = Path(os.getenv("PREPROCESSOR_PATH", str(DATA_DIR / "preprocessor.json")))
SCHEMA_PATH = DATA_DIR / "feature_schema.json"
DEMO_PATH = DATA_DIR / "demo_traffic.csv"
FIGURE_DIR = ROOT / "report" / "figures"

SEED = 42

# ---------------------------------------------------------------------------
# NSL-KDD definition
# ---------------------------------------------------------------------------

TRAIN_FILE = "KDDTrain+.txt"
TEST_FILE = "KDDTest+.txt"
DOWNLOAD_BASE = "https://raw.githubusercontent.com/defcom17/NSL_KDD/master/"

# Order matters: this is the column order of the raw files and of feature_schema.json.
FEATURES = [
    "duration", "protocol_type", "service", "flag", "src_bytes", "dst_bytes", "land",
    "wrong_fragment", "urgent", "hot", "num_failed_logins", "logged_in", "num_compromised",
    "root_shell", "su_attempted", "num_root", "num_file_creations", "num_shells",
    "num_access_files", "num_outbound_cmds", "is_host_login", "is_guest_login", "count",
    "srv_count", "serror_rate", "srv_serror_rate", "rerror_rate", "srv_rerror_rate",
    "same_srv_rate", "diff_srv_rate", "srv_diff_host_rate", "dst_host_count",
    "dst_host_srv_count", "dst_host_same_srv_rate", "dst_host_diff_srv_rate",
    "dst_host_same_src_port_rate", "dst_host_srv_diff_host_rate", "dst_host_serror_rate",
    "dst_host_srv_serror_rate", "dst_host_rerror_rate", "dst_host_srv_rerror_rate",
]
CATEGORICAL = ["protocol_type", "service", "flag"]
NUMERIC = [c for c in FEATURES if c not in CATEGORICAL]
RAW_COLUMNS = FEATURES + ["label", "difficulty"]

CLASSES = ["normal", "dos", "probe", "r2l", "u2r"]

# NSL-KDD stores the specific attack name. We map each one to its family.
ATTACK_FAMILY = {
    "normal": "normal",
    # denial of service
    "back": "dos", "land": "dos", "neptune": "dos", "pod": "dos", "smurf": "dos",
    "teardrop": "dos", "apache2": "dos", "udpstorm": "dos", "processtable": "dos",
    "worm": "dos", "mailbomb": "dos",
    # probing
    "satan": "probe", "ipsweep": "probe", "nmap": "probe", "portsweep": "probe",
    "mscan": "probe", "saint": "probe",
    # remote to local
    "guess_passwd": "r2l", "ftp_write": "r2l", "imap": "r2l", "phf": "r2l",
    "multihop": "r2l", "warezmaster": "r2l", "warezclient": "r2l", "spy": "r2l",
    "xlock": "r2l", "xsnoop": "r2l", "snmpguess": "r2l", "snmpgetattack": "r2l",
    "httptunnel": "r2l", "sendmail": "r2l", "named": "r2l",
    # user to root
    "buffer_overflow": "u2r", "loadmodule": "u2r", "rootkit": "u2r", "perl": "u2r",
    "sqlattack": "u2r", "xterm": "u2r", "ps": "u2r",
}

DESCRIPTIONS = {
    "duration": "Length of the connection in seconds",
    "protocol_type": "Transport protocol (tcp, udp, icmp)",
    "service": "Destination network service (http, ftp, smtp, ...)",
    "flag": "Connection status flag (SF, S0, REJ, ...)",
    "src_bytes": "Bytes sent from source to destination",
    "dst_bytes": "Bytes sent from destination to source",
    "land": "1 if source and destination address and port are the same",
    "wrong_fragment": "Number of wrong fragments",
    "urgent": "Number of urgent packets",
    "hot": "Number of hot indicators (access to system directories, program execution)",
    "num_failed_logins": "Number of failed login attempts",
    "logged_in": "1 if login succeeded",
    "num_compromised": "Number of compromised conditions",
    "root_shell": "1 if a root shell was obtained",
    "su_attempted": "1 if 'su root' was attempted",
    "num_root": "Number of root accesses",
    "num_file_creations": "Number of file creation operations",
    "num_shells": "Number of shell prompts",
    "num_access_files": "Number of operations on access control files",
    "num_outbound_cmds": "Number of outbound commands in an ftp session",
    "is_host_login": "1 if the login belongs to the host list",
    "is_guest_login": "1 if the login is a guest login",
    "count": "Connections to the same host in the past 2 seconds",
    "srv_count": "Connections to the same service in the past 2 seconds",
    "serror_rate": "Fraction of those connections with SYN errors",
    "srv_serror_rate": "Fraction of same-service connections with SYN errors",
    "rerror_rate": "Fraction of those connections with REJ errors",
    "srv_rerror_rate": "Fraction of same-service connections with REJ errors",
    "same_srv_rate": "Fraction of connections to the same service",
    "diff_srv_rate": "Fraction of connections to different services",
    "srv_diff_host_rate": "Fraction of same-service connections to different hosts",
    "dst_host_count": "Connections to the destination host (last 100 connections)",
    "dst_host_srv_count": "Connections to the same service on the destination host",
    "dst_host_same_srv_rate": "Fraction of destination host connections to the same service",
    "dst_host_diff_srv_rate": "Fraction of destination host connections to different services",
    "dst_host_same_src_port_rate": "Fraction of destination host connections from the same source port",
    "dst_host_srv_diff_host_rate": "Fraction of same-service connections from different hosts",
    "dst_host_serror_rate": "Fraction of destination host connections with SYN errors",
    "dst_host_srv_serror_rate": "Fraction of destination host same-service connections with SYN errors",
    "dst_host_rerror_rate": "Fraction of destination host connections with REJ errors",
    "dst_host_srv_rerror_rate": "Fraction of destination host same-service connections with REJ errors",
}

# Numeric columns whose largest training value exceeds this get a log1p transform
# before scaling, because byte and count features are extremely heavy tailed.
LOG_THRESHOLD = 100.0


# ---------------------------------------------------------------------------
# The preprocessor
# ---------------------------------------------------------------------------

class IDSPreprocessor:
    """Raw NSL-KDD records -> float32 matrix.

    Steps, in order:
      1. Numeric columns: convert to numbers, fill missing or invalid values with the
         training median.
      2. Heavy tailed columns: log1p (negative values are clipped to the training
         minimum first).
      3. Min-max scale to [0, 1] using training minimum and maximum. Values outside
         the training range are clipped, so unseen traffic cannot produce huge inputs.
      4. Categorical columns (protocol_type, service, flag): one-hot encode. A category
         never seen in training becomes all zeros instead of raising an error.
    """

    VERSION = 1

    def __init__(self) -> None:
        self.input_columns: list[str] = []
        self.numeric: list[str] = []
        self.categorical: list[str] = []
        self.categories: dict[str, list[str]] = {}
        self.medians: dict[str, float] = {}
        self.minimums: dict[str, float] = {}
        self.maximums: dict[str, float] = {}
        self.log_columns: list[str] = []
        self.output_names: list[str] = []
        self.fitted = False

    # -- fitting --------------------------------------------------------

    def fit(self, df: pd.DataFrame, columns: list[str] | None = None,
            categorical: list[str] | None = None) -> "IDSPreprocessor":
        self.input_columns = list(columns or FEATURES)
        self.categorical = list(categorical if categorical is not None else CATEGORICAL)
        self.numeric = [c for c in self.input_columns if c not in self.categorical]

        num = self._numeric_frame(df)
        for c in self.numeric:
            col = num[c]
            self.medians[c] = float(col.median()) if col.notna().any() else 0.0
        num = num.fillna(pd.Series(self.medians))

        self.log_columns = [c for c in self.numeric
                            if num[c].min() >= 0 and num[c].max() > LOG_THRESHOLD]
        for c in self.log_columns:
            num[c] = np.log1p(num[c])
        for c in self.numeric:
            self.minimums[c] = float(num[c].min())
            self.maximums[c] = float(num[c].max())

        for c in self.categorical:
            self.categories[c] = sorted(df[c].astype(str).str.strip().str.lower().unique().tolist())

        self.output_names = self._build_output_names()
        self.fitted = True
        return self

    def _build_output_names(self) -> list[str]:
        names: list[str] = []
        for c in self.input_columns:
            if c in self.categorical:
                names += [f"{c}={v}" for v in self.categories[c]]
            else:
                names.append(c)
        return names

    # -- transforming ---------------------------------------------------

    def _numeric_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        return df[self.numeric].apply(pd.to_numeric, errors="coerce").astype("float64")

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("Preprocessor is not fitted. Call fit() or load().")
        missing = [c for c in self.input_columns if c not in df.columns]
        if missing:
            raise ValueError(f"Missing columns: {missing}")
        n = len(df)

        num = self._numeric_frame(df)
        num = num.replace([np.inf, -np.inf], np.nan).fillna(pd.Series(self.medians))
        out = {}
        for c in self.numeric:
            v = num[c].to_numpy()
            if c in self.log_columns:
                v = np.log1p(np.clip(v, 0.0, None))
            lo, hi = self.minimums[c], self.maximums[c]
            v = np.zeros(n) if hi <= lo else (v - lo) / (hi - lo)
            out[c] = np.clip(v, 0.0, 1.0)

        cat_values = {c: df[c].astype(str).str.strip().str.lower().to_numpy() for c in self.categorical}
        columns = []
        for c in self.input_columns:
            if c in self.categorical:
                for cat in self.categories[c]:
                    columns.append((cat_values[c] == cat).astype("float32"))
            else:
                columns.append(out[c].astype("float32"))
        return np.column_stack(columns).astype("float32") if columns else np.zeros((n, 0), "float32")

    def transform_one(self, record: dict) -> np.ndarray:
        return self.transform(pd.DataFrame([record]))[0]

    @property
    def n_outputs(self) -> int:
        return len(self.output_names)

    # -- persistence ----------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "version": self.VERSION,
            "input_columns": self.input_columns,
            "numeric": self.numeric,
            "categorical": self.categorical,
            "categories": self.categories,
            "medians": self.medians,
            "log_columns": self.log_columns,
            "minimums": self.minimums,
            "maximums": self.maximums,
            "output_names": self.output_names,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "IDSPreprocessor":
        p = cls()
        p.input_columns = d["input_columns"]
        p.numeric = d["numeric"]
        p.categorical = d["categorical"]
        p.categories = d["categories"]
        p.medians = d["medians"]
        p.log_columns = d["log_columns"]
        p.minimums = d["minimums"]
        p.maximums = d["maximums"]
        p.output_names = d["output_names"]
        p.fitted = True
        return p

    def save(self, path: str | Path = PREPROCESSOR_PATH) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=1))
        return path

    @classmethod
    def load(cls, path: str | Path = PREPROCESSOR_PATH) -> "IDSPreprocessor":
        return cls.from_dict(json.loads(Path(path).read_text()))


def load_preprocessor(path: str | Path | None = None) -> IDSPreprocessor:
    """Load the fitted preprocessor. Used by inference.py."""
    return IDSPreprocessor.load(path or PREPROCESSOR_PATH)


def load_classes() -> list[str]:
    """Class names in label order. Index in this list = integer label used in y_*.npy."""
    p = PROCESSED_DIR / "label_classes.json"
    return json.loads(p.read_text()) if p.exists() else list(CLASSES)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def download_raw() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in (TRAIN_FILE, TEST_FILE):
        target = RAW_DIR / name
        if target.exists() and target.stat().st_size > 0:
            continue
        print(f"Downloading {name} ...")
        urllib.request.urlretrieve(DOWNLOAD_BASE + name, target)


def read_raw(name: str) -> pd.DataFrame:
    path = RAW_DIR / name
    if not path.exists():
        raise SystemExit(f"{path} not found. Run without --no-download, or pull data with "
                         "'python data/s3_utils.py pull-data'.")
    df = pd.read_csv(path, header=None, names=RAW_COLUMNS)
    for c in CATEGORICAL:
        df[c] = df[c].astype(str).str.strip().str.lower()
    df["attack_name"] = df["label"].astype(str).str.strip().str.lower()
    unknown = sorted(set(df["attack_name"]) - set(ATTACK_FAMILY))
    if unknown:
        raise SystemExit(f"Attack names with no family mapping in {name}: {unknown}")
    df["label"] = df["attack_name"].map(ATTACK_FAMILY)
    return df.drop(columns=["difficulty"])


def clean(df: pd.DataFrame, name: str, report: dict, dedupe: bool = True) -> pd.DataFrame:
    """Missing values and duplicates. Reports what was found.

    The official test file is left intact (dedupe=False) so results stay comparable
    with published NSL-KDD numbers.
    """
    before = len(df)
    report[f"{name}_rows_raw"] = before
    report[f"{name}_missing_cells"] = int(df[FEATURES].isna().sum().sum())
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["label"])
    dups = int(df.duplicated(subset=FEATURES + ["label"]).sum())
    report[f"{name}_duplicates_found"] = dups
    if dedupe:
        df = df.drop_duplicates(subset=FEATURES + ["label"])
    df = df.reset_index(drop=True)
    report[f"{name}_rows_clean"] = len(df)
    return df


def make_splits(train_df: pd.DataFrame, test_df: pd.DataFrame, mode: str):
    from sklearn.model_selection import train_test_split

    if mode == "official":
        # Test comes from the official KDDTest+ file, which contains attack types
        # that never appear in training. Validation is a stratified 20% of KDDTrain+.
        train, val = train_test_split(train_df, test_size=0.20, stratify=train_df["label"],
                                      random_state=SEED)
        return train, val, test_df
    # random: pool everything, stratified 70/15/15
    pool = pd.concat([train_df, test_df], ignore_index=True)
    train, rest = train_test_split(pool, test_size=0.30, stratify=pool["label"], random_state=SEED)
    val, test = train_test_split(rest, test_size=0.50, stratify=rest["label"], random_state=SEED)
    return train, val, test


def class_weights(y: np.ndarray, n_classes: int) -> dict[str, float]:
    """Smoothed inverse frequency: sqrt(total / (k * count)).

    Plain 'balanced' weights give the rarest class (u2r, about 40 training rows) a
    weight near 500, which makes training unstable. The square root keeps the rare
    classes important without letting them dominate.
    """
    counts = np.bincount(y, minlength=n_classes).astype(float)
    w = np.sqrt(len(y) / (n_classes * np.maximum(counts, 1)))
    return {str(i): round(float(v), 4) for i, v in enumerate(w)}


def write_schema(pre: IDSPreprocessor, train_df: pd.DataFrame) -> None:
    feats = []
    for c in FEATURES:
        if c in CATEGORICAL:
            feats.append({"name": c, "type": "categorical", "categories": pre.categories[c],
                          "description": DESCRIPTIONS[c]})
        else:
            col = train_df[c]
            binary = set(col.dropna().unique()) <= {0, 1}
            kind = "binary" if binary else ("integer" if (col.dropna() % 1 == 0).all() else "float")
            feats.append({"name": c, "type": "numeric", "dtype": kind,
                          "min": float(col.min()), "max": float(col.max()),
                          "description": DESCRIPTIONS[c]})
    schema = {
        "dataset": "NSL-KDD",
        "schema_version": 1,
        "n_features": len(feats),
        "n_encoded_features": pre.n_outputs,
        "note": "Raw input columns in this exact order. The API accepts extra columns "
                "(such as 'label') and ignores them. Encoding to the model input is done "
                "by data/preprocess.py (IDSPreprocessor).",
        "features": feats,
        "label": {"column": "label", "classes": CLASSES,
                  "normal_class": "normal", "attack_classes": CLASSES[1:]},
    }
    SCHEMA_PATH.write_text(json.dumps(schema, indent=2))


def write_demo(test_df: pd.DataFrame) -> None:
    """40 raw records from the official test file: 12 normal, 10 dos, 8 probe, 6 r2l, 4 u2r."""
    plan = {"normal": 12, "dos": 10, "probe": 8, "r2l": 6, "u2r": 4}
    parts = [test_df[test_df["label"] == k].sample(n=min(n, (test_df["label"] == k).sum()),
                                                   random_state=SEED) for k, n in plan.items()]
    demo = pd.concat(parts).sample(frac=1, random_state=SEED)[FEATURES + ["label"]]
    demo.to_csv(DEMO_PATH, index=False)


def plot_distribution(frames: dict[str, pd.DataFrame]) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    width = 0.8 / len(frames)
    x = np.arange(len(CLASSES))
    for i, (name, df) in enumerate(frames.items()):
        counts = df["label"].value_counts().reindex(CLASSES).fillna(0).to_numpy()
        bars = ax.bar(x + i * width, counts, width, label=f"{name} ({len(df):,})")
        ax.bar_label(bars, fmt="%d", fontsize=7, padding=2)
    ax.set_xticks(x + width * (len(frames) - 1) / 2, CLASSES)
    ax.set_yscale("log")
    ax.set_ylabel("records (log scale)")
    ax.set_title("NSL-KDD class distribution by split")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / "class_distribution.png", dpi=150)
    plt.close(fig)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Preprocess NSL-KDD for the cloud IDS")
    ap.add_argument("--split", choices=["official", "random"], default="official",
                    help="official: test = KDDTest+ (default). random: 70/15/15 stratified")
    ap.add_argument("--no-download", action="store_true", help="do not fetch the raw files")
    ap.add_argument("--upload", action="store_true", help="push raw + processed data to S3")
    args = ap.parse_args(argv)

    if not args.no_download:
        download_raw()

    report: dict = {}
    train_df = clean(read_raw(TRAIN_FILE), "train_file", report)
    test_df = clean(read_raw(TEST_FILE), "test_file", report, dedupe=False)
    print(json.dumps(report, indent=2))

    train, val, test = make_splits(train_df, test_df, args.split)

    pre = IDSPreprocessor().fit(train)  # fit on the training split only: no leakage
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    label_index = {c: i for i, c in enumerate(CLASSES)}

    sizes, class_counts = {}, {}
    for name, df in (("train", train), ("val", val), ("test", test)):
        X = pre.transform(df)
        y = df["label"].map(label_index).to_numpy(dtype="int64")
        assert X.shape[1] == pre.n_outputs and not np.isnan(X).any()
        np.save(PROCESSED_DIR / f"X_{name}.npy", X)
        np.save(PROCESSED_DIR / f"y_{name}.npy", y)
        sizes[name] = int(len(df))
        class_counts[name] = {c: int((df["label"] == c).sum()) for c in CLASSES}
        print(f"{name:5s} X{X.shape} y{y.shape}  {class_counts[name]}")

    y_train = np.load(PROCESSED_DIR / "y_train.npy")
    weights = class_weights(y_train, len(CLASSES))
    (PROCESSED_DIR / "label_classes.json").write_text(json.dumps(CLASSES))
    (PROCESSED_DIR / "feature_names.json").write_text(json.dumps(pre.output_names, indent=1))
    (PROCESSED_DIR / "class_weights.json").write_text(json.dumps(weights, indent=1))
    metadata = {
        "dataset": "NSL-KDD", "split_mode": args.split, "seed": SEED,
        "n_raw_features": len(FEATURES), "n_encoded_features": pre.n_outputs,
        "log_transformed_columns": pre.log_columns,
        "sizes": sizes, "class_counts": class_counts, "cleaning": report,
        "class_weights": weights,
    }
    (PROCESSED_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2))

    pre.save()
    write_schema(pre, train)
    write_demo(test_df)
    plot_distribution({"train": train, "val": val, "test": test})

    # Round trip check: the saved preprocessor must reproduce the saved matrix exactly.
    again = IDSPreprocessor.load().transform(test.head(500))
    assert np.array_equal(again, np.load(PROCESSED_DIR / "X_test.npy")[:500]), "preprocessor round trip failed"
    print(f"\nSaved {pre.n_outputs} encoded features. Preprocessor -> {PREPROCESSOR_PATH}")

    if args.upload:
        sys.path.insert(0, str(ROOT))
        from data.s3_utils import push_data
        push_data()


if __name__ == "__main__":
    main()
