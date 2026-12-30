# Amendment 2: cohort-run-2 failed at its first judge call, next run directory cohort-run-3

Written 9 Dec 2026, about 08:20 IST. No probe score of the evaluation cohort has been computed. PROTOCOL.md and every sealed file are unchanged.

## What happened

- Launch attempt 2 of cohort-run-2 was queued at 08:03:32 and the runner started at 08:15:20, when `prt heavy` granted a slot.
- The label step exited 1 after 16.0 s, before any trace was written. The receipt `results/cohort-run-2/receipts/label.json.gz` holds the traceback: `http.client.RemoteDisconnected: Remote end closed connection without response`, raised inside `src/labeling.py` `_chat` on the first window of trace 0.
- At 08:18 no `ollama` process was running and `127.0.0.1:11434` did not answer. At 07:53 the shared server had been running (`ollama serve`, started 06:38, one model loaded at a time, one request at a time). Load average was 255 and 4.3 GB of 48 GB memory was free. The cause of the server's exit is not known from this package.
- `results/extension-run.json` records this run: exit code 1, `failure_kept` true, one receipt. It is kept unedited. The run directory `results/cohort-run-2/` is kept unedited.
- This is the failure mode the protocol expects: a lost judge raises and stops the step, so no chunk was silently labeled "no result".

## Correction

- No change to methods, cohort, judge, features, probe, metrics, endpoint, outcome rules or tolerances.
- The next run goes in a new directory, cohort-run-3, with the sealed runner unchanged, once the shared Ollama server answers again: `sh scripts/launch_cohort_run.sh cohort-run-3`, started detached in its own session.
- The wrapper `scripts/launch_cohort_run.sh` (unsealed) now refuses to queue when `http://127.0.0.1:11434/api/version` does not answer within 10 s. It cannot detect an outage that starts while the job waits for its slot; a failure of that kind is again kept and amended.
- Restarting the shared Ollama server is left to the orchestrator, because other packages use it and its settings.

## Status

The primary endpoint is unrun. The label-determinism check on ids 0 to 11 from AMENDMENT-1 is also unrun, because cohort-run-2 labeled no trace.
