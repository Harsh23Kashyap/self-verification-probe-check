#!/bin/sh
# clean_rerun_a4.sh with the judge on 127.0.0.1:11436 (AMENDMENT-5). Usage: sh validate/clean_rerun_a5.sh [first run, default cohort-run-4]
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
FIRST=${1:-cohort-run-4}
RERUN=cohort-rerun-1
ENV_DIR="$PKG/private/rerun-env"
LOG="$PKG/results/$RERUN.console.log"
JUDGE=http://127.0.0.1:11436
if [ ! -f "$PKG/results/$FIRST/scores.jsonl" ] || [ ! -f "$PKG/results/$FIRST/analysis-cohort.json" ]; then
  echo "refusing: results/$FIRST has no finished outputs"; exit 5; fi
if [ -e "$PKG/results/$RERUN" ] || [ -e "$LOG" ] || [ -e "$PKG/results/rerun.json" ]; then
  echo "refusing: results/$RERUN, its log or results/rerun.json exists"; exit 4; fi
if [ -e "$ENV_DIR" ]; then echo "refusing: $ENV_DIR exists; a clean rerun needs a fresh environment"; exit 4; fi
if ! curl -s -m 10 "$JUDGE/api/version" > /dev/null; then
  echo "refusing: Ollama at $JUDGE not answering"; exit 5; fi
FREE_GB=$(python3 -c "import shutil;print(int(shutil.disk_usage('$PKG').free/2**30))")
if [ "$FREE_GB" -lt 15 ]; then echo "refusing: $FREE_GB GB free; the venv build needs about 2 GB and 12 GB must stay free"; exit 5; fi
mkdir -p "$ENV_DIR"
cp "$PKG/environment/pyproject.toml" "$PKG/environment/uv.lock" "$ENV_DIR/"
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/$RERUN.queued"
cd "$PKG/../../toolkit" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 uv sync --frozen --python 3.12"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C1" > "$LOG" 2>&1 || { echo "venv build failed" >> "$LOG"; exit 6; }
OFF="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1"
C2="$OFF $ENV_DIR/.venv/bin/python $PKG/scripts/run_amendment5.py --run $RERUN --phase label"
C3="$OFF $ENV_DIR/.venv/bin/python $PKG/scripts/run_amendment5.py --run $RERUN --phase score"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C2" >> "$LOG" 2>&1
RC=$?
if [ "$RC" -eq 0 ]; then PRT_HEAVY_GB=8 python3 -m prt heavy -- sh -c "$C3" >> "$LOG" 2>&1; RC=$?; fi
echo "exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
[ "$RC" -eq 0 ] || exit "$RC"
cd "$PKG" || exit 3
PYTHONDONTWRITEBYTECODE=1 "$ENV_DIR/.venv/bin/python" validate/compare_rerun.py --first "results/$FIRST" --rerun "results/$RERUN" \
  --out results/rerun.json --environment "fresh uv venv in private/rerun-env from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1; runner scripts/run_amendment5.py (AMENDMENT-5, judge on 127.0.0.1:11436)" \
  --command "$C1" --command "$C2" --command "$C3" >> "$LOG" 2>&1
