import json
import os

import run_cohort


def _pkg(tmp_path, sealed_text, current_text):
    (tmp_path / "results").mkdir()
    (tmp_path / "PROTOCOL.md").write_text(current_text)
    import hashlib
    digest = hashlib.sha256(sealed_text.encode()).hexdigest()
    (tmp_path / "results" / "freeze.json").write_text(json.dumps({"files": {"PROTOCOL.md": digest}}))
    return str(tmp_path)


def test_refuses_changed_seal(tmp_path):
    pkg = _pkg(tmp_path, "a", "b")
    assert any("changed" in p for p in run_cohort.preflight(pkg, os.path.join(pkg, "results", "r1")))


def test_refuses_existing_run_dir(tmp_path):
    pkg = _pkg(tmp_path, "a", "a")
    os.makedirs(os.path.join(pkg, "results", "r1"))
    assert any("refusing to overwrite" in p for p in run_cohort.preflight(pkg, os.path.join(pkg, "results", "r1")))


def test_clean_preflight(tmp_path):
    pkg = _pkg(tmp_path, "a", "a")
    assert run_cohort.preflight(pkg, os.path.join(pkg, "results", "r1")) == []


def test_refuses_without_seal(tmp_path):
    assert run_cohort.preflight(str(tmp_path), str(tmp_path / "r1")) == ["no seal at results/freeze.json"]
