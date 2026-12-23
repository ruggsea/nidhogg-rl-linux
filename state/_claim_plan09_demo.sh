#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan09_demo.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("entry_ok") is True, d
assert d.get("script") == "play_vs_agent.sh", d
assert Path(d.get("weights") or "").exists() or d.get("weights"), d
n = int(d.get("rounds_won") or 0) + int(d.get("rounds_lost") or 0)
assert n >= 1 or (d.get("events") and len(d["events"]) >= 1), d
assert "seconds" in d and float(d["seconds"]) > 0, d
print("OK", {
    "weights": d.get("weights"),
    "seconds": d.get("seconds"),
    "rounds_won": d.get("rounds_won"),
    "rounds_lost": d.get("rounds_lost"),
    "n_events": len(d.get("events") or []),
    "entry_ok": d.get("entry_ok"),
})
PY
