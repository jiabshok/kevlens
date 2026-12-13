# kevlens — see your QNX real-time behaviour, not just your code

**kevlens** turns QNX OS 8.0 kernel event traces into

1. an interactive **Perfetto timeline** (per-CPU scheduling, per-thread states,
   kernel calls, interrupts, and message-passing arrows between client and server), and
2. a **real-time latency report** that answers the questions you actually have:
   *Did my periodic task meet its deadline? How much jitter? Was there a priority
   inversion, and which thread caused it?*

It reads the text output of `traceprinter` (the QNX SAT tool that decodes `.kev`
files from `tracelogger`), runs on any host with Python ≥ 3.9, and has **no
dependencies**.

```
target$ tracelogger -d1 -n0 -s6 -f /tmp/app.kev &   # capture (QNX)
target$ ./your_app                                  # app calls TraceEvent(_NTO_TRACE_START)
target$ traceprinter -f /tmp/app.kev -o /tmp/app.txt
host$   kevlens report  app.txt --period-us 1000 -o app.report.md
host$   kevlens convert app.txt -o app.perfetto.json   # open in https://ui.perfetto.dev
```

## Why

QNX already records everything a real-time engineer needs: every scheduling decision,
kernel call, interrupt and message, with cycle-accurate timestamps. But the raw
`traceprinter` output is thousands of lines in which most events don't even say which
thread caused them, and the Momentics System Profiler is tied to the IDE. kevlens gives
you a scriptable, CI-friendly answer to "is my control loop still deterministic?" and a
shareable timeline in the browser.

## What it reconstructs

| From trace events | kevlens builds |
|---|---|
| `THREAD:TH*` (wide mode adds priority) | per-thread state timeline, per-CPU "who ran" track, READY→RUNNING latency |
| `KER_CALL` / `KER_EXIT` | kernel-call durations (attributed to the thread running on that CPU) |
| `COMM:SND_MESSAGE` / `REC_MESSAGE` / `REPLY_MESSAGE` | client→server→client flow arrows, MsgSend round-trip times |
| `INT_ENTR` / `INT_EXIT` | interrupt service durations per IRQ |
| `USREVENT` (ids 100/101 by default) | periodic cycles: release jitter, response time, deadline misses, histogram |
| all of the above | **priority-inversion windows**: a thread READY or blocked on a MUTEX/SEM while lower-priority threads use the CPU, with the culprits ranked |

Timestamps are reconstructed to 64 bits from `CONTROL:TIME` events (and 32-bit
roll-over is detected), then converted with `TRACE_CYCLES_PER_SEC`.

## Demo workload: `examples/rtdemo`

A small QNX program that shows the classic priority-inversion bug and its fix:

* `control` (FIFO 40): 1 ms periodic loop driven by a timer **pulse**, does a
  **MsgSend** to a `sensor` server thread (FIFO 30), and marks each cycle with
  `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, 100/101, ...)`.
* every 50 cycles a low-priority `logger` (FIFO 10) holds a lock that `control`
  needs, while a medium-priority `hog` (FIFO 20) wants the CPU.
* `-l sem`: the lock is a semaphore (no priority inheritance) → the hog starves the
  logger and `control` misses its deadline.
* `-l pi`: the lock is a QNX mutex with `PTHREAD_PRIO_INHERIT` → the logger is boosted,
  the deadline is met.

rtdemo also measures its own response times with `ClockCycles()`, so kevlens' numbers
can be cross-checked against an independent measurement.

## Build and run on QNX 8.0 (QEMU, x86_64)

Target setup (captured logs go in `docs/evidence/`):

* QNX SDP 8.0 (QNX Everywhere, non-commercial licence), host toolchain `qcc -Vgcc_ntox86_64`
* Target: QNX OS 8.0 x86_64 image running in QEMU (created with `mkqnximage`)

```sh
# host: build
source ~/qnx800/qnxsdp-env.sh
make -C examples/rtdemo                    # or ARCH=aarch64le for a Raspberry Pi
# copy examples/rtdemo/rtdemo and scripts/capture.sh to the target, e.g. with scp

# target (root):
./capture.sh sem 3                         # -> /tmp/rtdemo-sem.{kev,txt,log}
./capture.sh pi 3                          # -> /tmp/rtdemo-pi.{kev,txt,log}
# copy /tmp/rtdemo-*.txt /tmp/rtdemo-*.log back to docs/evidence/

# host: analyse
scripts/analyze.sh docs/evidence/rtdemo-sem.txt docs/evidence/rtdemo-pi.txt
```

The kernel must be the instrumented one (`procnto-smp-instr`), which is the default in
QNX 8.0 images.

## Install

```sh
pip install .            # provides the `kevlens` command
# or without installing:
PYTHONPATH=src python3 -m kevlens --help
```

## Commands

```
kevlens summary <trace.txt>
kevlens report  <trace.txt> [-o report.md] [--period-us N] [--deadline-us N]
                [--cycle-start ID] [--cycle-end ID] [--inversion-threshold-us N]
kevlens convert <trace.txt> -o trace.json [--cycle-start ID] [--cycle-end ID]
```

Use `-` as the input to read from stdin.

## Instrumenting your own application

```c
#include <sys/trace.h>
TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, 100, cycle, 0);   /* cycle start */
/* ... work ... */
TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, 101, cycle, 0);   /* cycle end */
```

Capture in **wide** mode (`tracelogger -w`, or `TraceEvent(_NTO_TRACE_SETALLCLASSESWIDE)`)
so thread events carry priorities; priority-inversion analysis needs them.

## Limitations

* Input is `traceprinter`'s default text format; custom `-p` formats are not supported.
* Events that do not name a thread are attributed to the last thread reported RUNNING on
  the same CPU, as the QNX SAT guide recommends; heavily filtered traces can break this.
* Timing on QEMU reflects the emulator, not real hardware; use it for relative comparisons.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The unit tests use **synthetic** traces (`tests/synth.py`) that follow the documented
format; they are clearly marked and are not evidence of behaviour on a real system.

## Licence

MIT — see [LICENSE](LICENSE).
