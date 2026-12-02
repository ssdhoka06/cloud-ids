# Intrusion Detection System for Cloud Computing using Deep Learning

A deep learning intrusion detection system (IDS) that classifies network traffic as normal or as an attack type (DoS, Probe, R2L, U2R). The main model is a hybrid CNN-LSTM, compared against standalone CNN, LSTM and DNN models and three classical machine learning baselines. The trained model is served as a REST API, containerized with Docker, load balanced with Nginx, and deployed on a free-tier cloud VM through a GitHub Actions CI/CD pipeline.

Cloud Computing course project.

## Architecture

```
Client request
      |
      v
Nginx load balancer
      |
      +--> API container 1 (FastAPI + CNN-LSTM)
      +--> API container 2 (FastAPI + CNN-LSTM)
      |
      v
Prediction returned to client
      |
      +--> Prediction log saved to AWS S3
      +--> Metrics scraped by Prometheus, shown in Grafana

GitHub push --> GitHub Actions --> build Docker image --> redeploy on Oracle Cloud VM
```

## Cloud concepts covered

| Concept | Tool |
|---|---|
| Cloud GPU training | Google Colab |
| Cloud storage | AWS S3 (datasets, model versions, prediction logs) |
| Access control | AWS IAM user limited to one bucket |
| Containerization | Docker |
| Load balancing | Nginx across two API replicas |
| Scaling (simulated) | `docker compose up --scale` |
| IaaS deployment | Oracle Cloud Free Tier VM |
| CI/CD | GitHub Actions |
| Monitoring | Prometheus and Grafana |

## Models

| Model | Type | Owner |
|---|---|---|
| CNN-LSTM hybrid (main) | Deep learning | Person 2 |
| CNN | Deep learning | Person 1 |
| LSTM | Deep learning | Person 3 |
| DNN | Deep learning | Person 4 |
| SVM, Random Forest, Naive Bayes | Classical ML | Person 4 |

All deep learning models use the same training template (`common/train_template.py`) and are scored with the same script (`common/evaluate.py`): accuracy, precision, recall, F1-score, ROC-AUC and confusion matrix.

## Project structure

```
data/                 preprocessing, feature schema, S3 helpers
common/               shared training template and evaluation
models/cnn/           standalone CNN
models/cnn_lstm/      CNN-LSTM hybrid and inference.py
models/lstm/          standalone LSTM
models/dnn/           deep neural network
baselines/            SVM, Random Forest, Naive Bayes
results/              metrics files and comparison plots
api/                  FastAPI service
deploy/nginx/         Nginx load balancer config
monitoring/           Prometheus and Grafana config
.github/workflows/    CI/CD pipeline
report/               project report
```

## Dataset

**NSL-KDD**: 41 features, 5 classes (normal, dos, probe, r2l, u2r), preprocessed to 122 encoded features. Raw and processed data are stored in S3, not in this repository. `data/feature_schema.json` lists the 41 raw input columns, their order and their types. The models, the API and `data/demo_traffic.csv` all follow it. `data/preprocessor.json` is the fitted preprocessor the API uses to encode incoming records.

Test scores on the official `KDDTest+` file are around 75% because it contains 17 attack types that never appear in training. This is expected for this benchmark. Details, file formats and how to load the data: [data/README.md](data/README.md). AWS setup: [deploy/aws/README.md](deploy/aws/README.md).

## Running locally

Requires Python 3.10 or later and Docker Desktop.

```bash
# Set up the environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Get the data: preprocess it yourself, or download the finished files from S3
python data/preprocess.py
# python data/s3_utils.py pull-data

# Train a model (example: CNN-LSTM)
python models/cnn_lstm/train_cnn_lstm.py

# Start the API, two replicas and Nginx
docker compose up --build

# Send a test prediction
curl -X POST http://localhost/predict -F "file=@data/demo_traffic.csv"
```

To test scaling to three replicas:

```bash
docker compose up --scale api=3
```

## API endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/predict` | POST | Takes a CSV or JSON of traffic records, returns a label and confidence score for each |
| `/health` | GET | Health check for Docker and Nginx |
| `/metrics` | GET | Metrics for Prometheus |

## Deployment

Every push to `main` triggers `.github/workflows/deploy.yml`, which builds the Docker image, pushes it to GitHub Container Registry, and redeploys it on the Oracle Cloud VM over SSH.

The SSH key and AWS keys are stored as GitHub Secrets. Do not commit keys, `.env` files or `.pem` files.

## Team

| Person | Responsibilities |
|---|---|
| Person 1 | Dataset, preprocessing, CNN model, AWS S3 storage and logging |
| Person 2 | CNN-LSTM model, shared training template and evaluation, Prometheus and Grafana |
| Person 3 | LSTM model, FastAPI service, Docker, Nginx load balancing |
| Person 4 | DNN model, classical baselines, comparison chart, Oracle Cloud VM, CI/CD |

## Contributing

1. Create a branch: `git checkout -b your-name/feature`
2. Commit your changes and push the branch.
3. Open a pull request. One other team member reviews it before merging into `main`.
