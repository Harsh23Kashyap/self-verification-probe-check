# Amendment 9: a second judge family decides which chunks reach a result, with math-verify kept and the probe frozen

Written 12 Dec 2026, about 11:05 IST, before any call to the second judge. PROTOCOL.md and AMENDMENT-1 to AMENDMENT-7 are unchanged; every seal in results/freeze*.json passed at 10:58.

## Why

The judge decides which raw chunks reach a result. Those are the merge points, so the judge sets which merged chunks exist, which traces hold both a right and a wrong chunk (144 of 486 cohort traces under the sealed judge) and every within-trace pair. Nothing has checked that choice. The local merged chunk count is 3,425 on the 484 scored cohort traces (7.08 per scored trace), against the paper's 4,089 on 495 problems (8.26 per problem, Table 4). The 0.775 judge against math-verify agreement checks correctness only, not the merge points.

## Arm

- Judge: gemma2:9b-instruct-q4_K_M (Gemma 2 family, 9.2B, Q4_K_M), digest c20bec88025f3aefa420efd64dca0ee4abc8e36078d6b74b0f660cdcbd5d1982, on the shared Ollama server at 127.0.0.1:11434 (0.32.1). The dedicated server at 11436 was not answering at 11:00. `scripts/label_amend9_10.py` refuses to judge if the digest differs.
- Unchanged from the sealed method: chunking, the window prompt (25 chunk endings of 500 characters, repeats shown once), JSON parsing, math-verify 0.8.0 deciding correctness when it parses both sides, the judge verdict otherwise, forward merging, dropping trailing unanswered chunks, feature extraction at the last real token (`scripts/score_traces.py`, unchanged), and the released probe.
- Changed: the model name, and `num_ctx` 8,192 instead of 32,768 (the shared server's per-request cap and Gemma 2's trained context). Every call logs prompt_eval_count, eval_count and done_reason to `<run>/judge-calls.jsonl` (no content), so prompts that reach the context limit are counted. AMENDMENT-4's timeout rule is kept (1,800 s, at most 2 retries on timeout only).
- Traces: the 486-trace evaluation cohort (`--split cohort`).

## Outputs and reading

`scripts/amend9_analysis.py` writes `results/a9-judge2-1/amendment-9.json`:

1. Mixed traces: how many of the 144 sealed-judge mixed traces stay mixed under the second judge, how many become mixed only under it, and how many stop being mixed.
2. Merge points, per raw chunk: answered by both judges (and label agreement there), by the sealed judge only, by the second judge only. Merged chunks per trace under each judge.
3. With the frozen released probe, under each judge's labels: pooled AUC, pair-weighted and trace-weighted within-trace AUC, and pooled minus pair-weighted within, each with a problem-cluster bootstrap interval (10,000 resamples, resampling streams 0, 1 and 2, the union of cohort ids labeled by either judge as the unit), and the paired difference second judge minus sealed judge on the same resampled traces. The same on the 144 sealed-judge mixed traces alone (stream 0).
4. Failed windows of the second judge. Above 5% of windows the arm is reported with that caveat, as in PROTOCOL.md Failure handling.

Reading, fixed now: if both within-trace weightings under the second judge have lower bounds above 0.5, the within-trace signal is not an artefact of the sealed judge's merge points. If either interval includes 0.5, the within-trace result depends on the judge and is reported that way. The judge-to-judge difference is read only through its paired interval. The second judge is not a gold standard; disagreement bounds label noise, it does not say which judge is right.

## Run

`sh scripts/launch_amendment9_10.sh a9 a9-judge2-1`, detached: phases label (`PRT_HEAVY_GB=7`), score (`PRT_HEAVY_GB=8`) and analyze (`PRT_HEAVY_GB=3`) of `scripts/run_amendment9_10.py`, each through `python3 -m prt heavy`, one gzip receipt per attempt, `progress.jsonl`, then `scripts/write_run_record.py` writes `results/a9-judge2-1.run-record.json`. A label phase that stops is resumed with the same command: finished traces are skipped, never redone. Expected: about 8 to 11 h of judging at the sealed judge's 52.8 s per trace (Gemma 2 9B is larger), then about 1.5 h of extraction and about 30 min of bootstrap.

## Exposure

Before this seal, `scripts/amend9_analysis.py` was run on cohort-run-4 against itself (private/scratch-a9a10dry, 200 resamples) to test the code: it printed the known cohort-run-4 values (144 mixed, 3,425 chunks, pooled 0.838, within 0.587 and 0.620). No second-judge output exists. Recorded in results/exposure-ledger.md.

## Sealed under this amendment

`results/freeze-amendment-9-10.json` (label `amendment-9-10`) hashes this file, AMENDMENT-10.md, `scripts/judge_amend9_10.py`, `scripts/label_amend9_10.py`, `scripts/amend9_10_stats.py`, `scripts/amend9_analysis.py`, `scripts/amend10_train_eval.py`, `scripts/run_amendment9_10.py`, `scripts/launch_amendment9_10.sh` and `tests/test_amendment9_10.py` (7 tests pass).
