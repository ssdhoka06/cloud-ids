FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TF_CPP_MIN_LOG_LEVEL=2 \
    MODEL_DIR=/app/saved_models

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first so Docker caches this layer
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

# Application code
COPY api/ api/
COPY common/ common/
COPY models/cnn_lstm/ models/cnn_lstm/
COPY models/dnn/inference.py models/dnn/dnn_weights.npz models/dnn/
COPY data/s3_utils.py data/preprocess.py data/preprocessor.json data/feature_schema.json data/

# Run as a non-root user
RUN useradd --create-home appuser && mkdir -p /app/saved_models && chown -R appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fs http://localhost:8000/health || exit 1

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
