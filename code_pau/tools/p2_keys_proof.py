#!/usr/bin/env python3
"""P2 (orange) keys: find and prove the jump key through the live state, p2_y only.

Cut-down of critic plan step 2 (2026-11-27T21:12Z): no screenshots, no animation
forensics. A jump is vertical and the arena camera does not move in y, so a P2 jump
shows as p2_y leaving the ground; the witness is p2_y alone.

Modes
  scan  : test a candidate keysym list, print p2_y / p1_y response for each.
  prove : idle control window, then one key (P2 JUMP_KEY env, default Up) -> json.

What it does NOT do: no reward, no training, no park-dose, no TRAINING entry.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau"))
os.environ.setdefault("NIDFARM", "/home/ruggsea/nf-p/pau86")
os.environ.setdefault("NID_DISPLAY_BASE", "88")
import nidlinux as n       # noqa: E402
import nidstate as s       # noqa: E402
from tools import entry_health as eh   # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = os.environ.get("NIDRUN", "/home/ruggsea/nf-p/pau86/results/runs")
RUN_MOVED = 10.0           # px of p2_y travel that counts as a jump

# Candidate P2 action keys. P2 walks on arrows; the jump is one of the keys near them
# or the key the game's own 2P layout uses.
SCAN_KEYS = [
    "Up", "Down", "Left", "Right",
    "slash", "period", "comma", "semicolon", "apostrophe", "bracketleft", "bracketright",
    "z", "x", "c", "v", "b", "n", "m", "g", "f", "w", "s", "space",
    "KP_8", "KP_5", "KP_2", "KP_0", "KP_Add", "KP_Enter",
]


def tracked_pid():
    pid = n._game_pid(IID)
    if not pid or not n.ping(pid):
        return None
    return pid


def sample(pid, secs, step=0.02):
    out, t0 = [], time.time()
    while time.time() - t0 < secs:
        st = n.state(pid)
        if st and (st.flags & n.FLAG_P1) and (st.flags & n.FLAG_P2):
            out.append((st.p2_y, st.p1_y))
        time.sleep(step)
    return out


def yrange(rows, k):
    vals = [r[k] for r in rows]
    return [min(vals), max(vals)] if vals else [None, None]


def test_key(pid, keysym, hold=0.12, idle=0.9, after=1.3):
    """Idle window, then press; return p2_y/p1_y ranges for each window."""
    idle_rows = sample(pid, idle)
    n.key(IID, keysym, hold=hold)
    press_rows = sample(pid, after)
    return {
        "key": keysym,
        "idle_p2_y": yrange(idle_rows, 0),
        "press_p2_y": yrange(press_rows, 0),
        "press_p1_y": yrange(press_rows, 1),
        "idle_p2_range": round(yrange(idle_rows, 0)[1] - yrange(idle_rows, 0)[0], 1),
        "press_p2_range": round(yrange(press_rows, 0)[1] - yrange(press_rows, 0)[0], 1),
        "press_p1_range": round(yrange(press_rows, 1)[1] - yrange(press_rows, 1)[0], 1),
    }


def find_and_track(pid):
    fp = s.find_players_by_input(IID, hold=0.45)
    if not fp or not fp.get("P1") or not fp.get("P2"):
        return None
    tick = s.find_tick(pid) or 0
    try:
        n.untrack(pid)
    except Exception:
        pass
    n.track(pid, p1=fp["P1"], p2=fp["P2"], tick=tick)
    time.sleep(0.3)
    return fp


def scan():
    if not eh.ensure_entry(IID):
        print("entry failed", flush=True)
        return
    pid = tracked_pid()
    if not find_and_track(pid):
        print("could not bind P1/P2 by input", flush=True)
        return
    for k in SCAN_KEYS:
        rows = test_key(pid, k)
        rows["jump?"] = rows["press_p2_range"] >= RUN_MOVED
        print(json.dumps(rows), flush=True)
        time.sleep(0.3)


def prove():
    key = os.environ.get("P2_JUMP_KEY", "Up")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    entered = bool(eh.ensure_entry(IID))
    pid = tracked_pid()
    fp = find_and_track(pid) if pid else None
    if not entered or not pid or not fp:
        print(json.dumps({"stamp": stamp, "entered": entered, "tracked": bool(fp)}))
        return
    res = test_key(pid, key, idle=1.0, after=1.3)
    res.update({
        "stamp": stamp,
        "entered": entered,
        "pid": pid,
        "instance": IID,
        "p1_addr": "0x%x" % fp["P1"],
        "p2_addr": "0x%x" % fp["P2"],
        "p2_y_moved": res["press_p2_range"] >= RUN_MOVED,
        "idle_still": res["idle_p2_range"] < RUN_MOVED,
        "key": key,
    })
    path = os.path.join(RUN, "p2_keys_proof_%s.json" % stamp)
    os.makedirs(RUN, exist_ok=True)
    json.dump(res, open(path, "w"), indent=1)
    print(json.dumps(res))
    print("wrote", path)


if __name__ == "__main__":
    (scan if (len(sys.argv) > 1 and sys.argv[1] == "scan") else prove)()