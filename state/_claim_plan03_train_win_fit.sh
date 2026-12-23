#!/bin/bash
# Claim: train_win.py pays a round term on observed room_change; fitness moved.
set -e
python3 - <<'PY'
import json
from pathlib import Path
tw = Path("train_win.py").read_text()
assert "def room_change_round" in tw, "train_win.py missing room_change_round"
assert "def fitness_rounds" in tw, "train_win.py missing fitness_rounds"
assert "def fitness_delta_on_room_change" in tw, "train_win.py missing fitness_delta_on_room_change"
assert "ROOM_CHANGE" in tw or "room_change_round(prev_room" in tw, "train_win.py missing play() hook"
p = Path("state/plan03_train_win_fit.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = next(r for r in rows[::-1] if r.get("phase") == "summary")
assert s.get("source") == "train_win_room_change_hook", s
assert s.get("module") == "train_win.py", s
assert s.get("fitness_delta") not in (0, None) and s["fitness_before"] != s["fitness_after"], s
tr = s.get("transitions") or []
assert tr and tr[0].get("kind") == "room_change", tr
assert tr[0].get("from") == 29 and tr[0].get("to") == 20, tr
assert tr[0].get("source") == "train_win.room_change_round", tr
assert s.get("coeffs", {}).get("ROUND_LOSS") == 30.0 and s.get("coeffs", {}).get("ROUND_WIN") == 60.0, s
print("OK", {k: s[k] for k in ("fitness_before", "fitness_after", "fitness_delta", "transitions", "coeffs", "source")})
PY
