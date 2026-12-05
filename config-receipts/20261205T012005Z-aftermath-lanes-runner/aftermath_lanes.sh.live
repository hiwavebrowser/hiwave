#!/bin/bash
# aftermath_lanes.sh: run FUNCTIONAL jobs dropped into ~/gate-queue/lanes side by side on Aftermath (Pete 2026-12-04:
# "start the Aftermath lanes now"; the machine sat at ~7% CPU with one job at a time).
#
# The serial runner (aftermath_runner.sh, ~/gate-queue/*.cmd) stays as it is: batch gates, timed runs and the real
# window go there. This runner takes everything that only checks right or wrong and does not time anything:
# crate suites, verify sweeps, replays, WEB-1000 slices, diff-fuzz, WPT testharness runs, board captures.
# A job that measures time must NOT be queued here: it goes to the serial queue and uses gate_timed_begin.
#
#   queue:   ~/gate-queue/lanes/<name>.cmd   a bash script; write it as <name>.cmd.tmp, then mv it to <name>.cmd
#   running: ~/gate-queue/lanes/running/<name>.cmd
#   output:  ~/gate-queue/done/<name>.log   stdout+stderr, then "EXIT <code> <time>"; the .cmd moves to done/ after
#   log:     ~/gate-queue/lanes/lanes.log
#
# Rules, checked every 5 s before a job starts (a running job is never stopped):
#   - at most AFTERMATH_LANES jobs at once (default 3);
#   - none starts while a timed run holds or waits for the machine (gate.busy / gate.handed in the sharing dir,
#     see gate_busy.sh): the lanes drain so the timed run gets its quiet window;
#   - none starts while the 1-minute load is at or above AFTERMATH_LANES_LOAD (default 12, machine.toml load_max).
# Each job gets LANE_SLOT (1..N) and runs under nice 10; a job that builds should use its own target dir
# (e.g. CARGO_TARGET_DIR=$HOME/lane-target-$LANE_SLOT, cloned from a warm one), not a dir another lane uses.
#
# Start it on Aftermath with: nohup bash scripts/gate/aftermath_lanes.sh >/dev/null 2>&1 &
# Stop it with: kill <pid> (from lanes.log); running jobs finish on their own.
set -u
Q="$HOME/gate-queue/lanes"; R="$Q/running"; D="$HOME/gate-queue/done"; L="$Q/lanes.log"
N=${AFTERMATH_LANES:-3}; LOAD_MAX=${AFTERMATH_LANES_LOAD:-12}
SHARE=${GATE_BUSY_DIR:-/Users/Shared/hiwave-ci}
mkdir -p "$R" "$D"
log() { echo "[$(date '+%F %T')] $*" >> "$L"; }

timed_holds() {   # 0 if a live timed run holds or waits for the machine
  local m p
  for m in busy handed; do
    p=$(sed -n 's/.* pid \([0-9][0-9]*\)$/\1/p' "$SHARE/gate.$m" 2>/dev/null)
    [ -n "$p" ] && kill -0 "$p" 2>/dev/null && return 0
  done
  return 1
}
load1() { sysctl -n vm.loadavg | awk '{print int($2)}'; }

PID_OF=()    # slot -> pid (indexed: /bin/bash on macOS is 3.2, no -A)
NAME_OF=()   # slot -> job name

reap() {
  local s p rc
  for s in "${!PID_OF[@]}"; do
    p=${PID_OF[$s]}
    if ! kill -0 "$p" 2>/dev/null; then
      wait "$p"; rc=$?
      echo "EXIT $rc $(date '+%F %T')" >> "$D/${NAME_OF[$s]}.log"
      mv -f "$R/${NAME_OF[$s]}.cmd" "$D/${NAME_OF[$s]}.cmd"
      log "done ${NAME_OF[$s]} slot $s rc=$rc"
      unset "PID_OF[$s]" "NAME_OF[$s]"
    fi
  done
}

free_slot() { local s; for s in $(seq 1 "$N"); do [ -z "${PID_OF[$s]:-}" ] && { echo "$s"; return 0; }; done; return 1; }

log "lanes start pid $$ slots $N load_max $LOAD_MAX"
trap 'log "lanes stop pid $$ (running jobs left to finish: ${NAME_OF[*]:-none})"; exit 0' INT TERM
said=""
while :; do
  reap
  next=$(ls -tr "$Q"/*.cmd 2>/dev/null | head -1)
  if [ -n "$next" ] && slot=$(free_slot); then
    why=""
    timed_holds && why="a timed run holds or waits for the machine"
    [ -z "$why" ] && [ "$(load1)" -ge "$LOAD_MAX" ] && why="load $(load1) >= $LOAD_MAX"
    if [ -n "$why" ]; then
      [ "$why" != "$said" ] && { log "holding: $why"; said=$why; }
    else
      said=""
      name=$(basename "$next" .cmd)
      mv "$next" "$R/$name.cmd" || { sleep 5; continue; }
      echo "[$(date '+%F %T')] START $name (lane slot $slot)" > "$D/$name.log"
      LANE_SLOT=$slot nice -n 10 bash "$R/$name.cmd" >> "$D/$name.log" 2>&1 &
      PID_OF[$slot]=$!; NAME_OF[$slot]=$name
      log "run $name slot $slot pid $!"
      continue
    fi
  fi
  sleep 5
done
