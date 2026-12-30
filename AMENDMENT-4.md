# Amendment 4: cohort-run-3 stopped on one judge timeout after 330 of 500 traces; finish in cohort-run-4 with a longer timeout

Written 9 Dec 2026, about 15:00 IST, before any new judge call. No probe score of the evaluation cohort has been computed. PROTOCOL.md and every file under `results/freeze.json` are unchanged (`prt check-seal` PASS at 14:55).

## What happened

- `cohort-run-3` was queued at 08:39:35, started at 09:37:10 and exited 1 at 14:40:02 (`results/cohort-run-3.run-record.json`).
- The label step (`results/cohort-run-3/receipts/label.json.gz`, 18,172 s) labeled ids 0 to 329 of 500, in order, and wrote them to `results/cohort-run-3/labels.jsonl` (330 lines, 330 unique ids, last write 14:28). On the next trace (id 330) one HTTP call to the judge raised `TimeoutError: timed out` in `src/labeling.py` `_chat`, at the 600 s per-call timeout that `judge_trace` passes.
- The judge server at 127.0.0.1:11434 (`ollama serve`, Ollama 0.32.1, running since about 08:39) stayed up through the run and answered at 14:49. At 14:49 it held two models from other packages' work (qwen2.5:7b-instruct-q4_K_M and llama3:8b-instruct-q4_K_M, both loaded at an 8,192-token context with 2 parallel slots); load average was 242. The timeout is attributed to queueing on this shared server, not to the judge model. That attribution is an inference from the load and the server state; the server's own logs were not read.
- Our sealed requests ask for a 32,768-token context, which differs from the 8,192 the other packages use for the same model. Ollama may reload the model when the context differs, which would add to the wait. Not measured; recorded as a likely contributor.
- Everything in `results/cohort-run-3/` is kept unedited.

## Correction

Methods, cohort, judge model, prompt, judge options (temperature 0, seed 0, `num_ctx` 32,768), windows, parsing, merge rule, features, probe, metrics, endpoint, outcome rules and tolerances are unchanged. Two things change, both in new files:

1. Judge timeout and retries. `scripts/label_amend4.py` runs the sealed `scripts/label_traces.py` unchanged, with `src/labeling._chat` wrapped: the per-call timeout is 1,800 s instead of 600 s, and a call that times out is retried at most 2 times, 30 s apart. Any other error (refused or closed connection, HTTP error) is raised at once, as before. Each timed-out attempt is logged to `<run>/judge-retries.jsonl` with time, attempt number, seconds and the prompt's sha256 (no content). A timeout returns no reply, so a retry cannot replace a reply that was already received.
2. Resume into a new run directory. `scripts/run_amendment4.py --run cohort-run-4 --phase label --resume-from cohort-run-3` creates `results/cohort-run-4/`, copies `results/cohort-run-3/labels.jsonl` byte for byte, checks the copy (sha256 equal, ids unique) and records it in `results/cohort-run-4/resumed-from.json`. The sealed label script skips finished traces, so the 330 labels are kept unchanged and only ids 330 to 499 (170 traces) are judged. Then `--phase score` runs the sealed `score_traces.py` and `analyze.py` exactly as `run_cohort.py` does, one receipt per step, progress in JSONL.

The run still covers all 500 traces (`--split all`), as the sealed runner does: S1 fidelity uses all 500, and the primary endpoint uses the 486-trace cohort subset. Of the 486 cohort traces, 318 have ids 0 to 329 and keep their cohort-run-3 labels; the other 168 are new.

The two phases run under separate `prt heavy` calls with declared memory: `PRT_HEAVY_GB=2` for labeling (HTTP calls only) and `PRT_HEAVY_GB=8` for the bfloat16 1.5B model on MPS. The launcher is `scripts/launch_amendment4.sh`, started detached in its own session; it writes `results/cohort-run-4.run-record.json` when the run ends (`results/extension-run.json` already holds the cohort-run-2 failure and is not edited).

## Consequence for the first run's labels

The labels now come from two processes: ids 0 to 329 from the cohort-run-3 process (09:37 to 14:28) and ids 330 to 499 from the cohort-run-4 process. Same code, same server build, same judge settings. The judge is deterministic at temperature 0 and seed 0 only if the server returns the same output for the same request across load states; the clean rerun tests that, because it relabels all 500 traces in one process.

## Clean rerun

`validate/clean_rerun_a4.sh cohort-run-4` follows `validate/clean_rerun.sh` (fresh venv from `environment/uv.lock` with `UV_NO_CACHE=1`, `HF_HUB_OFFLINE=1`, `PYTHONDONTWRITEBYTECODE=1`, new directory `cohort-rerun-1`, then `validate/compare_rerun.py` into `results/rerun.json`), except that it runs `scripts/run_amendment4.py` without `--resume-from`, so the rerun uses the same timeout rule and relabels every trace. The launcher starts it only after cohort-run-4 exits 0, so the two runs never load the shared judge at the same time.

## Exposure after the seal

To diagnose the stop I printed the label receipt's stdout for ids 0 to 62 and id 329: raw chunk count, merged chunk count, positive-label count and seconds per trace. I also checked the ids in `labels.jsonl` (0 to 329, unique). No feature, probe score or metric was seen. Labels are fixed inputs and nothing is tuned on them, so no trace leaves the cohort. Recorded in `results/exposure-ledger.md`.

## Sealed under this amendment

`results/freeze-amendment-4.json` (label `amendment-4`) hashes this file, `scripts/label_amend4.py`, `scripts/run_amendment4.py`, `scripts/launch_amendment4.sh`, `scripts/write_run_record.py`, `validate/clean_rerun_a4.sh` and `tests/test_amendment4.py`. `run_amendment4.py` refuses to start if either seal fails. Tests: 29 of 29 pass (22 sealed plus 7 new: timeout replaced, at most 2 retries, other errors not retried, existing directory refused, amendment seal required, score phase needs a clean label receipt, label copy identical and write-once).
