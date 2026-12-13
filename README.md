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
3 s per run (3000 cycles). Full reports and the raw `traceprinter` text are in
[`docs/evidence/qemu-run1/`](docs/evidence/qemu-run1/).

| rtdemo lock | rtdemo self-measured | kevlens: misses / worst response | kevlens: why |
|---|---|---|---|
| `sem` (semaphore, no inheritance) | 4 misses, worst 3453 µs | 4 / 3442.6 µs | **all 4 are priority inversions**: `control` (prio 40) waited ~3.1 ms in SEM; the releaser `logger` (prio 10) was kept off the CPU by `hog` (prio 20), which ran ~2.8 ms |
| `pi` (mutex, `PTHREAD_PRIO_INHERIT`) | 1 miss, worst 2225 µs | 1 / 2221.0 µs | **no inversion**: `logger` was boosted 10 → 40 and `hog` never got in; the one miss is the holder's own 1.7 ms critical section (300 µs by design, slowed down by emulation) |

The per-miss table from the `sem` report:

| Cycle | Response µs | Waiting µs | Cause |
|---|---|---|---|
| 1200 | 3,442.6 | SEM 3,096.5, READY 70.0, REPLY 52.2 | priority inversion: waited 3,096.5 µs in SEM, released by rtdemo [1044504/4] (prio 10); lower-priority rtdemo [1044504/3] (prio 20) ran 2,783.8 µs instead |

kevlens' counts match rtdemo's independent `ClockCycles()` measurements, and the
generated Perfetto JSON loads in Perfetto's `trace_processor` with zero import errors
(173,056 slices and 11,637 message flows for the `sem` run).

> These runs used QEMU with **TCG software emulation** (no KVM was available), so
> absolute times include emulator overhead and release jitter is noisy. The point is the
> *relative* contrast — semaphore vs. priority-inheritance mutex — and that kevlens
> explains each miss correctly. Real hardware will show much smaller numbers.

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
  needs, while a medium-priority `hog` (FIFO 20) wants the CPU.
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
scripts/analyze.sh docs/evidence/qemu-run1/rtdemo-sem.txt.gz docs/evidence/qemu-run1/rtdemo-pi.txt.gz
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
