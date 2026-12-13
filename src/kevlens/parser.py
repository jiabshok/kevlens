"""Parser for QNX `traceprinter` text output (QNX OS 8.0 SAT format).

Input is the default traceprinter format::

    t:0x4f86e276 CPU:00 KER_CALL:MSG_SENDV/11 coid:0x00000000 msg:"" (0x00040116)

Some events (e.g. PROCCREATE_NAME, wide KER_EXIT) continue on indented
lines that hold extra ``key:value`` arguments; those are folded into the
preceding event.

Timestamps are the low 32 bits of a 64-bit cycle counter. The high word
is announced by ``CONTROL :TIME msb:... lsb(offset):...`` events; between
those we also detect 32-bit roll-over heuristically.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, List, Optional, TextIO

_EVENT_RE = re.compile(r"^t:0x([0-9a-fA-F]+)\s+CPU:(\d+)\s+(.*)$")
_ARG_RE = re.compile(r'([A-Za-z_][^\s:"]*):("[^"]*"|\S+)')
_HEADER_RE = re.compile(r"^\s*([A-Z_]+)::\s?(.*)$")
_CONT_RE = re.compile(r'^[A-Za-z_][^\s:"]*:\S')
# rest of a message buffer that contained newlines: `...text" (0x... 0x...)`
_STR_TAIL_RE = re.compile(r'^[^:]*" \(0x[0-9a-fA-F]+')
_IRQ_RE = re.compile(r"^(0x[0-9a-fA-F]+)\s*(?:\((\d+)\))?")
_KCALL_RE = re.compile(r"^([A-Z0-9_]+)/(\d+)")
_USR_RE = re.compile(r"^EVENT:(\d+)")
_TIME_RE = re.compile(r"CONTROL\s*:\s*TIME\s+msb:(0x[0-9a-fA-F]+)")

_WRAP = 1 << 32
_HALF = 1 << 31


@dataclass
class Event:
    """One kernel event."""

    cycles: int  # 64-bit (reconstructed) cycle count
    cpu: int
    cls: str  # e.g. THREAD, KER_CALL, INT_ENTR, COMM, USREVENT
    name: str  # e.g. THRUNNING, MSG_SENDV, 0x00000051, 111
    args: Dict[str, str] = field(default_factory=dict)
    text: str = ""  # remainder after the class, for display / fallback
    line: int = 0
    ts_ns: float = 0.0  # filled in by Trace: nanoseconds since first event

    def arg_int(self, key: str, default: Optional[int] = None) -> Optional[int]:
        v = self.args.get(key)
        if v is None:
            return default
        try:
            return int(v, 0)
        except ValueError:
            try:
                return int(v, 16)
            except ValueError:
                return default


@dataclass
class Trace:
    header: Dict[str, str]
    events: List[Event]
    cycles_per_sec: float
    warnings: List[str] = field(default_factory=list)

    @property
    def cpu_count(self) -> int:
        n = self.header.get("TRACE_CPU_NUM")
        if n and n.strip().isdigit():
            return int(n)
        return 1 + max((e.cpu for e in self.events), default=0)

    @property
    def duration_ns(self) -> float:
        return self.events[-1].ts_ns if self.events else 0.0


def _split_class(rest: str):
    """Split 'THREAD  :THRUNNING  pid:1 tid:2' into class and remainder."""
    if ":" not in rest:
        return rest.strip(), ""
    cls, remainder = rest.split(":", 1)
    return cls.strip(), remainder.strip()


def _event_name(cls: str, remainder: str):
    """Return (name, extra_args, text_after_name)."""
    extra: Dict[str, str] = {}
    if cls.startswith("INT_"):
        m = _IRQ_RE.match(remainder)
        if m:
            extra["irq"] = m.group(2) if m.group(2) is not None else str(int(m.group(1), 16))
            return m.group(1).lower(), extra, remainder[m.end():]
    if cls in ("KER_CALL", "KER_EXIT"):
        m = _KCALL_RE.match(remainder)
        if m:
            extra["kcall_num"] = m.group(2)
            return m.group(1), extra, remainder[m.end():]
    if cls == "USREVENT":
        m = _USR_RE.match(remainder)
        if m:
            tail = remainder[m.end():].lstrip(", ")
            s = re.search(r'STR:"(.*)"', tail)
            if s:
                extra["str"] = s.group(1)
            return m.group(1), extra, tail
    parts = remainder.split(None, 1)
    if not parts:
        return "", extra, ""
    return parts[0], extra, parts[1] if len(parts) > 1 else ""


def _parse_args(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in _ARG_RE.findall(text):
        if v.startswith('"') and v.endswith('"'):
            v = v[1:-1]
        out[k] = v
    return out


def parse_lines(lines: Iterable[str]) -> Trace:
    lines = list(lines)
    header: Dict[str, str] = {}
    events: List[Event] = []
    warnings: List[str] = []
    in_events = False
    # The first CONTROL:TIME event usually comes right *after* the first
    # BUFFER event, so seed the high word from it before parsing.
    msb = 0
    for raw in lines:
        mt = _TIME_RE.search(raw)
        if mt:
            msb = int(mt.group(1), 16)
            break
    last_full: Optional[int] = None
    cur: Optional[Event] = None

    def finish(ev: Optional[Event]):
        if ev is not None:
            events.append(ev)

    for lineno, raw in enumerate(lines, 1):
        line = raw.rstrip("\n")
        if not line.strip():
            continue
        if not in_events:
            if "KERNEL EVENTS" in line:
                in_events = True
                continue
            m = _HEADER_RE.match(line)
            if m:
                header[m.group(1)] = m.group(2).strip()
                continue
            if not line.startswith("t:0x"):
                continue  # banner lines (TRACEPRINTER version ...)
            in_events = True  # headerless output

        m = _EVENT_RE.match(line)
        if m is None:
            if cur is not None and (line[:1] == '"' or _STR_TAIL_RE.match(line)):
                # tail of a quoted message buffer that contained a newline,
                # e.g. `msg[0]:"` followed by `" (0x0000000a ...)`
                cur.text += " " + line.strip()
            elif cur is not None and (line[:1].isspace() or _CONT_RE.match(line)):
                # continuation line of the previous event; traceprinter
                # right-aligns keys, so long ones (`itime->interval_nsec(nsec)`)
                # start in column 0
                cur.args.update(_parse_args(line))
                cur.text += " " + line.strip()
            elif line.strip() != "...":
                warnings.append(f"line {lineno}: unrecognised: {line[:80]!r}")
            continue

        finish(cur)
        lsb = int(m.group(1), 16)
        cpu = int(m.group(2))
        cls, remainder = _split_class(m.group(3))
        name, extra, tail = _event_name(cls, remainder)
        args = _parse_args(tail)
        args.update(extra)

        if cls == "CONTROL" and name == "TIME":
            try:
                msb = int(args.get("msb", "0"), 16)
            except ValueError:
                pass
        full = (msb << 32) | lsb
        if last_full is not None and full + _HALF < last_full:
            # 32-bit roll-over not announced by a CONTROL:TIME event
            msb += 1
            full = (msb << 32) | lsb
        last_full = full if last_full is None else max(last_full, full)
        cur = Event(cycles=full, cpu=cpu, cls=cls, name=name, args=args,
                    text=remainder, line=lineno)
    finish(cur)

    cps = 0.0
    try:
        cps = float(header.get("TRACE_CYCLES_PER_SEC", "0"))
    except ValueError:
        pass
    if cps <= 0:
        warnings.append("TRACE_CYCLES_PER_SEC missing; assuming 1 GHz")
        cps = 1e9

    events.sort(key=lambda e: (e.cycles, e.line))
    if events:
        base = events[0].cycles
        scale = 1e9 / cps
        for e in events:
            e.ts_ns = (e.cycles - base) * scale
    return Trace(header=header, events=events, cycles_per_sec=cps, warnings=warnings)


def parse_file(fp: TextIO) -> Trace:
    return parse_lines(fp)


def iter_class(trace: Trace, cls: str) -> Iterator[Event]:
    return (e for e in trace.events if e.cls == cls)
