#!/bin/sh
# Clean rerun of the AMENDMENT-9 or -10 analysis from the run's stored labels, scores and features; refuses to rerun.
set -u
ARM=$1
PKG=$(cd "$(dirname "$0")/.." && pwd)
case "$ARM" in
  a9) RUN=a9-judge2-1; SCRIPT=amend9_analysis.py; OUT=amendment-9.json ;;
  a10) RUN=a10-retrain-1; SCRIPT=amend10_train_eval.py; OUT=amendment-10.json ;;
  *) echo "usage: sh validate/clean_rerun_a9_a10.sh a9|a10"; exit 2 ;;
esac
FIRST="$PKG/results/$RUN"
NEW="$PKG/results/$RUN-rerun-1"
ENV_DIR="$PKG/private/rerun-env-$ARM"
LOG="$PKG/results/$RUN-rerun-1.console.log"
CMP="$PKG/results/amendment-${ARM#a}-rerun.json"
[ -f "$PKG/results/$RUN.run-record.json" ] || { echo "refusing: $RUN has no run record yet"; exit 3; }
for p in "$NEW" "$ENV_DIR" "$LOG" "$CMP"; do
  if [ -e "$p" ]; then echo "refusing: $p exists"; exit 4; fi
done
mkdir -p "$NEW" "$ENV_DIR"
cp "$FIRST/labels.jsonl" "$FIRST/scores.jsonl" "$NEW/"
ln -s "$FIRST/features" "$NEW/features"
cp "$PKG/environment/pyproject.toml" "$PKG/environment/uv.lock" "$ENV_DIR/"
cd "$PKG/../../toolkit" || exit 3
C1="cd $ENV_DIR && UV_NO_CACHE=1 uv sync --frozen --python 3.12"
echo "venv start $(date +%Y-%m-%dT%H:%M:%S%z)" > "$LOG"
PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C1" >> "$LOG" 2>&1 || { echo "venv build failed" >> "$LOG"; exit 6; }
OFF="PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1"
PY="$ENV_DIR/.venv/bin/python -B"
C2="cd $PKG && $OFF $PY scripts/$SCRIPT --run $NEW --out $NEW/$OUT"
PRT_HEAVY_GB=3 python3 -m prt heavy -- sh -c "$C2" > "$NEW/analysis.console.log" 2>&1
echo "analysis exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
cd "$PKG" || exit 3
if [ -f "$NEW/$OUT" ]; then
  PYTHONDONTWRITEBYTECODE=1 $PY validate/compare_rerun_a6.py "$FIRST/$OUT" "$NEW/$OUT" "$CMP" \
    --scope "$ARM analysis rerun from the stored labels, scores and features (no judge call, no extraction): scripts/$SCRIPT" \
    --environment "fresh uv venv in private/rerun-env-$ARM from environment/uv.lock, UV_NO_CACHE=1, offline flags, python -B" \
    --command "$C1" --command "$C2" >> "$LOG" 2>&1
  echo "compare exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
fi
echo "chain end $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
