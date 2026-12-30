"""Paths, splits and data loading shared by the dev and sealed runners."""
import json
import os
import sys

import numpy as np

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PKG)
ROOT = os.path.dirname(os.path.dirname(PKG))
CACHE = os.path.join(ROOT, "cache")
MODEL_DIR = os.path.join(CACHE, "models", "DeepSeek-R1-Distill-Qwen-1.5B-ad9f0ae")
COT_FILE = os.path.join(PKG, "private", "src-clone", "reasoning_models_probing", "initial_cot", "DeepSeek-R1-Distill-Qwen-1.5B_math_500_rollout_temperature0.6.jsonl")
PROBE_FILE = os.path.join(CACHE, "models", "reasoning-models-probing-probes", "qwen1.5b-math-hs16-lr0.001-wd0.01-alpha2.0.safetensors")
DEV_SIZE = 12
DEV_SEED = 291
# Traces whose judge outputs were read during pre-seal smoke tests (no probe scores were computed).
EXPOSED_IDS = (10, 21)


def load_rows():
    with open(COT_FILE) as f:
        return [json.loads(line) for line in f]


def dev_ids(n_rows=500):
    rng = np.random.default_rng(DEV_SEED)
    return sorted(int(i) for i in rng.choice(n_rows, size=DEV_SIZE, replace=False))


def cohort_ids(n_rows=500):
    skip = set(dev_ids(n_rows)) | set(EXPOSED_IDS)
    return [i for i in range(n_rows) if i not in skip]


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
