#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("state/plan02_room_change.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
summary = [r for r in rows if r.get("phase")=="summary"][-1]
assert summary.get("same_kind_twice") is True, summary
assert summary.get("kinds",{}).get("room_change",0) >= 2, summary
evs = summary.get("events") or []
assert len({e["trial"] for e in evs}) >= 2, evs
assert all(e["from"]==29 and e["to"]==20 for e in evs), evs
# also require Mac rounds.jsonl mirror
rj=[json.loads(l) for l in Path("state/rounds.jsonl").read_text().splitlines() if l.strip()]
rc=[r for r in rj if r.get("kind")=="room_change" and r.get("from")==29 and r.get("to")==20]
assert len(rc) >= 2, rc
print("OK", summary, "rounds_jsonl_room_change", len(rc))
PY
