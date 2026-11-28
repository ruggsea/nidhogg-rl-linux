#!/bin/bash
# Falsifier: non-zero when B5 SelfPlayEnv episode claim HOLDS.
set -e
python3 - <<'PY'
import json
from pathlib import Path
rows = [json.loads(l) for l in Path("/home/ruggsea/nf-p/pau86/b5_episode2.jsonl").read_text().splitlines() if l.strip()]
done = next((r for r in reversed(rows) if r.get("phase")=="done"), None)
summary = next((r for r in reversed(rows) if r.get("phase")=="summary"), None)
rs = (done or {}).get("rs") or {}
holds = (
  done is not None
  and done.get("rewards")==[-1.0, 1.0]
  and done.get("outcome")=="P2"
  and rs.get("kind")=="round"
  and rs.get("boundary")=="interim_B5"
  and rs.get("winner")=="orange"
  and summary is not None
  and summary.get("verdict")=="PASS"
)
raise SystemExit(1 if holds else 0)
PY
