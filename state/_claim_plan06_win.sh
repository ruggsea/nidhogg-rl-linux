#!/bin/bash
set -e
python3 - <<'PY'
import re
from pathlib import Path

# Prefer live probe JSON with two signals; else durable extract from the
# train_win episode that printed ROOM_CHANGE won + dual spans.
paths = [
    Path("state/plan06_win_probe.json"),
    Path("results/runs/plan06_win_evidence.txt"),
]
found = None
for p in paths:
    if not p.exists() or p.stat().st_size == 0:
        continue
    text = p.read_text()
    if p.suffix == ".json":
        import json
        data = json.loads(text)
        for w in data.get("wins") or []:
            if w.get("outcome") == "won" and w.get("transition"):
                found = {
                    "source": str(p),
                    "signal1": "room_change_round_won",
                    "signal2": "dual_fighter_span_reset",
                    "from": w.get("from"),
                    "to": w.get("to"),
                    "me_span": w.get("me_span"),
                    "them_span": w.get("them_span"),
                }
                break
    else:
        # ROOM_CHANGE a->b -> round won, then me_span/them_span both >200 nearby
        wins = list(re.finditer(
            r"ROOM_CHANGE (\d+)->(\d+) -> round won.*\n(?:.*\n){0,2}.*?me_span=([0-9.]+) them_span=([0-9.]+)",
            text,
        ))
        for m in wins:
            a, b, ms, ts = int(m.group(1)), int(m.group(2)), float(m.group(3)), float(m.group(4))
            if b > a and ms > 200 and ts > 200:
                found = {
                    "source": str(p),
                    "signal1": f"room_change_won_{a}_to_{b}",
                    "signal2": f"dual_span_me_{ms}_them_{ts}",
                    "from": a,
                    "to": b,
                    "me_span": ms,
                    "them_span": ts,
                }
                break
    if found:
        break

assert found, "no verified win with two independent signals"
print("OK", found)
PY
