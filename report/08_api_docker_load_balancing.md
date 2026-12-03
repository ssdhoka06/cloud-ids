# 8 Model serving: FastAPI, Docker and Nginx load balancing

The trained model is useful only if other systems can send it traffic and get an answer back. This part of the system turns the CNN-LSTM into a web service, packages it in containers, and spreads requests across several copies of it.

```
Client ──► Nginx :80 ──round robin──► API replica 1 (FastAPI + CNN-LSTM) ──► S3 prediction log
                     └──────────────► API replica 2 (FastAPI + CNN-LSTM) ──► S3 prediction log
                                          ▲
                              Prometheus scrapes /metrics on each replica
```

## 8.1 REST API (FastAPI)

The service is written with FastAPI (`api/main.py`) and runs under the Uvicorn server. FastAPI was chosen because it validates request bodies automatically, generates interactive documentation at `/docs`, and handles many concurrent requests.

| Method | Path | Purpose |
|---|---|---|
| POST | `/predict` | upload a CSV file of traffic records |
| POST | `/predict/json` | send a JSON list of records |
| GET | `/health` | health check; also names the container that answered |
| GET | `/status` | model in use, number of input features, S3 logging on or off, row limit, class names |
| GET | `/schema` | the 41 input columns in the expected order |
| GET | `/metrics` | Prometheus metrics (blocked at Nginx, scraped directly) |

A prediction request goes through four steps.

1. Validation. The request must contain at least one record and at most 10,000 (`MAX_ROWS`). Every one of the 41 columns listed in `data/feature_schema.json` must be present. Extra columns, such as a `label` column in a test file, are dropped, and the remaining columns are put in a fixed order. A CSV upload must have a `.csv` name.
2. Encoding. The fitted preprocessor from Section 6.3 turns the 41 raw columns into the 122 features the model was trained on. Training and serving use the same code and the same saved parameters (`data/preprocessor.json`), so a record is encoded the same way in both.
3. Prediction. The model returns a probability for each of the five classes. The API reports the most likely class, its probability as the confidence, and `is_attack`, which is true for every class except `normal`.
4. Logging. The predictions are written to S3 in a background task after the response has been sent, so a slow S3 call does not delay the client.

The response also says which container answered and which model was used. A response for two records has this shape:

```json
{"instance": "b393d0fce56a", "model": "cnn-lstm", "count": 2, "attacks": 1,
 "predictions": [{"row": 0, "label": "normal", "confidence": 0.9991, "is_attack": false},
                 {"row": 1, "label": "dos",    "confidence": 0.9998, "is_attack": true}]}
```

Errors get specific status codes so that a client can tell what went wrong: 400 for an empty or unreadable file, 413 for too many rows, 415 for a file that is not a CSV, 422 for missing columns (with the list of missing names), and 500 if the model fails.

### Model loading and fallback

The model is loaded once when a container starts, not on every request. `models/cnn_lstm/inference.py` loads `cnn_lstm.keras` and the preprocessor, checks that the model's input size matches the preprocessor's output (122) and that its output size matches the number of classes (5), and then exposes a `predict(df)` function. If the model file is missing or does not match, the import fails on purpose and the API falls back in a fixed order: first the CNN-LSTM, then the DNN (whose weights are small enough to ship inside the image), and finally a random placeholder used only for testing. `/health` always reports which one is running, so a deployment that is missing the real model shows up at once.

## 8.2 Containers (Docker)

The API is packaged as a Docker image (`Dockerfile`) based on `python:3.11-slim`.

* Dependencies are installed in their own layer before the application code is copied, so changing the code does not reinstall TensorFlow and a rebuild takes seconds.
* The container runs as a normal user (`appuser`), not as root.
* The image contains the code and the preprocessor but not the CNN-LSTM model file. The model is mounted read-only from `saved_models/` at run time. On the cloud VM the deployment job first downloads the newest model from S3 into that folder. This keeps the image small and lets a new model be deployed without rebuilding it.
* A health check calls `/health` every 30 seconds, waits 40 seconds after start-up for the model to load, and marks the container unhealthy after three failures in a row.

Docker Compose (`docker-compose.yml`) runs the full system on one machine. The `api` service is started with two replicas and the restart policy `unless-stopped`, so Docker restarts a replica that crashes. Nginx is configured to wait until the API reports healthy before it starts, so it never forwards requests to a container that is still loading the model. Prometheus and Grafana belong to an optional `monitoring` profile (Section 9).

## 8.3 Load balancing (Nginx)

Nginx is the single entry point on port 80. Clients never talk to an API container directly.

* Requests to `/api/...` and to the API paths (`/predict`, `/health`, `/status`, `/schema`, `/docs`) are forwarded to the upstream group `ids_api`, which points at the Compose service name `api`. Docker's internal DNS returns one address per replica, and Nginx sends requests to them in turn (round robin).
* Every forwarded response gets an `X-Served-By` header with the address of the replica that answered, and the access log records the same address. This is how the load balancing can be checked from outside.
* `/metrics` is blocked at Nginx, so the internal metrics are not public. Prometheus reads them from each replica directly on the internal Docker network.
* Nginx also serves the project website and the console from `website/`, and the results files from `results/` as a JSON directory listing, which the console uses to draw the model comparison.
* Uploads up to 10 MB are accepted, and the API is given up to 120 seconds to answer a large batch.

To add capacity, the API is scaled with `docker compose up -d --scale api=3`. Prometheus finds the new replica on its own. Nginx resolves the service name when it starts, so it has to be restarted (`docker compose restart nginx`) to include a replica added later. A production setup would use a resolver with periodic re-resolution or a managed load balancer for this.

## 8.4 Why this design

Running more than one replica means one container can fail or restart without taking the service down, and the work of a busy period is shared. Keeping the model out of the image, loading it once at start-up, and exposing which model and container answered each request make the service easy to update and easy to check. The same Compose file runs on a laptop and on the Oracle Cloud VM (Section 7), so what is tested locally is what is deployed.

Measurements of this setup under load are in Section 10.
