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
from typing import Dict, List, Optional, TextIO, Tuple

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


def _span(a: float, b: float) -> Dict[str, float]:
    """ts/dur in µs, rounding both ends so back-to-back slices never overlap."""
    ts = _us(a)
    return {"ts": ts, "dur": round(_us(b) - ts, 3)}


def to_chrome_trace(model: Model, cycle_start_id: int = 100, cycle_end_id: int = 101,
                    window: Optional[Tuple[float, float]] = None) -> Dict:
    """Build a Chrome Trace JSON dict.

    `window` = (start_ns, end_ns) keeps only what overlaps that time range
    (slices are clipped), e.g. a few periods around one deadline miss, so the
    file stays small and Perfetto opens zoomed in on it.
    """
    ev: List[Dict] = []
    tr = model.trace
    w0, w1 = window if window else (float("-inf"), float("inf"))

    def clip(a: float, b: float) -> Optional[Tuple[float, float]]:
        if b < w0 or a > w1:
            return None
        return max(a, w0), min(b, w1)

    def inside(t: float) -> bool:
        return w0 <= t <= w1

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
        tname = model.thread_names.get(key)
        label = f"{tname} (tid {key[1]}){prio}" if tname else f"tid {key[1]}{prio}"
        ev.append({"ph": "M", "name": "thread_name", "pid": key[0], "tid": key[1],
                   "args": {"name": label}})

    # ---- CPU tracks ---------------------------------------------------------
    for cpu, segs in model.cpu_running.items():
        for s in segs:
            c = clip(s.start, s.end)
            if s.dur <= 0 or c is None or c[1] <= c[0]:
                continue
            ev.append({"ph": "X", "pid": CPU_PID, "tid": cpu, "name": s.name, "cat": "sched",
                       **_span(c[0], c[1]), "args": s.args})
    for cpu, segs in model.irqs.items():
        for s in segs:
            c = clip(s.start, max(s.start, s.end))
            if c is None:
                continue
            ev.append({"ph": "X", "pid": CPU_PID, "tid": IRQ_TID_BASE + cpu, "name": s.name,
                       "cat": "irq", **_span(c[0], c[1]),
                       "args": s.args})

    # ---- thread tracks ------------------------------------------------------
    async_id = 0
    for key, th in model.threads.items():
        pid, tid = key
        if window and not any(w0 < x < w1 for st in th.states for x in (st.start, st.end)):
            continue  # nothing happened to this thread inside the window
        for s in th.states:
            c = clip(s.start, s.end)
            if s.dur <= 0 or c is None or c[1] <= c[0]:
                continue
            e = {"ph": "X", "pid": pid, "tid": tid, "name": s.name, "cat": "state",
                 **_span(c[0], c[1]), "args": {"cpu": s.cpu}}
            colour = _STATE_COLOURS.get(s.name)
            if colour:
                e["cname"] = colour
            ev.append(e)
        for s in th.kcalls:
            c = clip(s.start, s.end)
            if c is None:
                continue
            async_id += 1
            common = {"pid": pid, "tid": tid, "cat": "kercall", "name": s.name,
                      "id": async_id}
            ev.append({**common, "ph": "b", "ts": _us(c[0]), "args": s.args})
            ev.append({**common, "ph": "e", "ts": _us(c[1])})
        cycle_open = None
        for u in th.user_events:
            label = u.args.get("str") or f"user {u.name}"
            if inside(u.ts_ns):
                ev.append({"ph": "i", "s": "t", "pid": pid, "tid": tid, "name": label,
                           "cat": "user", "ts": _us(u.ts_ns), "args": dict(u.args)})
            if u.name == str(cycle_start_id):
                cycle_open = u
            elif u.name == str(cycle_end_id) and cycle_open is not None:
                c = clip(cycle_open.ts_ns, u.ts_ns)
                if c is None:
                    cycle_open = None
                    continue
                async_id += 1
                n = cycle_open.args.get("d0", "")
                common = {"pid": pid, "tid": tid, "cat": "cycle",
                          "name": f"cycle {int(n, 16) if n else ''}".strip(), "id": async_id}
                ev.append({**common, "ph": "b", "ts": _us(c[0])})
                ev.append({**common, "ph": "e", "ts": _us(c[1])})
                cycle_open = None

    # ---- message flows ------------------------------------------------------
    for i, f in enumerate(model.flows, 1):
        if not (inside(f.src_ts) and inside(f.dst_ts)):
            continue
        name = f"msg {f.kind}"
        ev.append({"ph": "s", "id": i, "name": name, "cat": "ipc", "pid": f.src[0],
                   "tid": f.src[1], "ts": _us(f.src_ts)})
        ev.append({"ph": "f", "bp": "e", "id": i, "name": name, "cat": "ipc",
                   "pid": f.dst[0], "tid": f.dst[1], "ts": _us(f.dst_ts)})

    if window:
        # list the processes that used the most CPU in the window first
        busy: Dict[int, float] = {}
        for segs in model.cpu_running.values():
            for sg in segs:
                c = clip(sg.start, sg.end)
                if c and sg.args.get("priority"):
                    busy[sg.args["pid"]] = busy.get(sg.args["pid"], 0.0) + c[1] - c[0]
        for rank, pid in enumerate(sorted(busy, key=lambda p: -busy[p])):
            ev.append({"ph": "M", "name": "process_sort_index", "pid": pid,
                       "args": {"sort_index": rank}})
        # drop name metadata of processes / threads with nothing in the window
        used = {(e["pid"], e.get("tid")) for e in ev if e["ph"] != "M"}
        used_pids = {p for p, _ in used}
        ev = [e for e in ev if e["ph"] != "M" or e["pid"] == CPU_PID
              or (e["name"] == "thread_name" and (e["pid"], e["tid"]) in used)
              or (e["name"] != "thread_name" and e["pid"] in used_pids)]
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
