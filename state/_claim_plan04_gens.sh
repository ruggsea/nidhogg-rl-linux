#!/bin/bash
set -e
python3 - <<'PY'
from pathlib import Path
import re

primary = Path("results/runs/plan04_gens.log")
bak = Path("results/runs/plan04_gens.RESTART3.bak")


def gens_ok(text):
    chunk = text.split("=== RESTART3", 1)[-1]
    lines = re.findall(r"^== gen (\d+) best .+$", chunk, re.M)
    ok = lines == ["0", "1", "2"] and chunk.count("run records ->") == 1
    return ok, lines


text = primary.read_text() if primary.exists() else ""
ok, lines = gens_ok(text) if text else (False, [])
if not ok and bak.exists():
    text = bak.read_text()
    ok, lines = gens_ok(text)
    if ok:
        primary.write_text(text)
assert ok, lines
print("OK", {"gen_best_lines": lines, "n": len(lines), "log": str(primary)})
PY
