# 2. Problem Statement

**Given** a record describing one network connection (its protocol, service, duration, bytes transferred,
error rates and 36 other features), **decide** whether the connection is normal or an attack, and if it is
an attack, which family it belongs to: denial of service (DoS), probing (Probe), remote-to-local (R2L) or
user-to-root (U2R). Return the decision with a confidence score, in real time, for many clients at once.

This is a five-class classification problem on tabular data with three properties that make it hard:

1. **Severe class imbalance.** In the NSL-KDD training file 53% of connections are normal and 36% are DoS,
   while U2R attacks are 52 records out of 125,973 (0.04%). A model that ignores the rare classes can still
   report high accuracy while missing the most dangerous attacks.
2. **New attacks at test time.** The official test file contains 17 attack types that never appear in the
   training file. A useful IDS must generalise to attack variants it has not been trained on, so accuracy
   on that file is a realistic and much lower measure than accuracy on held-out training data.
3. **Heterogeneous features.** The inputs mix categorical fields (protocol, service, connection flag),
   counts and byte totals spanning many orders of magnitude, and rates between 0 and 1, so careful
   preprocessing is required before any neural network can use them.

Beyond the model, the system has to work as a cloud service. The objectives that follow from this are:

* build and compare deep learning and classical models on one shared, identical dataset and metric set;
* store datasets, model versions and prediction logs durably and securely in cloud storage;
* serve predictions through a scalable, load-balanced REST API running in containers;
* deploy to a cloud virtual machine automatically on every code change, and monitor the running service.
