# Amendment 3: the first validator run missed one planted corruption; corrected validator writes a new record

Written 9 Dec 2026, about 08:32 IST. PROTOCOL.md, every sealed file and every run output are unchanged. This amendment changes only the unsealed validator `validate/validate_run.py`.

## What happened

- The validator was run on the development slice (`results/dev`, 12 traces) into `results/dev-validation.json`. Every check on the real outputs passed (38 of 38), and 9 of 10 planted corruptions were rejected.
- The tenth corruption, adding 0.5 to every dimension of one stored feature row, was not rejected. It moved that chunk's probe score by 0.0014 (0.72839 to 0.72698), below the recomputation tolerance of 0.002 that the validator used. The record says `passed: false` and is kept unedited.
- The defect is in the validator, not in the run: on the clean outputs the largest gap between a stored probe score and the score recomputed from the stored features was 4.6e-07, so 0.002 was far looser than needed.

## Correction

- Recomputation tolerance for probe scores lowered from 0.002 to 1e-5 (about 20 times the largest clean gap). The clean gap shows the stored scores were computed from inputs equal to the stored float16 features, so MPS floating-point noise does not enter this check; the protocol's 0.005 AUC tolerance for the rerun is unchanged.
- Two corruptions added: first feature rows swapped between two traces, and one trace's question-only feature replaced by another trace's.
- A check added that every recomputed probe score is finite, because numpy on this machine raises spurious floating-point flags in matrix products and Python's `max` can skip a NaN.
- The corrected validator writes `results/amendment-3-validation.json` (39 of 39 checks pass, 12 of 12 corruptions rejected, recomputed D = 0.212 on the slice, equal to the reported value); `results/validation-disposition.json` records that it supersedes `results/dev-validation.json`.

## Status

This validates the 12-trace development slice only. The evaluation cohort has no probe scores yet (AMENDMENT-2), so the primary endpoint on the cohort is still unrun and has not been validated. The same validator runs on it with `--split cohort` once a cohort run finishes.
