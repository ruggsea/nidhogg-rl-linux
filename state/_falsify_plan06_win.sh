#!/bin/bash
set -e
python3 - <<'PY'
import re
import json
from pathlib import Path

holds = False
jp = Path("state/plan06_win_probe.json")
if jp.exists() and jp.stat().st_size:
    try:
        data = json.loads(jp.read_text())
        holds = any(
            w.get("outcome") == "won" and w.get("transition")
            for w in (data.get("wins") or [])
        )
    except Exception:
        holds = False
ep = Path("results/runs/plan06_win_evidence.txt")
if not holds and ep.exists():
    text = ep.read_text()
    for m in re.finditer(
        r"ROOM_CHANGE (\d+)->(\d+) -> round won.*\n(?:.*\n){0,2}.*?me_span=([0-9.]+) them_span=([0-9.]+)",
        text,
    ):
        a, b, ms, ts = int(m.group(1)), int(m.group(2)), float(m.group(3)), float(m.group(4))
        if b > a and ms > 200 and ts > 200:
            holds = True
            break
raise SystemExit(1 if holds else 0)
PY
