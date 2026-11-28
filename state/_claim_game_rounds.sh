#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
rows = [json.loads(l) for l in Path("state/rounds.jsonl").read_text().splitlines() if l.strip()]
gr = [r for r in rows if r.get("source") == "game.rounds" and r.get("api") == "game.rounds"]
assert gr, "no game.rounds rows"
trans = [r for r in gr if r.get("kind") in ("room_change", "teleport")]
assert len(trans) >= 1, gr[-3:]
kinds = {}
for r in gr:
    kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
same = len(trans) >= 2 and max(kinds.values()) >= 2
print("OK", "n", len(gr), "kinds", kinds, "same_kind_twice", same, "transitions", len(trans))
PY