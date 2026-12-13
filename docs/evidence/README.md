# Evidence: kevlens on QNX OS 8.0

Everything in this folder must come from a real QNX OS 8.0 target. Nothing here is
synthetic. (The synthetic test data lives in `tests/` and is labelled as such.)

| File | What it proves | How it was produced |
|---|---|---|
| `uname.txt` | target is QNX OS 8.0 | `uname -a` on the target |
| `build.log` | rtdemo builds with the SDP 8.0 toolchain | `make -C examples/rtdemo 2>&1 \| tee docs/evidence/build.log` |
| `rtdemo-sem.log`, `rtdemo-pi.log` | rtdemo's self-measured results | `scripts/capture.sh sem 3` / `pi 3` on the target |
| `rtdemo-sem.txt`, `rtdemo-pi.txt` | raw `traceprinter` output | same |
| `rtdemo-*.report.md`, `rtdemo-*.perfetto.json` | kevlens output | `scripts/analyze.sh` on the host |
| `perfetto-*.png` | timeline screenshots | ui.perfetto.dev |

Commit at which the evidence was captured: _(fill in)_
