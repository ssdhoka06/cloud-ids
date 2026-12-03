"""Send demo traffic through Nginx so the Grafana dashboard has something to show. Owner: Person 2.

Posts batches of rows from data/demo_traffic.csv to /predict/json, then prints which
replica answered each request (Nginx adds the X-Served-By header).

Usage (with the stack running: docker compose --profile monitoring up -d)
  python monitoring/send_traffic.py                       # 60 requests to http://localhost
  python monitoring/send_traffic.py --requests 300 --delay 0.2
  python monitoring/send_traffic.py --url http://<VM-IP>
"""
import argparse
import csv
import json
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="Send demo traffic to the IDS API")
    parser.add_argument("--url", default="http://localhost")
    parser.add_argument("--requests", type=int, default=60)
    parser.add_argument("--batch", type=int, default=10, help="records per request")
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between requests")
    parser.add_argument("--csv", default=str(ROOT / "data" / "demo_traffic.csv"))
    args = parser.parse_args()

    with open(args.csv, newline="") as f:
        rows = list(csv.DictReader(f))
    endpoint = args.url.rstrip("/") + "/predict/json"
    replicas, labels, errors = Counter(), Counter(), 0

    for i in range(1, args.requests + 1):
        batch = random.sample(rows, min(args.batch, len(rows)))
        req = urllib.request.Request(endpoint, data=json.dumps(batch).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read())
                replicas[resp.headers.get("X-Served-By") or body.get("instance", "?")] += 1
                labels.update(p["label"] for p in body["predictions"])
                print(f"{i:>4}  {body['instance']:<14} model={body['model']:<9} attacks={body['attacks']}/{body['count']}")
        except (urllib.error.URLError, TimeoutError) as exc:
            errors += 1
            print(f"{i:>4}  error: {exc}")
        time.sleep(args.delay)

    print("\nRequests per replica:", dict(replicas))
    print("Predicted labels:   ", dict(labels))
    print("Errors:             ", errors)


if __name__ == "__main__":
    main()
