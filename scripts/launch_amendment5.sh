#!/bin/sh
# AMENDMENT-5 chain (label, score, run record, clean rerun). Usage, detached: sh scripts/launch_amendment5.sh
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
RUN=cohort-run-4
PY="$PKG/environment/.venv/bin/python"
JUDGE=http://127.0.0.1:11436
LOG="$PKG/results/$RUN.a5.console.log"
C0='(AMENDMENT-4, parked at 339 of 500 labels) cd $PKG/../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment4.py --run cohort-run-4 --phase label --resume-from cohort-run-3'
C1='cd $PKG/../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment5.py --run cohort-run-4 --phase label --resume-in-place'
C2='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment5.py --run cohort-run-4 --phase score'
if [ -e "$LOG" ] || [ -e "$PKG/results/$RUN.run-record.json" ]; then echo "refusing: $LOG or results/$RUN.run-record.json exists"; exit 4; fi
if ! curl -s -m 10 "$JUDGE/api/version" > /dev/null; then echo "refusing: Ollama at $JUDGE not answering"; exit 5; fi
QUEUED=$(command cat "$PKG/results/$RUN.queued")
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/$RUN.a5.queued"
cd "$PKG/../../toolkit" || exit 3
PRT_HEAVY_GB=2 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment5.py" --run "$RUN" --phase label --resume-in-place > "$LOG" 2>&1
RC=$?
echo "label phase exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
if [ "$RC" -eq 0 ]; then
  PRT_HEAVY_GB=8 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment5.py" --run "$RUN" --phase score >> "$LOG" 2>&1
  RC=$?
fi
FINISHED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "exit $RC $FINISHED" >> "$LOG"
"$PY" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code "$RC" --queued "$QUEUED" --finished "$FINISHED" \
  --command "$C0 ; $C1 ; $C2" --amendment AMENDMENT-5.md >> "$LOG" 2>&1
[ "$RC" -eq 0 ] || exit "$RC"
"$PY" "$PKG/scripts/point_execute_record.py" --record "results/$RUN.run-record.json" >> "$LOG" 2>&1
cd "$PKG" || exit 3
sh validate/clean_rerun_a5.sh "$RUN" > "$PKG/results/cohort-rerun-1.launcher.log" 2>&1
RC=$?
echo "clean rerun exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
exit "$RC"
