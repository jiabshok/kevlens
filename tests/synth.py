"""Generate SYNTHETIC traceprinter-format text for tests.

These traces are hand-built to follow the QNX 8.0 traceprinter format
documented in the System Analysis Toolkit guide. They are NOT captured
from a QNX system and must never be presented as evidence.

Scenario (1 CPU, 1 GHz clock so 1 cycle == 1 ns):
  pid 1     procnto-smp-instr, tid 1 = idle (prio 0)
  pid 5000  rtdemo: tid 2 control (prio 40, periodic 1 ms)
                    tid 3 sensor server (prio 30)
                    tid 4 logger (prio 10, shares a mutex with control)
                    tid 5 cpu hog (prio 20)
One cycle (index `bad_cycle`) suffers a priority inversion: control
blocks on the mutex held by the logger while the hog runs for 3 ms.
"""
from __future__ import annotations

from typing import List, Tuple

PERIOD = 1_000_000  # ns


class Synth:
    def __init__(self, base: int = 0x10000000, cpus: int = 1):
        self.base = base
        self.cpus = cpus
        self.lines: List[Tuple[int, int, str]] = []

    def ev(self, t: int, body: str, cpu: int = 0) -> None:
        self.lines.append((self.base + t, cpu, body))

    def th(self, t: int, state: str, pid: int, tid: int, prio: int, cpu: int = 0) -> None:
        self.ev(t, f"THREAD  :TH{state:<12} pid:{pid} tid:{tid} priority:{prio} policy:2", cpu)

    def text(self) -> str:
        out = [
            "TRACEPRINTER version 1.02",
            "TRACEPARSER LIBRARY version 1.02",
            " -- HEADER FILE INFORMATION -- ",
            "       TRACE_FILE_NAME:: synthetic.kev",
            "       TRACE_VER_MAJOR:: 1",
            "  TRACE_CYCLES_PER_SEC:: 1000000000",
            f"         TRACE_CPU_NUM:: {self.cpus}",
            "         TRACE_SYSNAME:: QNX",
            "     TRACE_SYS_RELEASE:: 8.0.0",
            "         TRACE_MACHINE:: x86_64 (SYNTHETIC TEST DATA)",
            " -- KERNEL EVENTS -- ",
        ]
        msb = None
        for full, cpu, body in sorted(self.lines, key=lambda x: x[0]):
            hi, lo = full >> 32, full & 0xFFFFFFFF
            if hi != msb:
                out.append(f"t:0x{lo:08x} CPU:{cpu:02d} CONTROL :TIME msb:0x{hi:08x} "
                           f"lsb(offset):0x{lo:08x}")
                msb = hi
            if "\n" in body:
                first, *rest = body.split("\n")
                out.append(f"t:0x{lo:08x} CPU:{cpu:02d} {first}")
                out += [" " * 22 + r for r in rest]
            else:
                out.append(f"t:0x{lo:08x} CPU:{cpu:02d} {body}")
        return "\n".join(out) + "\n"


def rtdemo_trace(cycles: int = 20, bad_cycle: int = 10, base: int = 0x10000000) -> str:
    s = Synth(base=base)
    s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:0\npid:1\nname:proc/boot/procnto-smp-instr")
    s.ev(10, "PROCESS :PROCCREATE_NAME\nppid:1\npid:5000\nname:./rtdemo")
    s.th(20, "RUNNING", 1, 1, 0)  # idle

    t0 = 100_000
    rcvid = 0x40
    for c in range(cycles):
        # the inverted cycle overruns by ~3 periods; later releases slip
        t = t0 + c * PERIOD + (3 * PERIOD if c > bad_cycle else 0)
        # timer pulse wakes the control thread
        s.ev(t, "INT_ENTR:0x00000000 (0)       IP:0xffff8000")
        s.ev(t + 2_000, "INT_EXIT:0x00000000 (0) inkernel:0x00000001")
        s.th(t + 2_100, "READY", 5000, 2, 40)
        s.th(t + 3_000, "RUNNING", 5000, 2, 40)
        s.ev(t + 3_100, f"USREVENT:EVENT:100, d0:0x{c:08x} d1:0x00000000")
        if c == bad_cycle:
            # logger grabbed the mutex earlier; control blocks on it
            s.ev(t + 4_000, "KER_CALL:SYNC_MUTEX_LOCK/82 sync_p:0x8048000 count:0")
            s.th(t + 4_200, "MUTEX", 5000, 2, 40)
            s.th(t + 4_250, "READY", 5000, 4, 10)  # preempted holder waits for CPU
            # medium-priority hog runs instead of the low-priority holder
            s.th(t + 4_300, "RUNNING", 5000, 5, 20)
            s.th(t + 3_004_300, "READY", 5000, 5, 20)
            s.th(t + 3_004_400, "RUNNING", 5000, 4, 10)  # holder finally runs
            s.ev(t + 3_010_000, "KER_CALL:SYNC_MUTEX_UNLOCK/83 sync_p:0x8048000")
            s.th(t + 3_010_200, "READY", 5000, 2, 40)
            s.th(t + 3_010_300, "READY", 5000, 4, 10)
            s.th(t + 3_010_400, "RUNNING", 5000, 2, 40)
            s.ev(t + 3_010_500, "KER_EXIT:SYNC_MUTEX_LOCK/82 ret_val:0x00000000")
            done = t + 3_020_000
        else:
            # MsgSend to the sensor server
            s.ev(t + 4_000, "KER_CALL:MSG_SENDV/11 coid:0x40000003 msg:\"\" (0x00040116)")
            s.ev(t + 4_200, f"COMM    :SND_MESSAGE   rcvid:0x{rcvid:08x} pid:5000")
            s.th(t + 4_300, "REPLY", 5000, 2, 40)
            s.th(t + 4_400, "READY", 5000, 3, 30)
            s.th(t + 4_500, "RUNNING", 5000, 3, 30)
            s.ev(t + 4_600, f"COMM    :REC_MESSAGE   rcvid:0x{rcvid:08x} pid:5000")
            s.ev(t + 20_000, f"KER_CALL:MSG_REPLYV/15 rcvid:0x{rcvid:08x} status:0x00000000")
            s.ev(t + 20_200, "COMM    :REPLY_MESSAGE tid:2 pid:5000")
            s.th(t + 20_300, "READY", 5000, 2, 40)
            s.th(t + 20_400, "RECEIVE", 5000, 3, 30)
            s.th(t + 20_500, "RUNNING", 5000, 2, 40)
            s.ev(t + 20_600, "KER_EXIT:MSG_SENDV/11 rbytes:16 status:0x00000000")
            done = t + 100_000
        s.ev(done, f"USREVENT:EVENT:101, d0:0x{c:08x} d1:0x00000000")
        s.th(done + 500, "RECEIVE", 5000, 2, 40)  # waits for the next timer pulse
        s.th(done + 600, "RUNNING", 1, 1, 0)
        rcvid += 1
    return s.text()
