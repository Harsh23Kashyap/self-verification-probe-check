"""Judge call for AMENDMENT-9 and AMENDMENT-10: the sealed window prompt, parsing and merge rule, with a named model and server.

Replaces src/labeling._chat with a call that sends the same request body except for the model name and num_ctx
(8,192 on the shared server, its per-request cap), keeps the AMENDMENT-4 timeout and retry rule, and logs one line per
call (model, prompt_eval_count, eval_count, done_reason, seconds, prompt sha256; no content) to <out>/judge-calls.jsonl.
"""
import hashlib
import json
import time
import urllib.request

import common  # noqa: F401  (puts the package root on sys.path)
import label_amend4
from src import labeling

BASE = "http://127.0.0.1:11434"
NUM_CTX = 8192
DIGESTS = {
    "gemma2:9b-instruct-q4_K_M": "c20bec88025f3aefa420efd64dca0ee4abc8e36078d6b74b0f660cdcbd5d1982",
    "qwen2.5:7b-instruct-q4_K_M": "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e",
}


def _get(path, timeout=10):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as resp:
        return json.loads(resp.read())


def server_problems(model, get=_get):
    try:
        digests = {m.get("name"): m.get("digest") for m in get("/api/tags").get("models", [])}
    except Exception as exc:
        return [f"judge server {BASE} not answering: {type(exc).__name__}: {exc}"]
    if digests.get(model) != DIGESTS[model]:
        return [f"{model} digest {digests.get(model)}, expected {DIGESTS[model]}"]
    return []


def make_raw_chat(model, log_path, post=None):
    def default_post(body, timeout):
        req = urllib.request.Request(BASE + "/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())

    post = post or default_post

    def chat(prompt, num_predict, timeout):
        body = {
            "model": model, "messages": [{"role": "user", "content": prompt}], "format": "json", "stream": False,
            "options": {"temperature": 0, "seed": 0, "num_ctx": NUM_CTX, "num_predict": num_predict},
        }
        t0 = time.time()
        res = post(body, timeout)
        with open(log_path, "a") as f:
            f.write(json.dumps({
                "model": model, "prompt_eval_count": res.get("prompt_eval_count"), "eval_count": res.get("eval_count"),
                "done_reason": res.get("done_reason"), "num_predict": num_predict, "seconds": round(time.time() - t0, 2),
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            }) + "\n")
        return res["message"]["content"]

    return chat


def install(model, out_dir):
    import os

    labeling.JUDGE_MODEL = model
    labeling.OLLAMA_URL = BASE + "/api/chat"
    raw = make_raw_chat(model, os.path.join(out_dir, "judge-calls.jsonl"))
    labeling._chat = label_amend4.make_chat(raw, os.path.join(out_dir, "judge-retries.jsonl"))
