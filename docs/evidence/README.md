# Evidence: kevlens on QNX OS 8.0

Everything in this folder comes from a real QNX OS 8.0 target and the real QNX SDP 8.0
toolchain. Nothing here is synthetic (the synthetic unit-test data lives in `tests/` and
is labelled as such).

Environment: QNX SDP 8.0 + patchset 8.0.6 (`com.qnx.qnx800.patchset806`) on an x86_64
Ubuntu 24.04.2 cloud container; target QNX OS 8.0.0 x86_64 (`procnto-smp-instr`,
2 vCPUs, 1 GB) built with `mkqnximage` and run in QEMU with TCG software emulation
(`-cpu Haswell-noTSX-IBRS`, user-mode networking; see `scripts/qemu-user-net.sh`).

## qemu-run2 (current rtdemo) — 2026-12-13

| File | What it shows | How it was produced |
|---|---|---|
| `build-rtdemo-run2.log` | rtdemo builds with `qcc` 12.2.0 (`gcc_ntox86_64`), zero warnings, and links QNX APIs (`MsgSend`, `ChannelCreate`, `TraceEvent`, `pthread_setname_np`, …); rtdemo.c sha256 recorded | `make -C examples/rtdemo` on the SDP host |
| `qemu-run2/rtdemo-sem.log`, `rtdemo-pi.log` | `uname -a` of the target (QNX 8.0.0 x86pc) and rtdemo's own `ClockCycles()` measurements | `scripts/capture.sh sem 3` / `pi 3` on the target |
| `qemu-run2/rtdemo-sem.txt.gz`, `rtdemo-pi.txt.gz` | the full kernel traces decoded by `traceprinter` (gzip only, otherwise unmodified) | `tracelogger` on the target, SDP `traceprinter` on the host |
| `qemu-run2/report-sem.md`, `report-pi.md` | kevlens' reports | `python3 -m kevlens report rtdemo-<mode>.txt.gz -o report-<mode>.md` |
| `qemu-run2/perfetto-sem-cycle50.png`, `perfetto-pi-cycle50.png` | ui.perfetto.dev showing the staged conflict at cycle 50 (5.1 ms windows) | `kevlens convert … --from-ms 60.9 --to-ms 66.0` (sem) / `--from-ms 58.05 --to-ms 63.15` (pi), opened in ui.perfetto.dev |

| Lock | rtdemo self-measured | kevlens |
|---|---|---|
| semaphore | 59 misses, worst 3780 µs | 59 misses, worst 3775.0 µs; all 59 explained as priority inversion (logger prio 10 starved by hog prio 20) |
| PI mutex | 0 misses, worst 730 µs | 0 misses, worst 724.9 µs; logger boosted 10 → 40 |

In the PI run kevlens also reports one 88 µs READY window in which `logger` (prio 10)
ran while `control` (prio 40) was READY, and a few similar short windows for system
threads. On real hardware the scheduler would preempt immediately; we attribute these to
cross-CPU wake-up latency under TCG emulation and report them as found.

## qemu-video (current rtdemo, the run2 build: rtdemo.c sha256 2af4efca…) — 2026-12-14

The two terminal takes recorded for the demo video. Each take is one real interactive
session on the QNX guest (`uname -a`, `./capture.sh sem 3`, `./capture.sh pi 3`). It
was recorded with util-linux `script --log-timing` on the host side of the ssh
connection and rendered to video frame by frame from that recording (pyte, Pillow, ffmpeg), so text and timing
are exactly what the terminal received. The `.kev` files were copied off the guest after
each take and decoded with the SDP's `traceprinter`. The reports are kevlens' output for
those traces.

| File | What it is |
|---|---|
| `takeN-session.typescript`, `takeN-session.timing` | the raw terminal recording (replay with `scriptreplay takeN-session.timing takeN-session.typescript`) |
| `takeN-rtdemo-{sem,pi}.log` | rtdemo's own measurements and `uname -a` |
| `takeN-rtdemo-{sem,pi}.txt.gz` | traceprinter text of the capture |
| `takeN-report-{sem,pi}.md` | `kevlens report` on that trace |

| Take | Lock | rtdemo (self-measured) | kevlens |
|---|---|---|---|
| 1 | semaphore | 59 misses, worst 3751 µs | 59 misses, worst 3,746.2 µs; causes: inversion 59 |
| 1 | PI mutex | 1 miss, worst 1131 µs | 1 miss, worst 1,119.3 µs, in cycle 50 (the first staged conflict); cause: **overrun**: control's own execution took 845.7 µs of the 1,119.3 µs; no inversion windows on control |
| 2 | semaphore | 59 misses, worst 4693 µs | 59 misses, worst 4,678.6 µs; causes: inversion 59 |
| 2 | PI mutex | 0 misses, worst 758 µs | 0 misses, worst 753.1 µs |

Take 2 is used in the video. Take 1 is kept because its single PI miss is a genuine
result. It is the same pattern as qemu-run1: one miss in the first staged conflict cycle,
where the control loop's own code runs unusually long. We believe this comes from
emulation (TCG translating that code path for the first time), but we have not verified
it.

## qemu-run1 (earlier rtdemo) — 2026-12-12

Same environment, earlier rtdemo (source sha256 in `build-rtdemo.log`, unnamed
threads). Semaphore: 4 misses, worst 3453 µs (kevlens: 4 misses, all priority
inversions). PI mutex: 1 miss, worst 2225 µs (kevlens: no inversion; the holder,
boosted 10 → 40, ran 1.7 ms inside the lock).

Only 4 of 59 staged conflicts turned into a miss because that rtdemo scheduled the
logger's lock from absolute `CLOCK_MONOTONIC` time ("50 µs before the release"), while
the periodic timer's expiries are aligned to the clock tick and sit at a different
phase. The run1 trace shows it: in non-missing staged cycles (e.g. 100, 150) the logger
took the lock ~0.76 ms before the release and was already back in `SEM` (lock
released) ~0.45 ms before `control` started; only in cycles like 750 was it still
holding the lock when `control` arrived. A capture with named threads but the old
staging (not kept) showed 0 misses in both modes for the same reason. rtdemo now uses
a handshake: the logger takes the lock in the previous cycle and holds it until 300 µs
after `control` publishes the start of the staged cycle, so the conflict happens every
time (run2).

## Timing caveat

TCG emulation inflates absolute times and jitter. Use these numbers for the relative
semaphore vs. priority-inheritance comparison only.
