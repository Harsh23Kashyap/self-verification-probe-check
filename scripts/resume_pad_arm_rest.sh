#!/bin/sh
# Resume of the AMENDMENT-6 rest phase after the 11 Dec reboot, then the run record. Not an amendment:
# the sealed run_amendment6.py and score_pad.py run unchanged in the same directory; score_pad.py skips
# the traces already in results/pad-arm-1/scores.jsonl. Usage, detached: sh scripts/resume_pad_arm_rest.sh
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
RUN=pad-arm-1
PY="$PKG/environment/.venv/bin/python"
LOG="$PKG/results/$RUN.rest-resume-1.console.log"
C1='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment6.py --run pad-arm-1 --phase mixed'
C2='cd $PKG/../../toolkit && PRT_HEAVY_GB=8 python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_amendment6.py --run pad-arm-1 --phase rest (started 11 Dec 13:07 IST, stopped by the reboot with no receipt, resumed by scripts/resume_pad_arm_rest.sh)'
if [ -e "$LOG" ] || [ -e "$PKG/results/$RUN.run-record.json" ]; then echo "refusing: $LOG or results/$RUN.run-record.json exists"; exit 4; fi
if [ -e "$PKG/results/$RUN/receipts/extract-rest.json.gz" ]; then echo "refusing: a rest receipt exists"; exit 4; fi
date +%Y-%m-%dT%H:%M:%S%z > "$PKG/results/$RUN.rest-resume-1.queued"
cd "$PKG/../../toolkit" || exit 3
PRT_HEAVY_GB=8 python3 -m prt heavy -- "$PY" "$PKG/scripts/run_amendment6.py" --run "$RUN" --phase rest > "$LOG" 2>&1
RC=$?
echo "rest phase exit $RC $(date +%Y-%m-%dT%H:%M:%S%z)" >> "$LOG"
FINISHED=$(date +%Y-%m-%dT%H:%M:%S%z)
"$PY" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code "$RC" --queued "$(command cat "$PKG/results/$RUN.queued")" \
  --finished "$FINISHED" --command "$C1 ; $C2" --amendment AMENDMENT-6.md >> "$LOG" 2>&1
exit "$RC"
