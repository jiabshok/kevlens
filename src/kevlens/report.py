"""Real-time latency analysis and Markdown report."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .model import Model, Segment, ThreadKey


# --------------------------------------------------------------------------- stats
def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return math.nan
    s = sorted(values)
    k = (len(s) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (k - lo)


@dataclass
class Stats:
    n: int
    mean: float
    p50: float
    p99: float
    max: float
    min: float

    @classmethod
    def of(cls, v: Sequence[float]) -> "Stats":
        if not v:
            return cls(0, math.nan, math.nan, math.nan, math.nan, math.nan)
        return cls(len(v), sum(v) / len(v), percentile(v, 50), percentile(v, 99), max(v), min(v))


def us(ns: float) -> str:
    if ns != ns:  # NaN
        return "–"
    return f"{ns / 1000.0:,.1f}"


def histogram(values: Sequence[float], bins: int = 12, width: int = 40,
              mark: Optional[float] = None) -> str:
    """ASCII histogram (values in ns, labels in µs)."""
    if not values:
        return "(no samples)"
    lo, hi = min(values), max(values)
    if hi == lo:
        hi = lo + 1
    step = (hi - lo) / bins
    counts = [0] * bins
    for v in values:
        counts[min(int((v - lo) / step), bins - 1)] += 1
    top = max(counts)
    lines = []
    for i, c in enumerate(counts):
        a, b = lo + i * step, lo + (i + 1) * step
        bar = "#" * (round(c / top * width) if c else 0)
        flag = "  <-- deadline" if mark is not None and a <= mark < b else ""
        lines.append(f"{us(a):>10} – {us(b):>10} µs | {bar:<{width}} {c}{flag}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- analyses
@dataclass
class CycleAnalysis:
    thread: ThreadKey
    starts: List[float]
    intervals: List[float]
    responses: List[float]
    period: float
    deadline: float
    misses: List[Tuple[int, float, float]]  # (cycle index, start ts, response)
    overruns: List[Tuple[int, float, float]]  # (cycle index, start ts, interval)


def analyse_cycles(model: Model, start_id: int, end_id: int,
                   period_ns: Optional[float], deadline_ns: Optional[float],
                   tolerance: float = 0.10) -> List[CycleAnalysis]:
    out = []
    for key, th in model.threads.items():
        starts, responses = [], []
        open_start = None
        for u in th.user_events:
            if u.name == str(start_id):
                open_start = u.ts_ns
                starts.append(u.ts_ns)
            elif u.name == str(end_id) and open_start is not None:
                responses.append(u.ts_ns - open_start)
                open_start = None
        if len(starts) < 2:
            continue
        intervals = [b - a for a, b in zip(starts, starts[1:])]
        period = period_ns or percentile(intervals, 50)
        deadline = deadline_ns or period
        misses = [(i, starts[i], r) for i, r in enumerate(responses) if r > deadline]
        overruns = [(i + 1, starts[i + 1], iv) for i, iv in enumerate(intervals)
                    if iv > period * (1 + tolerance)]
        out.append(CycleAnalysis(key, starts, intervals, responses, period, deadline,
                                 misses, overruns))
    return out


@dataclass
class Inversion:
    victim: ThreadKey
    victim_prio: Optional[int]
    state: str  # READY, MUTEX or SEM
    start: float
    dur: float
    culprits: Dict[ThreadKey, float] = field(default_factory=dict)  # lower-prio CPU time
    # for blocked windows: the lower-priority thread that finally woke the
    # victim (released the lock / posted the semaphore) and its priority
    releaser: Optional[ThreadKey] = None
    releaser_prio: Optional[int] = None

    @property
    def lower_prio_time(self) -> float:
        return sum(self.culprits.values())


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _cpu_time_by_thread(model: Model, cpus: Sequence[int], t0: float, t1: float,
                        lo: int, hi: int) -> Dict[ThreadKey, float]:
    """CPU time in [t0, t1] of threads that ran with lo < priority < hi.

    The priority is the one a thread ran at in each CPU segment, so time a
    low-priority thread spent boosted by priority inheritance is excluded.
    """
    acc: Dict[ThreadKey, float] = {}
    for cpu in cpus:
        for s in model.cpu_running.get(cpu, []):
            if s.end <= t0 or s.start >= t1:
                continue
            p = s.args.get("priority")
            if p is None or not (lo < p < hi):
                continue
            k = (s.args["pid"], s.args["tid"])
            acc[k] = acc.get(k, 0.0) + _overlap(t0, t1, s.start, s.end)
    return acc


def _running_at(model: Model, cpu: int, t: float) -> Optional[Segment]:
    for seg in model.cpu_running.get(cpu, []):
        if seg.start < t <= seg.end:
            return seg
    return None


def find_inversions(model: Model, threshold_ns: float = 50_000) -> List[Inversion]:
    """Find windows where a thread waited while lower-priority work ran.

    * READY windows: the CPU the thread eventually ran on was busy with
      lower-priority threads (idle thread excluded) for >= threshold.
    * Blocked windows (MUTEX / SEM / CONDVAR): the classic bounded-inversion
      signature. The victim V is woken by a releaser R running at lower
      priority (the thread on the CPU where V became READY); while V was
      blocked, R itself sat READY because medium-priority threads M with
      prio(R) < prio(M) < prio(V) held the CPU. The time M ran while R was
      READY is the inversion. With priority inheritance (QNX mutexes) R is
      boosted to prio(V), so no M can preempt it and the window vanishes;
      semaphores have no owner and therefore no inheritance.
    A thread idling on a semaphore that nobody is about to post is *not*
    reported: its waker is not a starved lower-priority thread.
    """
    out: List[Inversion] = []
    for key, th in model.threads.items():
        if th.priority is None:
            continue
        states = th.states
        for i, s in enumerate(states):
            if s.dur < threshold_ns:
                continue
            vprio = s.args.get("priority", th.priority)
            if vprio is None:
                continue
            nxt = states[i + 1] if i + 1 < len(states) else None
            if s.name == "READY":
                if nxt is None or nxt.name != "RUNNING":
                    continue
                # priority 0 is the idle thread: idle time is not an inversion
                culprits = {k: t for k, t in
                            _cpu_time_by_thread(model, [nxt.cpu], s.start, s.end, 0, vprio).items()
                            if k != key}
                if sum(culprits.values()) >= threshold_ns:
                    out.append(Inversion(key, vprio, s.name, s.start, s.dur, culprits))
            elif s.name in ("MUTEX", "SEM", "CONDVAR"):
                if nxt is None or nxt.name not in ("READY", "RUNNING") or nxt.cpu < 0:
                    continue
                seg = _running_at(model, nxt.cpu, s.end)
                if seg is None:
                    continue
                rkey = (seg.args["pid"], seg.args["tid"])
                rprio = seg.args.get("priority")
                if rkey == key or rprio is None or not (0 < rprio < vprio):
                    continue
                culprits: Dict[ThreadKey, float] = {}
                rstates = model.thread(rkey).states
                for ri, rs in enumerate(rstates):
                    if rs.name != "READY" or rs.end <= s.start or rs.start >= s.end:
                        continue
                    t0, t1 = max(rs.start, s.start), min(rs.end, s.end)
                    # only the CPU the releaser went on to run on could have
                    # served it (it may be pinned); fall back to all CPUs
                    rn = rstates[ri + 1] if ri + 1 < len(rstates) else None
                    cpus = ([rn.cpu] if rn is not None and rn.name == "RUNNING"
                            and rn.cpu >= 0 else list(model.cpu_running))
                    for k, t in _cpu_time_by_thread(model, cpus,
                                                    t0, t1, rprio, vprio).items():
                        if k not in (key, rkey):
                            culprits[k] = culprits.get(k, 0.0) + t
                if sum(culprits.values()) >= threshold_ns:
                    out.append(Inversion(key, vprio, s.name, s.start, s.dur, culprits,
                                         rkey, rprio))
    out.sort(key=lambda x: -x.lower_prio_time)
    return out


@dataclass
class MissCause:
    cycle: int
    start: float
    response: float
    states: Dict[str, float]  # time the periodic thread spent in each state
    kind: str  # inversion | blocked | preempted | overrun | unknown
    text: str


def _thread_runtime(model: Model, key: ThreadKey, t0: float, t1: float
                    ) -> Tuple[float, Optional[int]]:
    """CPU time of `key` in [t0, t1] and the highest priority it ran at."""
    total, top = 0.0, None
    for segs in model.cpu_running.values():
        for s in segs:
            if s.end <= t0 or s.start >= t1 or (s.args["pid"], s.args["tid"]) != key:
                continue
            total += _overlap(t0, t1, s.start, s.end)
            p = s.args.get("priority")
            if p is not None and (top is None or p > top):
                top = p
    return total, top


def explain_misses(model: Model, c: CycleAnalysis, inversions: Sequence[Inversion]
                   ) -> List[MissCause]:
    """Say, for each deadline miss, where the periodic thread's time went.

    The response window [start, start + response] is split by the thread's
    own states. The dominant non-RUNNING state decides the explanation:
    an overlapping priority-inversion window wins; a blocked state names the
    thread that woke it (the lock holder / poster) and how long, and at what
    priority, that thread ran; READY names the threads that held the CPU.
    """
    th = model.thread(c.thread)
    mine = [i for i in inversions if i.victim == c.thread]
    out: List[MissCause] = []
    for idx, t0, resp in c.misses:
        t1 = t0 + resp
        acc: Dict[str, float] = defaultdict(float)
        blocks: List[Tuple[int, Segment]] = []
        for j, s in enumerate(th.states):
            ov = _overlap(t0, t1, s.start, s.end)
            if ov > 0:
                acc[s.name] += ov
                if s.name not in ("RUNNING", "READY"):
                    blocks.append((j, s))
        waiting = {k: v for k, v in acc.items() if k != "RUNNING"}
        hit = [i for i in mine if _overlap(t0, t1, i.start, i.start + i.dur) > 0]
        if hit:
            inv = max(hit, key=lambda i: i.lower_prio_time)
            m, mt = max(inv.culprits.items(), key=lambda x: x[1])
            rel = (f", released by {model.label(inv.releaser)} (prio {inv.releaser_prio})"
                   if inv.releaser is not None else "")
            out.append(MissCause(idx, t0, resp, dict(acc), "inversion",
                                 f"priority inversion: waited {us(inv.dur)} µs in {inv.state}"
                                 f"{rel}; lower-priority {model.label(m)} "
                                 f"(prio {model.thread(m).priority}) ran {us(mt)} µs instead"))
            continue
        if not waiting or acc.get("RUNNING", 0) >= sum(waiting.values()):
            out.append(MissCause(idx, t0, resp, dict(acc), "overrun",
                                 f"own execution: the thread itself ran "
                                 f"{us(acc.get('RUNNING', 0))} µs of the {us(resp)} µs"))
            continue
        state = max(waiting.items(), key=lambda x: x[1])[0]
        if state == "READY":
            cpu_users: Dict[ThreadKey, float] = defaultdict(float)
            for s in th.states:
                if s.name != "READY" or _overlap(t0, t1, s.start, s.end) <= 0:
                    continue
                a, b = max(s.start, t0), min(s.end, t1)
                for segs in model.cpu_running.values():
                    for r in segs:
                        k = (r.args["pid"], r.args["tid"])
                        if k != c.thread and r.args.get("priority"):
                            cpu_users[k] += _overlap(a, b, r.start, r.end)
            top3 = sorted(cpu_users.items(), key=lambda x: -x[1])[:3]
            who = ", ".join(f"{model.label(k)} (prio {model.thread(k).priority}) "
                            f"{us(t)} µs" for k, t in top3) or "unknown"
            out.append(MissCause(idx, t0, resp, dict(acc), "preempted",
                                 f"waiting for a CPU {us(acc['READY'])} µs while {who} ran"))
            continue
        j, blk = max(blocks, key=lambda x: _overlap(t0, t1, x[1].start, x[1].end))
        nxt = th.states[j + 1] if j + 1 < len(th.states) else None
        seg = (_running_at(model, nxt.cpu, blk.end)
               if nxt is not None and nxt.cpu >= 0 else None)
        if seg is None:
            out.append(MissCause(idx, t0, resp, dict(acc), "blocked",
                                 f"blocked {us(acc[state])} µs in {state}"))
            continue
        rkey = (seg.args["pid"], seg.args["tid"])
        rt, rp = _thread_runtime(model, rkey, max(blk.start, t0), min(blk.end, t1))
        base = model.thread(rkey).priority
        boost = (f", boosted from {base} to {rp} by priority inheritance"
                 if rp is not None and base is not None and rp > base else "")
        out.append(MissCause(idx, t0, resp, dict(acc), "blocked",
                             f"blocked {us(acc[state])} µs in {state} until "
                             f"{model.label(rkey)} released it; that thread ran {us(rt)} µs "
                             f"at prio {rp}{boost} (no lower-priority thread got in)"))
    return out


def sched_latency(model: Model) -> List[Tuple[ThreadKey, Optional[int], Stats]]:
    rows = []
    for key, th in model.threads.items():
        lat = [d for _, d, _ in th.ready_to_run]
        if lat:
            rows.append((key, th.priority, Stats.of(lat)))
    rows.sort(key=lambda r: (-(r[1] if r[1] is not None else -1), -r[2].max))
    return rows


def msg_stats(model: Model) -> List[Tuple[str, str, Stats]]:
    groups: Dict[Tuple[int, int], List[float]] = defaultdict(list)
    for client, server, _start, rtt in model.msg_round_trips:
        groups[(client[0], server)].append(rtt)
    rows = [(model.proc_name(c), model.proc_name(s) if s >= 0 else "?", Stats.of(v))
            for (c, s), v in groups.items()]
    rows.sort(key=lambda r: -r[2].max)
    return rows


def kcall_stats(model: Model) -> List[Tuple[str, Stats, float]]:
    groups: Dict[str, List[float]] = defaultdict(list)
    for th in model.threads.values():
        for s in th.kcalls:
            groups[s.name].append(s.dur)
    rows = [(n, Stats.of(v), sum(v)) for n, v in groups.items()]
    rows.sort(key=lambda r: -r[2])
    return rows


def irq_stats(model: Model) -> List[Tuple[str, Stats]]:
    groups: Dict[str, List[float]] = defaultdict(list)
    for segs in model.irqs.values():
        for s in segs:
            if s.name.startswith("IRQ"):
                groups[s.name].append(s.dur)
    rows = [(n, Stats.of(v)) for n, v in groups.items()]
    rows.sort(key=lambda r: -r[1].max)
    return rows


# --------------------------------------------------------------------------- report
def _table(headers: List[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def render_markdown(model: Model, *, cycle_start_id: int = 100, cycle_end_id: int = 101,
                    period_ns: Optional[float] = None, deadline_ns: Optional[float] = None,
                    inversion_threshold_ns: float = 50_000, top: int = 15) -> str:
    tr = model.trace
    h = tr.header
    counts: Dict[str, int] = defaultdict(int)
    for e in tr.events:
        counts[e.cls] += 1

    md: List[str] = ["# kevlens real-time report", ""]
    md.append(_table(["Item", "Value"], [
        ["Trace file", h.get("TRACE_FILE_NAME", "?")],
        ["System", f"{h.get('TRACE_SYSNAME', '?')} {h.get('TRACE_SYS_RELEASE', '')} "
                   f"({h.get('TRACE_MACHINE', '?')})"],
        ["CPUs", str(tr.cpu_count)],
        ["Clock", f"{tr.cycles_per_sec / 1e6:,.1f} MHz"],
        ["Duration", f"{tr.duration_ns / 1e6:,.3f} ms"],
        ["Events", f"{len(tr.events):,} (" + ", ".join(f"{k} {v}" for k, v in
                                                     sorted(counts.items(), key=lambda x: -x[1]))
         + ")"],
        ["Processes / threads", f"{len(model.procs)} / {len(model.threads)}"],
    ]))
    md.append("")

    # ---- verdict ------------------------------------------------------------
    cycles = analyse_cycles(model, cycle_start_id, cycle_end_id, period_ns, deadline_ns)
    inversions = find_inversions(model, inversion_threshold_ns)
    verdict = []
    for c in cycles:
        own = sum(1 for i in inversions if i.victim == c.thread)
        verdict.append(f"- **{model.label(c.thread)}**: {len(c.responses)} cycles, "
                       f"{len(c.misses)} deadline misses (deadline {us(c.deadline)} µs), "
                       f"{len(c.overruns)} late releases, worst response "
                       f"{us(max(c.responses) if c.responses else math.nan)} µs; "
                       f"{own} priority-inversion windows on this thread")
    if inversions:
        worst = inversions[0]
        worst_m = max(worst.culprits.items(), key=lambda x: x[1])[0]
        holder = (f"; it was released by {model.label(worst.releaser)} "
                  f"(prio {worst.releaser_prio}), which could not run"
                  if worst.releaser is not None else "")
        verdict.append(f"- **{len(inversions)} priority-inversion windows** found; worst: "
                       f"{model.label(worst.victim)} (prio {worst.victim_prio}) waited "
                       f"{us(worst.dur)} µs in {worst.state}{holder} while "
                       f"{model.label(worst_m)} (prio {model.thread(worst_m).priority}) ran "
                       f"{us(worst.culprits[worst_m])} µs")
    else:
        verdict.append(f"- No priority inversion longer than {us(inversion_threshold_ns)} µs found")
    md += ["## Verdict", ""] + verdict + [""]

    # ---- periodic tasks -----------------------------------------------------
    md += ["## Periodic tasks", "",
           f"Cycles are delimited by user events {cycle_start_id} (start) and {cycle_end_id} "
           f"(end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.", ""]
    if not cycles:
        md += ["_No periodic user-event markers found._", ""]
    for c in cycles:
        iv, rs = Stats.of(c.intervals), Stats.of(c.responses)
        jitter = [abs(x - c.period) for x in c.intervals]
        md += [f"### {model.label(c.thread)}", "",
               _table(["Metric", "n", "min µs", "p50 µs", "p99 µs", "max µs"], [
                   ["Release interval", str(iv.n), us(iv.min), us(iv.p50), us(iv.p99), us(iv.max)],
                   ["Release jitter (abs(interval − period))", str(len(jitter)),
                    us(min(jitter)), us(percentile(jitter, 50)), us(percentile(jitter, 99)),
                    us(max(jitter))],
                   ["Response time (start → end)", str(rs.n), us(rs.min), us(rs.p50), us(rs.p99),
                    us(rs.max)],
               ]), "",
               f"Period {us(c.period)} µs, deadline {us(c.deadline)} µs → "
               f"**{len(c.misses)} misses**, {len(c.overruns)} late releases.", "",
               "Response-time histogram:", "", "```",
               histogram(c.responses, mark=c.deadline), "```", ""]
        if c.misses:
            causes = sorted(explain_misses(model, c, inversions), key=lambda x: -x.response)
            kinds: Dict[str, int] = defaultdict(int)
            for m in causes:
                kinds[m.kind] += 1
            md += ["#### Why each deadline was missed", "",
                   "Causes: " + ", ".join(f"{k} {n}" for k, n in
                                          sorted(kinds.items(), key=lambda x: -x[1])) + ".", "",
                   _table(["Cycle", "At (ms)", "Response µs", "Running µs", "Waiting µs",
                           "Cause"],
                          [[str(m.cycle), f"{m.start / 1e6:,.3f}", us(m.response),
                            us(m.states.get("RUNNING", 0)),
                            ", ".join(f"{k} {us(v)}" for k, v in
                                      sorted(m.states.items(), key=lambda x: -x[1])
                                      if k != "RUNNING") or "–",
                            m.text] for m in causes[:top]]), ""]

    # ---- inversions ---------------------------------------------------------
    md += ["## Priority inversion", "",
           f"Windows ≥ {us(inversion_threshold_ns)} µs where a thread was READY while "
           "lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) "
           "until a lower-priority *releaser* woke it while that releaser was itself kept "
           "off the CPU by medium-priority threads.", ""]
    if inversions:
        rows = []
        for inv in inversions[:top]:
            culprits = sorted(inv.culprits.items(), key=lambda x: -x[1])[:3]
            who = "; ".join(f"{model.label(k)} prio {model.thread(k).priority}: {us(t)} µs"
                            for k, t in culprits)
            rel = (f"{model.label(inv.releaser)} prio {inv.releaser_prio}"
                   if inv.releaser is not None else "–")
            rows.append([model.label(inv.victim), str(inv.victim_prio), inv.state,
                         f"{inv.start / 1e6:,.3f}", us(inv.dur), rel, who])
        md += [_table(["Waiting thread", "Prio", "State", "At (ms)", "Wait µs",
                       "Released by", "Lower-priority threads that ran instead"], rows), ""]
    else:
        md += ["_None found._", ""]

    # ---- scheduling latency -------------------------------------------------
    rows = [[model.label(k), str(p) if p is not None else "?", str(s.n), us(s.p50), us(s.p99),
             us(s.max)] for k, p, s in sched_latency(model)[:top]]
    md += ["## Scheduling latency (READY → RUNNING)", "",
           _table(["Thread", "Prio", "n", "p50 µs", "p99 µs", "max µs"], rows) if rows
           else "_No samples._", ""]

    # ---- IPC ----------------------------------------------------------------
    rows = [[c, s, str(st.n), us(st.p50), us(st.p99), us(st.max)]
            for c, s, st in msg_stats(model)[:top]]
    md += ["## Message passing round trips (MsgSend → reply)", "",
           _table(["Client", "Server", "n", "p50 µs", "p99 µs", "max µs"], rows) if rows
           else "_No samples._", ""]

    # ---- kernel calls -------------------------------------------------------
    rows = [[n, str(st.n), us(tot), us(st.p50), us(st.max)] for n, st, tot in
            kcall_stats(model)[:top]]
    md += ["## Kernel calls (entry → exit, including blocking)", "",
           _table(["Call", "n", "total µs", "p50 µs", "max µs"], rows) if rows
           else "_No samples._", ""]

    # ---- interrupts ---------------------------------------------------------
    rows = [[n, str(st.n), us(st.p50), us(st.p99), us(st.max)] for n, st in irq_stats(model)[:top]]
    md += ["## Interrupts (entry → exit)", "",
           _table(["IRQ", "n", "p50 µs", "p99 µs", "max µs"], rows) if rows
           else "_No samples._", ""]

    if tr.warnings:
        md += ["## Parser warnings", ""] + [f"- {w}" for w in tr.warnings[:20]] + [""]
    return "\n".join(md)
