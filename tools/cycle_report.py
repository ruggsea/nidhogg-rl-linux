#!/usr/bin/env python3
"""One line per soak-loop cycle: what the run dir holds, against what the loop logged for it.

WHY (supervisor 2026-12-05T17:28Z). Between 14:44:10Z and 17:32:35Z the loop wrote 23 run dirs whose
only member was `meta.json`, one episode row in total, and nobody saw it for over two hours. The loop's
own `logs/loop_restarts.log` said `rc=3 rows=0` for every one of those cycles, and the run dir said what
existed; the two were never read together per cycle, and `meta.json` alone looks like a cycle that
merely failed late. This tool prints both, per cycle, with the file list, so a dir holding `meta.json`
alone is visible the same minute it happens. It is the record's instrument, not a verdict: it prints no
judgement, and the number that matters is `rows` (a cycle ending with rows=0 is not a generation).

Read-only: globs run dirs, reads `meta.json` and `episodes.jsonl`, parses `loop_restarts.log`.

On the farm:
    ~/nf-p/venv/bin/python3 cycle_report.py                      # last 20 cycles, aligned
    ~/nf-p/venv/bin/python3 cycle_report.py --markdown --n 10    # ticklog table rows
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re

START = re.compile(r"cycle (\d+) starting .*log=(\S+) at (\S+) mode")
END = re.compile(r"cycle (\d+) train_win rc=(-?\d+) rows=(\d+) at (\S+) log=(\S+)")


def loop_cycles(farm: str) -> dict:
    """log path -> dict(cycle, rc, rows, start, end), from the loop's own restarts log."""
    out: dict = {}
    path = os.path.join(farm, "logs", "loop_restarts.log")
    if not os.path.exists(path):
        return out
    for line in open(path, errors="replace"):
        m = START.search(line)
        if m:
            c, log, ts = m.group(1), m.group(2), m.group(3)
            rec = out.setdefault(log, {})
            rec.update(cycle=int(c), start=ts)
            continue
        m = END.search(line)
        if m:
            c, rc, rows, ts, log = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            rec = out.setdefault(log, {})
            rec.update(cycle=int(c), rc=int(rc), rows=int(rows), end=ts)
    return out


def compact(iso: str) -> str:
    """`2026-12-05T17:38:58Z` and the run dir's `20261205-173858` are the same instant, written differently."""
    return iso[:10].replace("-", "") + "-" + iso[11:19].replace(":", "")


def rows_of(path: str) -> int:
    if not os.path.exists(path):
        return 0
    with open(path, errors="replace") as fh:
        return sum(1 for line in fh if line.strip())


def validity_of(run_dir: str) -> str:
    """What the run dir says about itself: the stored validity, and the first row's if there is one."""
    v = meta = ""
    try:
        meta = json.load(open(os.path.join(run_dir, "meta.json"))).get("validity", "")
    except Exception:
        meta = "no-meta"
    ep = os.path.join(run_dir, "episodes.jsonl")
    if os.path.exists(ep) and rows_of(ep):
        try:
            v = json.loads(open(ep).readline()).get("validity", "")
        except Exception:
            v = "unreadable"
    return f"{meta}" + (f" row:{v}" if v else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--farm", default=os.path.expanduser("~/nf-p/pau86"))
    ap.add_argument("--n", type=int, default=20, help="how many of the newest run dirs")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()

    cycles = loop_cycles(a.farm)
    is_cycle = re.compile(r"^\d{8}-\d{6}-p\d+$").match      # a cycle dir; the tree also holds probes
    allruns = [p for p in glob.glob(os.path.join(a.farm, "results", "runs", "*"))
               if os.path.isdir(p) and is_cycle(os.path.basename(p))]
    dirs = sorted(allruns, key=os.path.basename, reverse=True)[: a.n]

    if a.markdown:
        print("| cycle | start (UTC) | end (UTC) | rc | rows | run dir | files | validity |")
        print("|---|---|---|---|---|---|---|---|")
    else:
        print(f"{'run dir':32s} {'cycle':>5s} {'start':>9s} {'end':>9s} {'rc':>3s} {'rows':>4s}  files / validity")

    for d in dirs:
        name = os.path.basename(d)
        stamp = name[:15]  # 20261205-173858
        files = sorted(os.listdir(d))
        rows = rows_of(os.path.join(d, "episodes.jsonl"))
        # the loop's line for this cycle: the run dir's stamp IS the cycle start, so the cycle is the
        # newest loop entry whose start is at or before that stamp (the loop logs start a second later).
        cands = [v for v in cycles.values() if compact(v.get("start", "Z" * 30)) <= stamp]
        cyc = max(cands, key=lambda v: v.get("start", "")) if cands else {}
        fl = ", ".join(files) if files else "(empty)"
        start = (cyc.get("start") or "")[11:19] or stamp[9:].replace("-", ":")
        end = (cyc.get("end") or "-")[11:19] or "-"
        if a.markdown:
            print(f"| {cyc.get('cycle','?')} | {start} | {end} | {cyc.get('rc','?')} | {rows} | "
                  f"`{name}` | {fl} | {validity_of(d)} |")
        else:
            print(f"{name:32s} {str(cyc.get('cycle','?')):>5s} {start:>9s} {end:>9s} "
                  f"{str(cyc.get('rc','?')):>3s} {rows:>4d}  {fl} | {validity_of(d)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
