# kevlens — Devpost submission text

**Category:** Developer Tooling & Host Tools

**Project name:** kevlens

**Elevator pitch (≤ 200 chars):**
kevlens turns QNX 8.0 kernel traces into a Perfetto timeline and a report that explains
every missed deadline, e.g. "priority inversion: logger (prio 10) was starved by hog
(prio 20)".

---

## Inspiration

Real-time bugs on QNX rarely look like bugs. The code is correct and the tests pass,
but once in a while a 1 ms control loop answers in 3.8 ms. The classic culprit is
priority inversion: a high-priority thread waits for a lock held by a low-priority
thread, and a medium-priority thread keeps the lock holder off the CPU.

QNX already records everything needed to prove it. The instrumented kernel logs every
scheduling decision, kernel call, message and interrupt. But `traceprinter` output is
hundreds of thousands of lines, most events don't even say which thread they belong to,
and the graphical System Profiler lives inside the IDE. We wanted something you can run
in a terminal or in CI that answers one question: **did my real-time task meet its
deadlines, and if not, exactly why?**

## What it does

kevlens is a host tool (pure Python ≥ 3.9, no dependencies) that reads `traceprinter`
output from a QNX OS 8.0 target and produces:

1. **A Perfetto timeline** (Chrome Trace JSON for ui.perfetto.dev):
   - per-CPU "who ran" tracks and per-thread state tracks (RUNNING, READY, RECEIVE,
     REPLY, MUTEX, SEM, …), with thread names;
   - kernel calls and interrupts as slices;
   - MsgSend → MsgReceive → MsgReply as flow arrows between client and server.
   - `--from-ms/--to-ms` exports just the few milliseconds around one miss.
2. **A real-time report** (Markdown):
   - periodic tasks found from `TraceEvent` user-event markers: release jitter,
     response times, histogram, deadline misses;
   - **priority-inversion detection** that understands QNX semantics:
     - it identifies the lower-priority *releaser* that woke the blocked thread, and
       the medium-priority threads that kept it off the CPU;
     - it uses the priority each thread actually ran at, so time spent boosted by
       priority inheritance is not counted as an inversion;
   - **one line of explanation per missed deadline**: inversion (who released, who
     starved it), blocked on a lock holder (named, with its run time and inheritance
     boost), preempted (who held the CPU), or the task's own overrun;
   - scheduling latency, MsgSend round-trip times, kernel-call and interrupt durations.

It ships with **rtdemo**, a QNX-native workload: a 1 ms control loop driven by a timer
pulse, a message-passing sensor server, and a low/medium/high-priority lock conflict.
You can switch the lock between a POSIX semaphore and a `PTHREAD_PRIO_INHERIT` mutex.

## Results on real QNX OS 8.0

These are real captures on QNX OS 8.0.0 in QEMU. Each run is 3000 cycles, with a lock
conflict staged every 50 cycles (59 conflicts):

| Lock | rtdemo's own measurement | kevlens |
|---|---|---|
| semaphore | 59 misses, worst 3780 µs | 59 misses, worst 3775 µs; **all 59 explained as priority inversion**: control (prio 40) waited ~3.2 ms in SEM; logger (prio 10) held the semaphore while hog (prio 20) ran ~2.9 ms |
| PI mutex | 0 misses, worst 730 µs | 0 misses; logger boosted 10 → 40, hog never gets in |

kevlens' numbers match rtdemo's independent `ClockCycles()` measurements. The exported
JSON loads in Perfetto's trace_processor with zero import errors.

## How we built it

- **QNX side:**
  - QNX SDP 8.0 (patchset 8.0.6), `qcc` 12.2.0 targeting `gcc_ntox86_64`.
  - A QNX OS 8.0 x86_64 image built with `mkqnximage`, with the instrumented kernel
    `procnto-smp-instr`.
  - rtdemo uses `ChannelCreate`/`ConnectAttach`, `MsgSend`/`MsgReceive`/`MsgReply`,
    `MsgReceivePulse` with a `timer_create` pulse (`SIGEV_PULSE_INIT`),
    `ThreadCtl(_NTO_TCTL_RUNMASK)`, `pthread_mutexattr_setprotocol`,
    `pthread_setname_np`, and `TraceEvent()` to start tracing in wide mode and insert
    cycle markers.
  - Capture is `tracelogger -d1` in daemon mode, then `traceprinter`.
- **Host side:**
  - A `traceprinter` parser that handles multi-line arguments, 64-bit timestamp
    reconstruction from `CONTROL:TIME`, and 32-bit roll-over.
  - A timeline model that attributes thread-less events to the thread running on that
    CPU, as the QNX System Analysis Toolkit guide recommends.
  - Analyses written around QNX scheduling: FIFO priorities, inheritance through
    mutexes and message passing, and blocked states.
- 27 unit tests on clearly labelled synthetic traces. All real-system evidence is in
  `docs/evidence/`: build log, target `uname`, raw traces, reports and screenshots.

## Why it needs a real-time OS

The bug kevlens finds only exists because of strict priority scheduling. On a
time-sharing OS a starved low-priority thread eventually gets CPU time. On an RTOS a
medium-priority thread can delay a high-priority one for as long as it likes, and
that is exactly the inversion. The fix (priority inheritance, which QNX mutexes and
message passing provide) is also an RTOS feature. kevlens shows both cases side by side,
measured from the kernel's own trace.

## Challenges we ran into

- **No x86 machine.** SDP 8.0 needs an x86_64 Linux or Windows host. We installed it
  in a cloud container without KVM or tap networking, and ran QEMU with TCG software
  emulation and user-mode networking. Along the way:
  - the Nehalem CPU model hangs at boot, so we use `Haswell-noTSX-IBRS`;
  - the guest's `sshd` crashes in OpenSSL's CPU-feature probe under TCG
    (`OPENSSL_ia32cap=:0` fixes it).
- **The real trace format differs from the docs.** Long argument names start in
  column 0, and message buffers can span lines. We fixed the parser against real
  captures; they now parse with zero warnings.
- **False positives.** An idle thread waiting on a semaphore is not an inversion, and
  neither is a boosted lock holder running at high priority. We redesigned the
  detector around the "starved releaser" signature and per-segment run priorities.
- **Our own demo was flaky.** The first rtdemo turned only 4 of 59 staged conflicts
  into misses. kevlens' timeline showed why. The logger's lock time was computed from
  absolute clock time, but the periodic timer fires on clock ticks at a different
  phase. So in most staged cycles the logger had finished its critical section
  ~0.45 ms before the control loop was even released. A handshake now makes the
  conflict deterministic: 59 of 59.

## Accomplishments we're proud of

- Each missed deadline gets a plain-English cause, and the causes agree with an
  independent in-process measurement.
- It distinguishes "a semaphore caused an inversion" from "a PI mutex worked, but the
  critical section was long". Those are two different fixes.
- The analysis has zero dependencies, and the output opens in any browser.

## What we learned

How QNX actually behaves under the hood. Message passing propagates the client's
priority to the server. Mutexes boost their owner. Periodic timers fire on clock ticks,
not at the exact time you computed. And the kernel trace is detailed enough to reconstruct all of it after the
fact.

## What's next

- Read `.kev` files directly, without `traceprinter`.
- A CI mode that fails a build when a periodic task's worst-case response exceeds a
  budget.
- Interrupt-to-thread latency chains (IRQ → pulse → handler thread).
- Validation on real hardware (Raspberry Pi 4 with QNX 8.0), where timing is not
  inflated by emulation.

## Honest notes

- Measurements come from QEMU with TCG software emulation, so absolute times include
  emulator overhead. Compare the two lock types against each other, not against
  real-hardware numbers.
- The project was started for this hackathon (repository created 2026-12-11).
  Everything in it was written during the contest.
- We used AI coding assistants (Claude Code) while developing it. The tool itself
  runs no AI model.

## Built with

QNX SDP 8.0 · QNX OS 8.0 · qcc · tracelogger / traceprinter (QNX System Analysis
Toolkit) · mkqnximage · QEMU · Python · Perfetto

## Links

- Code: https://github.com/jiabshok/kevlens
- Video: _(YouTube link, added after upload)_
