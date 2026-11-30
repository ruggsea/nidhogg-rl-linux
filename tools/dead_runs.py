#!/usr/bin/env python3
"""Audit results/runs/*/ : rows, size, whether the run's pid is alive, whether its log has the
wrapper's exit line, whether any generation completed, and the last meaningful log line.

    python3 tools/dead_runs.py [--dirs]

Read-only. No deletes. Used for the no-idle cleanup chore (item 4) so the dead-run list is
produced from the files rather than from memory.
"""
import glob
import os
import re
import subprocess
import sys

def humansize(path):
    out = subprocess.run(["du", "-sh", path], capture_output=True, text=True).stdout
    return out.split()[0] if out else "?"


def main():
    if not os.path.isdir("results/runs"):
        sys.exit("run me from the repo root (code_pau)")
    logs = sorted(glob.glob("results/runs/*.log"))
    print(f"{'run':30s} {'rows':>4s} {'size':>7s} {'alive':>5s} {'exit':>7s} {'gen':>3s}  reason")
    for d in sorted(glob.glob("results/runs/*/")):
        d = d.rstrip("/")
        n = os.path.basename(d)
        pid = int(n.split("-p")[-1])
        ep = os.path.join(d, "episodes.jsonl")
        rows = sum(1 for _ in open(ep)) if os.path.exists(ep) else 0
        size = humansize(d)
        alive = subprocess.run(["kill", "-0", str(pid)]).returncode == 0
        ts = n.split("-p")[0].replace("-", "T", 1)
        cand = ([l for l in logs if ts in l]
                or [l for l in logs if ts[:13] in os.path.basename(l)])
        log = cand[0] if cand else ""
        txt = open(log, errors="replace").read() if log else ""
        m = re.search(r"run_exit rc=(-?\d+)", txt)
        gen = len(re.findall(r"== gen ", txt))
        lines = [l.strip() for l in txt.splitlines()
                 if l.strip() and not re.search(r"raw=|t= *[0-9]", l)]
        reason = lines[-1][:95] if lines else "(no log)"
        print(f"{n:30s} {rows:4d} {size:>7s} {str(alive):>5s} {('rc=' + m.group(1)) if m else 'none':>7s} "
              f"{gen:3d}  {reason}")


if __name__ == "__main__":
    sys.exit(main())
