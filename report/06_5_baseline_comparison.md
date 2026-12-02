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
| CNN | Deep learning | 0.7436 | 0.7476 | 0.7436 | 0.7174 | 0.9317 | 804.4 |
| DNN | Deep learning | 0.7814 | 0.8077 | 0.7814 | 0.7631 | 0.9160 | 81.0 |
| Random Forest | Classical | 0.7385 | 0.8005 | 0.7385 | 0.6911 | 0.9455 | 9.5 |
| SVM | Classical | 0.7597 | 0.7304 | 0.7597 | 0.7256 | 0.9286 | 20.7 |
| Naive Bayes | Classical | 0.5605 | 0.6729 | 0.5605 | 0.5320 | 0.6955 | 0.1 |

The CNN-LSTM and LSTM rows are added once their `results_*.json` files exist (Person 2 and Person 3).

## Discussion

* Accuracy sits around 74-78% for every reasonable model. This is the known behaviour of NSL-KDD: validation accuracy is above 99.7%, but KDDTest+ contains new attacks, so the test numbers measure generalisation, not memorisation.
* The simple DNN is the best model trained so far, ahead of the CNN and of every classical model. Convolution adds little because the 122 encoded columns are not spatially ordered like pixels.
* Random Forest has the highest ROC-AUC (0.946): it ranks classes well but is less accurate at the default threshold.
* Naive Bayes is clearly worst: its feature-independence assumption does not hold for correlated traffic statistics.
* Classical models train in seconds, deep models in minutes.
* The hardest classes for all models are R2L and U2R (rare in training and different in the test file); for the DNN, R2L recall is only 0.23.
