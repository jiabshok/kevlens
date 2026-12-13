# kevlens — see your QNX real-time behaviour, not just your code

**kevlens** turns QNX OS 8.0 kernel event traces into

1. an interactive **Perfetto timeline** (per-CPU scheduling, per-thread states,
   kernel calls, interrupts, and message-passing arrows between client and server), and
2. a **real-time latency report** that answers the questions you actually have:
   *Did my periodic task meet its deadline? How much jitter? Was there a priority
   inversion, and which thread caused it?* — down to **one line of explanation per
   missed deadline**.

It reads the text output of `traceprinter` (the QNX SAT tool that decodes `.kev`
files from `tracelogger`), runs on any host with Python ≥ 3.9, and has **no
dependencies**.

```
target$ tracelogger -d1 -n 0 -s 6 -f /tmp/app.kev &  # capture (QNX)
target$ ./your_app                                  # app calls TraceEvent(_NTO_TRACE_START)
host$   traceprinter -f app.kev -o app.txt          # SDP host tool (or on the target)
host$   kevlens report  app.txt --period-us 1000 -o app.report.md
host$   kevlens convert app.txt -o app.perfetto.json   # open in https://ui.perfetto.dev
```

## Results on real QNX OS 8.0

Captured with `scripts/capture.sh` on QNX OS 8.0.0 (SDP 8.0 + patchset 8.0.6,
`procnto-smp-instr`, 2 vCPUs) in QEMU, then analysed with kevlens. 1 ms period,
3 s per run (3000 cycles, a lock conflict staged every 50 cycles → 59 conflicts).
Reports, raw `traceprinter` text and screenshots are in
[`docs/evidence/qemu-run2/`](docs/evidence/qemu-run2/).

| rtdemo lock | rtdemo self-measured | kevlens: misses / worst response | kevlens: why |
|---|---|---|---|
| `sem` (semaphore, no inheritance) | 59 misses, worst 3780 µs | 59 / 3775.0 µs | **all 59 are priority inversions**: `control` (prio 40) waited ~3.2–3.5 ms in SEM; the releaser `logger` (prio 10) was kept off the CPU by `hog` (prio 20) for ~2.7–2.9 ms |
| `pi` (mutex, `PTHREAD_PRIO_INHERIT`) | 0 misses, worst 730 µs | 0 / 724.9 µs | `logger` is boosted 10 → 40 while it holds the lock, `hog` waits, every deadline is met |

**Semaphore** — `control` blocked in `SEM` for ~3 ms while the medium-priority `hog`
owns CPU 0 and the lock holder `logger` sits `READY`:

![sem: priority inversion in Perfetto](docs/evidence/qemu-run2/perfetto-sem-cycle50.png)

**Priority-inheritance mutex** — same staged conflict; `logger` runs boosted, releases
the lock, and `hog` only gets the CPU once `control` is done:

![pi: no inversion in Perfetto](docs/evidence/qemu-run2/perfetto-pi-cycle50.png)

kevlens explains every miss on its own line (from the `sem` report):

| Cycle | Response µs | Waiting µs | Cause |
|---|---|---|---|
| 50 | 3,775.0 | SEM 3,167.3, REPLY 43.0, READY 36.8 | priority inversion: waited 3,167.3 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,909.2 µs instead |

kevlens' counts match rtdemo's independent `ClockCycles()` measurements, and the
generated Perfetto JSON loads in Perfetto's `trace_processor` with zero import errors.
An earlier capture (`docs/evidence/qemu-run1/`, older rtdemo) is kept as well; see
[`docs/evidence/README.md`](docs/evidence/README.md) for what changed between runs and
why.

> These runs used QEMU with **TCG software emulation** (no KVM was available), so
> absolute times include emulator overhead and release jitter is noisy; kevlens also
> flags a few short (< 0.5 ms) READY windows elsewhere that are most likely cross-CPU
> wake-up latency of the emulator. The point is the *relative* contrast — semaphore
> vs. priority-inheritance mutex — and that kevlens explains each miss correctly.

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
| `PROCESS:PROCCREATE_NAME` / `PROCTHREAD_NAME` | process and thread names |
| `THREAD:TH*` (wide mode adds priority) | per-thread state timeline, per-CPU "who ran" track, READY→RUNNING latency |
| `KER_CALL` / `KER_EXIT` | kernel-call durations (attributed to the thread running on that CPU) |
| `COMM:SND_MESSAGE` / `REC_MESSAGE` / `REPLY_MESSAGE` | client→server→client flow arrows, MsgSend round-trip times |
| `INT_ENTR` / `INT_EXIT` | interrupt service durations per IRQ |
| `USREVENT` (ids 100/101 by default) | periodic cycles: release jitter, response time, deadline misses, histogram |
| all of the above | **priority-inversion windows**: a thread READY while lower-priority threads use its CPU, or blocked on a MUTEX/SEM/CONDVAR until a lower-priority *releaser* — itself kept off the CPU by medium-priority threads — wakes it; culprits ranked. Time a thread runs boosted by priority inheritance is not counted. |
| cycles + states + inversions | **why each deadline was missed**: the periodic thread's time split by state, and the cause — inversion, blocked on a lock holder (named, with its run time and any inheritance boost), preempted (threads that held the CPU), or its own overrun |

Timestamps are reconstructed to 64 bits from `CONTROL:TIME` events (and 32-bit
roll-over is detected), then converted with `TRACE_CYCLES_PER_SEC`.

## Demo workload: `examples/rtdemo`

A small QNX program that shows the classic priority-inversion bug and its fix:

* `control` (FIFO 40): 1 ms periodic loop driven by a timer **pulse**, does a
  **MsgSend** to a `sensor` server thread (FIFO 30), and marks each cycle with
  `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, 100/101, ...)`.
* every 50 cycles a low-priority `logger` (FIFO 10) holds a lock that `control`
  needs, while a medium-priority `hog` (FIFO 20) wants the CPU. The logger takes the
  lock in the cycle before and keeps it until 300 µs into the staged cycle (a
  handshake with `control`), so the conflict happens every time.
* threads are named with `pthread_setname_np`, so the trace (and Perfetto) shows
  `control`, `sensor`, `hog`, `logger`.
* `-l sem`: the lock is a semaphore (no priority inheritance) → the hog starves the
  logger and `control` misses its deadline.
* `-l pi`: the lock is a QNX mutex with `PTHREAD_PRIO_INHERIT` → the logger is boosted,
  the deadline is met.

rtdemo also measures its own response times with `ClockCycles()`, so kevlens' numbers
can be cross-checked against an independent measurement.

## Build and run on QNX 8.0 (QEMU, x86_64)

What we used (any QNX 8.0 x86_64 target works the same way):

* **QNX SDP 8.0** (QNX Everywhere, non-commercial licence) with patchset 8.0.6, on an
  x86_64 Ubuntu 24.04 host. Toolchain: `qcc` 12.2.0, `-Vgcc_ntox86_64`.
* **Target**: QNX OS 8.0.0 x86_64 image built with `mkqnximage`, run in QEMU
  (instrumented kernel `procnto-smp-instr`, the default).

```sh
# 1. host: build the demo with the SDP toolchain
source ~/qnx800/qnxsdp-env.sh
make -C examples/rtdemo                    # ARCH=aarch64le for a Raspberry Pi 4

# 2. host: make and boot a QNX 8.0 QEMU image
ssh-keygen -t ed25519 -N '' -f ~/.ssh/qnxvm   # key for the guest's root login
mkdir ~/qnxvm && cd ~/qnxvm
mkqnximage --type=qemu --arch=x86_64 --cpu=2 --ram=1G --hostname=qnxdemo \
           --ssh-ident=$HOME/.ssh/qnxvm.pub --python=no --noprompt
mkqnximage --run                           # needs KVM + a bridge; otherwise:
QNXVM=~/qnxvm scripts/qemu-user-net.sh     # TCG + user-mode net, guest ssh on :2222

# 3. copy the demo to the target and capture both variants
scp -P 2222 -i ~/.ssh/qnxvm examples/rtdemo/rtdemo scripts/capture.sh root@127.0.0.1:/tmp/
ssh -p 2222 -i ~/.ssh/qnxvm root@127.0.0.1 'cd /tmp && ./capture.sh sem 3 && ./capture.sh pi 3'
scp -P 2222 -i ~/.ssh/qnxvm 'root@127.0.0.1:/tmp/rtdemo-*.{kev,log}' .

# 4. host: decode and analyse
traceprinter -f rtdemo-sem.kev -o rtdemo-sem.txt
traceprinter -f rtdemo-pi.kev  -o rtdemo-pi.txt
scripts/analyze.sh rtdemo-sem.txt rtdemo-pi.txt   # -> *.report.md, *.perfetto.json
```

Notes from running this inside a container without `/dev/kvm` or tap networking
(details in `scripts/qemu-user-net.sh`):

* use `-cpu Haswell-noTSX-IBRS`; the Nehalem model hangs at boot under TCG;
* the guest `sshd` crashes in OpenSSL's CPU-feature probe under TCG — start it from the
  serial console with `OPENSSL_ia32cap=:0 /system/bin/sshd -f /system/etc/ssh/sshd_config`;
* `traceprinter` is not in the default `mkqnximage` target, so decode on the host with
  the SDP copy (`capture.sh` tells you when).

To re-run the analysis on our captured traces without any QNX setup:

```sh
scripts/analyze.sh docs/evidence/qemu-run2/rtdemo-sem.txt.gz docs/evidence/qemu-run2/rtdemo-pi.txt.gz
```

## How it uses QNX

* `examples/rtdemo/rtdemo.c` is a QNX-native program: `ChannelCreate`/`ConnectAttach`,
  `MsgSend`/`MsgReceive`/`MsgReply` and `MsgReceivePulse`, a `timer_create` timer that
  delivers a pulse (`SIGEV_PULSE_INIT`), `ThreadCtl(_NTO_TCTL_RUNMASK)`,
  `pthread_mutexattr_setprotocol(PTHREAD_PRIO_INHERIT)`, and `TraceEvent()` to start
  tracing and insert cycle markers. See `docs/evidence/build-rtdemo.log` for the `qcc`
  build and the QNX symbols it links.
* kevlens reads the QNX System Analysis Toolkit pipeline: `tracelogger` (`.kev`) →
  `traceprinter` text, including `CONTROL:TIME` 64-bit timestamp reconstruction and the
  QNX 8.0 event/argument names (`THREAD:TH*`, `KER_CALL`/`KER_EXIT`, `COMM:*_MESSAGE`,
  `INT_ENTR`/`INT_EXIT`, `USREVENT`).
* Its analyses are built around QNX scheduling semantics: per-CPU FIFO priorities,
  priority inheritance on mutexes and through message passing, and blocked states
  (`MUTEX`, `SEM`, `REPLY`, `RECEIVE`, …).

## Install

```sh
pip install .            # provides the `kevlens` command
# or without installing:
PYTHONPATH=src python3 -m kevlens --help
```

## Commands

```
kevlens summary <trace.txt>
kevlens report  <trace.txt|trace.txt.gz> [-o report.md] [--period-us N] [--deadline-us N]
                [--cycle-start ID] [--cycle-end ID] [--inversion-threshold-us N]
kevlens convert <trace.txt> -o trace.json [--from-ms MS] [--to-ms MS]
                [--cycle-start ID] [--cycle-end ID]
```

Use `-` as the input to read from stdin. `--from-ms/--to-ms` export only a time window
(e.g. a few periods around one miss, using the "At (ms)" column of the report), which
keeps the JSON small and opens Perfetto zoomed in on it.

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
