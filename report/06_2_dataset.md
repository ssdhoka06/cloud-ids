# 6.2 Dataset

## Choice of dataset

The project uses **NSL-KDD** (Tavallaee et al., 2009). It is the cleaned version of the KDD Cup 1999 data
set. The original KDD Cup 99 data has a large amount of redundancy: roughly 78% of its training records and
75% of its test records are duplicates, which makes classifiers favour the frequent records and inflates
test scores. NSL-KDD removes the redundant records and gives a more balanced difficulty.

Reasons for choosing NSL-KDD over UNSW-NB15 and CICIDS2017:

* it is small (about 150,000 records), so every one of the seven models can be trained repeatedly and
  compared on a free Colab GPU or a laptop CPU;
* it is the most widely used benchmark for deep learning IDS research, so the results can be compared
  directly with published papers;
* its fixed official train and test files, with unseen attack types in the test file, give a built-in
  generalisation test;
* its 41 features are already per-connection summaries, so a request to the API is a single row of numbers.

Its main limitation is age: the traffic comes from a simulated 1998 network and does not reflect modern
protocols and attacks. The report treats the results as a comparison between models and not as a claim
about present-day network security.

## Records and features

Each record describes one TCP, UDP or ICMP connection with 41 features and a label.

| Group | Features | Examples |
|---|---|---|
| Basic connection | 9 | `duration`, `protocol_type`, `service`, `flag`, `src_bytes`, `dst_bytes` |
| Content | 13 | `hot`, `num_failed_logins`, `logged_in`, `root_shell`, `num_file_creations` |
| Time-based traffic (2 s window) | 9 | `count`, `srv_count`, `serror_rate`, `same_srv_rate` |
| Host-based traffic (last 100 connections) | 10 | `dst_host_count`, `dst_host_srv_count`, `dst_host_serror_rate` |

Three features are categorical (`protocol_type` with 3 values, `service` with 70, `flag` with 11). The other
38 are numeric: 6 binary flags, 17 integer counts and byte totals, and 15 rates between 0 and 1. The complete
list, with types, observed ranges and descriptions, is in `data/feature_schema.json`.

## Classes

The 39 specific attack names in the files are grouped into four families, giving five classes:

| Class | Description | Example attacks |
|---|---|---|
| normal | Legitimate traffic | |
| DoS | Denial of service, exhausts a service | neptune, smurf, back, teardrop, pod |
| Probe | Scanning for open ports and services | satan, ipsweep, nmap, portsweep |
| R2L | Unauthorised access from a remote machine | guess_passwd, warezclient, ftp_write, imap |
| U2R | Privilege escalation to root | buffer_overflow, rootkit, loadmodule, perl |

## Size and distribution

| File | Records | normal | DoS | Probe | R2L | U2R |
|---|---|---|---|---|---|---|
| KDDTrain+ | 125,973 | 67,343 (53.5%) | 45,927 (36.5%) | 11,656 (9.3%) | 995 (0.8%) | 52 (0.04%) |
| KDDTest+ | 22,544 | 9,711 (43.1%) | 7,460 (33.1%) | 2,421 (10.7%) | 2,885 (12.8%) | 67 (0.3%) |

The training file has 22 attack types. The test file has 37, of which **17 never occur in training**
(for example `apache2`, `mailbomb`, `mscan`, `snmpguess`, `sqlattack`, `xterm`). R2L makes up 12.8% of the
test file but only 0.8% of the training file, so the test distribution is deliberately different from the
training distribution. Neither file has missing values. Figure: `report/figures/class_distribution.png`.

## Splits

| Split | Source | Records | Purpose |
|---|---|---|---|
| Train | 80% of KDDTrain+ (stratified, seed 42, after removing 9 duplicates) | 100,771 | fit models and the preprocessor |
| Validation | 20% of KDDTrain+ (stratified) | 25,193 | early stopping, tuning |
| Test | the official KDDTest+ file, unchanged | 22,544 | final reported scores |

Validation comes from the same distribution as training, so it can reach 99%+ accuracy. The test file
contains new attack types, so scores on it are lower; for this benchmark published deep learning results
are typically in the 75% to 85% range. As an independent check, a Random Forest trained on exactly these
splits scores 99.9% on validation and 74.8% on KDDTest+. Both numbers are reported, because the gap is the
honest measure of how well each model handles attacks it has not seen.

## Storage

The raw files and the processed arrays are stored in the project S3 bucket under `data/raw/` and
`data/processed/`, not in the git repository, so that every team member and the training environment use
byte-identical data.
