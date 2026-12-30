"""The authors' probe architecture (one hidden ReLU layer, or linear when hidden size is 0), loaded from safetensors."""
import numpy as np


def load_probe(path):
    from safetensors.numpy import load_file

    return load_file(path)


def probe_logits(weights, x):
    x = np.asarray(x, dtype=np.float32)
    if "hidden.weight" in weights:
        h = np.maximum(x @ weights["hidden.weight"].T + weights["hidden.bias"], 0.0)
        return (h @ weights["output.weight"].T + weights["output.bias"])[:, 0]
    return (x @ weights["output.weight"].T + weights["output.bias"])[:, 0]


def probe_probs(weights, x):
    return 1.0 / (1.0 + np.exp(-probe_logits(weights, x)))
