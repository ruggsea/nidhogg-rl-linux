#!/bin/bash
set -e
python3 - <<'PY'
import json, re, subprocess, sys
from pathlib import Path
p = Path("results/runs/plan12_sigma.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("pass") is True, d
assert float(d.get("max_sigma") or 0) >= 2.0, d
assert set(d.get("fits", {})) >= {"pusher", "idle"}
assert len(d["fits"]["pusher"]) >= 5 and len(d["fits"]["idle"]) >= 5
# summarize.py also reports >=2 sigma on the companion log
slog = Path("results/runs/plan12_sigma_summarize.log")
assert slog.exists(), slog
out = subprocess.check_output([sys.executable, "summarize.py", str(slog)], text=True)
sigs = [float(m) for m in re.findall(r"\(([0-9.]+) sigma\)", out)]
assert sigs and max(sigs) >= 2.0, out
print("OK", {"max_sigma": d["max_sigma"], "summarize_sigma": max(sigs),
             "metric": d.get("metric"), "n": {k: len(v) for k, v in d["fits"].items()}})
print(out.rstrip())
PY
