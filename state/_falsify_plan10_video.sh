#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan10_video.json")
holds = False
if p.exists():
    try:
        d = json.loads(p.read_text())
        vid = Path(d.get("video") or "")
        done = Path(d.get("VIDEO_DONE") or "out/VIDEO_DONE")
        covers = set(d.get("covers") or [])
        holds = bool(
            d.get("pass") is True
            and covers >= {"failures", "fixes", "training", "result"}
            and vid.exists() and vid.stat().st_size > 10000
            and done.exists() and "ok" in done.read_text().lower()
            and (d.get("frames") or 0) >= 100
        )
    except Exception:
        holds = False
raise SystemExit(1 if holds else 0)
PY
