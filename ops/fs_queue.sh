#!/bin/bash
# Full-sample queue (all test days). One heavy job at a time, each uses at most 3 CPU worker processes.
#   nohup bash ops/fs_queue.sh > logs/fs_queue.out 2>&1 &      # start, or resume after a crash/kill/reboot: every task is cached per item
# Order: daily fits, pinn_calib test, attribution, buckets, crosssection, identifiability; then a partial/complete report.
# A task that fails is logged and the queue continues; a second pass at the end retries tasks that have no done-marker.
# Tasks with a marker in logs/fs_done/ are skipped (delete the marker to force a rerun; the cache makes a rerun cheap).
# Logs: logs/fs_<task>.log, queue log logs/fs_queue.log, report log logs/fs_report.log. FS_SMOKE=1 runs the 3-day scratch version.
cd "$(dirname "$0")/.." || exit 1
SM=""
[ "$FS_SMOKE" = "1" ] && SM="_smoke"
mkdir -p logs "logs/fs_done$SM"
LOCK="logs/fs_queue$SM.lock"
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK")" 2>/dev/null; then
  echo "fs_queue is already running (pid $(cat "$LOCK"))"
  exit 1
fi
echo $$ > "$LOCK"
trap 'rm -f "$LOCK"' EXIT
caffeinate -ims -w $$ > /dev/null 2>&1 &     # keep the Mac awake while the queue runs
QLOG="logs/fs_queue$SM.log"

run() {   # run <name> <command...>
  name="$1"; shift
  if [ -f "logs/fs_done$SM/$name" ]; then
    echo "$(date '+%F %T') skip $name (done)" >> "$QLOG"
    return 0
  fi
  echo "$(date '+%F %T') START $name: $*" >> "$QLOG"
  "$@" >> "logs/fs_$name$SM.log" 2>&1
  rc=$?
  if [ "$rc" -eq 0 ]; then
    touch "logs/fs_done$SM/$name"
  fi
  echo "$(date '+%F %T') END   $name rc=$rc" >> "$QLOG"
  python3 scripts/fs_report.py "$name" >> "logs/fs_report$SM.log" 2>&1       # refresh that task's partial/complete report (light, single process)
  return 0
}

pass() {
  run daily_fits python3 scripts/fs_daily_fits.py
  run pinn_calib python3 scripts/fs_pinn_calib.py test
  run attribution python3 scripts/fs_attribution.py
  run buckets python3 scripts/fs_buckets.py
  run crosssection python3 scripts/fs_crosssection.py
  run identifiability python3 scripts/fs_identifiability.py
}

pass
echo "$(date '+%F %T') second pass (retries tasks without a done-marker)" >> "$QLOG"
pass
python3 scripts/fs_report.py >> "logs/fs_report$SM.log" 2>&1
echo "$(date '+%F %T') queue finished" >> "$QLOG"
touch "logs/fs_done$SM/QUEUE"
