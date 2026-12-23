#!/bin/bash
# Falsifier: non-zero when B5 same_kind_twice claim HOLDS.
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("/home/ruggsea/nf-p/pau86/boundary_verify2.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = rows[-1]
holds = s.get("same_kind_twice") is True and s.get("kinds") == ["round", "round"]
raise SystemExit(1 if holds else 0)
PY
