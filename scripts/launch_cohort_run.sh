#!/bin/sh
# Start one sealed cohort run under prt heavy, then write its run record. Usage: sh scripts/launch_cohort_run.sh <run-name>
set -u
PKG=$(cd "$(dirname "$0")/.." && pwd)
RUN=$1
CMD='cd $PKG/../../toolkit && python3 -m prt heavy -- $PKG/environment/.venv/bin/python $PKG/scripts/run_cohort.py --run '"$RUN"
LOG="$PKG/results/$RUN.console.log"
if [ -e "$LOG" ] || [ -e "$PKG/results/$RUN" ]; then echo "refusing: $LOG or results/$RUN exists"; exit 4; fi
# the judge server is shared; refuse to queue when it is not answering (AMENDMENT-2)
if ! curl -s -m 10 http://127.0.0.1:11434/api/version > /dev/null; then echo "refusing: Ollama at 127.0.0.1:11434 not answering"; exit 5; fi
QUEUED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "$QUEUED" > "$PKG/results/$RUN.queued"
cd "$PKG/../../toolkit" || exit 3
python3 -m prt heavy -- "$PKG/environment/.venv/bin/python" "$PKG/scripts/run_cohort.py" --run "$RUN" > "$LOG" 2>&1
RC=$?
FINISHED=$(date +%Y-%m-%dT%H:%M:%S%z)
echo "exit $RC $FINISHED" >> "$LOG"
"$PKG/environment/.venv/bin/python" "$PKG/scripts/write_run_record.py" --run "$RUN" --exit-code "$RC" \
  --queued "$QUEUED" --finished "$FINISHED" --command "$CMD" >> "$LOG" 2>&1
exit $RC
