#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("/home/ruggsea/nf-p/pau86/selfplay_signcheck2.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = rows[-1]
assert s.get("verdict") == "PASS", s
assert s.get("P2") == 1.0 and s.get("P1") == -1.0, s
assert s.get("delta", {}).get("orange") == 1 and s.get("delta", {}).get("yellow") == 0, s
assert s.get("kind") == "round", s
print("OK", s)
PY
