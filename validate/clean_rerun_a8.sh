#!/bin/sh
# AMENDMENT-8 clean rerun in a fresh venv, compared by PROTOCOL.md's rerun rules; refuses to rerun.
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
ENV_DIR="$PKG/private/rerun-env-a8"
RUN=a8-early-exit-rerun-1
LOG="$PKG/results/$RUN.console.log"
CMP="$PKG/results/amendment-8-rerun.json"
[ -f "$PKG/results/a8-early-exit-1.run-record.json" ] || { echo "refusing: a8-early-exit-1 has no run record"; exit 3; }
for p in "$ENV_DIR" "$PKG/results/$RUN" "$LOG" "$CMP"; do
  if [ -e "$p" ]; then echo "refusing: $p exists"; exit 4; fi
done
mkdir -p "$ENV_DIR"
cp "$PKG/environment/pyproject.toml" "$PKG/environment/uv.lock" "$ENV_DIR/"
cd "$PKG/../../toolkit" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 uv sync --frozen --python 3.12"
echo "venv start $(date +%Y-%m-%dT%H:%M:%S%z)" > "$LOG"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C1" >> "$LOG" 2>&1 || { echo "venv build failed" >> "$LOG"; exit 6; }
echo "venv done $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
OFF="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1"
PY="$ENV_DIR/.venv/bin/python -B"
C2="cd $PKG && $OFF $PY scripts/run_amendment8.py --run $RUN"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C2" >> "$LOG" 2>&1
echo "run exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
cd "$PKG" || exit 3
if [ -f "results/$RUN/amendment-8.json" ]; then
  PYTHONDONTWRITEBYTECODE=1 $PY validate/compare_rerun_a6.py results/a8-early-exit-1/amendment-8.json \
    "results/$RUN/amendment-8.json" "$CMP" \
    --scope "AMENDMENT-8 early-exit replay on the stored cohort-run-4 and pad-arm-1 scores (no model): scripts/run_amendment8.py" \
    --environment "fresh uv venv in private/rerun-env-a8 from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1, python -B" \
    --command "$C1" --command "$C2" >> "$LOG" 2>&1
  echo "compare exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
fi
echo "chain end $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
