"""CNN-LSTM hybrid, the main model of the cloud IDS. Owner: Person 2.

Each traffic record (122 encoded features) is read as a 1D sequence:
  1. Two Conv1D blocks learn local patterns between neighbouring features (for example the
     error-rate and host-count columns that sit next to each other) and shorten the
     sequence from 122 to 30 steps with max pooling.
  2. A bidirectional LSTM reads those 30 learned feature maps forwards and backwards and
     combines patterns that are far apart in the record, which plain convolution misses.
  3. Dense layers turn the LSTM summary into a probability for each of the 5 classes.

Same data, class weights, metric keys and plot names as the CNN, LSTM and DNN scripts,
because training and evaluation go through common/train_template.py and common/evaluate.py.
This is the model the API serves (models/cnn_lstm/inference.py).

Usage
  python models/cnn_lstm/train_cnn_lstm.py --demo --epochs 3   # random data, quick check
  python models/cnn_lstm/train_cnn_lstm.py                     # real data
  python models/cnn_lstm/train_cnn_lstm.py --upload            # also push model + results to S3

Output
  saved_models/cnn_lstm.keras
  results/results_cnn_lstm.json
  results/plots/cnn_lstm_confusion_matrix.png, cnn_lstm_training_curves.png, cnn_lstm_roc_curve.png
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from common.train_template import add_common_args, run_training  # noqa: E402


def build_model(n_features: int, n_classes: int):
    from tensorflow.keras import layers, models, optimizers

    model = models.Sequential([
        layers.Input(shape=(n_features, 1)),
        # CNN part: local patterns between neighbouring features
        layers.Conv1D(64, 3, padding="same"),
        layers.BatchNormalization(),
        layers.Activation("relu"),
        layers.MaxPooling1D(2),
        layers.Conv1D(128, 3, padding="same"),
        layers.BatchNormalization(),
        layers.Activation("relu"),
        layers.MaxPooling1D(2),
        layers.Dropout(0.2),
        # LSTM part: reads the learned feature maps in both directions, so patterns at the
        # start of the record are not forgotten by the end of the sequence
        layers.Bidirectional(layers.LSTM(64)),
        layers.Dropout(0.3),
        layers.Dense(64, activation="relu"),
        layers.Dropout(0.3),
        layers.Dense(n_classes, activation="softmax"),
    ], name="cnn_lstm_ids")
    model.compile(
        optimizer=optimizers.Adam(learning_rate=1e-3),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model


def main():
    parser = argparse.ArgumentParser(description="Train the CNN-LSTM hybrid IDS model")
    add_common_args(parser, default_epochs=25)
    run_training("cnn_lstm", build_model, parser.parse_args())


if __name__ == "__main__":
    main()
