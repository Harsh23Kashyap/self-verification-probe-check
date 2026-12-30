import amend7_analysis
import run_amendment7


def test_complete_arm_with_unscored_cohort_traces_passes():
    cohort = {1, 2, 3, 4}
    cur = {1, 2, 3, 9}  # 4 has no labeled chunk; 9 is outside the cohort
    problems, counts = amend7_analysis.completeness(cohort, cur, {1, 2, 3, 9})
    assert problems == []
    assert counts["cohort_scored_in_cohort_run_4"] == 3 and counts["cohort_unscored"] == [4]


def test_missing_scored_cohort_trace_fails():
    problems, _ = amend7_analysis.completeness({1, 2, 3}, {1, 2, 3}, {1, 3})
    assert len(problems) == 1 and "lacks 1" in problems[0]


def test_trace_not_scored_in_current_arm_fails():
    problems, _ = amend7_analysis.completeness({1, 2}, {1, 2}, {1, 2, 7})
    assert len(problems) == 1 and "did not score" in problems[0]


def test_runner_refuses_without_amendment7_seal(tmp_path, monkeypatch):
    monkeypatch.setattr(run_amendment7.A6R, "seal_problems", lambda pkg: [])
    assert run_amendment7.seal_problems(str(tmp_path)) == ["no seal at results/freeze-amendment-7.json"]


def test_runner_refuses_existing_run_dir_and_missing_receipts(tmp_path, monkeypatch):
    monkeypatch.setattr(run_amendment7, "seal_problems", lambda pkg: [])
    run_dir = tmp_path / "results" / "pad-arm-1-a7"
    run_dir.mkdir(parents=True)
    problems = run_amendment7.preflight(str(tmp_path), str(run_dir))
    assert any("refusing to overwrite" in p for p in problems)
    assert sum("has no" in p for p in problems) == 3


def test_rerun_subset_is_the_sealed_list():
    import rerun_pad_subset
    assert rerun_pad_subset.subset_ids() == [3, 8, 19, 26, 83, 88, 136, 162, 174, 225, 232, 250, 262, 273, 323, 333,
                                             381, 434, 451, 490]
