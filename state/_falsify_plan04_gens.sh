#!/bin/bash
set -e
python3 - <<'PY'
from pathlib import Path
import re


def holds(path):
    if not path.exists():
        return False
    chunk = path.read_text().split("=== RESTART3", 1)[-1]
    lines = re.findall(r"^== gen (\d+) best .+$", chunk, re.M)
    return lines == ["0", "1", "2"] and chunk.count("run records ->") == 1


primary = Path("results/runs/plan04_gens.log")
bak = Path("results/runs/plan04_gens.RESTART3.bak")
raise SystemExit(1 if (holds(primary) or holds(bak)) else 0)
PY
