#!/bin/bash
set -e
python3 - <<'PY'
import json
from pathlib import Path
p = Path("results/runs/plan08_wsp.json")
assert p.exists(), p
d = json.loads(p.read_text())
assert "layer_dump" in d and d["layer_dump"], d
assert "reasoning" in d and len(d["reasoning"]) > 40, d
assert d.get("base_eval") and d.get("edit_eval"), d
assert (d["base_eval"].get("rounds_total") or 0) >= 1
assert (d["edit_eval"].get("rounds_total") or 0) >= 1
assert d.get("winner") in ("edited", "base", "tie"), d
print("OK", {
    "winner": d["winner"],
    "base_wr": d["base_eval"].get("win_rate"),
    "edit_wr": d["edit_eval"].get("win_rate"),
    "base_n": d["base_eval"].get("rounds_total"),
    "edit_n": d["edit_eval"].get("rounds_total"),
    "b2_nnz": d["layer_dump"].get("b2", {}).get("nnz"),
})
PY
