#!/usr/bin/env python3
"""Judge one R2 row against docs/PREREG-OPTION2-ADVANCE.md, without the probe's own judge.

Why this exists: the row is produced by the engineer's `produced_win_probe.py`, and a result cannot be
graded by the code that produced it. This applies §2 (is the row measured) and §3 (did the room walk out
of arena 29 in yellow's direction) from the text of the pre-registration, independently of
`judge_forward`/`measure_window`, and cross-checks the row's own arithmetic so a `measured: true` that
was computed from a different statistic than the one it prints is caught.

Limits, stated so the verdict is not read as stronger than it is: a row stores the folded room sequence
and the window's gap statistics, not the raw (time, room) pairs, so the gaps are CHECKED FOR
CONSISTENCY here, not recomputed. Ask for raw sample times in the row before a verdict is load-bearing.

Usage:
    python3 tools/critic_judge.py --runs results/runs/r2_20261201T1120Z/runs.jsonl --tag goal_yellowarrow
    python3 tools/critic_judge.py --runs /tmp/live.jsonl --attempt 25
    python3 tools/critic_judge.py --stdin < row.json
"""
from __future__ import annotations

import argparse
import json
import sys

ARENA = 29
GAP_MS = 100.0
MIN_SAMPLES = 60
# yellow's direction out of arena 29 (§1): 29->30, then 31 or 32, then 20 (stats screen)
OK_AFTER_29 = {30}
OK_AFTER_30 = {31, 20}
OK_AFTER_31 = {32, 20}
OK_AFTER_32 = {20}


def measured(row: dict) -> dict:
    """§2. Returns the verdict plus every reason it failed; a row that fails is not evidence."""
    win = row.get("window") or {}
    gap = row.get("gap_ms") or {}
    tick = row.get("tick") or {}
    why = []
    if row.get("sampler") != "state-file":
        why.append(f"sampler is {row.get('sampler')!r}, not 'state-file' (fallback clock is not a clock)")
    if not row.get("pid") or row.get("pid_end") not in (None, row.get("pid")):
        why.append("pid changed during the window")
    n = win.get("n_window")
    if not isinstance(n, int) or n < MIN_SAMPLES:
        why.append(f"{n} samples in the window, bar is {MIN_SAMPLES}")
    mx = win.get("max_gap_ms")
    if not isinstance(mx, (int, float)) or mx > GAP_MS:
        why.append(f"window max gap {mx} ms, bar is {GAP_MS} ms")
    # the row must not print one gap statistic and gate on another
    for key, val in (("max_gap_ms", mx), ("gap_ms.max", gap.get("max"))):
        if val is not None and mx is not None and val != mx:
            why.append(f"{key} is {val} but the window says {mx}")
    if not tick:
        why.append("no tick block: the clock was never validated")
    elif not tick.get("ok"):
        why.append(f"tick not ok: {tick.get('reason')}")
    if win.get("measured") is False and not why:
        why.append("the row's window says not measured")
    if not row.get("room_seq"):
        why.append("no room_seq stored: nothing to judge")
    return {"measured": not why, "why": why}


def judge_sequence(seq: list) -> dict:
    """§3, on the raw distinct-value sequence. No gating: a value held once is still a step."""
    vals = []
    for item in seq or []:
        if item.get("room") is None:
            return {"advance": False, "why": ["a null read is in the sequence: the room was not read"]}
        if not vals or vals[-1] != item["room"]:
            vals.append(item["room"])
    holds = [int(i.get("n") or 0) for i in seq or []]
    if len(vals) < 2:
        return {"advance": False, "raw": vals, "why": [f"no distinct change in the window ({vals})"]}
    why = []
    if vals[0] != ARENA:
        why.append(f"first value is {vals[0]}, not {ARENA}")
    if vals[1] not in OK_AFTER_29:
        why.append(f"first change is {vals[0]}->{vals[1]}, not out of the arena")
    if ARENA in vals[1:]:
        why.append(f"the room returns to {ARENA}: {vals}")
    for a, b in zip(vals[1:], vals[2:]):
        allowed = {30: OK_AFTER_30, 31: OK_AFTER_31, 32: OK_AFTER_32}.get(a)
        if allowed and b not in allowed:
            why.append(f"{a}->{b} is not yellow's direction")
    if holds and holds[-1] < 3:
        why.append(f"final value held {holds[-1]} samples, bar is 3")
    return {"advance": not why, "raw": vals, "why": why}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs")
    ap.add_argument("--tag")
    ap.add_argument("--attempt", type=int)
    ap.add_argument("--stdin", action="store_true")
    a = ap.parse_args()
    if a.stdin:
        rows = [json.load(sys.stdin)]
    else:
        rows = [json.loads(l) for l in open(a.runs) if l.strip()]
    if a.tag:
        rows = [r for r in rows if r.get("tag") == a.tag]
    if a.attempt is not None:
        rows = [r for r in rows if r.get("attempt") == a.attempt]
    if not rows:
        print("no row matched")
        return 2
    for r in rows:
        m = measured(r)
        j = judge_sequence(r.get("room_seq") or [])
        verdict = "ADVANCE" if (m["measured"] and j["advance"]) else (
            "NOT-ADVANCE" if m["measured"] else "NOT-MEASURED")
        print(f"tag={r.get('tag')} attempt={r.get('attempt')} t_start={r.get('t_start')}")
        print(f"  measured: {m['measured']}  {('; '.join(m['why'])) if m['why'] else ''}")
        print(f"  sequence: {j.get('raw')}  {('; '.join(j['why'])) if j['why'] else ''}")
        print(f"  VERDICT: {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
