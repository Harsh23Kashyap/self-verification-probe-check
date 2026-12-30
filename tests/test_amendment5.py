import hashlib
import json
import os
import urllib.request

import pytest

import label_amend4
import label_amend5
import label_traces
import point_execute_record
import run_amendment5
from src import labeling

GOOD = {"/api/version": {"version": label_amend5.SERVER_VERSION},
        "/api/tags": {"models": [{"name": labeling.JUDGE_MODEL, "digest": label_amend5.MODEL_DIGEST}]}}


def _getter(answers):
    def get(path):
        out = answers[path]
        if isinstance(out, Exception):
            raise out
        return out
    return get


def test_server_check_passes_on_expected_build_and_digest():
    assert label_amend5.server_problems(_getter(GOOD)) == []


@pytest.mark.parametrize("answers, needle", [
    ({**GOOD, "/api/version": {"version": "0.33.0"}}, "version"),
    ({**GOOD, "/api/tags": {"models": [{"name": labeling.JUDGE_MODEL, "digest": "0" * 64}]}}, "digest"),
    ({**GOOD, "/api/tags": {"models": []}}, "digest"),
    ({**GOOD, "/api/version": ConnectionRefusedError()}, "not answering"),
])
def test_server_check_refuses(answers, needle):
    problems = label_amend5.server_problems(_getter(answers))
    assert problems and needle in problems[0]


def test_main_refuses_without_server(monkeypatch):
    monkeypatch.setattr(labeling, "OLLAMA_URL", labeling.OLLAMA_URL)
    called = []
    monkeypatch.setattr(label_amend4, "main", lambda argv=None: called.append(argv))
    assert label_amend5.main([], get=_getter({**GOOD, "/api/version": ConnectionRefusedError()})) == 2
    assert not called and labeling.OLLAMA_URL.startswith("http://127.0.0.1:11434")


def test_judge_call_goes_to_dedicated_server_with_amendment4_timeout(monkeypatch, tmp_path):
    monkeypatch.setattr(labeling, "OLLAMA_URL", labeling.OLLAMA_URL)
    monkeypatch.setattr(labeling, "_chat", labeling._chat)
    seen = []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps({"message": {"content": "ok"}}).encode()

    def fake_urlopen(req, timeout=None):
        seen.append((req.full_url, timeout, json.loads(req.data)["options"]))
        return Reply()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(label_traces, "main", lambda: seen.append(labeling._chat("p", 10, 600)))
    assert label_amend5.main(["--split", "all", "--out", str(tmp_path)], get=_getter(GOOD)) == 0
    assert seen[0][0] == "http://127.0.0.1:11436/api/chat"
    assert seen[0][1] == 1800
    assert seen[0][2] == {"temperature": 0, "seed": 0, "num_ctx": 32768, "num_predict": 10}
    assert seen[1] == "ok"


def _pkg(tmp_path, labels_text):
    (tmp_path / "results").mkdir()
    (tmp_path / "PROTOCOL.md").write_text("a")
    digest = hashlib.sha256(b"a").hexdigest()
    for name in ("freeze.json", "freeze-amendment-4.json", "freeze-amendment-5.json"):
        (tmp_path / "results" / name).write_text(json.dumps({"files": {"PROTOCOL.md": digest}}))
    run = tmp_path / "results" / "cohort-run-4"
    (run / "receipts").mkdir(parents=True)
    (run / "labels.jsonl").write_bytes(labels_text)
    (run / "resumed-from.json").write_text("{}")
    parked = {"run": "cohort-run-4", "lines": 3, "first_id": 0, "last_id": 2, "bytes": len(labels_text),
              "sha256": hashlib.sha256(labels_text).hexdigest()}
    return str(tmp_path), str(run), parked


LABELS = b'{"id": 0}\n{"id": 1}\n{"id": 2}\n'


def test_parked_state_accepted(tmp_path):
    pkg, run, parked = _pkg(tmp_path, LABELS)
    assert run_amendment5.label_preflight(pkg, run, True, parked) == []


@pytest.mark.parametrize("change, needle", [
    (lambda run: open(os.path.join(run, "labels.jsonl"), "a").write('{"id": 3}\n'), "not in the parked state"),
    (lambda run: open(os.path.join(run, "receipts", "label.json.gz"), "w").write("x"), "receipts already present"),
    (lambda run: open(os.path.join(run, "progress.jsonl"), "w").write("{}\n"), "progress.jsonl exists"),
    (lambda run: open(os.path.join(run, "scores.jsonl"), "w").write("{}\n"), "scores.jsonl exists"),
    (lambda run: os.remove(os.path.join(run, "resumed-from.json")), "no resumed-from.json"),
    (lambda run: os.remove(os.path.join(os.path.dirname(run), "freeze-amendment-5.json")), "no seal at results/freeze-amendment-5.json"),
])
def test_parked_state_refusals(tmp_path, change, needle):
    pkg, run, parked = _pkg(tmp_path, LABELS)
    change(run)
    assert any(needle in p for p in run_amendment5.label_preflight(pkg, run, True, parked))


def test_resume_in_place_only_for_parked_run(tmp_path):
    pkg, run, parked = _pkg(tmp_path, LABELS)
    other = os.path.join(pkg, "results", "cohort-rerun-1")
    os.makedirs(other)
    assert any("applies only to cohort-run-4" in p for p in run_amendment5.label_preflight(pkg, other, True, parked))


def test_ids_out_of_order_refused(tmp_path):
    text = b'{"id": 1}\n{"id": 0}\n{"id": 2}\n'
    pkg, run, parked = _pkg(tmp_path, text)
    assert any("in order" in p for p in run_amendment5.label_preflight(pkg, run, True, parked))


def test_new_run_refuses_existing_directory(tmp_path):
    pkg, run, parked = _pkg(tmp_path, LABELS)
    assert any("refusing to overwrite" in p for p in run_amendment5.label_preflight(pkg, run, False, parked))


def test_record_parked_write_once_and_prefix(tmp_path):
    pkg, run, parked = _pkg(tmp_path, LABELS)
    rec = run_amendment5.record_parked(pkg, run, parked)
    assert rec["identical"] and rec["parked_bytes"] == len(LABELS)
    assert open(os.path.join(pkg, rec["copy"]), "rb").read() == LABELS
    assert any("refusing to overwrite" in p or "resumed-in-place.json exists" in p
               for p in run_amendment5.label_preflight(pkg, run, True, parked))
    with pytest.raises(FileExistsError):
        run_amendment5.record_parked(pkg, run, parked)
    with open(os.path.join(run, "labels.jsonl"), "ab") as f:
        f.write(b'{"id": 3}\n')
    assert run_amendment5.prefix_sha256(os.path.join(run, "labels.jsonl"), parked["bytes"]) == parked["sha256"]


def test_execute_pointer_needs_finished_run(tmp_path):
    (tmp_path / "results").mkdir()
    out = tmp_path / "results" / "out.txt"
    out.write_text("x")
    rec = {"ran": True, "run": "r", "exit_code": 1, "outputs": ["results/out.txt"], "receipts": 1}
    (tmp_path / "results" / "r.run-record.json").write_text(json.dumps(rec))
    with pytest.raises(ValueError):
        point_execute_record.build(str(tmp_path), "results/r.run-record.json", "AMENDMENT-5.md")
    rec["exit_code"] = 0
    (tmp_path / "results" / "r.run-record.json").write_text(json.dumps(rec))
    got = point_execute_record.build(str(tmp_path), "results/r.run-record.json", "AMENDMENT-5.md")
    assert got["superseded"][0]["record"] == "extension-run.json" and got["exit_code"] == 0
