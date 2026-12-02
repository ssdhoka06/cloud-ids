"""Tests for Person 1's code: preprocessing, schema, demo file and S3 logging.

Run from the repository root:  python -m pytest data -q
The S3 tests use moto (a fake S3), so they need no AWS account.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data import preprocess as P  # noqa: E402


def synthetic(n=200, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.integers(0, 5, n) for c in P.NUMERIC})
    df["src_bytes"] = rng.integers(0, 100000, n)
    df["serror_rate"] = rng.random(n)
    df["protocol_type"] = rng.choice(["tcp", "udp", "icmp"], n)
    df["service"] = rng.choice(["http", "ftp", "smtp"], n)
    df["flag"] = rng.choice(["SF", "S0"], n)
    return df[P.FEATURES]


def test_fit_transform_shape_and_range():
    df = synthetic()
    pre = P.IDSPreprocessor().fit(df)
    X = pre.transform(df)
    assert X.dtype == np.float32
    assert X.shape == (len(df), 38 + 3 + 3 + 2)  # numeric + protocol + service + flag one-hots
    assert not np.isnan(X).any() and X.min() >= 0.0 and X.max() <= 1.0
    assert len(pre.output_names) == X.shape[1]


def test_unseen_values_do_not_break():
    pre = P.IDSPreprocessor().fit(synthetic())
    row = synthetic(1)
    row["service"] = "never_seen"
    row["src_bytes"] = 10**12      # far outside the training range
    row["duration"] = np.nan       # missing
    row["hot"] = "garbage"         # not a number
    X = pre.transform(row)
    assert not np.isnan(X).any() and X.max() <= 1.0
    cols = [i for i, n in enumerate(pre.output_names) if n.startswith("service=")]
    assert X[0, cols].sum() == 0   # unknown category -> all zeros


def test_categories_are_case_insensitive():
    df = synthetic()
    pre = P.IDSPreprocessor().fit(df)
    upper = df.copy()
    upper["flag"] = upper["flag"].str.upper()
    lower = df.copy()
    lower["flag"] = lower["flag"].str.lower()
    assert np.array_equal(pre.transform(upper), pre.transform(lower))


def test_missing_column_is_reported():
    pre = P.IDSPreprocessor().fit(synthetic())
    with pytest.raises(ValueError, match="Missing columns"):
        pre.transform(synthetic().drop(columns=["duration"]))


def test_save_load_roundtrip(tmp_path):
    df = synthetic()
    pre = P.IDSPreprocessor().fit(df)
    path = pre.save(tmp_path / "pre.json")
    assert np.array_equal(P.IDSPreprocessor.load(path).transform(df), pre.transform(df))


def test_class_weights_favor_rare_classes():
    w = P.class_weights(np.array([0] * 900 + [1] * 90 + [2] * 10), 3)
    assert w["2"] > w["1"] > w["0"]


def test_attack_mapping_covers_five_classes():
    assert set(P.ATTACK_FAMILY.values()) == set(P.CLASSES)


@pytest.mark.skipif(not P.PREPROCESSOR_PATH.exists(), reason="run data/preprocess.py first")
def test_committed_files_agree():
    """feature_schema.json, preprocessor.json and demo_traffic.csv must describe the same columns."""
    schema = json.loads(P.SCHEMA_PATH.read_text())
    names = [f["name"] for f in schema["features"]]
    pre = P.load_preprocessor()
    assert names == pre.input_columns == P.FEATURES
    assert schema["n_encoded_features"] == pre.n_outputs == 122
    assert schema["label"]["classes"] == P.CLASSES
    demo = pd.read_csv(P.DEMO_PATH)
    assert set(names) <= set(demo.columns)
    assert pre.transform(demo).shape == (len(demo), pre.n_outputs)


# ---------------------------------------------------------------------------
# S3 logging
# ---------------------------------------------------------------------------

@pytest.fixture
def s3(monkeypatch):
    moto = pytest.importorskip("moto")
    import boto3
    from data import s3_utils

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("S3_BUCKET", "test-ids-bucket")
    with moto.mock_aws():
        s3_utils._client = None
        client = boto3.client("s3", region_name="ap-south-1")
        client.create_bucket(Bucket="test-ids-bucket",
                             CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        yield s3_utils, client
        s3_utils._client = None


def test_log_to_s3_writes_jsonl(s3):
    s3_utils, client = s3
    preds = [{"row": 0, "label": "dos", "confidence": 0.97, "is_attack": True},
             {"row": 1, "label": "normal", "confidence": 0.88, "is_attack": False}]
    s3_utils.log_to_s3(preds, source="api-container-1")
    keys = [o["Key"] for o in client.list_objects_v2(Bucket="test-ids-bucket", Prefix="prediction-logs/")["Contents"]]
    assert len(keys) == 1 and keys[0].endswith(".jsonl")
    lines = client.get_object(Bucket="test-ids-bucket", Key=keys[0])["Body"].read().decode().splitlines()
    rows = [json.loads(x) for x in lines]
    assert [r["label"] for r in rows] == ["dos", "normal"]
    assert all(r["source"] == "api-container-1" and r["batch_id"] and r["timestamp"] for r in rows)
    assert preds[0].keys() == {"row", "label", "confidence", "is_attack"}  # input not mutated
    assert [r["label"] for r in s3_utils.read_recent_logs(10)].count("dos") == 1


def test_log_to_s3_is_noop_without_bucket(monkeypatch):
    from data import s3_utils
    monkeypatch.delenv("S3_BUCKET", raising=False)
    assert s3_utils.log_to_s3([{"row": 0, "label": "normal", "confidence": 1.0}], source="x") is None


def test_model_versions(s3, tmp_path):
    s3_utils, client = s3
    f = tmp_path / "cnn.keras"
    f.write_bytes(b"weights")
    prefix = s3_utils.upload_model("cnn", f, version="v1")
    assert prefix == "models/cnn/v1"
    keys = s3_utils.list_keys("models/cnn/")
    assert "models/cnn/v1/cnn.keras" in keys and "models/cnn/latest/cnn.keras" in keys
    out = s3_utils.download_model("cnn", tmp_path / "dl")
    assert (tmp_path / "dl" / "cnn.keras").read_bytes() == b"weights" and len(out) == 1
