#!/bin/sh
# AMENDMENT-4 run plus run record; the clean rerun starts only on exit 0. Run detached: sh scripts/launch_amendment4.sh
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
RUN=cohort-run-4
PY="$PKG/environment/.venv/bin/python"
C1='cd $PKG/../../toolkit && PRT_HEAVY_GB=2 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment4.py --run cohort-run-4 --phase label --resume-from cohort-run-3'
C2='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment4.py --run cohort-run-4 --phase score'
LOG="$PKG/results/$RUN.console.log"
if [ -e "$LOG" ] || [ -e "$PKG/results/$RUN" ]; then echo "refusing: $LOG or results/$RUN exists"; exit 4; fi
if ! curl -s -m 10 http://127.0.0.1:11434/api/version > /dev/null; then echo "refusing: Ollama at 127.0.0.1:11434 not answering"; exit 5; fi
QUEUED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "$QUEUED" > "$PKG/results/$RUN.queued"
cd "$PKG/../../toolkit" || exit 3
PRT_HEAVY_GB=2 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment4.py" --run "$RUN" --phase label --resume-from cohort-run-3 > "$LOG" 2>&1
RC=$?
echo "label phase exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
if [ "$RC" -eq 0 ]; then
  PRT_HEAVY_GB=8 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment4.py" --run "$RUN" --phase score >> "$LOG" 2>&1
  RC=$?
fi
FINISHED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "exit $RC $FINISHED" >> "$LOG"
"$PY" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code "$RC" --queued "$QUEUED" --finished "$FINISHED" \
  --command "$C1 ; $C2" --amendment AMENDMENT-4.md >> "$LOG" 2>&1
[ "$RC" -eq 0 ] || exit "$RC"
cd "$PKG" || exit 3
sh validate/clean_rerun_a4.sh "$RUN" > "$PKG/results/cohort-rerun-1.launcher.log" 2>&1
exit $?
