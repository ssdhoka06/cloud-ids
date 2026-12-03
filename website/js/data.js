/* ==========================================================================
   SITE CONTENT. Edit only this file to update the website.

   Each work has a status:
     "done"      finished: shows its image or headline number on the monitor
     "progress"  being worked on: shows an orange "In progress" pill
     "template"  not started: the monitor shows "NO SIGNAL" and a slot note

   To publish finished work: set status to "done", then fill
   screen (an image path OR a big number), kpis, links and images.
   ========================================================================== */
window.SITE = {
  email: "team@cloud-ids.example",            // TODO: put the team email here
  github: "https://github.com/ssdhoka06/cloud-ids",
  apiBase: "/api",                             // Nginx proxies /api/ to FastAPI

  team: [
    { name: "Layer 1 · Data", initials: "L1", role: "Data · CNN · Storage",
      focus: ["NSL-KDD preprocessing", "Standalone CNN", "AWS S3 and IAM", "Prediction logging"] },
    { name: "Layer 2 · Model", initials: "L2", role: "CNN-LSTM · Monitoring",
      focus: ["Training template", "CNN-LSTM model", "inference.py", "Prometheus and Grafana"] },
    { name: "Layer 3 · Service", initials: "L3", role: "LSTM · API · Containers",
      focus: ["Standalone LSTM", "FastAPI service", "Docker Compose", "Nginx load balancing"] },
    { name: "Layer 4 · Deployment", initials: "L4", role: "DNN · Baselines · Deployment",
      focus: ["DNN model", "SVM, Random Forest, Naive Bayes", "Comparison chart", "Oracle Cloud and CI/CD"] },
  ],

  works: [
    { id: "cnnlstm", title: "CNN-LSTM Hybrid", owner: "Layer 2 · Model", kind: "Main model", status: "done",
      text: "The main model, served by the API. Convolution layers pick out patterns between neighbouring features, then a bidirectional LSTM learns how those patterns relate across the whole connection.",
      screen: { big: "75.3%", label: "ACCURACY · KDDTEST+" },
      kpis: [["Accuracy", "75.3%"], ["ROC-AUC", "0.928"], ["Parameters", "133k"]],
      links: [["Training script", "https://github.com/ssdhoka06/cloud-ids/blob/main/models/cnn_lstm/train_cnn_lstm.py"],
              ["Inference", "https://github.com/ssdhoka06/cloud-ids/blob/main/models/cnn_lstm/inference.py"]],
      images: ["../results/plots/cnn_lstm_confusion_matrix.png", "../results/plots/cnn_lstm_training_curves.png", "../results/plots/cnn_lstm_roc_curve.png"], halo: "rgba(25,255,122,.22)" },

    { id: "dnn", title: "Deep Neural Network", owner: "Layer 4 · Deployment", kind: "Deep learning", status: "done",
      text: "Stacked fully connected layers with batch normalisation and dropout. The simplest deep model, and so far the strongest on attacks it has never seen.",
      screen: { big: "78.1%", label: "ACCURACY · KDDTEST+" },
      kpis: [["Accuracy", "78.1%"], ["F1-score", "0.763"], ["Training", "65 s"]],
      links: [["Training script", "https://github.com/ssdhoka06/cloud-ids/blob/main/models/dnn/train_dnn.py"]],
      images: ["../results/plots/dnn_confusion_matrix.png", "../results/plots/dnn_training_curves.png"], halo: "rgba(25,255,122,.22)" },

    { id: "cnn", title: "Standalone CNN", owner: "Layer 1 · Data", kind: "Deep learning", status: "done",
      text: "1D convolutions slide across the 122 encoded features of each connection to find local combinations that signal an attack.",
      screen: { img: "../results/plots/cnn_confusion_matrix.png" },
      kpis: [["Accuracy", "74.4%"], ["ROC-AUC", "0.932"]],
      links: [["Training script", "https://github.com/ssdhoka06/cloud-ids/blob/main/models/cnn/train_cnn.py"]],
      images: ["../results/plots/cnn_confusion_matrix.png", "../results/plots/cnn_roc_curve.png"], halo: "rgba(90,200,250,.20)" },

    { id: "lstm", title: "Standalone LSTM", owner: "Layer 3 · Service", kind: "Deep learning", status: "done",
      text: "A recurrent model on its own. It reads the 122 encoded features of each connection as a sequence, one value per step, to show what the convolution layers add to the hybrid.",
      screen: { img: "../results/plots/lstm_confusion_matrix.png" },
      kpis: [["Accuracy", "74.5%"], ["ROC-AUC", "0.915"], ["Parameters", "30,533"]],
      links: [["Training script", "https://github.com/ssdhoka06/cloud-ids/blob/main/models/lstm/train_lstm.py"]],
      images: ["../results/plots/lstm_confusion_matrix.png", "../results/plots/lstm_training_curves.png", "../results/plots/lstm_roc_curve.png"], halo: "rgba(191,90,242,.18)" },

    { id: "baselines", title: "Classical Baselines", owner: "Layer 4 · Deployment", kind: "SVM · Random Forest · Naive Bayes", status: "done",
      text: "Three classical models trained on exactly the same data, so the comparison with deep learning is fair.",
      screen: { img: "../results/plots/model_comparison.png" },
      kpis: [["SVM", "76.0%"], ["Random Forest", "73.9%"], ["Naive Bayes", "56.1%"]],
      links: [["Baselines script", "https://github.com/ssdhoka06/cloud-ids/blob/main/baselines/train_baselines.py"]],
      images: ["../results/plots/model_comparison.png"], halo: "rgba(255,159,10,.16)" },

    { id: "storage", title: "S3 Storage & IAM", owner: "Layer 1 · Data", kind: "Cloud storage", status: "done",
      text: "One private bucket for datasets, model versions and a log of every prediction, reached through an IAM user that can touch nothing else.",
      screen: { big: "S3", label: "DATA · MODELS · LOGS" },
      kpis: [["Buckets", "1"], ["IAM scope", "1 bucket"]],
      links: [["AWS setup", "https://github.com/ssdhoka06/cloud-ids/blob/main/deploy/aws/README.md"]], images: [], halo: "rgba(255,159,10,.16)" },

    { id: "api", title: "API, Docker & Nginx", owner: "Layer 3 · Service", kind: "Serving", status: "done",
      text: "A FastAPI service with /predict, /health and /metrics, packed into Docker containers and load balanced by Nginx across two replicas. Docker restarts a replica that fails its health check.",
      screen: { big: "×2", label: "API REPLICAS" },
      kpis: [["Replicas", "2"], ["Endpoints", "6"], ["Health check", "every 30 s"]],
      links: [["API code", "https://github.com/ssdhoka06/cloud-ids/blob/main/api/main.py"],
              ["Docker Compose", "https://github.com/ssdhoka06/cloud-ids/blob/main/docker-compose.yml"],
              ["Nginx config", "https://github.com/ssdhoka06/cloud-ids/blob/main/deploy/nginx/nginx.conf"]],
      images: [], halo: "rgba(90,200,250,.18)" },

    { id: "monitoring", title: "Prometheus & Grafana", owner: "Layer 2 · Model", kind: "Monitoring", status: "done",
      text: "Prometheus scrapes every API replica every 15 seconds. Grafana shows requests per replica, attacks detected, predictions by class and inference time, and four alert rules watch for problems.",
      screen: { img: "assets/grafana_dashboard.png" },
      kpis: [["Alert rules", "4"], ["Scrape", "every 15 s"], ["Dashboard panels", "9"]],
      links: [["Prometheus config", "https://github.com/ssdhoka06/cloud-ids/blob/main/monitoring/prometheus.yml"],
              ["Alert rules", "https://github.com/ssdhoka06/cloud-ids/blob/main/monitoring/alert_rules.yml"]],
      images: ["assets/grafana_dashboard.png", "assets/prometheus_alerts.png"], halo: "rgba(255,69,58,.16)" },

    { id: "cicd", title: "Oracle Cloud & CI/CD", owner: "Layer 4 · Deployment", kind: "Deployment", status: "progress",
      text: "Every push to main is tested and built into an ARM Docker image by GitHub Actions, then pushed to the container registry. The last step redeploys it on an Oracle Cloud VM and health checks it. That step runs once the VM exists; until then it is skipped.",
      screen: { big: "CI/CD", label: "TEST → BUILD → DEPLOY" },
      kpis: [["Pipeline jobs", "3"], ["Target", "ARM64 VM"]],
      links: [["Workflow", "https://github.com/ssdhoka06/cloud-ids/blob/main/.github/workflows/deploy.yml"]], images: [], halo: "rgba(25,255,122,.20)" },
  ],

  // Shown in the results chart. Live values are read from results/results_<key>.json when available.
  models: [
    { key: "cnn_lstm", label: "CNN-LSTM", kind: "deep" }, { key: "cnn", label: "CNN", kind: "deep" },
    { key: "lstm", label: "LSTM", kind: "deep" }, { key: "dnn", label: "DNN", kind: "deep" },
    { key: "rf", label: "Random Forest", kind: "classical" }, { key: "svm", label: "SVM", kind: "classical" },
    { key: "nb", label: "Naive Bayes", kind: "classical" },
  ],
  fallbackResults: {
    cnn: { accuracy: 0.7436, precision: 0.7476, recall: 0.7436, f1_score: 0.7174, roc_auc: 0.9317 },
    dnn: { accuracy: 0.7814, precision: 0.8077, recall: 0.7814, f1_score: 0.7631, roc_auc: 0.916 },
    rf:  { accuracy: 0.7385, precision: 0.8005, recall: 0.7385, f1_score: 0.6911, roc_auc: 0.9455 },
    svm: { accuracy: 0.7597, precision: 0.7304, recall: 0.7597, f1_score: 0.7256, roc_auc: 0.9286 },
    nb:  { accuracy: 0.5605, precision: 0.6729, recall: 0.5605, f1_score: 0.532,  roc_auc: 0.6955 },
    lstm: { accuracy: 0.7452, precision: 0.7856, recall: 0.7452, f1_score: 0.7112, roc_auc: 0.9151 },
    cnn_lstm: { accuracy: 0.753, precision: 0.7918, recall: 0.753, f1_score: 0.7318, roc_auc: 0.9284 },
  },

  pipeline: ["Traffic", "Preprocess", "CNN-LSTM", "FastAPI", "Nginx", "S3 logs", "Grafana", "Oracle Cloud"],
};
