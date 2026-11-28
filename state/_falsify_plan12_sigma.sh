#!/bin/bash
set -e
python3 - <<'PY'
import json, re, subprocess, sys
from pathlib import Path
holds = False
p = Path("results/runs/plan12_sigma.json")
slog = Path("results/runs/plan12_sigma_summarize.log")
if p.exists() and slog.exists():
    try:
        d = json.loads(p.read_text())
        out = subprocess.check_output([sys.executable, "summarize.py", str(slog)], text=True)
        sigs = [float(m) for m in re.findall(r"\(([0-9.]+) sigma\)", out)]
        holds = (
            d.get("pass") is True and float(d.get("max_sigma") or 0) >= 2.0
            and len(d.get("fits", {}).get("pusher", [])) >= 5
            and len(d.get("fits", {}).get("idle", [])) >= 5
            and sigs and max(sigs) >= 2.0
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
