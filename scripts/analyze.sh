#!/bin/sh
# Run ON THE HOST: turn the captured traceprinter text into reports + Perfetto JSON.
#   scripts/analyze.sh rtdemo-sem.txt rtdemo-pi.txt.gz   (.txt or .txt.gz)
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
for f in "$@"; do
  base=${f%.gz}; base=${base%.txt}
  python3 -m kevlens summary "$f"
  python3 -m kevlens report "$f" -o "$base.report.md"
  python3 -m kevlens convert "$f" -o "$base.perfetto.json"
done
