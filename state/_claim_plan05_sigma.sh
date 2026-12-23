#!/bin/bash
set -e
python3 - <<'PY'
import re
import subprocess
import sys
from pathlib import Path

log = Path("results/runs/archive-2026-11-08-night/pau_train53.log")
assert log.exists(), log
out = subprocess.check_output(
    [sys.executable, "summarize.py", str(log)], text=True
)
# lines like: "... (-27.89 +-10.23 (2.7 sigma)"
sigs = [float(m) for m in re.findall(r"\(([0-9]+(?:\.[0-9]+)?) sigma\)", out)]
assert sigs, out
best = max(sigs)
assert best >= 2.0, {"max_sigma": best, "all": sigs, "out": out}
print("OK", {"log": str(log), "max_sigma": best, "sigmas": sigs})
print(out.rstrip())
PY
