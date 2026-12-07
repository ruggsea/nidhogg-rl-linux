#!/usr/bin/env python3
"""Hold trace: name the release site that ends a hold, and whether the record moved while keys were down.

The question this answers, once, from one traced run: a window holds `d` for 95-99% of 45 s and the
tracked record travels 6-24 px, while the same `keydown` held 2.00 s alone travels 219 px (110 px/s).
Four places can end a hold (`train_win.py`): the arena check, the READY accept, an idle decision, and
the end of the window. A fifth possibility is that nothing releases and the keystroke is simply not
applied - a focus loss, or a record that is not the fighter being driven.

`NID_HOLD_TRACE=1` writes one JSONL line per event to `<run_dir>/hold_trace.jsonl`:

    {"ev": "sample",  "me_x": 1238.0, "drawn_xc": 1112.0, "focus_ok": true, "keys": ["d", "Right"], ...}
    {"ev": "release", "reason": "idle", "me_x": 1238.0, ...}

`report <run_dir>` reads that file and prints, per episode: the count at each release site, and for
every stall (keys down, `me_x` frozen for 20+ consecutive samples) whether the drawn sprite moved during
it and whether the window had focus. The classification is deliberately one line, not a guess:

    released:<site>   a release fired at the start of the stall
    focus             the game window was not focused while the keys were down
    attribution       the drawn sprite moved >= 3 px while the record did not: the record is not our fighter
    never-applied     keys down, focus held, recorded sprite frozen too: the press did not reach the game
    unexplained       none of the above matched and the trace cannot say

Read-only over the file. The writer is inert unless NID_HOLD_TRACE=1.
"""
import json
import os
import subprocess
import sys
import time

TRACE = os.environ.get("NID_HOLD_TRACE", "").strip().lower() in ("1", "true", "yes")
STALL_SAMPLES = 20          # a stall is 20 consecutive samples with the record frozen (>= 3.6 s at 5.5 Hz)
SPRITE_MOVED_PX = 3.0       # the same 3 px the identity rule calls a move


def event(run_dir, **kv):
    """Append one trace line. Inert unless tracing is on; never raises into the caller."""
    if not TRACE or not run_dir:
        return
    kv.setdefault("ts", round(time.time(), 3))
    try:
        with open(os.path.join(run_dir, "hold_trace.jsonl"), "a") as f:
            f.write(json.dumps(kv) + "\n")
    except Exception:
        pass


def focus(iid, game_window, timeout=1.0):
    """(focused window id or None, focused == game_window). Deadline-guarded: xdotool can hang."""
    try:
        r = subprocess.run(["xdotool", "getwindowfocus"], capture_output=True,
                           text=True, timeout=timeout)
        w = (r.stdout or "").strip().splitlines()
        w = w[0].strip() if w else None
        if w is None or game_window is None:
            return w, None
        return w, int(w) == int(game_window)
    except Exception:
        return None, None


def _stalls(samples):
    """Consecutive runs of >= STALL_SAMPLES samples where keys are down and me_x does not change."""
    out, run = [], []
    for s in samples:
        keys = s.get("keys") or []
        x = s.get("me_x")
        if keys and x is not None and (not run or run[-1].get("me_x") == x):
            run.append(s)
            continue
        if len(run) >= STALL_SAMPLES:
            out.append(run)
        run = [s] if (keys and x is not None) else []
    if len(run) >= STALL_SAMPLES:
        out.append(run)
    return out


def classify(stall, releases):
    """One label per stall, from the trace alone."""
    t0, t1 = stall[0].get("ts"), stall[-1].get("ts")
    for r in releases:
        if r.get("ts") is not None and t0 is not None and 0 <= t0 - r["ts"] <= 3.0:
            return "released:%s" % r.get("reason")
    if any(s.get("focus_ok") is False for s in stall):
        return "focus"
    draws = [s.get("drawn_xc") for s in stall if s.get("drawn_xc") is not None]
    if len(draws) >= 2 and (max(draws) - min(draws)) >= SPRITE_MOVED_PX:
        return "attribution"
    if draws and (max(draws) - min(draws)) < SPRITE_MOVED_PX:
        return "never-applied"
    return "unexplained"


def report(run_dir):
    path = os.path.join(run_dir, "hold_trace.jsonl")
    if not os.path.exists(path):
        print("no hold_trace.jsonl in %s (was the run started with NID_HOLD_TRACE=1?)" % run_dir)
        return 1
    per = {}
    for line in open(path):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        per.setdefault(e.get("tag") or e.get("iid"), []).append(e)
    for tag in sorted(per, key=lambda k: str(k)):
        evs = per[tag]
        samples = [e for e in evs if e.get("ev") == "sample"]
        releases = [e for e in evs if e.get("ev") == "release"]
        counts = {}
        for r in releases:
            counts[r.get("reason")] = counts.get(r.get("reason"), 0) + 1
        print("== %s: %d samples, %d releases %s" % (tag, len(samples), len(releases), counts))
        st = _stalls(samples)
        if not st:
            print("   no stall (>= %d samples with keys down and the record frozen)" % STALL_SAMPLES)
            continue
        labels = {}
        for s in st:
            lab = classify(s, releases)
            labels[lab] = labels.get(lab, 0) + 1
            print("   stall t=%.1f-%.1f %d samples keys=%s -> %s"
                  % (s[0].get("ts", 0) % 1000, s[-1].get("ts", 0) % 1000, len(s),
                     ",".join(s[0].get("keys") or []), lab))
        print("   verdict: %s" % ", ".join("%s x%d" % (k, v) for k, v in sorted(labels.items())))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(report(sys.argv[-1]))
