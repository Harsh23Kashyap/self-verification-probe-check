# Amendment 5: cohort-run-4 parked at 339 of 500 labels; finish it on a dedicated judge server

Written 10 Dec 2026, about 01:40 IST, before any judge call to the new server. No probe score of the evaluation cohort has been computed. PROTOCOL.md and every file under `results/freeze.json` and `results/freeze-amendment-4.json` are unchanged (`prt check-seal` PASS for both seals at 01:25).

## What happened

- cohort-run-4 (AMENDMENT-4) began labeling at 15:19:54 on 9 Dec. It copied 330 lines from cohort-run-3 (`results/cohort-run-4/resumed-from.json`), then the AMENDMENT-4 process judged ids 330 to 338 against the shared server at 127.0.0.1:11434. The last write to `labels.jsonl` was at 16:12:46.
- The orchestrator parked (stopped) the run on 9 Dec at 339 of 500 labels. The label step never returned, so it left no receipt and no `progress.jsonl`; `results/cohort-run-4.console.log` and `results/cohort-run-4.launcher.log` are empty because the runner keeps a step's output in its receipt. No run record, feature, score or analysis file exists for the run.
- Cause, as the orchestrator reports it: the shared server switched qwen2.5 between this study's 32,768-token context and other studies' 8,192-token context. The per-trace judge times of ids 330 to 338 fit that: 3,162 s for 9 traces (51 s to 853 s each; the 6 one-window traces took 51 s to 467 s), against a mean of 52.8 s per trace over the 330 cohort-run-3 traces. I did not read that server's logs.
- State at parking, checked 01:23 to 01:30 on 10 Dec: `labels.jsonl` has 339 lines, ids 0 to 338 in order and unique, 6,234,254 bytes, sha256 2c5280fdfcf25db671692a0d483c5ff0d075fe333a8949df12934a27fbbb3206. Its first 6,058,325 bytes (330 lines) are byte-identical to `results/cohort-run-3/labels.jsonl` (sha256 b40b0380249d13aa6bc520252369d813a6961625fd9cc40048f68135b0740a56). `receipts/` is empty and no `judge-retries.jsonl` exists, so no AMENDMENT-4 call timed out. No process of this package was running.

## Correction

Methods, cohort, judge model, prompt, judge options (temperature 0, seed 0, `num_ctx` 32,768, `num_predict` per window), windows, parsing, merge rule, features, probe, metrics, endpoint, outcome rules and tolerances are unchanged. The AMENDMENT-4 timeout and retry rule is unchanged: 1,800 s per call, at most 2 retries on timeout only, 30 s apart, each timed-out attempt logged to `<run>/judge-retries.jsonl`.

The one change to the method is the judge URL. `scripts/label_amend5.py` runs `scripts/label_amend4.py` unchanged, with `src/labeling.OLLAMA_URL` set to `http://127.0.0.1:11436/api/chat` instead of `http://127.0.0.1:11434/api/chat`.

The dedicated server was started by the orchestrator at 01:21:53 on 10 Dec for this study only; this package does not start or stop it. Its settings, read from the process environment: Ollama 0.32.1 (the build of the shared server), the same models directory (`cache/ollama-models`), `OLLAMA_CONTEXT_LENGTH=32768`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_KEEP_ALIVE=60m`. The shared server that labeled ids 0 to 338 (pid 9868, up since 08:39:01 on 9 Dec) runs with `OLLAMA_NUM_PARALLEL=2`, `OLLAMA_MAX_LOADED_MODELS=2`, `OLLAMA_KEEP_ALIVE=30m` and no context default.

Judge model digest, checked on both servers before this file was written: `qwen2.5:7b-instruct-q4_K_M` is 845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e on 11436 and on 11434, equal to the sha256 of its manifest file in `cache/ollama-models`; 4,683,087,332 bytes, Q4_K_M, 7.6B parameters, trained context 32,768. `label_amend5.py` refuses to judge unless `/api/version` on 11436 reports 0.32.1 and `/api/tags` reports that digest for the judge model; the refusal is a non-zero exit inside the label receipt.

Two procedural changes, neither of which touches a label already written:

1. Resume in place. The sealed `scripts/label_traces.py` appends one line per trace and skips traces already in `labels.jsonl`, "so an interrupted run resumes without redoing or overwriting finished traces" (its docstring). This run was interrupted, not failed: no step returned an error. So cohort-run-4 is finished in its own directory instead of being copied a second time. `scripts/run_amendment5.py --run cohort-run-4 --phase label --resume-in-place` accepts that directory only in the exact parked state above: the sha256 and byte length of `labels.jsonl` are written into the sealed runner, and it refuses if any receipt, `progress.jsonl`, `scores.jsonl`, `judge-retries.jsonl` or an earlier parked record exists, or if `resumed-from.json` is missing. Before the first judge call it writes, once, a byte copy of the parked file to `results/cohort-run-4.parked-labels.jsonl` and the parked state to `results/cohort-run-4/resumed-in-place.json`. After the label step it checks that the first 6,234,254 bytes of `labels.jsonl` still hash to the parked sha256 and exits 3 if not. The step judges ids 339 to 499: 161 traces, 160 of them in the cohort (id 367 is in the development slice).
2. The score phase is the AMENDMENT-4 score phase, unchanged: `run_amendment5.py --phase score` checks all three seals and then calls `run_amendment4.py --phase score`, which runs the sealed `score_traces.py` and `analyze.py` (all 500 traces for S1, the 486-trace cohort for the primary endpoint), one receipt per step, progress in JSONL.

Cohort count by label source: 318 cohort traces from cohort-run-3 (ids 0 to 329), 8 from the AMENDMENT-4 process (ids 330 to 338, without 337), 160 from this amendment (ids 339 to 499, without 367); 318 + 8 + 160 = 486.

## Launch

`scripts/launch_amendment5.sh`, started detached in its own session, runs in order, each later step only after the score phase exits 0:

1. `cd toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- environment/.venv/bin/python scripts/run_amendment5.py --run cohort-run-4 --phase label --resume-in-place`
2. `PRT_HEAVY_GB=8 python3 -m prt heavy -- environment/.venv/bin/python scripts/run_amendment5.py --run cohort-run-4 --phase score`
3. The sealed `scripts/write_run_record.py` writes `results/cohort-run-4.run-record.json` (it runs whatever the exit code; `results/extension-run.json` keeps the cohort-run-2 failure and is not edited). On exit 0, `scripts/point_execute_record.py` writes `results/extension-run-disposition.json`, naming the new record.
4. The clean rerun, `sh validate/clean_rerun_a5.sh cohort-run-4`: as `validate/clean_rerun_a4.sh` (fresh venv in `private/rerun-env` from `environment/uv.lock` with `UV_NO_CACHE=1`, `HF_HUB_OFFLINE=1`, `PYTHONDONTWRITEBYTECODE=1`, new directory `cohort-rerun-1`, every trace relabeled), with the judge on 11436 through `run_amendment5.py`; then `validate/compare_rerun.py` writes `results/rerun.json`.

Logs: `results/cohort-run-4.a5.console.log`, `results/cohort-rerun-1.launcher.log`, `results/cohort-rerun-1.console.log`.

The second implementation is not in this chain. `validate/validate_cohort.py` requires the ids in `scores.jsonl` and in `features/` to equal every id in `labels.jsonl`, but the sealed `score_traces.py` skips traces with no labeled chunk, as PROTOCOL.md expects ("drop out by construction"). One of the 330 cohort-run-3 traces has none (`results/cohort-run-3-labels-validation.json`, `traces_without_labeled_chunk`), so two of its checks would fail on a correct run and leave a failed record that can never be edited. The validator belongs to the validator stage; the defect is handed to it in CONTINUATION.md, and it runs after the fix: `environment/.venv/bin/python validate/validate_cohort.py --run results/cohort-run-4 --layout cohort --resume-source results/cohort-run-3 --out results/cohort-run-4-validation.json`.

Expected time, not yet measured on the new server: at cohort-run-3's 52.8 s per trace, about 2.4 h for the 161 traces, then about 1.5 h of scoring (PROTOCOL.md, Costs); the clean rerun relabels 500 traces (about 7.3 h at the same rate) and scores them again.

## Consequence for the labels

The labels now come from three processes and two server states: ids 0 to 329 from the cohort-run-3 process (9 Dec, 09:37 to 14:28) and ids 330 to 338 from the AMENDMENT-4 process (15:19 to 16:12), both on the shared server; ids 339 to 499 from this amendment's process on the dedicated server. The request body (model, prompt, options) is the same in all three. The servers differ in parallel slots (2 against 1), in which other models were loaded and in load. Whether Ollama returns the same tokens for the same request across those states is not known. The clean rerun relabels all 500 traces in one process on the dedicated server, so it measures this. Added descriptive check, which changes no rule: label agreement between cohort-run-4 and cohort-rerun-1 reported separately for ids 0 to 338 (shared server against dedicated) and ids 339 to 499 (dedicated against dedicated). The protocol's rerun rule applies unchanged: labels exact, otherwise the agreement rate is reported and the rerun's D must be within 0.02.

## Exposure after the seal

From 01:23 to 01:45 on 10 Dec I read the id list of `results/cohort-run-4/labels.jsonl` (0 to 338), its byte length and sha256; for ids 330 to 338 the raw chunk count, `judge_seconds`, `failed_windows` and number of judge replies; and, from `results/cohort-run-3-labels-validation.json`, the count of traces without a labeled chunk among ids 0 to 329 (1). No label value, feature, probe score or metric was seen. Labels are fixed inputs and nothing is tuned on them, so no trace leaves the cohort. Recorded in `results/exposure-ledger.md`.

## Sealed under this amendment

`results/freeze-amendment-5.json` (label `amendment-5`) hashes this file, `scripts/label_amend5.py`, `scripts/run_amendment5.py`, `scripts/launch_amendment5.sh`, `scripts/point_execute_record.py`, `validate/clean_rerun_a5.sh` and `tests/test_amendment5.py`. `run_amendment5.py` refuses to start if any of the three seals fails. Tests: 48 of 48 pass (29 earlier plus 19 new: server build and digest check, refusal without a server, the judge call reaching 11436 with the 1,800 s timeout and the sealed options, the parked-state acceptance and its 8 refusals, a new run refusing an existing directory, write-once parked record and prefix check, execute pointer only for a finished run).
