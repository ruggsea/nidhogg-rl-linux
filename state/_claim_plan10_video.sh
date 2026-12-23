#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan10_video.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert d.get("pass") is True, d
covers = set(d.get("covers") or [])
assert covers >= {"failures", "fixes", "training", "result"}, covers
vid = Path(d.get("video") or "")
assert vid.exists() and vid.stat().st_size > 10000, (vid, vid.stat().st_size if vid.exists() else None)
done = Path(d.get("VIDEO_DONE") or "out/VIDEO_DONE")
assert done.exists() and "ok" in done.read_text().lower(), done
assert (d.get("frames") or 0) >= 100, d
print("OK", {"video": str(vid), "bytes": vid.stat().st_size, "scenes": d.get("scenes"), "covers": sorted(covers), "frames": d.get("frames")})
PY
