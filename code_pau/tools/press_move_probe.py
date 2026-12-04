#!/usr/bin/env python3
"""Does a synthetic key press move a fighter? One table, with the elapsed time per press.

Written for the orchestrator's 2026-12-04T23:58Z finding: three runs in a row died in the acquire
stage's identity test. This separates the worlds that look identical in a log:
  (a) the game is not in a match at all  -> no cross-type pair at a fighting height, no movement;
  (b) the window is not focused          -> xdotool keys go nowhere but spy keys still arrive;
  (c) the key is wrong for this launch   -> one channel's press moves one record, the other nothing.

Read-only except for key presses INSIDE an arena (never D/A when the room counter is outside
nidmem.ARENA_ROOMS: in a menu those keys are sliders and the language selector).

  press_move_probe.py                 # measure the current state, press only if it is an arena
  press_move_probe.py --enter 3       # first press Return up to 3 times, room-checked, to reach one
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))          # .../code_pau/tools
_ROOT = os.path.dirname(_HERE)                              # .../code_pau, where nidlinux lives
for _p in (_ROOT, os.path.dirname(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import nidlinux as n                                       # noqa: E402
from nidmem import ARENA_ROOMS                             # noqa: E402
from tools.enter_live import census                        # noqa: E402
from tools.p1_impact_probe import fields                   # noqa: E402

DRIVE_KEYS = ["d", "a", "Right", "Left", "g", "f"]


def _stdout(cp):
    """_xdo(..., text=True) hands back str; a non-text call hands back bytes."""
    if cp is None or getattr(cp, "stdout", None) is None:
        return "?"
    out = cp.stdout
    return (out.decode(errors="replace") if isinstance(out, bytes) else out).strip()


def cross_pair(recs):
    """The closest cross-type pair in the census, IGNORING height.

    The measurement must be able to ask "would a press move these two?" even when the answer is
    expected to be no. fast_state.pick_pair refuses such a census on purpose; this probe is not the
    trainer and does not arm anything the trainer reads.
    """
    best = None
    for a in recs:
        for b in recs:
            if a["id"] == b["id"] or a["type"] == b["type"]:
                continue
            d = abs(a["x"] - b["x"]) + abs(a["y"] - b["y"])
            if best is None or d < best[0]:
                best = (d, a, b)
    return (best[1], best[2]) if best else (None, None)


def report(pid, focus_note=""):
    room = None
    try:
        from tools import fast_state as fs
        room = fs.room_now(pid)
    except Exception as exc:                                # noqa: BLE001
        print(f"  room read failed: {exc}")
    recs = census(pid)
    print(f"  census records={len(recs)}")
    print("    id       obj    x        y")
    for r in recs:
        print(f"    {r['id']:<8} {r['type']:<5} {r['x']:<8.1f} {r['y']:.1f}")
    me, them = cross_pair(recs)
    print(f"  closest cross-type pair (height rule off): "
          f"me={(me or {}).get('id')} obj{(me or {}).get('type')} "
          f"them={(them or {}).get('id')} obj{(them or {}).get('type')}  {focus_note}")
    return room, me, them


def measure(pid, me, them, keys, hold):
    """Press each key on both channels and read both records around each press.

    `read_direct` is not used here: it needs fast_state.arm, and this probe deliberately does not
    arm anything. fields() is the same read that arm uses (x at +0xEC, y at +0xF0), plus the id.
    """
    print(f"  hold={hold}s. chan xdo = xdotool key (needs focus), spy = XTEST from inside "
          f"the game process (needs no focus).")
    print("    key   chan  me_x -> after (d)      me_y -> (d)     them_x -> (d)     ms")
    for k in keys:
        for chan in ("xdo", "spy"):
            b_me, b_them = fields(pid, me["addr"]), fields(pid, them["addr"])
            if not b_me:
                print(f"    {k:<5} {chan}  record gone")
                continue
            t0 = time.time()
            try:
                if chan == "xdo":
                    n.key(0, k, hold=hold)
                else:
                    n.spy_key(pid, k, ms=int(hold * 1000))
                    time.sleep(hold + 0.1)
            except Exception as exc:                        # noqa: BLE001
                print(f"    {k:<5} {chan}  press failed: {exc}")
                continue
            ms = (time.time() - t0) * 1000.0
            a_me, a_them = fields(pid, me["addr"]), fields(pid, them["addr"])
            if not a_me:
                print(f"    {k:<5} {chan}  record gone after the press")
                continue
            print(f"    {k:<5} {chan}  {b_me['x']:6.1f} -> {a_me['x']:6.1f} "
                  f"({a_me['x'] - b_me['x']:+6.1f})  "
                  f"{b_me['y']:5.1f} -> {a_me['y']:5.1f} ({a_me['y'] - b_me['y']:+5.1f})  "
                  f"{b_them['x']:6.1f} -> {a_them['x']:6.1f} "
                  f"({a_them['x'] - b_them['x']:+6.1f})  {ms:6.0f}")
            time.sleep(0.6)          # let the game settle a step before the next press


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enter", type=int, default=0,
                    help="press Return up to N times, room-checked, before measuring")
    ap.add_argument("--hold", type=float, default=0.30)
    ap.add_argument("--keys", default=",".join(DRIVE_KEYS[:4]))
    args = ap.parse_args()

    # A MISSING xdotool LOOKS EXACTLY LIKE AN UNFOCUSED WINDOW. Measured 2026-12-04T23:2xZ: run from
    # a shell without `source env.sh`, `_xdo` cannot spawn `xdotool` (it lives in
    # ~/nf-p/nidroot/wrap-bin), every X call returns None, `n.window(0)` reports None and this probe
    # printed "NOT focused" against a game window that was in fact focused (getwindowfocus and the
    # window id were both 29360129 once PATH was right). Refuse to measure rather than report that.
    xdo = shutil.which("xdotool")
    if xdo is None:
        print("REFUSED: xdotool is not on PATH (source ~/nf-p/pau86/env.sh). Every X answer would "
              "read as None = 'the game is not focused', which is not a measurement.",
              file=sys.stderr)
        return 4
    print(f"xdotool: {xdo}")
    pid = n._game_pid(0)
    win = n.window(0)
    print(f"game pid={pid} window={win} display {os.environ.get('DISPLAY')}")
    geo = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True,
                         timeout=10, env=n._env(0))
    print(f":{os.environ.get('NID_DISPLAY_BASE') or '?'} answers getdisplaygeometry: "
          f"{geo.stdout.strip() or 'NOTHING (rc=%s)' % geo.returncode}")
    if not pid:
        print("no game process: nothing to measure")
        return 2
    fb = _stdout(n._xdo(["getwindowfocus"], 0, text=True))
    print(f"focus before _focus: {fb}  (the game window is {win}: "
          f"{'focused' if str(win) == fb else 'NOT focused'})")
    n._focus(0)
    fa = _stdout(n._xdo(["getwindowfocus"], 0, text=True))
    print(f"focus after  _focus: {fa}  ({'focused' if str(win) == fa else 'NOT focused'})")

    room, me, them = report(pid, f"win_focus={fa}")
    for i in range(args.enter):
        if room is not None and room in ARENA_ROOMS:
            break
        print(f"  --enter {i + 1}/{args.enter}: room={room} is not an arena; pressing Return")
        n.key(0, "Return", hold=0.0)
        time.sleep(2.5)
        room, me, them = report(pid, f"win_focus={fa}")
    if me is None or them is None:
        print("REFUSED: no cross-type pair in the census; nothing to press toward")
        return 1
    if room is None or room not in ARENA_ROOMS:
        print(f"REFUSED to press drive keys: room={room} is not an arena "
              f"({ARENA_ROOMS.start}..{ARENA_ROOMS.stop - 1}). In a menu D/A are sliders and the "
              f"language selector. Use --enter to reach an arena first.")
        return 1
    print(f"room={room} IS an arena: pressing now")
    measure(pid, me, them, [k for k in args.keys.split(",") if k], args.hold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
