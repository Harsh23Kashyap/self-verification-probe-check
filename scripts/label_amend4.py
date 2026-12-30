"""AMENDMENT-4 label step: the sealed scripts/label_traces.py, unchanged, with one change to the judge call.

The per-call HTTP timeout is 1800 s instead of 600 s, and a call that times out is retried at most 2 times.
Any other error (refused connection, closed connection, HTTP error) is raised at once, as before.
Prompt, model, options, windows, parsing, merge rule and output records are the sealed ones.
Each timed-out attempt is logged to <out>/judge-retries.jsonl (time, attempt, seconds, prompt sha256; no content).

python label_amend4.py --split all --out <run dir>
"""
import argparse
import hashlib
import json
import os
import socket
import sys
import time
import urllib.error

import common  # noqa: F401  (puts the package root on sys.path)
import label_traces
from src import labeling

TIMEOUT_S = 1800
MAX_RETRIES = 2
RETRY_WAIT_S = 30


def is_timeout(exc):
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    return isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, (TimeoutError, socket.timeout))


def make_chat(call, log_path, timeout_s=TIMEOUT_S, max_retries=MAX_RETRIES, wait_s=RETRY_WAIT_S, sleep=time.sleep):
    """Wrap the sealed _chat(prompt, num_predict, timeout); the caller's timeout argument is replaced by timeout_s."""

    def chat(prompt, num_predict, timeout=None):
        for attempt in range(max_retries + 1):
            t0 = time.time()
            try:
                return call(prompt, num_predict, timeout_s)
            except Exception as exc:
                if not is_timeout(exc):
                    raise
                with open(log_path, "a") as f:
                    f.write(json.dumps({
                        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "attempt": attempt + 1,
                        "of": max_retries + 1, "seconds": round(time.time() - t0, 1), "error": type(exc).__name__,
                        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                    }) + "\n")
                if attempt == max_retries:
                    raise
                sleep(wait_s)

    return chat


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    known, _ = ap.parse_known_args(argv if argv is not None else sys.argv[1:])
    os.makedirs(known.out, exist_ok=True)
    labeling._chat = make_chat(labeling._chat, os.path.join(known.out, "judge-retries.jsonl"))
    label_traces.main()


if __name__ == "__main__":
    main()
