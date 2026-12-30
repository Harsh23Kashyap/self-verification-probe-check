# Amendment 1: cohort-run-1 interrupted, new run directory cohort-run-2

Written 9 Dec 2026, about 07:55 IST, after the seal (02:26) and before any probe score of the evaluation cohort was computed. PROTOCOL.md and every sealed file are unchanged; the seal check returned no problems at 07:55.

## What happened

- `scripts/run_cohort.py --run cohort-run-1` was queued under `prt heavy` at 02:32:01 and started at 02:39:40 (creation time of `results/cohort-run-1/`).
- The label step wrote 12 of 500 traces to `results/cohort-run-1/labels.jsonl` (ids 0 to 11; last write 02:48:02). The process was then stopped with every other job on the laptop when the disk and swap filled on 9 Dec.
- The runner writes a step's receipt only when the step returns, so the killed label step left no receipt and `results/cohort-run-1/progress.jsonl` was never written. `results/cohort-run-1.console.log` is empty. No score, feature or analysis file exists for this run.
- Everything in `results/cohort-run-1/` is kept as it was. It is not edited, resumed or deleted.

## Correction

- No change to methods, cohort, judge, features, probe, metrics, endpoint, outcome rules or tolerances.
- The run is repeated in a new directory with the sealed runner, unchanged: `cd $PKG/../../toolkit && python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_cohort.py --run cohort-run-2` (PKG is the package root).
- cohort-run-2 relabels all 500 traces from scratch. The 12 labels from cohort-run-1 are not reused, so the endpoint comes from one uninterrupted run.
- A new wrapper, `scripts/launch_cohort_run.sh`, starts that command, records the queue time, finish time and exit code, and then runs `scripts/write_run_record.py` to write `results/extension-run.json`. Neither file is sealed and neither touches the run's outputs.

## Added check (descriptive, not an endpoint)

The 12 traces labeled in both runs (ids 0 to 11) will be compared field by field (`verdicts`, `labels`, `merged_chunks`). This is an early test of the rerun tolerance's assumption that temperature 0 and seed 0 make the judge deterministic. The agreement rate is reported; it changes no rule.

## Exposure after the seal

At 07:55, to diagnose the interruption, I printed for cohort-run-1 ids 0 to 11: raw chunk count, labeled chunk count, positive count, failed windows and judge seconds. No probe score, feature or metric was seen. Labels are an input of the endpoint but nothing is tuned on them, so the 12 traces stay in the cohort.

## Launch attempt 1 of cohort-run-2 (failed before start, kept)

- Queued at 07:55:34 with `nohup`, still waiting for a `prt heavy` slot (three slots busy, swap 3.9 GB, over the 3 GB limit). At 07:58:32 a 2-minute timeout on an unrelated monitoring shell command sent SIGTERM to the whole process group, which included the launcher. `prt heavy` exited 143 before `run_cohort.py` started, so `results/cohort-run-2/` was never created and no trace was labeled.
- The wrapper then wrote a run record that said `"ran": true`. That field is wrong: the runner never started. The three files are kept unedited under new names: `results/cohort-run-2.attempt-1.run-record.json`, `results/cohort-run-2.attempt-1.console.log`, `results/cohort-run-2.attempt-1.queued`.
- Fixes, both outside the seal: `scripts/write_run_record.py` now sets `ran` to whether the run directory exists, and `scripts/launch_cohort_run.sh` refuses to start if the console log or run directory already exists.
- Attempt 2 was started in its own session (Python `subprocess.Popen(start_new_session=True)`, parent PID 1), so a shell timeout cannot signal it. The run name stays cohort-run-2 because that directory was never created.
