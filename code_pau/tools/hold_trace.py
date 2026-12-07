#!/usr/bin/env python3
"""Hold trace: name the release site that ends a hold, and the state at the moment x stops changing.

The question, once, from one traced run: a window holds `d` for 95-99% of 45 s and the tracked record
travels 6-24 px, while the same `keydown` held 2.00 s alone travels 219 px (110 px/s). Five exits can end a
hold (`train_win.py`), and a sixth possibility is that nothing releases and the press is not applied at all
- a focus loss, or a record that is not the fighter being driven.

`NID_HOLD_TRACE=1` writes one JSONL line per event to `<run_dir>/hold_trace.jsonl`. This reads it back.

    python3 tools/hold_trace.py <file-or-run-dir>          # report
    python3 tools/hold_trace.py tools/fixtures/hold_trace_fixture.jsonl

THE COLUMNS, so nothing here can be misread:

    ev          "sample" (once per second) or "release" (before the keys come up)
    ts          epoch seconds, float
    iid         nidlinux instance id
    tag         episode tag, e.g. "g7i1r0"
    keys        the keysyms actually down (`_HELD`), e.g. ["d", "Right"]; [] means nothing is held
    me_x        the tracked record's x at that sample (the position the liveness floor is computed from)
    drawn_xc    the drawn yellow sprite's centroid x, every fifth sample, None when not grabbed
    focus_ok    True/False/None: is the game window the X input focus (`xdotool getwindowfocus`)?
    room        the room number read at that sample
    reason      (release lines only) one of: non-arena, accept, idle, window-end, episode-start

A STALL is 20+ consecutive samples with keys down and `me_x` unchanged (>= 3.6 s at the 5.5 Hz sample rate).
Each stall gets exactly one label:

    released:<site>   a release fired within 3 s before x stopped changing
    focus             the game window was not focused at some point inside the stall
    attribution       the drawn sprite moved >= 3 px while the record did not: the record is not our fighter
    never-applied     keys down, focus held, the drawn sprite frozen as well: the press did not reach the game
    unexplained       no drawn samples in the stall, so this file cannot say
"""
import json
import os
import subprocess
import sys
import time

TRACE = os.environ.get("NID_HOLD_TRACE", "").strip().lower() in ("1", "true", "yes")
STALL_SAMPLES = 20          # 20 consecutive frozen samples at ~5.5 Hz is 3.6 s of a 45 s window
SPRITE_MOVED_PX = 3.0       # the 3 px the identity rule already calls a move
SITES = ("non-arena", "accept", "idle", "window-end", "episode-start")
FIELDS = ("ev", "ts", "iid", "tag", "keys", "me_x", "drawn_xc", "focus_ok", "room", "reason")


# ---------------------------------------------------------------- writing (called from train_win.py)
def event(run_dir, **kv):
    """Append one trace line. Inert unless NID_HOLD_TRACE is on; never raises into the caller."""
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


# ---------------------------------------------------------------- reading
def read(path):
    """[(line number, event dict)]; bad lines are kept as {"_bad": line} so their count is visible."""
    out = []
    with open(path) as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                out.append((n, {"_bad": line}))
                continue
            out.append((n, e))
    return out


def _stalls(samples):
    """Consecutive runs of >= STALL_SAMPLES samples where keys are down and `me_x` does not change."""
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
    """One label per stall, from the trace alone (see the module docstring)."""
    t0 = stall[0].get("ts")
    for r in releases:
        if r.get("ts") is not None and t0 is not None and 0 <= t0 - r["ts"] <= 3.0:
            return "released:%s" % r.get("reason")
    if any(s.get("focus_ok") is False for s in stall):
        return "focus"
    draws = [s.get("drawn_xc") for s in stall if s.get("drawn_xc") is not None]
    if len(draws) >= 2:
        return "attribution" if (max(draws) - min(draws)) >= SPRITE_MOVED_PX else "never-applied"
    if draws:
        return "never-applied"
    return "unexplained"


def analyse(events):
    """Pure: events in, per-episode stalls + per-site counts out. No printing, so it can be tested."""
    per = {}
    bad = 0
    for _n, e in events:
        if "_bad" in e:
            bad += 1
            continue
        per.setdefault(e.get("tag") or ("iid:%s" % e.get("iid")), []).append(e)
    eps = []
    for tag in per:
        evs = [e for e in per[tag] if "ts" in e]
        samples = sorted([e for e in evs if e.get("ev") == "sample"],
                         key=lambda e: e.get("ts") or 0)
        releases = sorted([e for e in evs if e.get("ev") == "release"],
                          key=lambda e: e.get("ts") or 0)
        counts = {}
        for r in releases:
            counts[r.get("reason")] = counts.get(r.get("reason"), 0) + 1
        items = []
        for st in _stalls(samples):
            lab = classify(st, releases)
            draws = [s.get("drawn_xc") for s in st if s.get("drawn_xc") is not None]
            items.append({
                "label": lab,
                "from": st[0].get("ts"),
                "to": st[-1].get("ts"),
                "samples": len(st),
                "keys": st[0].get("keys") or [],
                "me_x": st[0].get("me_x"),
                "focus_ok": st[0].get("focus_ok"),
                "focus_lost": sum(1 for s in st if s.get("focus_ok") is False),
                "drawn_first": draws[0] if draws else None,
                "drawn_span": (round(max(draws) - min(draws), 1) if len(draws) >= 2 else None),
                "drawn_n": len(draws),
            })
        eps.append({"tag": tag, "samples": len(samples), "releases": counts,
                    "released": len(releases), "stalls": items})
    sites = {}
    for e in eps:
        for it in e["stalls"]:
            sites[it["label"]] = sites.get(it["label"], 0) + 1
    return {"episodes": eps, "sites": sites, "bad_lines": bad,
            "samples": sum(e["samples"] for e in eps),
            "releases": sum(e["released"] for e in eps)}


def render(a, source=""):
    """The report as text: one command, no further analysis needed."""
    out = ["hold trace: %s" % (source or "(events)"),
           "  %d sample lines, %d release lines, %d unparseable lines"
           % (a["samples"], a["releases"], a["bad_lines"]),
           "  columns: %s" % ", ".join(FIELDS),
           "  (drawn_xc is every fifth sample; None means it was not grabbed)"]
    for e in a["episodes"]:
        out.append("")
        out.append("== %s: %d samples, %d releases %s"
                   % (e["tag"], e["samples"], e["released"],
                      e["releases"] if e["releases"] else ""))
        if not e["stalls"]:
            out.append("   no stall (%d+ samples with keys down and me_x unchanged)" % STALL_SAMPLES)
            continue
        for it in e["stalls"]:
            out.append("   stall %dsamp keys=%s me_x=%s  -> %s"
                       % (it["samples"], ",".join(it["keys"]), it["me_x"], it["label"]))
            out.append("      at the freeze: focus_ok=%s (lost in %d of %d samples), "
                       "drawn_xc=%s, drawn moved %s px over %d samples"
                       % (it["focus_ok"], it["focus_lost"], it["samples"], it["drawn_first"],
                          it["drawn_span"], it["drawn_n"]))
    out.append("")
    out.append("== stalls by site")
    for lab, n in sorted(a["sites"].items()):
        if not lab.startswith("released:"):
            out.append("   %-22s %d" % (lab, n))
    for s in SITES:
        out.append("   %-22s %d" % ("released:" + s, a["sites"].get("released:" + s, 0)))
    if not a["sites"]:
        out.append("   none - the trace contains no stall")
    return "\n".join(out)


def report(target):
    """Report on a trace file, or on `<run_dir>/hold_trace.jsonl`."""
    path = target
    if os.path.isdir(target):
        path = os.path.join(target, "hold_trace.jsonl")
    if not os.path.exists(path):
        print("no trace file at %s (was the run started with NID_HOLD_TRACE=1?)" % path)
        return 1
    a = analyse(read(path))
    print(render(a, path))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(report(sys.argv[-1]))
