"""AMENDMENT-5 label step: scripts/label_amend4.py unchanged (judge timeout 1800 s, at most 2 retries on timeout),
with the judge URL moved from the shared server (127.0.0.1:11434) to the dedicated one (127.0.0.1:11436).

Refuses to judge unless that server reports the Ollama build and judge model digest the earlier runs used.
Prompt, model, options, windows, parsing, merge rule and output records are the sealed ones.

python label_amend5.py --split all --out <run dir>
"""
import json
import sys
import urllib.request

import label_amend4
from src import labeling

JUDGE_BASE = "http://127.0.0.1:11436"
JUDGE_URL = JUDGE_BASE + "/api/chat"
SERVER_VERSION = "0.32.1"
MODEL_DIGEST = "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e"


def _get(path, timeout=10):
    with urllib.request.urlopen(JUDGE_BASE + path, timeout=timeout) as resp:
        return json.loads(resp.read())


def server_problems(get=_get):
    """Empty when the dedicated server answers with the expected build and judge model digest."""
    try:
        version = get("/api/version").get("version")
        digests = {m.get("name"): m.get("digest") for m in get("/api/tags").get("models", [])}
    except Exception as exc:
        return [f"judge server {JUDGE_BASE} not answering: {type(exc).__name__}: {exc}"]
    problems = []
    if version != SERVER_VERSION:
        problems.append(f"judge server version {version}, expected {SERVER_VERSION}")
    if digests.get(labeling.JUDGE_MODEL) != MODEL_DIGEST:
        problems.append(f"{labeling.JUDGE_MODEL} digest {digests.get(labeling.JUDGE_MODEL)}, expected {MODEL_DIGEST}")
    return problems


def main(argv=None, get=_get):
    problems = server_problems(get)
    if problems:
        print("refusing to label:\n  " + "\n  ".join(problems), flush=True)
        return 2
    labeling.OLLAMA_URL = JUDGE_URL
    print(json.dumps({"judge_url": labeling.OLLAMA_URL, "server_version": SERVER_VERSION,
                      "model": labeling.JUDGE_MODEL, "digest": MODEL_DIGEST}), flush=True)
    label_amend4.main(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
