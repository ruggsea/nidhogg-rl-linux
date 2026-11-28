#!/bin/bash
set -e
python3 - <<'PY'
import re
import subprocess
import sys
from pathlib import Path

log = Path("results/runs/archive-2026-11-08-night/pau_train53.log")
holds = False
if log.exists() and Path("summarize.py").exists():
    try:
        out = subprocess.check_output(
            [sys.executable, "summarize.py", str(log)], text=True
        )
        sigs = [float(m) for m in re.findall(r"\(([0-9]+(?:\.[0-9]+)?) sigma\)", out)]
        holds = bool(sigs) and max(sigs) >= 2.0
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
