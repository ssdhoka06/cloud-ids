# Data, preprocessing and S3 (Person 1)

Dataset: **NSL-KDD**. 41 raw features per network connection, 5 classes.

| Class | Meaning | Train | Val | Test (KDDTest+) |
|---|---|---|---|---|
| `normal` (0) | Normal traffic | 53,874 | 13,469 | 9,711 |
| `dos` (1) | Denial of service | 36,741 | 9,186 | 7,460 |
| `probe` (2) | Scanning and probing | 9,318 | 2,329 | 2,421 |
| `r2l` (3) | Remote to local | 796 | 199 | 2,885 |
| `u2r` (4) | User to root | 42 | 10 | 67 |

The integer in brackets is the label stored in `y_*.npy`. The order is fixed in
`data/processed/label_classes.json`: `["normal", "dos", "probe", "r2l", "u2r"]`.

## What every teammate needs

### Get the data (pick one)

```bash
python data/preprocess.py                 # downloads NSL-KDD, preprocesses, writes everything below
python data/s3_utils.py pull-data         # or download the finished files from S3 (needs the AWS keys)
```

Files in `data/processed/` (not in git, about 70 MB):

| File | Content |
|---|---|
| `X_train.npy`, `X_val.npy`, `X_test.npy` | float32, shape `(n, 122)`, all values in [0, 1] |
| `y_train.npy`, `y_val.npy`, `y_test.npy` | int64 labels 0 to 4 |
| `label_classes.json` | class names, list index = label |
| `class_weights.json` | per-class weights for the imbalance, `{"0": 0.61, ..., "4": 21.9}` |
| `feature_names.json` | names of the 122 encoded columns |
| `metadata.json` | sizes, class counts, cleaning report, split mode |

All seven models (4 deep learning, 3 classical) must train and test on exactly these files.

### How to use them

```python
import numpy as np, json
X_train = np.load("data/processed/X_train.npy")          # (100771, 122)
y_train = np.load("data/processed/y_train.npy")
classes = json.load(open("data/processed/label_classes.json"))
class_weight = {int(k): v for k, v in json.load(open("data/processed/class_weights.json")).items()}
model.fit(X_train, y_train, class_weight=class_weight)    # recommended, see "Preprocessing steps" below
```

* **CNN and LSTM** reshape to `(n, 122, 1)`. **DNN and the sklearn baselines** use the 2D array directly.
* sklearn: `RandomForestClassifier` and `SVC` accept `class_weight=class_weight`. Naive Bayes has no
  class weights, that is fine.

### Serving: Person 2 (inference.py) and Person 3 (API)

The API receives **raw** records (the 41 columns of `data/feature_schema.json`), not the 122 encoded
numbers. `predict(df)` must encode them with the same preprocessor used in training:

```python
from data.preprocess import load_preprocessor

pre = load_preprocessor()           # reads data/preprocessor.json (committed to git, about 9 KB)
X = pre.transform(df)               # float32 (len(df), 122); reshape to (n, 122, 1) for CNN-LSTM
```

`api/main.py` already selects the 41 columns in schema order before calling `predict(df)`. The
preprocessor tolerates real-world input: missing or non-numeric values become the training median,
numbers outside the training range are clipped, unseen categories become all zeros, and text is
case-insensitive. It raises `ValueError` only if a column is absent. Return labels using
`load_classes()` from the same module, or `data/processed/label_classes.json` (lowercase names, so the
web console and `NORMAL_LABELS` in the API recognise them).

`data/preprocess.py` and `data/preprocessor.json` are copied into the Docker image by the Dockerfile.
The preprocessor only needs numpy and pandas.

## `feature_schema.json`

The contract for the API, the demo file and the web console. It lists the 41 raw columns in order, with
type, observed range or allowed categories, and a description. `api/main.py` reads
`schema["features"][i]["name"]`. Extra columns such as `label` are ignored.
`data/demo_traffic.csv` has 40 real records from KDDTest+ in this format (12 normal, 10 dos, 8 probe,
6 r2l, 4 u2r) for `curl -X POST http://localhost/predict -F "file=@data/demo_traffic.csv"`.

## Preprocessing steps (fitted on the training split only)

1. Label mapping: the 39 specific attack names collapse to the 4 families (`ATTACK_FAMILY` in `preprocess.py`).
2. Cleaning: no missing cells in either file. 9 duplicate rows removed from the training file.
   The official test file is left untouched so results are comparable with published work.
3. Numeric columns: median imputation, then `log1p` on the 9 heavy tailed columns
   (`duration, src_bytes, dst_bytes, num_compromised, num_root, count, srv_count, dst_host_count,
   dst_host_srv_count`), then min-max scaling to [0, 1].
4. Categorical columns: one-hot encoding of `protocol_type` (3), `service` (70) and `flag` (11).
5. Result: 38 numeric + 84 one-hot = **122** features.
6. Imbalance: smoothed inverse-frequency class weights, `sqrt(N / (k * count))`. Plain balanced weights
   would give `u2r` a weight near 500 and make training unstable.

## Split: official vs random

Default `python data/preprocess.py` (`--split official`):

* train 100,771 and validation 25,193: a stratified 80/20 split of KDDTrain+ (seed 42).
* test 22,544: the official **KDDTest+** file. It contains 17 attack types that never appear in
  training, so it measures generalization to new attacks.

**Expect roughly 75% test accuracy, not 99%.** A Random Forest sanity check on these files gives 99.9% on
validation and 74.8% on KDDTest+, which matches the published literature on this benchmark. The gap is
the new attack types, not a bug. Quote both numbers in the presentation.

`--split random` pools both files into a stratified 70/15/15 split, which scores 99%+ but does not
test unseen attacks. Everyone must use the same split mode. The default is the one the project uses.

## S3 (`s3_utils.py`)

```
s3://<bucket>/data/raw/                    original NSL-KDD files
s3://<bucket>/data/processed/              the files above
s3://<bucket>/models/<name>/<version>/     model versions (Person 2 uploads with upload_model)
s3://<bucket>/models/<name>/latest/        newest version of each model
s3://<bucket>/prediction-logs/YYYY/MM/DD/  one .jsonl file per API request
```

```python
from data.s3_utils import log_to_s3, upload_model, download_model
log_to_s3(predictions, source="container-id")                 # the API already does this
upload_model("cnn_lstm", "saved_models/cnn_lstm.keras")       # also refreshes models/cnn_lstm/latest/
download_model("cnn_lstm", "saved_models")                    # on the VM, fetch the newest
```

Command line: `python data/s3_utils.py ping | push-data | pull-data | push-model | pull-model | logs | list`.
Environment: `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`.
Without `S3_BUCKET` set, `log_to_s3()` silently does nothing, so local runs need no AWS account.

One log line looks like:

```json
{"timestamp": "2026-12-02T10:15:30.123+00:00", "batch_id": "9f1c...", "source": "a1b2c3d4e5f6",
 "row": 0, "label": "dos", "confidence": 0.9731, "is_attack": true}
```

AWS account setup: see [deploy/aws/README.md](../deploy/aws/README.md).

## Tests

```bash
python -m pytest data -q      # preprocessing, schema/preprocessor/demo agreement, S3 logging (mocked S3)
```
