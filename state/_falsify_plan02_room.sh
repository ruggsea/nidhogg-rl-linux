#!/bin/bash
# Falsifier: non-zero when PLAN02 room_change claim HOLDS.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/plan02_room_change.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = [r for r in rows if r.get("phase")=="summary"][-1]
holds = (
    s.get("same_kind_twice") is True
    and s.get("kinds", {}).get("room_change", 0) >= 2
    and len({e.get("trial") for e in (s.get("events") or [])}) >= 2
    and all(e.get("from")==29 and e.get("to")==20 for e in (s.get("events") or []))
)
rj=[json.loads(l) for l in Path("state/rounds.jsonl").read_text().splitlines() if l.strip()]
rc=[r for r in rj if r.get("kind")=="room_change" and r.get("from")==29 and r.get("to")==20]
holds = holds and len(rc) >= 2
raise SystemExit(1 if holds else 0)
PY
