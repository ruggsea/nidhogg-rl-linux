#!/usr/bin/env python3
"""Judge one R2 row against docs/PREREG-OPTION2-ADVANCE.md, without the probe's own judge.

Why this exists: the row is produced by the engineer's `produced_win_probe.py`, and a result cannot be
graded by the code that produced it. This applies §2 (is the row measured) and §3 (did the room walk out
of arena 29 in yellow's direction) from the text of the pre-registration, independently of
`judge_forward`/`measure_window`, and cross-checks the row's own arithmetic so a `measured: true` that
was computed from a different statistic than the one it prints is caught.

Since 2026-12-01T17:02Z a row may carry `samples_path`, a JSON of every kept sample
`[t_rel_s, room, tick]` (engineer's answer to my 17:10Z ask). When that file is present and readable the
gaps, the sample count and the tick advance are RECOMPUTED from it, and the row's own numbers are only
cross-checked; the verdict then rests on the file. When it is absent the verdict is marked `from_row`,
which is weaker and must be said so.

The tick check here splits the window into four EQUAL chunks; the probe's `tick_ok` splits by
`range(0, n, n // 4)`, which makes a trailing one-sample chunk whenever `n % 4 != 0` and then fails it
unconditionally, so `measured` on the farm can be false for a clean row (row 29, 2026-12-01T17:21Z).

Usage:
    python3 tools/critic_judge.py --runs results/runs/r2_20261201T1120Z/runs.jsonl --tag goal_yellowarrow
    python3 tools/critic_judge.py --runs /tmp/r2all.jsonl --attempt 29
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


def recompute(samples_path: str) -> dict | None:
    """§2 recomputed from the row's own samples file: gaps, count, and tick advance per quarter."""
    try:
        d = json.load(open(samples_path))
        S = d["samples"]
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
    t = [s[0] for s in S]
    rooms = [s[1] for s in S]
    ticks = [s[2] for s in S]
    gaps = sorted((t[i] - t[i - 1]) * 1000.0 for i in range(1, len(t))) or [0.0]
    q = max(1, len(ticks) // 4)
    chunks = [ticks[i:i + q] for i in range(0, len(ticks), q)]
    return {"n": len(S), "wall_s": round(t[-1] - t[0], 2) if t else 0.0,
            "max_gap_ms": round(gaps[-1], 1), "p95_gap_ms": round(gaps[min(len(gaps) - 1, int(.95 * len(gaps)))], 1),
            "rooms": sorted({r for r in rooms if r is not None}),
            "tick_distinct": len(set(ticks)),
            "tick_quarters": [len(set(c)) for c in chunks],
            "tick_ok": all(len(set(c)) >= 2 for c in chunks if len(c) >= 2),
            "dropped_reads": d.get("dropped_reads"),
            "pid": d.get("pid"), "t0": d.get("t0")}


def measured(row: dict, rec: dict | None = None) -> dict:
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
        # kept as a note, not a verdict, when the samples file can re-decide: the probe's own
        # tick_ok makes a trailing one-sample chunk whenever n % 4 != 0 (row 29, 17:21Z)
        why.append(f"ROW tick not ok: {tick.get('reason')}")
    if not row.get("room_seq"):
        why.append("no room_seq stored: nothing to judge")
    out = {"measured": not why, "why": why}
    if rec is None:
        if win.get("measured") is False and not why:
            out["why"].append("the row's window says not measured")
        out["measured"] = not out["why"]        # the append above must change the verdict
        out["basis"] = "from_row"
        return out
    if "error" in rec:
        out["why"].append(f"samples file unreadable ({rec['error']}): decided from the row")
        out["basis"] = "from_row"
        return out
    out["basis"] = "from_file"
    # the file re-decides the tick, so drop the row's own tick complaint (kept above as a note)
    out["why"] = [w for w in out["why"] if not w.startswith("ROW tick")]
    out["row_tick_note"] = [w for w in why if w.startswith("ROW tick")]
    out["recomputed"] = rec
    for name, got, want, cmp_ in (("n_window", rec["n"], n, "ge"),
                                  ("max_gap_ms", rec["max_gap_ms"], GAP_MS, "le")):
        bad = got < want if cmp_ == "ge" else got > want
        if bad:
            out["why"].append(f"file says {name} = {got}, bar is {cmp_} {want}")
    if isinstance(mx, (int, float)) and abs(rec["max_gap_ms"] - mx) > 0.25:
        out["why"].append(f"file max gap {rec['max_gap_ms']} ms but the row prints {mx} ms")
    if rec["pid"] and row.get("pid") and rec["pid"] != row["pid"]:
        out["why"].append(f"file pid {rec['pid']} is not the row's pid {row.get('pid')}")
    if not rec["tick_ok"]:
        out["why"].append(f"file: tick did not advance in every quarter {rec['tick_quarters']}")
    out["measured"] = not out["why"]
    return out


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
        rec = recompute(r["samples_path"]) if r.get("samples_path") else None
        m = measured(r, rec)
        j = judge_sequence(r.get("room_seq") or [])
        verdict = "ADVANCE" if (m["measured"] and j["advance"]) else (
            "NOT-ADVANCE" if m["measured"] else "NOT-MEASURED")
        print(f"tag={r.get('tag')} attempt={r.get('attempt')} t_start={r.get('t_start')}")
        print(f"  measured: {m['measured']}  [{m['basis']}]  {('; '.join(m['why'])) if m['why'] else ''}")
        if m.get("row_tick_note"):
            print(f"  note: {m['row_tick_note'][0]}")
        if m.get("recomputed"):
            rc = m["recomputed"]
            print(f"  file: n={rc['n']} wall={rc['wall_s']}s max_gap={rc['max_gap_ms']}ms "
                  f"p95={rc['p95_gap_ms']}ms rooms={rc['rooms']} ticks={rc['tick_distinct']} "
                  f"quarters={rc['tick_quarters']} tick_ok={rc['tick_ok']}")
        print(f"  sequence: {j.get('raw')}  {('; '.join(j['why'])) if j['why'] else ''}")
        print(f"  VERDICT: {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
