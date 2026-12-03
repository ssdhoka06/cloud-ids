# 10 Results and system testing

Section 6.5 compares all seven models on overall metrics. This section looks more closely at the two recurrent models, the CNN-LSTM and the LSTM, then reports how the running system behaved when it was tested as a whole.

## 10.1 CNN-LSTM and LSTM on KDDTest+

| Metric | CNN-LSTM | LSTM |
|---|---|---|
| Accuracy | 0.7530 | 0.7452 |
| Precision (weighted) | 0.7918 | 0.7856 |
| Recall (weighted) | 0.7530 | 0.7452 |
| F1-score (weighted) | 0.7318 | 0.7112 |
| Macro F1 | 0.5928 | 0.58 |
| ROC-AUC (weighted, one vs rest) | 0.9284 | 0.9151 |
| Best validation accuracy | 0.9975 | 0.9858 |
| Training time | 1,206 s | 1,014 s |

The hybrid model is better than the LSTM on every overall metric. Both lose more than 20 percentage points between validation and test, which is the effect of the 17 attack types that appear only in the test file (Section 6.2).

### Per-class results

| Class | Test records | CNN-LSTM precision | CNN-LSTM recall | CNN-LSTM F1 | LSTM precision | LSTM recall |
|---|---|---|---|---|---|---|
| normal | 9,711 | 0.67 | 0.92 | 0.77 | 0.66 | 0.92 |
| DoS | 7,460 | 0.96 | 0.80 | 0.87 | 0.98 | 0.81 |
| Probe | 2,421 | 0.66 | 0.62 | 0.64 | 0.63 | 0.64 |
| R2L | 2,885 | 0.89 | 0.19 | 0.31 | 0.85 | 0.07 |
| U2R | 67 | 0.44 | 0.31 | 0.37 | 0.56 | 0.45 |

The two models behave almost the same on normal, DoS and Probe traffic. The difference is in the rare classes. The CNN-LSTM finds 19% of R2L attacks against 7% for the LSTM, almost three times as many, while the LSTM finds more U2R attacks (45% against 31%). U2R has only 67 test records, so a difference of 9 records moves its recall by more than 13 points, and this result is less reliable than the R2L one.

### Where the CNN-LSTM goes wrong

Confusion matrix of the CNN-LSTM on KDDTest+ (rows are the true class, columns the predicted class):

| True \ Predicted | normal | DoS | Probe | R2L | U2R |
|---|---|---|---|---|---|
| normal | 8,948 | 63 | 688 | 2 | 10 |
| DoS | 1,376 | 5,954 | 69 | 61 | 0 |
| Probe | 746 | 164 | 1,510 | 1 | 0 |
| R2L | 2,312 | 0 | 14 | 542 | 17 |
| U2R | 41 | 0 | 0 | 5 | 21 |

Almost every error is an attack labelled as normal. 80% of R2L records, 61% of U2R records, 31% of Probe records and 18% of DoS records are predicted as normal. The opposite error is much rarer: 763 of 9,711 normal connections (7.9%) are flagged as attacks, most of them as Probe.

Seen as a two-class problem (attack or not), the CNN-LSTM flags 65.1% of the 12,833 attack records and raises a false alarm on 7.9% of normal records. The model is careful about false alarms but misses many new attacks. This fits the cause described in Section 6.2. R2L makes up 12.8% of the test file but only 0.8% of the training file, and its test records include types that never appear in training, such as `snmpguess`. Many of these sessions look like ordinary logins on the 41 features.

When an attack is reported, it is usually real. Precision is 0.96 for DoS and 0.89 for R2L, so an operator who receives an alert from the system can trust it, even though the system does not catch every attack.

Figures: `results/plots/cnn_lstm_confusion_matrix.png`, `results/plots/cnn_lstm_roc_curve.png`, `results/plots/cnn_lstm_training_curves.png`, and the same three files for the LSTM.

## 10.2 System testing

The complete system was run locally with `docker compose --profile monitoring up -d --build`: two API replicas serving the CNN-LSTM, Nginx, Prometheus and Grafana.

| Test | How | Result |
|---|---|---|
| Automated tests | `python -m pytest api data -q` | 17 passed |
| Health | `curl http://localhost/health` | status ok, `"model": "cnn-lstm"`, 41 input features |
| Container health checks | output of `docker compose up` | both API replicas reported healthy |
| Load balancing | `monitoring/send_traffic.py`, 81 requests of 10 records through Nginx | replica 1 answered 41 requests, replica 2 answered 40, alternating |
| Demo file | `python models/cnn_lstm/inference.py data/demo_traffic.csv` | 24 of 40 records correct |
| Monitoring | Grafana dashboard during the traffic run | 2 healthy replicas, about 2 requests per second, only 2xx responses |
| Model speed | Grafana, inference time p95 | about 97 ms for a batch of 10 records |
| Alerting | 400 requests over several minutes | HighAttackRate went from inactive to pending, then to firing after 2 minutes; the other three alerts stayed inactive |

The automated tests cover the API endpoints (health, CSV and JSON prediction, an empty request returning 400, a wrong file type returning 415), a check that the DNN fallback tells an obvious SYN flood apart from ordinary web traffic, and the data preprocessing.

The load-balancing run shows Nginx's round robin working as intended: the two replicas took turns and ended one request apart. Grafana's "Requests per replica" panel showed the same thing, two almost identical lines (Figure `report/figures/grafana_dashboard.png`).

The 24 of 40 result on the demo file matches the test-set results. The demo records are taken from KDDTest+, so several of its attacks are new types that the model labels as normal.

The alert test shows the monitoring reacting to what the model sees. The demo traffic was 70% attacks, so the attack rate stayed above 1 per second; Prometheus marked the alert as pending at once and as firing after the required 2 minutes (Figure `report/figures/prometheus_alerts.png`).

## 10.3 Limits of these tests

The system tests ran on one laptop, not on the Oracle Cloud VM, and the load was light (about 2 requests per second). They show that the parts work together correctly. They are not a measure of the maximum throughput of the cloud deployment, which would need a load-testing tool such as Locust or k6 run against the VM.
