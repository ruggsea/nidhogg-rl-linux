#!/bin/bash
# Verify B5 boundary evidence on pau86.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("/home/ruggsea/nf-p/pau86/boundary_verify2.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = rows[-1]
assert s.get("same_kind_twice") is True, s
assert s.get("kinds") == ["round", "round"], s
print("OK", s)
PY
