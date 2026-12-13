#!/bin/sh
# Run ON THE QNX TARGET (as root): capture one kernel trace of rtdemo.
#
#   ./capture.sh sem 3      # semaphore lock (no priority inheritance)
#   ./capture.sh pi  3      # pthread mutex with priority inheritance
#
# Produces /tmp/rtdemo-<mode>.kev, the traceprinter text /tmp/rtdemo-<mode>.txt
# (if traceprinter is installed on the target; otherwise convert on the host)
# and /tmp/rtdemo-<mode>.log (rtdemo's own measurements, `uname -a`).
set -e
MODE=${1:-sem}
DUR=${2:-3}
OUT=${3:-/tmp/rtdemo-$MODE}
DIR=$(dirname "$0")
RTDEMO=${RTDEMO:-$DIR/rtdemo}

case "$MODE" in sem|pi) ;; *) echo "usage: $0 sem|pi [seconds] [out-prefix]" >&2; exit 1;; esac

# Daemon mode: tracelogger waits until rtdemo calls TraceEvent(_NTO_TRACE_START).
tracelogger -d1 -n 0 -s $((DUR + 3)) -f "$OUT.kev" &
TL=$!
sleep 1

{
  echo "# $(date)"
  uname -a
  echo "# $RTDEMO -l $MODE -d $DUR"
  "$RTDEMO" -l "$MODE" -d "$DUR"
} > "$OUT.log" 2>&1
cat "$OUT.log"

wait $TL || true
# traceprinter is not part of every target image (e.g. the default mkqnximage
# QEMU image); it also ships with the SDP host tools, so convert on the host then.
if command -v traceprinter >/dev/null 2>&1; then
  traceprinter -f "$OUT.kev" -o "$OUT.txt"
  ls -l "$OUT.kev" "$OUT.txt" "$OUT.log"
else
  ls -l "$OUT.kev" "$OUT.log"
  echo "traceprinter not on target: copy $OUT.kev to the host and run" \
       "'traceprinter -f $(basename "$OUT").kev -o $(basename "$OUT").txt' there"
fi
