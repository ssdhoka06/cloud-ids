# 6.3 Preprocessing

Preprocessing is implemented once, in `data/preprocess.py`, as the class `IDSPreprocessor`. The same class
is used to build the training arrays and, at serving time, to encode every record that arrives at the API,
so the model sees identically prepared inputs in training and in production. The fitted parameters are saved
as a small JSON file (`data/preprocessor.json`) and not as a pickle, so they load the same way on any
machine and Python version.

All statistics (medians, minimums, maximums, category lists) are computed on the **training split only** and
then applied unchanged to validation, test and live data. This prevents information from the test set
leaking into training.

## Steps

1. **Label grouping.** The 39 specific attack names are mapped to the four families DoS, Probe, R2L and
   U2R, and `normal` stays as it is. Labels are encoded as integers 0 to 4, saved in `label_classes.json`.
   The difficulty column that NSL-KDD adds is dropped.
2. **Missing values.** Neither file contains missing cells, but live requests might, so the preprocessor
   converts every numeric field to a number and replaces missing or invalid values with the training
   median.
3. **Duplicates.** 9 duplicate rows are removed from the training file. The official test file is left
   unchanged so that results stay comparable with published work.
4. **Skew correction.** Nine columns (`duration`, `src_bytes`, `dst_bytes`, `num_compromised`, `num_root`,
   `count`, `srv_count`, `dst_host_count`, `dst_host_srv_count`) span several orders of magnitude (for
   example `src_bytes` runs from 0 to over a billion). They are compressed with `log(1 + x)` before scaling.
5. **Normalisation.** Every numeric column is min-max scaled to [0, 1] using the training minimum and
   maximum. Values outside the training range seen at serving time are clipped to [0, 1], so an unusual
   request cannot produce an extreme input.
6. **Encoding of categorical features.** `protocol_type` (3 values), `service` (70 values) and `flag`
   (11 values) are one-hot encoded, giving 84 columns. A category not seen in training becomes all zeros
   and does not cause an error. Matching is case-insensitive.
7. **Result.** 38 numeric + 84 one-hot = **122 features**, all in [0, 1], stored as float32.

## Class imbalance

U2R has 42 training records against 53,874 for normal. Two things address this:

* **Class weights.** During training each class contributes to the loss in proportion to
  `sqrt(N / (k × count))` (N training records, k = 5 classes), saved in `class_weights.json`:
  normal 0.61, DoS 0.74, Probe 1.47, R2L 5.03, U2R 21.9. The square root is a deliberate smoothing:
  plain inverse-frequency weights would give U2R a weight of about 480 and destabilise training.
* **Per-class metrics.** The evaluation reports precision, recall and F1 for each class and the confusion
  matrix, not only overall accuracy, so failures on rare classes are visible.

Oversampling (such as SMOTE) was not used. It would create synthetic records that the identical preprocessing
at serving time could not distinguish from real traffic, and weighting achieves a similar effect without
changing the data.

## Outputs

| File | Content |
|---|---|
| `X_train.npy`, `X_val.npy`, `X_test.npy` | 100,771 / 25,193 / 22,544 rows × 122 features |
| `y_train.npy`, `y_val.npy`, `y_test.npy` | integer labels |
| `label_classes.json`, `feature_names.json`, `class_weights.json`, `metadata.json` | supporting information |
| `preprocessor.json` | fitted preprocessor used by the API |
| `feature_schema.json` | the 41 raw input columns the API expects |

The convolutional and recurrent models read each 122-value record as a one-dimensional sequence of shape
(122, 1). The DNN and the classical models read it as a flat vector.
