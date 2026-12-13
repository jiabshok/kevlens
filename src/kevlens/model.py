"""Reconstruct scheduling timelines from a parsed QNX kernel trace.

The trace mostly records *what happened* but not *who did it*: kernel
calls, interrupts and message events carry no thread id. Like the QNX SAT
guide recommends, we attribute them to the thread most recently reported
RUNNING on the same CPU.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .parser import Event, Trace

ThreadKey = Tuple[int, int]  # (pid, tid)


@dataclass
class Segment:
    start: float
    end: float
    name: str
    cpu: int = -1
    args: Dict[str, object] = field(default_factory=dict)

    @property
    def dur(self) -> float:
        return self.end - self.start


@dataclass
class ThreadInfo:
    pid: int
    tid: int
    priority: Optional[int] = None
    policy: Optional[int] = None
    states: List[Segment] = field(default_factory=list)
    kcalls: List[Segment] = field(default_factory=list)
    user_events: List[Event] = field(default_factory=list)
    # scheduling latency samples: READY -> RUNNING (ns), with priority
    ready_to_run: List[Tuple[float, float, Optional[int]]] = field(default_factory=list)

    @property
    def key(self) -> ThreadKey:
        return (self.pid, self.tid)


@dataclass
class Flow:
    kind: str  # "send" | "reply" | "pulse"
    src: ThreadKey
    src_ts: float
    dst: ThreadKey
    dst_ts: float
    rcvid: Optional[int] = None


@dataclass
class Model:
    trace: Trace
    procs: Dict[int, str] = field(default_factory=dict)
    thread_names: Dict[ThreadKey, str] = field(default_factory=dict)  # PROCTHREAD_NAME
    threads: Dict[ThreadKey, ThreadInfo] = field(default_factory=dict)
    cpu_running: Dict[int, List[Segment]] = field(default_factory=lambda: defaultdict(list))
    irqs: Dict[int, List[Segment]] = field(default_factory=lambda: defaultdict(list))
    flows: List[Flow] = field(default_factory=list)
    # (client thread, server pid, round trip ns) for MsgSend* calls
    msg_round_trips: List[Tuple[ThreadKey, int, float, float]] = field(default_factory=list)

    def thread(self, key: ThreadKey) -> ThreadInfo:
        t = self.threads.get(key)
        if t is None:
            t = ThreadInfo(pid=key[0], tid=key[1])
            self.threads[key] = t
        return t

    def label(self, key: ThreadKey) -> str:
        pid, tid = key
        name = self.procs.get(pid, f"pid {pid}")
        tname = self.thread_names.get(key)
        return f"{name} [{pid}/{tid}]" + (f" {tname}" if tname else "")

    def proc_name(self, pid: int) -> str:
        return self.procs.get(pid, f"pid {pid}")


_SEND_CALLS = ("MSG_SENDV", "MSG_SEND", "MSG_SENDVS", "MSG_SENDSV", "MSG_SENDVNC", "MSG_SENDNC")


def build(trace: Trace) -> Model:
    m = Model(trace=trace)
    end_ts = trace.duration_ns

    cpu_cur: Dict[int, Optional[ThreadKey]] = {}
    cpu_since: Dict[int, float] = {}
    # priority of the current runner when its CPU segment started (QNX boosts
    # priorities through inheritance, so the thread's priority may change)
    cpu_prio: Dict[int, Optional[int]] = {}

    def close_cpu(c: int, ts: float) -> None:
        k = cpu_cur.get(c)
        if k is not None and ts > cpu_since[c]:
            m.cpu_running[c].append(
                Segment(cpu_since[c], ts, m.label(k), c,
                        {"pid": k[0], "tid": k[1], "priority": cpu_prio.get(c)}))
        cpu_cur[c] = None
    cur_state: Dict[ThreadKey, Tuple[str, float, int]] = {}
    open_kcalls: Dict[ThreadKey, List[Tuple[str, float, Event]]] = defaultdict(list)
    open_irqs: Dict[int, List[Tuple[str, float, str]]] = defaultdict(list)
    pending_send: Dict[Tuple[int, int], Tuple[ThreadKey, float]] = {}
    pending_reply: Dict[ThreadKey, Tuple[ThreadKey, float]] = {}
    send_target: Dict[ThreadKey, int] = {}

    def set_state(key: ThreadKey, state: str, ts: float, cpu: int):
        prev = cur_state.get(key)
        th = m.thread(key)
        if prev is not None:
            pstate, pstart, pcpu, pprio = prev
            if ts > pstart or pstate != state:
                th.states.append(Segment(pstart, ts, pstate, pcpu, {"priority": pprio}))
            if pstate == "READY" and state == "RUNNING":
                th.ready_to_run.append((pstart, ts - pstart, th.priority))
        cur_state[key] = (state, ts, cpu, th.priority)

    for ev in trace.events:
        ts, cpu = ev.ts_ns, ev.cpu

        if ev.cls == "PROCESS" and ev.name.startswith("PROCTHREAD_NAME"):
            pid, tid = ev.arg_int("pid"), ev.arg_int("tid")
            if pid is not None and tid is not None and ev.args.get("name"):
                m.thread_names[(pid, tid)] = ev.args["name"]
            continue
        if ev.cls == "PROCESS" and ev.name.startswith("PROCCREATE"):
            pid = ev.arg_int("pid")
            if pid is not None and "name" in ev.args:
                m.procs[pid] = ev.args["name"].rsplit("/", 1)[-1]
            continue

        if ev.cls == "THREAD":
            pid, tid = ev.arg_int("pid"), ev.arg_int("tid")
            if pid is None or tid is None:
                continue
            key = (pid, tid)
            th = m.thread(key)
            prio = ev.arg_int("priority")
            if prio is not None:
                th.priority = prio
                th.policy = ev.arg_int("policy", th.policy)
            state = ev.name[2:] if ev.name.startswith("TH") else ev.name
            if state in ("CREATE", "DESTROY"):
                if state == "DESTROY" and key in cur_state:
                    set_state(key, "DEAD", ts, cpu)
                continue
            if state == "RUNNING":
                prev = cpu_cur.get(cpu)
                # a new runner, or the same one at a new (boosted/restored)
                # priority, starts a new CPU segment. A previous runner with
                # no explicit state event stays "RUNNING" in cur_state until
                # its next event, which is acceptable.
                if prev != key or cpu_prio.get(cpu) != th.priority:
                    close_cpu(cpu, ts)
                    cpu_cur[cpu] = key
                    cpu_since[cpu] = ts
                    cpu_prio[cpu] = th.priority
                # a thread can only run on one CPU at a time
                for c, k in list(cpu_cur.items()):
                    if c != cpu and k == key:
                        close_cpu(c, ts)
            else:
                # the thread blocked / was preempted wherever it was running
                for c, k in list(cpu_cur.items()):
                    if k == key:
                        close_cpu(c, ts)
            set_state(key, state, ts, cpu)
            if state in ("READY", "RUNNING") and key in pending_reply:
                src, sts = pending_reply.pop(key)
                m.flows.append(Flow("reply", src, sts, key, ts))
            continue

        running = cpu_cur.get(cpu)

        if ev.cls == "KER_CALL" and running is not None:
            open_kcalls[running].append((ev.name, ts, ev))
            continue
        if ev.cls == "KER_EXIT":
            if running is None:
                continue
            stack = open_kcalls.get(running)
            if stack:
                for i in range(len(stack) - 1, -1, -1):
                    if stack[i][0] == ev.name:
                        name, start, call_ev = stack.pop(i)
                        seg = Segment(start, ts, name, cpu, dict(call_ev.args))
                        m.thread(running).kcalls.append(seg)
                        if name in _SEND_CALLS:
                            server = send_target.pop(running, -1)
                            m.msg_round_trips.append((running, server, start, ts - start))
                        break
            continue

        if ev.cls in ("INT_ENTR", "INT_HANDLER_ENTR"):
            open_irqs[cpu].append((ev.cls, ts, ev.args.get("irq", ev.name)))
            continue
        if ev.cls in ("INT_EXIT", "INT_HANDLER_EXIT"):
            want = "INT_ENTR" if ev.cls == "INT_EXIT" else "INT_HANDLER_ENTR"
            stack = open_irqs.get(cpu)
            if stack:
                for i in range(len(stack) - 1, -1, -1):
                    if stack[i][0] == want:
                        kind, start, irq = stack.pop(i)
                        label = f"IRQ {irq}" if kind == "INT_ENTR" else f"handler IRQ {irq}"
                        m.irqs[cpu].append(Segment(start, ts, label, cpu, {"irq": irq}))
                        break
            continue

        if ev.cls == "COMM":
            rcvid = ev.arg_int("rcvid")
            if ev.name == "SND_MESSAGE" and running is not None and rcvid is not None:
                server = ev.arg_int("pid", -1)
                pending_send[(server, rcvid)] = (running, ts)
                send_target[running] = server
            elif ev.name == "REC_MESSAGE" and running is not None and rcvid is not None:
                k = (ev.arg_int("pid", -1), rcvid)
                if k in pending_send:
                    src, sts = pending_send.pop(k)
                    m.flows.append(Flow("send", src, sts, running, ts, rcvid))
            elif ev.name == "REPLY_MESSAGE" and running is not None:
                cpid, ctid = ev.arg_int("pid"), ev.arg_int("tid")
                if cpid is not None and ctid is not None:
                    pending_reply[(cpid, ctid)] = (running, ts)
            continue

        if ev.cls == "USREVENT" and running is not None:
            m.thread(running).user_events.append(ev)
            continue

    # close everything still open at the end of the trace
    for key, (state, start, cpu, prio) in cur_state.items():
        if end_ts > start:
            m.thread(key).states.append(Segment(start, end_ts, state, cpu, {"priority": prio}))
    for cpu in list(cpu_cur):
        close_cpu(cpu, end_ts)
    return m
