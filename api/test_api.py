import pandas as pd
from fastapi.testclient import TestClient

from api.main import FEATURES, app

client = TestClient(app)


def sample_record() -> dict:
    if FEATURES:
        return {c: 0 for c in FEATURES}
    return {"duration": 0, "src_bytes": 100, "dst_bytes": 200}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_predict_json():
    r = client.post("/predict/json", json=[sample_record(), sample_record()])
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 2
    assert len(body["predictions"]) == 2
    assert 0 <= body["predictions"][0]["confidence"] <= 1


def test_predict_csv():
    csv_text = pd.DataFrame([sample_record()]).to_csv(index=False)
    r = client.post("/predict", files={"file": ("test.csv", csv_text, "text/csv")})
    assert r.status_code == 200
    assert r.json()["count"] == 1


def test_empty_input():
    r = client.post("/predict/json", json=[])
    assert r.status_code == 400


def test_wrong_file_type():
    r = client.post("/predict", files={"file": ("test.txt", "hello", "text/plain")})
    assert r.status_code == 415
