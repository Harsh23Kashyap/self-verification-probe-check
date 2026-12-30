#!/bin/sh
# AMENDMENT-6 chain (pad-position arm: mixed phase, rest phase, run record). Usage, detached: sh scripts/launch_amendment6.sh
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
RUN=pad-arm-1
PY="$PKG/environment/.venv/bin/python"
LOG="$PKG/results/$RUN.console.log"
C1='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment6.py --run pad-arm-1 --phase mixed'
C2='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment6.py --run pad-arm-1 --phase rest'
if [ -e "$LOG" ] || [ -e "$PKG/results/$RUN.run-record.json" ]; then echo "refusing: $LOG or results/$RUN.run-record.json exists"; exit 4; fi
QUEUED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "$QUEUED" > "$PKG/results/$RUN.queued"
cd "$PKG/../../toolkit" || exit 3
PRT_HEAVY_GB=8 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment6.py" --run "$RUN" --phase mixed > "$LOG" 2>&1
RC=$?
echo "mixed phase exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
if [ "$RC" -eq 0 ]; then
  PRT_HEAVY_GB=8 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment6.py" --run "$RUN" --phase rest >> "$LOG" 2>&1
  RC=$?
  echo "rest phase exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
fi
FINISHED=$(date +%Y-%m-%dT%H:%M:%S%z)
"$PY" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code "$RC" --queued "$QUEUED" --finished "$FINISHED" \
  --command "$C1 ; $C2" --amendment AMENDMENT-6.md >> "$LOG" 2>&1
exit "$RC"
