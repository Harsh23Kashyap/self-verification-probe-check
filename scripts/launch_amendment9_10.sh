#!/bin/sh
# Usage: sh scripts/launch_amendment9_10.sh a9|a10 <run name>; phases in order through prt heavy, then the run record.
ARM="$1"; RUN="$2"
PKG="$(cd "$(dirname "$0")/.." && pwd)"
TK="$PKG/../../toolkit"
PY="$PKG/environment/.venv/bin/python"
LOG="$PKG/results/$RUN.console.log"
QUEUED="$(date +%Y-%m-%dT%H:%M:%S%z)"
CMD="sh scripts/launch_amendment9_10.sh $ARM $RUN"
if [ "$ARM" = a9 ]; then LABEL_GB=7; AMD=AMENDMENT-9.md; else LABEL_GB=6; AMD=AMENDMENT-10.md; fi
echo "chain start $QUEUED arm $ARM run $RUN pid $$" >> "$LOG"
rc=0
for PHASE in label score analyze; do
  case $PHASE in label) GB=$LABEL_GB;; score) GB=8;; analyze) GB=3;; esac
  echo "phase $PHASE queued $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
  (cd "$TK" && HF_HUB_OFFLINE=1 PRT_HEAVY_GB=$GB python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment9_10.py" --arm "$ARM" --run "$RUN" --phase $PHASE) >> "$LOG" 2>&1
  rc=$?
  echo "phase $PHASE exit $rc $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
  [ $rc -eq 0 ] || break
done
"$PY" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code $rc --queued "$QUEUED" --finished "$(date +%Y-%m-%dT%H:%M:%S%z)" --command "$CMD" --amendment $AMD >> "$LOG" 2>&1
echo "chain end rc $rc $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
