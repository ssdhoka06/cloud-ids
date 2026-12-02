# Literature review, papers 1 to 4 (Person 1)

Scope: the dataset, how it should be prepared and evaluated, and convolutional networks for intrusion
detection. These four papers support Sections 1, 2, 6.2, 6.3 and the CNN model.

> Note for the team: the work distribution says "Papers 1 to 4" without naming them. These four were chosen
> to match Person 1's topics. If the team has a different list, swap the entries but keep the one-line
> "what we took from it" lines. Person 4's final IEEE reference list should contain these in this order.

## Paper 1. NSL-KDD and the problems of KDD Cup 99

M. Tavallaee, E. Bagheri, W. Lu and A. A. Ghorbani, "A detailed analysis of the KDD CUP 99 data set,"
in *Proc. IEEE Symposium on Computational Intelligence for Security and Defense Applications (CISDA)*,
Ottawa, ON, Canada, 2009, pp. 1-6, doi: 10.1109/CISDA.2009.5356528.

* **What it does.** Analyses the KDD Cup 99 data, the most used benchmark for intrusion detection, and
  finds two serious problems: about 78% of training records and 75% of test records are duplicates, so
  classifiers are rewarded for memorising frequent records. The authors build NSL-KDD by removing the
  redundant records and by selecting records so that difficulty levels are better spread.
* **What we took from it.** The dataset itself, its official `KDDTrain+` and `KDDTest+` split, and the
  reason to report results on the official test file, which includes attack types absent from training.

## Paper 2. Survey of network-based intrusion detection data sets

M. Ring, S. Wunderlich, D. Scheuring, D. Landes and A. Hotho, "A survey of network-based intrusion
detection data sets," *Computers & Security*, vol. 86, pp. 147-167, 2019, doi: 10.1016/j.cose.2019.06.005.

* **What it does.** Defines 15 properties for judging how suitable an intrusion data set is (for example
  size, kind of traffic, labelling, anonymisation, recording environment), groups them into five
  categories, and compares the data sets that exist, including KDD Cup 99, NSL-KDD, UNSW-NB15 and
  CICIDS2017. Ends with recommendations for creating and using such data sets.
* **What we took from it.** The criteria we used to choose NSL-KDD over UNSW-NB15 and CICIDS2017
  (size, comparability with published work, labelled and ready to use), and the honest statement of its
  main limitation: it is old, simulated traffic, so results compare models and do not describe today's networks.

## Paper 3. CNN-based intrusion detection

K. Wu, Z. Chen and W. Li, "A novel intrusion detection model for a massive network using convolutional
neural networks," *IEEE Access*, vol. 6, pp. 50850-50859, 2018, doi: 10.1109/ACCESS.2018.2868993.

* **What it does.** Proposes a CNN-based intrusion detection model. The traffic features are converted into
  an image-like format so that convolution can be applied, and a weighted cost function is used to deal with
  the imbalance between classes in raw traffic data.
* **What we took from it.** Two design ideas: treating each record as a structured grid or sequence so that
  convolution filters can learn combinations of neighbouring features (our CNN reads the 122 encoded
  features as a one-dimensional signal), and using a class-weighted loss instead of discarding data to
  handle imbalance (our `class_weights.json`).

## Paper 4. Deep learning for intelligent intrusion detection

R. Vinayakumar, M. Alazab, K. P. Soman, P. Poornachandran, A. Al-Nemrat and S. Venkatraman, "Deep learning
approach for intelligent intrusion detection system," *IEEE Access*, vol. 7, pp. 41525-41550, 2019,
doi: 10.1109/ACCESS.2019.2895334.

* **What it does.** A large comparison of deep neural networks against classical machine learning
  classifiers for intrusion detection, run over several public data sets including NSL-KDD, and proposes a
  scalable framework for deploying such a system.
* **What we took from it.** Support for the project's central comparison (deep learning models against SVM,
  Random Forest and Naive Bayes on identical data), and the point that a practical IDS must also be
  deployable at scale, which motivates the containerised, load-balanced cloud design.

## How these papers shape Person 1's work

| Decision in the project | Supported by |
|---|---|
| Use NSL-KDD with its official train and test files | Papers 1, 2 |
| Report the lower test-file score next to the validation score | Paper 1 |
| State the age and simulation limitation openly | Paper 2 |
| 1D convolution over the encoded features | Paper 3 |
| Class weighting for U2R and R2L | Paper 3 |
| Compare deep and classical models on the same data | Paper 4 |

Before submission, check the page ranges and DOIs against the publisher pages. They were checked against
public bibliographic records while preparing this file.
