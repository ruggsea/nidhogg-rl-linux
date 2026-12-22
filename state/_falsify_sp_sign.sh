#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("/home/ruggsea/nf-p/pau86/selfplay_signcheck2.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
s = rows[-1]
holds = (s.get("verdict")=="PASS" and s.get("P2")==1.0 and s.get("P1")==-1.0
         and s.get("delta",{}).get("orange")==1 and s.get("delta",{}).get("yellow")==0
         and s.get("kind")=="round")
raise SystemExit(1 if holds else 0)
PY
