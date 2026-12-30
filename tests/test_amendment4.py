import gzip
import hashlib
import json
import os
import socket
import urllib.error

import pytest

import label_amend4
import run_amendment4


def _fake(outcomes):
    calls = []

    def call(prompt, num_predict, timeout):
        calls.append(timeout)
        out = outcomes[len(calls) - 1]
        if isinstance(out, Exception):
            raise out
        return out

    return call, calls


def test_timeout_replaced_and_retried(tmp_path):
    call, calls = _fake([TimeoutError("timed out"), "ok"])
    log = tmp_path / "r.jsonl"
    chat = label_amend4.make_chat(call, str(log), sleep=lambda s: None)
    assert chat("p", 10, 600) == "ok"
    assert calls == [1800, 1800]
    assert len(log.read_text().splitlines()) == 1


def test_at_most_two_retries(tmp_path):
    call, calls = _fake([socket.timeout(), TimeoutError(), urllib.error.URLError(TimeoutError()), "never"])
    chat = label_amend4.make_chat(call, str(tmp_path / "r.jsonl"), sleep=lambda s: None)
    with pytest.raises(urllib.error.URLError):
        chat("p", 10, 600)
    assert len(calls) == 3


def test_other_errors_not_retried(tmp_path):
    call, calls = _fake([ConnectionRefusedError(), "never"])
    chat = label_amend4.make_chat(call, str(tmp_path / "r.jsonl"), sleep=lambda s: None)
    with pytest.raises(ConnectionRefusedError):
        chat("p", 10, 600)
    assert len(calls) == 1
    assert not (tmp_path / "r.jsonl").exists()


def _pkg(tmp_path):
    (tmp_path / "results").mkdir()
    (tmp_path / "PROTOCOL.md").write_text("a")
    digest = hashlib.sha256(b"a").hexdigest()
    for name in ("freeze.json", "freeze-amendment-4.json"):
        (tmp_path / "results" / name).write_text(json.dumps({"files": {"PROTOCOL.md": digest}}))
    return str(tmp_path)


def test_label_phase_refuses_existing_dir(tmp_path):
    pkg = _pkg(tmp_path)
    os.makedirs(os.path.join(pkg, "results", "r4"))
    assert any("refusing to overwrite" in p for p in run_amendment4.preflight(pkg, os.path.join(pkg, "results", "r4"), "label"))


def test_needs_amendment_seal(tmp_path):
    pkg = _pkg(tmp_path)
    os.remove(os.path.join(pkg, "results", "freeze-amendment-4.json"))
    assert "no seal at results/freeze-amendment-4.json" in run_amendment4.preflight(pkg, os.path.join(pkg, "results", "r4"), "label")


def test_score_phase_needs_clean_label_receipt(tmp_path):
    pkg = _pkg(tmp_path)
    run = os.path.join(pkg, "results", "r4")
    assert any("no label receipt" in p for p in run_amendment4.preflight(pkg, run, "score"))
    os.makedirs(os.path.join(run, "receipts"))
    with gzip.open(os.path.join(run, "receipts", "label.json.gz"), "wt") as f:
        json.dump({"returncode": 1}, f)
    assert any("did not exit 0" in p for p in run_amendment4.preflight(pkg, run, "score"))


def test_copy_labels_identical(tmp_path):
    pkg = _pkg(tmp_path)
    src = tmp_path / "results" / "r3"
    src.mkdir()
    (src / "labels.jsonl").write_text('{"id": 0}\n{"id": 1}\n')
    run = tmp_path / "results" / "r4"
    run.mkdir()
    rec = run_amendment4.copy_labels(pkg, "r3", str(run))
    assert rec["identical"] and rec["traces"] == 2 and rec["last_id"] == 1
    with pytest.raises(FileExistsError):
        run_amendment4.copy_labels(pkg, "r3", str(run))
