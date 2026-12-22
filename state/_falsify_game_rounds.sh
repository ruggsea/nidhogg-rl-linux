#!/bin/bash
# Falsifier: rc=1 when game.rounds()-tagged claim holds (≥1 room_change, ≥2 rows same kind if n≥2).
set -e
python3 - <<'PY'
import json
from pathlib import Path
rows = [json.loads(l) for l in Path("state/rounds.jsonl").read_text().splitlines() if l.strip()]
gr = [r for r in rows if r.get("source") == "game.rounds" and r.get("api") == "game.rounds"]
trans = [r for r in gr if r.get("kind") in ("room_change", "teleport")]
holds = len(trans) >= 1
if len(trans) >= 2:
    kinds = {}
    for r in trans:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    holds = holds and max(kinds.values()) >= 2
raise SystemExit(1 if holds else 0)
PY