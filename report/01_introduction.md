# 1. Introduction

Organisations now run a large share of their services on cloud platforms. A cloud service is reachable
from anywhere on the internet, shared between many users and often scaled automatically, which makes it an
attractive target. Attacks such as denial of service floods, port scans, password guessing and privilege
escalation arrive as ordinary-looking network traffic, and a defender has to separate them from normal
traffic quickly and at scale.

An intrusion detection system (IDS) monitors network traffic and raises an alert when a connection looks
malicious. Traditional signature-based systems compare traffic against a list of known attack patterns.
They are fast and precise on attacks they have seen, but they miss new variants and need constant manual
updates. Anomaly-based systems built on machine learning learn what normal and attack traffic look like
from labelled examples, and can generalise to variations of known attacks.

Deep learning goes one step further. Convolutional and recurrent neural networks learn useful feature
combinations directly from the data instead of relying on hand-designed rules, and published results on
standard intrusion datasets show that they usually outperform classical classifiers such as Support Vector
Machines and Naive Bayes (see the literature review).

This project builds an intrusion detection system for cloud computing around deep learning, and treats the
cloud as part of the solution and not only as the place where the model runs:

* **Models.** A hybrid CNN-LSTM is the main model. A standalone CNN, a standalone LSTM and a deep neural
  network (DNN) are trained on the same data to show what each part contributes, and three classical
  models (SVM, Random Forest, Naive Bayes) serve as baselines. All are scored with the same metrics:
  accuracy, precision, recall, F1-score, ROC-AUC and the confusion matrix.
* **Cloud storage.** Datasets, trained model versions and every prediction made by the system are stored in
  Amazon S3, with access limited by an IAM user that can reach only that bucket.
* **Cloud training and serving.** Training uses an on-demand cloud GPU (Google Colab). The trained model is
  served by a REST API in Docker containers, balanced across replicas by Nginx, and run on an Oracle Cloud
  virtual machine.
* **Operations.** A GitHub Actions pipeline rebuilds and redeploys the system on every code push, and
  Prometheus and Grafana show live request, attack and latency metrics.

The report describes the problem and data (Sections 1 to 6.3), the models and their evaluation, and the
cloud deployment, and compares the deep learning models with the classical baselines.
