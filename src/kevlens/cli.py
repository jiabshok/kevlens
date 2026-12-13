"""Command line interface: kevlens {report,convert,summary}."""
from __future__ import annotations

import argparse
import gzip
import io
import sys
from typing import List, Optional

from . import __version__
from .model import build
from .parser import parse_file
from .perfetto import write as write_chrome
from .report import render_markdown


def _open_in(path: str):
    if path == "-":
        return io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    if path.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def _load(path: str):
    with _open_in(path) as fp:
        trace = parse_file(fp)
    if not trace.events:
        sys.exit(f"kevlens: no kernel events found in {path!r} "
                 "(expected `traceprinter -f file.kev` text output)")
    return build(trace)


def _add_cycle_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--cycle-start", type=int, default=100, metavar="ID",
                   help="user event id marking the start of a periodic cycle (default 100)")
    p.add_argument("--cycle-end", type=int, default=101, metavar="ID",
                   help="user event id marking the end of a periodic cycle (default 101)")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="kevlens",
        description="Turn QNX kernel event traces (traceprinter output) into Perfetto "
                    "timelines and real-time latency reports.")
    ap.add_argument("--version", action="version", version=f"kevlens {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("convert", help="write Chrome Trace JSON for ui.perfetto.dev")
    p.add_argument("input", help="traceprinter text output (.txt or .txt.gz), or - for stdin")
    p.add_argument("-o", "--output", required=True, help="output .json file")
    p.add_argument("--from-ms", type=float, metavar="MS",
                   help="only export from this time (ms, as in the report's 'At (ms)')")
    p.add_argument("--to-ms", type=float, metavar="MS", help="only export up to this time (ms)")
    _add_cycle_opts(p)

    p = sub.add_parser("report", help="write a Markdown real-time latency report")
    p.add_argument("input", help="traceprinter text output (.txt or .txt.gz), or - for stdin")
    p.add_argument("-o", "--output", help="output .md file (default: stdout)")
    _add_cycle_opts(p)
    p.add_argument("--period-us", type=float, help="nominal period (default: median interval)")
    p.add_argument("--deadline-us", type=float, help="deadline (default: the period)")
    p.add_argument("--inversion-threshold-us", type=float, default=50.0,
                   help="minimum wait to report as priority inversion (default 50)")

    p = sub.add_parser("summary", help="print a one-screen summary")
    p.add_argument("input", help="traceprinter text output (.txt or .txt.gz), or - for stdin")

    a = ap.parse_args(argv)
    model = _load(a.input)

    if a.cmd == "convert":
        with open(a.output, "w", encoding="utf-8") as fp:
            window = None
            if a.from_ms is not None or a.to_ms is not None:
                window = (a.from_ms * 1e6 if a.from_ms is not None else float("-inf"),
                          a.to_ms * 1e6 if a.to_ms is not None else float("inf"))
            write_chrome(model, fp, cycle_start_id=a.cycle_start, cycle_end_id=a.cycle_end,
                         window=window)
        print(f"wrote {a.output} — open it at https://ui.perfetto.dev", file=sys.stderr)
    elif a.cmd == "report":
        md = render_markdown(
            model, cycle_start_id=a.cycle_start, cycle_end_id=a.cycle_end,
            period_ns=a.period_us * 1000 if a.period_us else None,
            deadline_ns=a.deadline_us * 1000 if a.deadline_us else None,
            inversion_threshold_ns=a.inversion_threshold_us * 1000)
        if a.output:
            with open(a.output, "w", encoding="utf-8") as fp:
                fp.write(md)
            print(f"wrote {a.output}", file=sys.stderr)
        else:
            print(md)
    else:
        tr = model.trace
        print(f"{tr.header.get('TRACE_SYSNAME', '?')} {tr.header.get('TRACE_SYS_RELEASE', '')} "
              f"{tr.header.get('TRACE_MACHINE', '')}: {len(tr.events)} events, "
              f"{tr.cpu_count} CPU(s), {tr.duration_ns / 1e6:.3f} ms, "
              f"{len(model.procs)} processes, {len(model.threads)} threads, "
              f"{len(model.flows)} message flows")
        for w in tr.warnings[:10]:
            print("warning:", w, file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
