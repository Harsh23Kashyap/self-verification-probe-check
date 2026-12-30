#!/bin/sh
# Clean rerun of a11, r1 and a12 (a12 retrains the question probes) in one fresh venv; refuses to rerun.
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
ENV_DIR="$PKG/private/rerun-env-a11"
LOG="$PKG/results/a11-a12-rerun.console.log"
for f in a11-judges-1 r1-diagnostics-1 a12-question-probe-1; do
  [ -f "$PKG/results/$f.run-record.json" ] || { echo "refusing: $f has no run record"; exit 3; }
done
for p in "$ENV_DIR" "$LOG" "$PKG/results/a11-judges-rerun-1" "$PKG/results/r1-diagnostics-rerun-1" \
         "$PKG/results/a12-question-probe-rerun-1" "$PKG/results/amendment-11-rerun.json" \
         "$PKG/results/ruling1-rerun.json" "$PKG/results/amendment-12-rerun.json"; do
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
ENVTXT="fresh uv venv in private/rerun-env-a11 from environment/uv.lock, UV_NO_CACHE=1, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1, python -B"
run_arm() {
  ARM=$1; RUN=$2; FIRST=$3; OUT=$4; CMP=$5; SCOPE=$6
  C2="cd $PKG && $OFF $PY scripts/run_amendment11_12.py --arm $ARM --run $RUN"
  PRT_HEAVY_GB=2 python3 -m prt heavy -- sh -c "$C2" >> "$LOG" 2>&1
  echo "$ARM run exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
  if [ -f "$PKG/results/$RUN/$OUT" ]; then
    (cd "$PKG" && PYTHONDONTWRITEBYTECODE=1 $PY validate/compare_rerun_a6.py "results/$FIRST/$OUT" "results/$RUN/$OUT" "$CMP" \
      --scope "$SCOPE" --environment "$ENVTXT" --command "$C1" --command "$C2") >> "$LOG" 2>&1
    echo "$ARM compare exit $? $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
  fi
}
run_arm a11 a11-judges-rerun-1 a11-judges-1 amendment-11.json "$PKG/results/amendment-11-rerun.json" \
  "AMENDMENT-11: stored retrained probes scored on both judges' stored labels and features (no model): scripts/amend11_across_judges.py"
run_arm r1 r1-diagnostics-rerun-1 r1-diagnostics-1 ruling1-diagnostics.json "$PKG/results/ruling1-rerun.json" \
  "Ruling 1 diagnostics on stored files (tokenizer only, no model): scripts/ruling1_diagnostics.py"
run_arm a12 a12-question-probe-rerun-1 a12-question-probe-1 amendment-12.json "$PKG/results/amendment-12-rerun.json" \
  "AMENDMENT-12: five question-only probes retrained from stored question vectors (CPU) and scored: scripts/amend12_question_probe.py"
for s in 0 1 2 3 4; do
  a="$PKG/results/a12-question-probe-1/probes/question-seed-$s.safetensors"
  b="$PKG/results/a12-question-probe-rerun-1/probes/question-seed-$s.safetensors"
  if cmp -s "$a" "$b"; then echo "probe seed $s byte-identical" >> "$LOG"; else echo "probe seed $s DIFFERS" >> "$LOG"; fi
done
echo "chain end $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
