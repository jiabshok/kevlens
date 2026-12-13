"""Export a Model as Chrome Trace Event JSON (opens in ui.perfetto.dev).

Track layout
------------
* process "CPUs": one track per CPU showing which thread runs there,
  plus one "CPU n IRQ" track per CPU for interrupt service.
* one process per QNX process, one track per thread with its scheduling
  state (RUNNING / READY / RECEIVE / REPLY / MUTEX / ...), user events as
  instants, kernel calls as async slices (they span blocking states, so
  they cannot be nested inside the state slices).
* message passing as flow arrows: client -> server (send) and
  server -> client (reply).
"""
from __future__ import annotations

import json
from typing import Dict, List, TextIO

from .model import Model

CPU_PID = 2_000_000_000  # synthetic pid for the CPU tracks, outside QNX pid space
IRQ_TID_BASE = 10_000

# Chrome trace reserved colour names, so states are recognisable at a glance
_STATE_COLOURS = {
    "RUNNING": "thread_state_running",
    "READY": "thread_state_runnable",
    "RECEIVE": "thread_state_sleeping",
    "SEND": "thread_state_iowait",
    "REPLY": "thread_state_iowait",
    "MUTEX": "terrible",
    "CONDVAR": "thread_state_uninterruptible",
    "SEM": "thread_state_uninterruptible",
    "NANOSLEEP": "thread_state_sleeping",
    "INTR": "thread_state_sleeping",
    "SIGWAITINFO": "thread_state_sleeping",
    "STOPPED": "thread_state_unknown",
    "DEAD": "thread_state_unknown",
}


def _us(ns: float) -> float:
    return round(ns / 1000.0, 3)


def to_chrome_trace(model: Model, cycle_start_id: int = 100, cycle_end_id: int = 101) -> Dict:
    ev: List[Dict] = []
    tr = model.trace

    # ---- metadata -----------------------------------------------------------
    ev.append({"ph": "M", "name": "process_name", "pid": CPU_PID, "args": {"name": "CPUs"}})
    ev.append({"ph": "M", "name": "process_sort_index", "pid": CPU_PID, "args": {"sort_index": -1}})
    for cpu in range(tr.cpu_count):
        ev.append({"ph": "M", "name": "thread_name", "pid": CPU_PID, "tid": cpu,
                   "args": {"name": f"CPU {cpu}"}})
        ev.append({"ph": "M", "name": "thread_name", "pid": CPU_PID, "tid": IRQ_TID_BASE + cpu,
                   "args": {"name": f"CPU {cpu} IRQ"}})
    for pid in sorted({k[0] for k in model.threads}):
        ev.append({"ph": "M", "name": "process_name", "pid": pid,
                   "args": {"name": f"{model.proc_name(pid)} ({pid})"}})
    for key, th in sorted(model.threads.items()):
        prio = f" prio {th.priority}" if th.priority is not None else ""
        ev.append({"ph": "M", "name": "thread_name", "pid": key[0], "tid": key[1],
                   "args": {"name": f"tid {key[1]}{prio}"}})

    # ---- CPU tracks ---------------------------------------------------------
    for cpu, segs in model.cpu_running.items():
        for s in segs:
            if s.dur <= 0:
                continue
            ev.append({"ph": "X", "pid": CPU_PID, "tid": cpu, "name": s.name, "cat": "sched",
                       "ts": _us(s.start), "dur": _us(s.dur), "args": s.args})
    for cpu, segs in model.irqs.items():
        for s in segs:
            ev.append({"ph": "X", "pid": CPU_PID, "tid": IRQ_TID_BASE + cpu, "name": s.name,
                       "cat": "irq", "ts": _us(s.start), "dur": _us(max(s.dur, 0)),
                       "args": s.args})

    # ---- thread tracks ------------------------------------------------------
    async_id = 0
    for key, th in model.threads.items():
        pid, tid = key
        for s in th.states:
            if s.dur <= 0:
                continue
            e = {"ph": "X", "pid": pid, "tid": tid, "name": s.name, "cat": "state",
                 "ts": _us(s.start), "dur": _us(s.dur), "args": {"cpu": s.cpu}}
            colour = _STATE_COLOURS.get(s.name)
            if colour:
                e["cname"] = colour
            ev.append(e)
        for s in th.kcalls:
            async_id += 1
            common = {"pid": pid, "tid": tid, "cat": "kercall", "name": s.name,
                      "id": async_id}
            ev.append({**common, "ph": "b", "ts": _us(s.start), "args": s.args})
            ev.append({**common, "ph": "e", "ts": _us(s.end)})
        cycle_open = None
        for u in th.user_events:
            label = u.args.get("str") or f"user {u.name}"
            ev.append({"ph": "i", "s": "t", "pid": pid, "tid": tid, "name": label,
                       "cat": "user", "ts": _us(u.ts_ns), "args": dict(u.args)})
            if u.name == str(cycle_start_id):
                cycle_open = u
            elif u.name == str(cycle_end_id) and cycle_open is not None:
                async_id += 1
                n = cycle_open.args.get("d0", "")
                common = {"pid": pid, "tid": tid, "cat": "cycle",
                          "name": f"cycle {int(n, 16) if n else ''}".strip(), "id": async_id}
                ev.append({**common, "ph": "b", "ts": _us(cycle_open.ts_ns)})
                ev.append({**common, "ph": "e", "ts": _us(u.ts_ns)})
                cycle_open = None

    # ---- message flows ------------------------------------------------------
    for i, f in enumerate(model.flows, 1):
        name = f"msg {f.kind}"
        ev.append({"ph": "s", "id": i, "name": name, "cat": "ipc", "pid": f.src[0],
                   "tid": f.src[1], "ts": _us(f.src_ts)})
        ev.append({"ph": "f", "bp": "e", "id": i, "name": name, "cat": "ipc",
                   "pid": f.dst[0], "tid": f.dst[1], "ts": _us(f.dst_ts)})

    return {
        "traceEvents": ev,
        "displayTimeUnit": "ns",
        "metadata": {
            "source": "kevlens (QNX traceprinter -> Chrome Trace)",
            "qnx_release": tr.header.get("TRACE_SYS_RELEASE", ""),
            "machine": tr.header.get("TRACE_MACHINE", ""),
            "cycles_per_sec": tr.cycles_per_sec,
        },
    }


def write(model: Model, fp: TextIO, **kw) -> None:
    json.dump(to_chrome_trace(model, **kw), fp, separators=(",", ":"))
