#!/bin/sh
# Clean rerun of the sealed cohort run: fresh venv from environment/uv.lock with the uv cache off,
# Hugging Face offline, no bytecode cache, new run directory, then the PROTOCOL.md tolerance comparison.
# Usage (from the package root): sh validate/clean_rerun.sh [first-run-name]   (default cohort-run-3)
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
FIRST=${1:-cohort-run-3}
RERUN=cohort-rerun-1
ENV_DIR="$PKG/private/rerun-env"
LOG="$PKG/results/$RERUN.console.log"
if [ ! -f "$PKG/results/$FIRST/scores.jsonl" ] || [ ! -f "$PKG/results/$FIRST/analysis-cohort.json" ]; then
  echo "refusing: results/$FIRST has no finished outputs"; exit 5; fi
if [ -e "$PKG/results/$RERUN" ] || [ -e "$LOG" ] || [ -e "$PKG/results/rerun.json" ]; then
  echo "refusing: results/$RERUN, its log or results/rerun.json exists"; exit 4; fi
if [ -e "$ENV_DIR" ]; then echo "refusing: $ENV_DIR exists; a clean rerun needs a fresh environment"; exit 4; fi
if ! curl -s -m 10 http://127.0.0.1:11434/api/version > /dev/null; then
  echo "refusing: Ollama at 127.0.0.1:11434 not answering"; exit 5; fi
FREE_GB=$(command df -g / | awk 'NR==2 {print $4}')
if [ "$FREE_GB" -lt 15 ]; then echo "refusing: $FREE_GB GB free; the venv build needs about 2 GB and 12 GB must stay free"; exit 5; fi
mkdir -p "$ENV_DIR"
cp "$PKG/environment/pyproject.toml" "$PKG/environment/uv.lock" "$ENV_DIR/"
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/$RERUN.queued"
cd "$PKG/../../toolkit" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 uv sync --frozen --python 3.12"
python3 -m prt heavy -- sh -c "$C1" > "$LOG" 2>&1 || { echo "venv build failed" >> "$LOG"; exit 6; }
C2="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 $ENV_DIR/.venv/bin/python $PKG/scripts/run_cohort.py --run $RERUN"
python3 -m prt heavy -- sh -c "$C2" >> "$LOG" 2>&1
RC=$?
echo "exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
[ "$RC" -eq 0 ] || exit "$RC"
cd "$PKG" || exit 3
PYTHONDONTWRITEBYTECODE=1 "$ENV_DIR/.venv/bin/python" validate/compare_rerun.py --first "results/$FIRST" --rerun "results/$RERUN" \
  --out results/rerun.json --environment "fresh uv venv in private/rerun-env from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1" \
  --command "$C1" --command "$C2" >> "$LOG" 2>&1
