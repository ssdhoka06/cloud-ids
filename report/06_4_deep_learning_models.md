# 6.4 Deep learning models

Four deep learning models are trained on the same preprocessed data (Section 6.3): a CNN, an LSTM, a DNN and the hybrid CNN-LSTM, which is the main model and the one the API serves. Each model answers a different question. The CNN tests whether local patterns between neighbouring features are enough, the LSTM tests whether reading the record in order is enough, the DNN is the simplest deep baseline, and the CNN-LSTM tests whether combining convolution and recurrence does better than either part alone.

## Shared training setup

All four models use the same data, loss, optimiser and stopping rules, so differences in their results come from the architecture.

| Setting | Value |
|---|---|
| Input | 122 features per record, shape (122, 1) for CNN, LSTM and CNN-LSTM, a flat vector of 122 for the DNN |
| Output | softmax over 5 classes (normal, DoS, Probe, R2L, U2R) |
| Loss | sparse categorical cross-entropy, weighted by `class_weights.json` (normal 0.61, DoS 0.74, Probe 1.47, R2L 5.03, U2R 21.9) |
| Optimiser | Adam, initial learning rate 0.001 |
| Batch size | 256 |
| Learning rate schedule | halved when validation loss has not improved for 2 epochs |
| Early stopping | stop when validation loss has not improved for 5 epochs, then restore the best weights |
| Random seed | 42 |

The CNN-LSTM uses `common/train_template.py`, which loads the data, applies these settings, saves the model and calls the shared evaluation. Every model, including the classical baselines, is scored by `common/evaluate.py`, which writes the same metric keys, a per-class report, the confusion matrix and the ROC curves to `results/`. Because of this, the comparison in Section 6.5 reads all seven results files in one format.

## CNN

The standalone CNN treats the 122 features as a one-dimensional signal. Three Conv1D layers (64, 128 and 128 filters, kernel size 3) with batch normalisation and two max-pooling steps learn combinations of neighbouring features, for example the error-rate columns that sit next to each other in the record. The feature maps are flattened, so the position of each pattern is kept, and passed to a dense layer of 128 units with dropout 0.4. It has 567,301 parameters, almost all of them in the dense layer after flattening.

## LSTM

The standalone LSTM reads each record as a sequence of 122 steps, one feature value per step. The first LSTM layer (64 units) returns its output at every step, so the second layer can use what was learned from earlier features. The second LSTM layer (32 units) compresses the whole sequence into a 32-value summary. Each LSTM layer is followed by dropout 0.3, and a dense layer of 32 units with ReLU leads to the softmax output. It has 30,533 parameters, the smallest of the four models.

A sequence of 122 steps is long for an LSTM, and the order of the features is the fixed column order of the dataset, not time. The LSTM therefore has to carry information about the first features across more than a hundred steps, which is a likely reason it detects so few R2L attacks compared with the hybrid model (Section 10).

## DNN

The DNN is a plain fully connected network: dense layers of 256, 128 and 64 units, with batch normalisation and dropout 0.3 after the first two. It does not assume any order between the features. It has 74,501 parameters and is by far the fastest deep model to train (81 seconds).

## CNN-LSTM (main model)

The hybrid model combines the two ideas. Convolution first finds local patterns and shortens the sequence, then a recurrent layer reads the shorter sequence of learned features in order.

| Layer | Output shape | Parameters |
|---|---|---|
| Input | (122, 1) | 0 |
| Conv1D, 64 filters, kernel 3, + batch normalisation + ReLU | (122, 64) | 512 |
| Max pooling, size 2 | (61, 64) | 0 |
| Conv1D, 128 filters, kernel 3, + batch normalisation + ReLU | (61, 128) | 25,216 |
| Max pooling, size 2 | (30, 128) | 0 |
| Dropout 0.2 | (30, 128) | 0 |
| Bidirectional LSTM, 64 units each way | (128) | 98,816 |
| Dropout 0.3 | (128) | 0 |
| Dense, 64 units, ReLU | (64) | 8,256 |
| Dropout 0.3 | (64) | 0 |
| Dense, 5 units, softmax | (5) | 325 |
| Total | | 133,125 |

The two pooling steps cut the sequence from 122 steps to 30, so the LSTM reads 30 learned feature maps instead of 122 raw values. This makes the recurrent part about four times shorter and lets each step carry information about several neighbouring features.

The LSTM is bidirectional. During development a single-direction LSTM was tested first on synthetic data where the class signal sat in the first five features. It did not learn the pattern: by the end of 30 steps it had lost the information from the start of the sequence. Reading the sequence in both directions fixed this, because the backward pass ends at the first features. On synthetic data of the same size as the real training split, the bidirectional version reached 99.7% validation accuracy within two epochs.

The model was trained for 25 epochs on an Apple M3 laptop CPU in 1,206 seconds (about 50 seconds per epoch). Early stopping did not trigger, because validation loss was still falling slowly: it reached its lowest value, 0.0086, in the last epoch, at 99.75% validation accuracy. The learning rate schedule reduced the learning rate four times, from 0.001 to 0.0000625.

## Comparison of the four architectures

| Model | Reads the record as | Parameters | Training time (s) |
|---|---|---|---|
| CNN | 1D signal, local patterns | 567,301 | 804 |
| LSTM | sequence of 122 single values | 30,533 | 1,014 |
| DNN | flat vector, no order | 74,501 | 81 |
| CNN-LSTM | 30 learned feature maps, read both ways | 133,125 | 1,206 |

The LSTM reached 98.6% and the CNN-LSTM 99.75% validation accuracy. All four models fit the training distribution well. Their test results on KDDTest+, where new attack types appear, are compared in Section 6.5 and analysed per class in Section 10.

Code: `models/cnn/train_cnn.py`, `models/lstm/train_lstm.py`, `models/dnn/train_dnn.py`, `models/cnn_lstm/train_cnn_lstm.py`. Training curves: `results/plots/<model>_training_curves.png`.
