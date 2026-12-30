#!/bin/sh
# Score phase of cohort-rerun-2 from its saved scores (labels untouched), then results/rerun.json.
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
FIRST=cohort-run-4
RERUN=cohort-rerun-2
ENV_DIR="$PKG/private/rerun-env-2"
TAG=${1:-resume-1}
LOG="$PKG/results/$RERUN.$TAG.console.log"
LABELS_SHA=$2
if [ -e "$LOG" ] || [ -e "$PKG/results/rerun.json" ]; then echo "refusing: $LOG or results/rerun.json exists"; exit 4; fi
if [ ! -x "$ENV_DIR/.venv/bin/python" ]; then echo "refusing: no venv at $ENV_DIR"; exit 5; fi
if [ -e "$PKG/results/$RERUN/receipts/score.json.gz" ]; then echo "refusing: score receipt exists"; exit 4; fi
NOW_SHA=$(shasum -a 256 "$PKG/results/$RERUN/labels.jsonl" | cut -d' ' -f1)
if [ "$NOW_SHA" != "$LABELS_SHA" ]; then echo "refusing: labels.jsonl sha256 $NOW_SHA differs from $LABELS_SHA"; exit 4; fi
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/$RERUN.$TAG.queued"
cd "$PKG/../../toolkit" || exit 3
OFF="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1"
C3="$OFF $ENV_DIR/.venv/bin/python $PKG/scripts/run_amendment5.py --run $RERUN --phase score"
echo "score phase resume $(date +%Y-%m-%dT%H:%M:%S%z); scores.jsonl lines before: $(wc -l < "$PKG/results/$RERUN/scores.jsonl")" >> "$LOG"
PRT_HEAVY_GB=8 python3 -m prt heavy -- sh -c "$C3" >> "$LOG" 2>&1
RC=$?
echo "exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
[ "$RC" -eq 0 ] || exit "$RC"
AFTER_SHA=$(shasum -a 256 "$PKG/results/$RERUN/labels.jsonl" | cut -d' ' -f1)
[ "$AFTER_SHA" = "$LABELS_SHA" ] || { echo "labels.jsonl changed during scoring" >> "$LOG"; exit 7; }
cd "$PKG" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 UV_HTTP_TIMEOUT=120 uv sync --frozen --python 3.12"
C2="$OFF $ENV_DIR/.venv/bin/python $PKG/scripts/run_amendment5.py --run $RERUN --phase label"
PYTHONDONTWRITEBYTECODE=1 "$ENV_DIR/.venv/bin/python" validate/compare_rerun.py --first "results/$FIRST" --rerun "results/$RERUN" \
  --out results/rerun.json --environment "fresh uv venv in private/rerun-env-2 from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1; runner scripts/run_amendment5.py (AMENDMENT-5, judge on 127.0.0.1:11436); attempt 2 (attempt 1, cohort-rerun-1, failed in the venv build); score phase interrupted by a laptop reboot after 203 of 498 traces and resumed in the same venv (validate/resume_rerun2_score.sh), labels not regenerated" \
  --command "$C1" --command "$C2" --command "$C3" >> "$LOG" 2>&1
RC=$?
echo "compare exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
exit "$RC"
