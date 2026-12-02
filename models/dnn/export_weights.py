"""Export the trained DNN (saved_models/dnn.keras) to a numpy file for the API.

The DNN is a plain MLP (Dense, BatchNorm, ReLU, Dense, BatchNorm, ReLU, Dense, Dense softmax),
so inference needs only numpy. This makes the API independent of the TensorFlow version
and lets the weights be committed to git (about 1 MB).

Usage:  python models/dnn/export_weights.py
"""
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "saved_models" / "dnn.keras"
DST = Path(__file__).with_name("dnn_weights.npz")


def main() -> None:
    import keras

    model = keras.models.load_model(SRC)
    arrays = {}
    n_dense = n_bn = 0
    for layer in model.layers:
        kind = type(layer).__name__
        if kind == "Dense":
            w, b = layer.get_weights()
            arrays[f"dense{n_dense}_w"], arrays[f"dense{n_dense}_b"] = w, b
            arrays[f"dense{n_dense}_act"] = np.array(layer.activation.__name__)
            n_dense += 1
        elif kind == "Activation":  # relu after batch norm: attach it to the previous dense layer
            arrays[f"dense{n_dense - 1}_act"] = np.array(layer.activation.__name__)
        elif kind == "BatchNormalization":
            arrays[f"bn{n_bn}_for"] = np.array(n_dense - 1)
            gamma, beta, mean, var = layer.get_weights()
            for k, v in (("gamma", gamma), ("beta", beta), ("mean", mean), ("var", var)):
                arrays[f"bn{n_bn}_{k}"] = v
            arrays[f"bn{n_bn}_eps"] = np.array(layer.epsilon)
            n_bn += 1
    np.savez_compressed(DST, **arrays)
    print(f"Saved {DST.name}: {n_dense} dense layers, {n_bn} batch-norm layers")


if __name__ == "__main__":
    main()
