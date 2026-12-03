# Literature review, papers 13 to 15 (Person 4)

Scope: the classical baselines (SVM, Random Forest, Naive Bayes) and intrusion detection in the cloud. These
three papers support Section 6.5 (baseline comparison), Section 7 (deployment stack) and Section 11 (conclusion).

## Paper 13. Support-vector networks

C. Cortes and V. Vapnik, "Support-vector networks," *Machine Learning*, vol. 20, no. 3, pp. 273-297, 1995,
doi: 10.1007/BF00994018.

* **What it does.** Introduces the support-vector machine: a classifier that finds the boundary with the
  widest margin between two classes, and uses kernel functions so the boundary can be non-linear. A soft
  margin lets it tolerate noisy or overlapping data.
* **What we took from it.** The SVM baseline (RBF kernel, class weights for the rare classes). On the
  official KDDTest+ file it scores 0.7597 accuracy, slightly below the DNN (0.7814) and above the CNN-LSTM
  (0.7530). A classical model that is this close to the deep models is the reason the project reports all
  seven models on the same data instead of assuming deep learning always wins.

## Paper 14. Random forests

L. Breiman, "Random forests," *Machine Learning*, vol. 45, no. 1, pp. 5-32, 2001,
doi: 10.1023/A:1010933404324.

* **What it does.** Describes an ensemble of decision trees, each trained on a random sample of the data and
  a random subset of the features, whose votes are combined. Shows that the error converges as trees are
  added and depends on the strength of the individual trees and the correlation between them.
* **What we took from it.** The Random Forest baseline. It reaches the highest ROC-AUC of all seven models
  (0.9455) while having a lower accuracy on the official test file (0.7385). That gap is the same
  pattern the deep models show: the ranking of the classes is good, but attack types that never appeared in
  training (the R2L and U2R classes) are often assigned to the wrong class. It is also fast to train
  (about 10 seconds), which matters for a system that must be retrained as new attacks appear.

## Paper 15. Intrusion detection in the cloud

C. Modi, D. Patel, B. Borisaniya, H. Patel, A. Patel and M. Rajarajan, "A survey of intrusion detection
techniques in cloud," *Journal of Network and Computer Applications*, vol. 36, no. 1, pp. 42-57, 2013,
doi: 10.1016/j.jnca.2012.05.003.

* **What it does.** Surveys intrusion detection methods for cloud computing, grouping them by where they run
  (host, network, hypervisor, distributed) and how they detect (signature, anomaly, hybrid). Discusses the
  cloud-specific problems: shared resources, virtualisation, scale, and the need for detection that does not
  become a single point of failure.
* **What we took from it.** The design argument for the deployment stack. The detector is a service behind
  a load balancer with two replicas, so one failing container does not stop detection. Every prediction is
  logged to object storage and the service exports metrics, so the operator can audit what was detected and
  watch the system. It runs on an IaaS virtual machine (Oracle Cloud Free Tier) and is redeployed by CI/CD
  on every push, so a change to the detector reaches production without manual steps.

## How these papers shape Person 4's work

| Decision in the project | Supported by |
|---|---|
| Train SVM, Random Forest and Naive Bayes on the same data as the deep models | Papers 4, 13, 14 |
| Report ROC-AUC next to accuracy, because the two rank the models differently | Paper 14 |
| Class weights for the rare classes in the baselines | Paper 13 |
| Two API replicas behind Nginx, prediction logs in S3, Prometheus metrics | Paper 15 |
| Deploy on an IaaS VM with automatic redeployment | Paper 15 |

Before submission, check the page ranges and DOIs against the publisher pages.
