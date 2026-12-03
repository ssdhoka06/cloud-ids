# 9 Monitoring with Prometheus and Grafana

A deployed IDS has to be watched as well as run: whether every replica is up, how much traffic arrives, how many records are classified as attacks, and how long the model takes. Prometheus collects these numbers and Grafana shows them on a dashboard.

## 9.1 Metrics exposed by the API

Each API replica publishes its metrics in the Prometheus text format at `/metrics`. Two groups of metrics are available.

| Metric | Type | Meaning |
|---|---|---|
| `http_requests_total` | counter | requests per endpoint, method and status class (2xx, 4xx, 5xx) |
| `http_request_duration_seconds` | histogram | full request time per endpoint, including reading the input and preprocessing |
| `ids_predictions_total` | counter | predictions made, by predicted class |
| `ids_attacks_detected_total` | counter | records classified as DoS, Probe, R2L or U2R |
| `ids_inference_seconds` | histogram | time spent inside the model only |

The first two come from the `prometheus-fastapi-instrumentator` library and are the same for any web service. The last three are specific to this project and are updated in `api/main.py` every time the model runs.

## 9.2 Prometheus

Prometheus (`monitoring/prometheus.yml`) collects the metrics every 15 seconds. It does not have a fixed list of API addresses. It asks Docker's internal DNS for the service name `api` every 30 seconds and scrapes every address it gets back, so a replica added with `--scale` is picked up without changing the configuration. Prometheus reaches the replicas directly on the internal network, because Nginx blocks `/metrics` from outside (Section 8.3). Collected data is kept in a Docker volume, so it survives a restart.

Four alert rules (`monitoring/alert_rules.yml`) are checked every 15 seconds.

| Alert | Condition | Must hold for | Severity |
|---|---|---|---|
| ApiReplicaDown | Prometheus cannot scrape a replica | 1 minute | critical |
| HighAttackRate | more than 1 record per second classified as an attack | 2 minutes | warning |
| SlowInference | 95th percentile of model time above 1 second | 5 minutes | warning |
| HighErrorRate | more than 5% of requests end in a 5xx error | 5 minutes | warning |

The "must hold for" period stops an alert from firing on a single spike. An alert is first shown as pending and becomes firing only when the condition has held for the whole period. The alerts are listed on the Prometheus Alerts page. Sending them by email or chat would need Alertmanager, which is not part of this project.

## 9.3 Grafana dashboard

Grafana (`monitoring/grafana/`) is set up entirely from files. On start-up it loads the Prometheus data source and the dashboard "Cloud IDS: API and model" from the repository, so nobody has to configure it by hand, and the dashboard opens as the home page. Visitors can view it without logging in; changing it needs the admin login.

| Panel | What it shows |
|---|---|
| Healthy API replicas | number of replicas Prometheus can reach; green at 2 |
| Requests per second | all API requests across every replica |
| Attacks detected | records classified as an attack in the selected time range |
| Inference time p95 | 95% of model calls are faster than this |
| Requests per replica | one line per container; similar lines mean Nginx spreads the load evenly |
| Predictions per second by class | stacked by predicted class |
| Predictions by class | share of each class over the time range |
| API latency by endpoint (p95) | full request time per endpoint |
| Responses by status | 2xx, 4xx and 5xx responses per second |

The dashboard refreshes every 10 seconds and shows the last 30 minutes by default.

## 9.4 Running it

Prometheus and Grafana are in the `monitoring` profile of `docker-compose.yml`, so they start only when asked for:

```
docker compose --profile monitoring up -d
python monitoring/send_traffic.py --requests 400
```

`send_traffic.py` sends batches of records from `data/demo_traffic.csv` through Nginx and prints which replica answered each request, so the dashboard has live data. Grafana is then at `http://localhost:3000` and the Prometheus alerts at `http://localhost:9090/alerts`.

In the current deployment the monitoring stack runs on a team member's machine. It is not started on the Oracle Cloud VM, because the deployment job starts only the API and Nginx and the VM opens only ports 22 and 80. Running it on the VM would need the monitoring profile in the deployment job and either two more open ports or Grafana served through Nginx.

Figures: `report/figures/grafana_dashboard.png` and `report/figures/prometheus_alerts.png`. The results of the monitoring test are in Section 10.
