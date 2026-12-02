"""AWS S3 helpers for the cloud IDS. Owner: Person 1.

Bucket layout (one bucket, three folders):

  data/raw/...                         original NSL-KDD files
  data/processed/...                   X_*.npy, y_*.npy, label_classes.json, ...
  models/<name>/<version>/<file>       every trained model, one folder per version
  models/<name>/latest/<file>          copy of the newest version
  prediction-logs/YYYY/MM/DD/*.jsonl   one file per API request, written by log_to_s3()

Configuration comes from environment variables, the same ones docker-compose.yml passes in:
  S3_BUCKET               bucket name. If unset, log_to_s3() does nothing and the API keeps working.
  AWS_ACCESS_KEY_ID       access key of the IAM user that can reach this bucket only
  AWS_SECRET_ACCESS_KEY
  AWS_DEFAULT_REGION      default ap-south-1

Contract with the API (api/main.py):
  log_to_s3(predictions: list[dict], source: str) -> None

Contract with Person 2 (model versions):
  upload_model(name, path, version=None) -> str          returns the S3 key
  download_model(name, dest_dir, version="latest")

Command line (run from the repository root):
  python data/s3_utils.py ping                    check credentials and bucket access
  python data/s3_utils.py push-data               upload data/raw and data/processed
  python data/s3_utils.py pull-data               download them (teammates run this instead of preprocessing)
  python data/s3_utils.py push-model cnn saved_models/cnn.keras [--version v1]
  python data/s3_utils.py pull-model cnn saved_models [--version latest]
  python data/s3_utils.py logs [--tail 20]        show the newest prediction logs
  python data/s3_utils.py list [prefix]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

DATA_PREFIX = "data"
MODELS_PREFIX = "models"
LOGS_PREFIX = "prediction-logs"

log = logging.getLogger("ids-s3")

_client = None


def bucket_name() -> str:
    return os.getenv("S3_BUCKET", "").strip()


def region() -> str:
    return os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_REGION") or "ap-south-1"


def get_client():
    """One shared boto3 client. Short timeouts so a slow S3 never stalls the API."""
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        _client = boto3.client(
            "s3",
            region_name=region(),
            config=Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 2}),
        )
    return _client


def _require_bucket() -> str:
    b = bucket_name()
    if not b:
        raise SystemExit("S3_BUCKET is not set. Export it (see deploy/aws/README.md).")
    return b


# ---------------------------------------------------------------------------
# Prediction logging (called by the API)
# ---------------------------------------------------------------------------

def log_to_s3(predictions: list[dict], source: str = "local") -> None:
    """Save one API request's predictions to S3 as a JSON Lines file.

    Each line is one prediction, with a timestamp and the container that served it added:
      {"timestamp": "...", "batch_id": "...", "source": "<container>", "row": 0,
       "label": "dos", "confidence": 0.98, "is_attack": true}

    Returns None. If S3_BUCKET is not set it does nothing, so local development works
    without AWS. Errors are raised to the caller (the API catches and logs them).
    """
    bucket = bucket_name()
    if not bucket or not predictions:
        return
    now = datetime.now(timezone.utc)
    batch_id = uuid.uuid4().hex
    lines = []
    for p in predictions:
        record = {"timestamp": now.isoformat(timespec="milliseconds"), "batch_id": batch_id,
                  "source": source}
        record.update(p)
        lines.append(json.dumps(record, default=str))
    key = f"{LOGS_PREFIX}/{now:%Y/%m/%d}/{now:%H%M%S}_{source}_{batch_id[:8]}.jsonl"
    get_client().put_object(
        Bucket=bucket,
        Key=key,
        Body=("\n".join(lines) + "\n").encode("utf-8"),
        ContentType="application/x-ndjson",
    )
    log.info("Logged %d predictions to s3://%s/%s", len(lines), bucket, key)


def read_recent_logs(limit: int = 20) -> list[dict]:
    """Newest prediction records first. Used by the 'logs' command, handy for the demo."""
    bucket = _require_bucket()
    s3 = get_client()
    keys = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=f"{LOGS_PREFIX}/"):
        keys += [(o["LastModified"], o["Key"]) for o in page.get("Contents", []) if o["Key"].endswith(".jsonl")]
    records: list[dict] = []
    for _, key in sorted(keys, reverse=True):
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
        records += [json.loads(line) for line in body.splitlines() if line]
        if len(records) >= limit:
            break
    records.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    return records[:limit]


# ---------------------------------------------------------------------------
# Datasets
# ---------------------------------------------------------------------------

def upload_file(local: str | Path, key: str) -> str:
    get_client().upload_file(str(local), _require_bucket(), key)
    return key


def download_file(key: str, local: str | Path) -> Path:
    local = Path(local)
    local.parent.mkdir(parents=True, exist_ok=True)
    get_client().download_file(_require_bucket(), key, str(local))
    return local


def upload_dir(local_dir: str | Path, prefix: str) -> list[str]:
    local_dir = Path(local_dir)
    keys = []
    for f in sorted(p for p in local_dir.rglob("*") if p.is_file()):
        keys.append(upload_file(f, f"{prefix}/{f.relative_to(local_dir).as_posix()}"))
    return keys


def download_dir(prefix: str, local_dir: str | Path) -> list[Path]:
    bucket, s3 = _require_bucket(), get_client()
    out = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix + "/"):
        for o in page.get("Contents", []):
            if o["Key"].endswith("/"):
                continue
            out.append(download_file(o["Key"], Path(local_dir) / o["Key"][len(prefix) + 1:]))
    return out


def push_data() -> None:
    for sub in ("raw", "processed"):
        d = DATA_DIR / sub
        if d.exists():
            keys = upload_dir(d, f"{DATA_PREFIX}/{sub}")
            print(f"Uploaded {len(keys)} files to s3://{bucket_name()}/{DATA_PREFIX}/{sub}/")
        else:
            print(f"Skipped {d} (not found)")
    for name in ("preprocessor.json", "feature_schema.json"):  # also kept in git, copy for safety
        if (DATA_DIR / name).exists():
            upload_file(DATA_DIR / name, f"{DATA_PREFIX}/{name}")


def pull_data() -> None:
    for sub in ("raw", "processed"):
        files = download_dir(f"{DATA_PREFIX}/{sub}", DATA_DIR / sub)
        print(f"Downloaded {len(files)} files into data/{sub}/")


# ---------------------------------------------------------------------------
# Model versions
# ---------------------------------------------------------------------------

def upload_model(name: str, path: str | Path, version: str | None = None) -> str:
    """Upload a model file (or folder) as models/<name>/<version>/ and refresh models/<name>/latest/.

    version defaults to a UTC timestamp like 20261202-153000. Returns the versioned prefix.
    """
    path = Path(path)
    version = version or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    prefix = f"{MODELS_PREFIX}/{name}/{version}"
    latest = f"{MODELS_PREFIX}/{name}/latest"
    if path.is_dir():
        upload_dir(path, prefix)
        upload_dir(path, latest)
    else:
        upload_file(path, f"{prefix}/{path.name}")
        upload_file(path, f"{latest}/{path.name}")
    return prefix


def download_model(name: str, dest_dir: str | Path, version: str = "latest") -> list[Path]:
    return download_dir(f"{MODELS_PREFIX}/{name}/{version}", dest_dir)


def list_keys(prefix: str = "") -> list[str]:
    bucket, keys = _require_bucket(), []
    for page in get_client().get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        keys += [o["Key"] for o in page.get("Contents", [])]
    return keys


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _ping() -> None:
    bucket = _require_bucket()
    s3 = get_client()
    s3.head_bucket(Bucket=bucket)
    key = f"{LOGS_PREFIX}/_ping/{uuid.uuid4().hex[:8]}.txt"
    s3.put_object(Bucket=bucket, Key=key, Body=b"ok")
    s3.get_object(Bucket=bucket, Key=key)
    print(f"OK: can read and write s3://{bucket} (region {region()})")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="S3 helpers for the cloud IDS")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ping")
    sub.add_parser("push-data")
    sub.add_parser("pull-data")
    pm = sub.add_parser("push-model")
    pm.add_argument("name")
    pm.add_argument("path")
    pm.add_argument("--version")
    gm = sub.add_parser("pull-model")
    gm.add_argument("name")
    gm.add_argument("dest", nargs="?", default=str(ROOT / "saved_models"))
    gm.add_argument("--version", default="latest")
    lg = sub.add_parser("logs")
    lg.add_argument("--tail", type=int, default=20)
    ls = sub.add_parser("list")
    ls.add_argument("prefix", nargs="?", default="")
    args = ap.parse_args(argv)

    if args.cmd == "ping":
        _ping()
    elif args.cmd == "push-data":
        push_data()
    elif args.cmd == "pull-data":
        pull_data()
    elif args.cmd == "push-model":
        print("Uploaded to", f"s3://{_require_bucket()}/{upload_model(args.name, args.path, args.version)}/")
    elif args.cmd == "pull-model":
        files = download_model(args.name, args.dest, args.version)
        print(f"Downloaded {len(files)} files to {args.dest}")
    elif args.cmd == "logs":
        for r in read_recent_logs(args.tail):
            print(f"{r.get('timestamp')}  {r.get('source', ''):<14} {r.get('label', ''):<8} "
                  f"{r.get('confidence', '')}  attack={r.get('is_attack')}")
    elif args.cmd == "list":
        print("\n".join(list_keys(args.prefix)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.path.insert(0, str(ROOT))
    main()
