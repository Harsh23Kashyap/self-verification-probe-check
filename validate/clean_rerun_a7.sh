#!/bin/sh
# AMENDMENT-7 clean rerun (fresh venv, 20-trace re-extraction, analysis rerun); ran 12 Dec, refuses to rerun.
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
ENV_DIR="$PKG/private/rerun-env-4"
SUB="$PKG/results/pad-subset-rerun-1"
ANA=pad-arm-1-a7-rerun-1
LOG="$PKG/results/amendment-7-rerun.console.log"
for p in "$ENV_DIR" "$SUB" "$PKG/results/$ANA" "$LOG" "$PKG/results/amendment-7-rerun.json"; do
  if [ -e "$p" ]; then echo "refusing: $p exists"; exit 4; fi
done
FREE_GB=$(python3 -c "import shutil;print(int(shutil.disk_usage('$PKG').free/2**30))")
if [ "$FREE_GB" -lt 15 ]; then echo "refusing: $FREE_GB GB free"; exit 5; fi
mkdir -p "$ENV_DIR"
cp "$PKG/environment/pyproject.toml" "$PKG/environment/uv.lock" "$ENV_DIR/"
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/amendment-7-rerun.queued"
cd "$PKG/../../toolkit" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 uv sync --frozen --python 3.12"
echo "venv start $(date +%Y-%m-%dT%H:%M:%S%z)" > "$LOG"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C1" >> "$LOG" 2>&1 || { echo "venv build failed" >> "$LOG"; exit 6; }
echo "venv done $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
OFF="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1"
PY="$ENV_DIR/.venv/bin/python -B"
C2="$OFF $PY $PKG/scripts/run_amendment7.py --run $ANA"
C3="$OFF $PY $PKG/scripts/rerun_pad_subset.py --out $SUB"
(PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C2" > "$PKG/results/$ANA.console.log" 2>&1; echo "analysis exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG") &
(PRT_HEAVY_GB=8 python3 -m prt heavy -- sh -c "$C3" > "$PKG/results/pad-subset-rerun-1.console.log" 2>&1; echo "subset exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG") &
wait
cd "$PKG" || exit 3
if [ -f "results/$ANA/amendment-7-full.json" ]; then
  PYTHONDONTWRITEBYTECODE=1 $PY validate/compare_rerun_a6.py results/pad-arm-1-a7/amendment-7-full.json \
    "results/$ANA/amendment-7-full.json" results/amendment-7-rerun.json \
    --scope "AMENDMENT-7 corrected full analysis on the stored pad-arm-1 scores (no model): scripts/amend7_analysis.py" \
    --environment "fresh uv venv in private/rerun-env-4 from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1, python -B" \
    --command "$C1" --command "$C2" >> "$LOG" 2>&1
  echo "compare exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
fi
echo "chain end $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
