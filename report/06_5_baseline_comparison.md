# 6.5 Baseline comparison

To judge whether deep learning is worth its cost, the four deep learning models (CNN-LSTM, CNN, LSTM, DNN) are compared with three classical machine learning models on identical data: the same preprocessed NSL-KDD training split and the official KDDTest+ file (22,544 records, including 17 attack types never seen in training).

## Baselines

| Model | Configuration |
|---|---|
| Support Vector Machine | RBF kernel, C = 10, `gamma="scale"`, class weights. Trained on a stratified subsample of 30,000 records because kernel SVM training grows roughly quadratically with data size. |
| Random Forest | 200 trees, class weights, all CPU cores. |
| Naive Bayes | Gaussian Naive Bayes (it has no class weights). |
| DNN (deep baseline) | Dense 256-128-64 with batch normalisation and dropout 0.3, Adam, early stopping, class weights. |

All models report accuracy, weighted precision, recall and F1, and weighted one-vs-rest ROC-AUC.

## Results on KDDTest+

Regenerate with `python results/compare_models.py` (table in `results/model_comparison.md`, chart in `results/plots/model_comparison.png`).

| Model | Type | Accuracy | Precision | Recall | F1 | ROC-AUC | Train time (s) |
|---|---|---|---|---|---|---|---|
| CNN-LSTM | Deep learning | 0.7530 | 0.7918 | 0.7530 | 0.7318 | 0.9284 | 1205.7 |
| CNN | Deep learning | 0.7436 | 0.7476 | 0.7436 | 0.7174 | 0.9317 | 804.4 |
| LSTM | Deep learning | 0.7452 | 0.7856 | 0.7452 | 0.7112 | 0.9151 | 1013.7 |
| DNN | Deep learning | 0.7814 | 0.8077 | 0.7814 | 0.7631 | 0.9160 | 81.0 |
| Random Forest | Classical | 0.7385 | 0.8005 | 0.7385 | 0.6911 | 0.9455 | 9.5 |
| SVM | Classical | 0.7597 | 0.7304 | 0.7597 | 0.7256 | 0.9286 | 20.7 |
| Naive Bayes | Classical | 0.5605 | 0.6729 | 0.5605 | 0.5320 | 0.6955 | 0.1 |

The architectures of the four deep models are in Section 6.4, and a per-class analysis of the CNN-LSTM and LSTM is in Section 10.

## Discussion

* Accuracy sits around 74-78% for every reasonable model. This is the known behaviour of NSL-KDD: validation accuracy is above 99.7%, but KDDTest+ contains new attacks, so the test numbers measure generalisation, not memorisation.
* The simple DNN has the best accuracy (0.781) and F1 (0.763) of all seven models. Convolution and recurrence add little on their own because the 122 encoded columns are not ordered like pixels or time steps.
* The CNN-LSTM is the best of the three convolutional and recurrent models (accuracy 0.753, F1 0.732), ahead of the CNN and the LSTM, so combining the two ideas helps. It is still behind the DNN and the SVM on accuracy, which means its extra complexity does not pay off on this test set. It remains the served model because it was the planned main model and it finds almost three times as many R2L attacks as the LSTM (Section 10).
* Random Forest has the highest ROC-AUC (0.946): it ranks classes well but is less accurate at the default threshold.
* Naive Bayes is clearly worst: its feature-independence assumption does not hold for correlated traffic statistics.
* Classical models train in seconds. The DNN takes about a minute, and the CNN, LSTM and CNN-LSTM take 13 to 20 minutes.
* The hardest classes for all models are R2L and U2R (rare in training and different in the test file). R2L recall is 0.23 for the DNN, 0.19 for the CNN-LSTM and 0.07 for the LSTM.
