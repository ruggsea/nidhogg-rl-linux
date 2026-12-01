#!/usr/bin/env python3
"""R2: can this rig produce ONE stage advance out of arena 29, read as an event?

Implements `docs/PREREG-OPTION2-PRODUCED-WIN.md` and nothing else: the room index is the only
signal (`code_pau/tools/outcome_events.py:37` round_boundary semantics), sampled at 20 ms by
`round_tally_probe.Rooms`, so an advance is timestamped rather than guessed between frames.

  --mode idle  no keys at all (the control: zero advances must be seen)
  --mode play  the documented recipe, held for the whole window
  --mode chase P1 closes on P2 by the identified record and swings in range
  --mode win   close, swing, and run right as soon as the opponent's object changes
  --mode throw stay outside the opponent's reach and attack at range (sword throw, dive)
  --mode mirror the wrong-direction recipe (P2 keys only), for the direction control
  --mode keys  compare the two key channels (xdotool vs in-game spy) in the same round
  --mode ledge which key clears the wall the goal-line run is pinned against
  --mode enter READY -> stage select -> live match, parking on the pads then nudging
  --mode goal  run right and jump only when x stops advancing (clears the walls)
  --mode winrun fight at range, then run the goal the moment the opponent is gone

Reports: sample count and rate, every transition with from->to and its timestamp, whether keys
were held at that moment, the pid before/after, and a final frame. Never launches the game; it
requires a live instance and says so.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
os.environ.setdefault("NIDFARM", "/home/ruggsea/nf-p/pau86")
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                       # noqa: E402
import nidstate as s                       # noqa: E402
import nidmem_room as mr                   # noqa: E402
from tools.round_tally_probe import Rooms, transitions, read_room   # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
OUT = Path(os.environ.get("NID_R2_OUT", "/home/ruggsea/nf-p/pau86/results/runs/r2_produced_win"))
ARENA = range(26, 78)
YELLOW_PATH = {(29, 30), (30, 31), (31, 32), (32, 20)}
ORANGE_PATH = {(29, 28), (28, 27), (27, 26), (26, 20)}


def play_recipe(pid: int, seconds: float, held: dict) -> None:
    """P1 plays: walk toward the far side, attack on the way, jump over the fence on contact.
    The exact keys are the ones PROVEN.md gives for P1 (a/d, w/s, f attack, g jump)."""
    t0 = time.time()
    step = 0
    while time.time() - t0 < seconds:
        held["keys"] = "d"
        n.spy_keydown(pid, "d")
        time.sleep(1.0)
        held["keys"] = "f"
        n.spy_key(pid, "f", ms=80)
        time.sleep(0.25)
        step += 1
        if step % 3 == 0:                     # every third cycle: jump + a swing the other way
            held["keys"] = "g"
            n.spy_key(pid, "g", ms=80)
            time.sleep(0.3)
            held["keys"] = "a"
            n.spy_key(pid, "a", ms=400)
            time.sleep(0.2)
        n.spy_keyup(pid, "d")
        held["keys"] = ""
        time.sleep(0.2)


def identify(pid: int):
    """Ask which record our keys actually move, before steering by any record at all (the chase
    loop's first version drove the wrong one and P1 stayed at the arena's right edge).

    Reuses `rig_gate.identity`, the press-test already proven on this rig: one `d` press per
    plausible fighter record, 1.6 s settle, actor = the record that moved +x, cross-checked
    against the drawn yellow centroid. It does not launch anything.
    """
    from tools.rig_gate import identity as press_test
    from tools.p1_impact_probe import fields as _f
    from tools.rig_gate import plausible as _plaus
    # Shortest honest route first: a single candidate that a real 800 ms press moves is the actor,
    # by the same rule (a record our keys move), measured rather than named. The 0.30 s press of
    # rig_gate's test and even its 2.5 s `a` step have both read 0.0 on records an 800 ms press
    # moves by 80 px, so the long press is what this rig answers to.
    cands = _plaus(pid)
    if len(cands) == 1:
        c = cands[0]
        prev = (_f(pid, c["addr"]) or {}).get("x")
        for key, ms in (("d", 800), ("a", 800), ("a", 1600), ("d", 1600)):
            n.spy_key(pid, key, ms=ms)
            time.sleep(0.45)
            now = (_f(pid, c["addr"]) or {}).get("x")
            if prev is not None and now is not None and abs(now - prev) >= 5.0:
                print(f"IDENT actor={c['addr']:#x} id={c['id']} by_{key}_{ms}ms="
                      f"{now-prev:+.1f} (single candidate)", flush=True)
                return c["addr"], None
            prev = now
        print(f"IDENT NOT DRIVABLE: single candidate {c['addr']:#x} id={c['id']} answered no "
              f"press of d/a at 0.8/1.6 s", flush=True)
        return None, None
    # A fighter pinned against the right wall cannot answer `d` (L108), so step off the wall with a
    # 2.5 s `a` and measure who answered it: a record that moved >= 5 px left is the actor, by the
    # same press-test rule, just in the direction that is available.
    before = {c["addr"]: (_f(pid, c["addr"]) or {}).get("x") for c in _plaus(pid)}
    n.spy_keydown(pid, "a")
    time.sleep(2.5)
    n.spy_keyup(pid, "a")
    time.sleep(0.5)
    after = {a: (_f(pid, a) or {}).get("x") for a in before}
    moved = [(a, round(after[a] - before[a], 1)) for a in before
             if before[a] is not None and after[a] is not None and abs(after[a] - before[a]) >= 5.0]
    for a, dx in moved:
        print(f"  ident[a] {hex(a)} dx={dx}", flush=True)
    if len(moved) == 1:
        actor = next(c for c in _plaus(pid) if c["addr"] == moved[0][0])
        print(f"IDENT actor={actor['addr']:#x} id={actor['id']} by_a={moved[0][1]:+.1f}", flush=True)
        others = [c for c in _plaus(pid) if c["addr"] != actor["addr"]]
        opp = min(others, key=lambda c: abs(c["x"] - actor["x"])) if others else None
        print(f"IDENT opp={'none' if not opp else hex(opp['addr'])}", flush=True)
        return actor["addr"], (opp["addr"] if opp else None)
    actor, rows = press_test(pid)
    for c, dx, dy in rows:
        print(f"  ident type{c['type']}@{c['addr']:#x} id={c['id']} key_d={dx} drawn_yellow={dy}",
              flush=True)
    if not actor:
        actor = press_test_any(pid, "a", -1)
        if not actor:
            print("IDENT FAIL no record answered d or a", flush=True)
            return None, None
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    others = [c for c in plausible(pid) if c["addr"] != actor["addr"]]
    opp = min(others, key=lambda c: abs(c["x"] - actor["x"])) if others else None
    print(f"IDENT actor={actor['addr']:#x} id={actor['id']} opp="
          f"{'none' if not opp else hex(opp['addr'])}", flush=True)
    return actor["addr"], (opp["addr"] if opp else None)


def key_channel_test(pid: int) -> None:
    """Which key channel still reaches the game: xdotool on the display, or the in-game spy.

    Not a guess and not a preference: the first chase run moved the fighter (so keys work), the
    next press-test saw every record static (so that channel stopped working). This prints the
    delta per plausible record for both channels, in the same round, one press each.
    """
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    recs = plausible(pid)
    for rec in recs:
        print(f"rec type{rec['type']}@{rec['addr']:#x} id={rec['id']} x={rec['x']:.1f}", flush=True)
    for channel in ("xdotool", "spy"):
        before = {r["addr"]: (fields(pid, r["addr"]) or {}).get("x") for r in recs}
        if channel == "xdotool":
            n.key(0, "a", hold=0.30)
        else:
            n.spy_key(pid, "a", ms=300)
        time.sleep(1.4)
        after = {r["addr"]: (fields(pid, r["addr"]) or {}).get("x") for r in recs}
        deltas = {hex(a): (None if before[a] is None or after[a] is None
                           else round(after[a] - before[a], 1)) for a in before}
        print(f"channel={channel} dx_by_record={deltas}", flush=True)


def press_test_any(pid: int, key: str, want_sign: int):
    """The press-test, but with the direction given: actor = the record that moved the way the
    key should (rig_gate.identity only offers `d`, and a fighter pinned at the right wall cannot
    move further +x, which is exactly the state the first chase run left the game in)."""
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    rows = []
    for c in plausible(pid):
        f0 = fields(pid, c["addr"])
        n.key(0, key, hold=0.30)
        time.sleep(1.6)
        f1 = fields(pid, c["addr"])
        dx = round(f1["x"] - f0["x"], 1) if f0 and f1 else None
        rows.append((c, dx))
        print(f"  ident[{key}] type{c['type']}@{c['addr']:#x} id={c['id']} dx={dx}", flush=True)
    actor = next((r for r in rows if r[1] is not None and want_sign * r[1] >= 2.0), None)
    return actor[0] if actor else None


def chase_recipe(pid: int, seconds: float, held: dict, actor=None, opp=None) -> None:
    """P1 closes on P2 and swings: the only recipe that can give P1 the lead a kill gives.

    Positions come from the spy state file (`p1_x`, `p2_x`), never from pixels: the colour masks
    are what the recolour broke (L107) and are not needed here.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    down = None
    while time.time() - t0 < seconds:
        if actor is not None:                  # steered by the pressed-and-proven record
            f1 = fields(pid, actor)
            f2 = fields(pid, opp) if opp else None
            if not f1 or (opp and not f2):
                time.sleep(0.1)
                continue
            dx = (f2["x"] - f1["x"]) if f2 else 0.0
        else:
            st = n.state(pid)
            if st is None:
                time.sleep(0.1)
                continue
            dx = st.p2_x - st.p1_x
        want = "d" if dx > 0 else "a"
        if down != want:                       # hold the walk key only while it points the right way
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, want)
            down = want
        held["keys"] = want
        if abs(dx) < 40:                       # in sword range: swing, twice
            n.spy_keyup(pid, want)
            down = None
            held["keys"] = "f"
            n.spy_key(pid, "f", ms=90)
            time.sleep(0.35)
            n.spy_key(pid, "f", ms=90)
        time.sleep(0.15)
    if down:
        n.spy_keyup(pid, down)


def win_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Close, swing, and the moment the opponent's object changes, run right through the goal.

    The match machine only advances when the winner runs (`docs/STATE.md:17`), so a kill without a
    run cannot move the room — which is exactly what the first chase run left on screen: the yellow
    body down, the orange GO arrow up, the room still 29. The opponent's id at `+0xB4` is the cue
    to run; the room index stays the only signal that counts.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    log, killed, down = [], False, None
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        if not f1:
            time.sleep(0.1)
            continue
        if not killed and f2 and opp_id0 is not None and f2.get("id") != opp_id0:
            killed = True
            print(f"OPP OBJECT CHANGED id {opp_id0} -> {f2.get('id')} at t={time.time()-t0:.1f}s", flush=True)
        if killed:                              # run right for the goal
            if down != "d":
                n.spy_keydown(pid, "d")
                down = "d"
            held["keys"] = "d"
            time.sleep(0.15)
            continue
        dx = (f2["x"] - f1["x"]) if f2 else 0.0
        want = "d" if dx > 0 else "a"
        if down != want:
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, want)
            down = want
        held["keys"] = want
        if abs(dx) < 55:
            n.spy_key(pid, "f", ms=90)
            held["keys"] = "f"
            if len(log) % 8 == 0:
                log.append({"t": round(time.time() - t0, 1), "dx": round(dx, 1)})
        time.sleep(0.12)
    if down:
        n.spy_keyup(pid, down)
    return {"killed": killed, "opp_id0": opp_id0, "dx_log": log[:20]}


def throw_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Keep out of the opponent's sword range and attack from where it cannot reach.

    Close-range recipes lose: the opponent kills at 25-33 px (L79-L81) and every one of our chases
    ended with the yellow body down (L108). Two ranged options exist and neither has been tried
    here: the sword throw (PROVEN.md:69, `f` in the pre-throw pose) and the dive (jump then attack).
    So: hold distance >= 60 px, raise the sword (`w`), throw (`f`); every third cycle jump then
    attack. If the opponent's object changes, run right for the goal.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    log, killed, down, cycle = [], False, None, 0
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        if not f1:
            time.sleep(0.1)
            continue
        if not killed and f2 and opp_id0 is not None and f2.get("id") != opp_id0:
            killed = True
            print(f"OPP OBJECT CHANGED id {opp_id0} -> {f2.get('id')} at t={time.time()-t0:.1f}s", flush=True)
        if killed:
            if down != "d":
                n.spy_keydown(pid, "d")
                down = "d"
            held["keys"] = "d"
            time.sleep(0.15)
            continue
        dx = (f2["x"] - f1["x"]) if f2 else 0.0
        if abs(dx) < 70:                       # too close: the opponent's reach is 25-33 px
            away = "a" if dx > 0 else "d"
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, away)
            time.sleep(0.35)
            n.spy_keyup(pid, away)
            down = None
            held["keys"] = away
            time.sleep(0.15)
            continue
        cycle += 1
        if cycle % 3 == 0:
            n.spy_key(pid, "g", ms=90)         # dive: jump ...
            time.sleep(0.25)
            n.spy_key(pid, "f", ms=90)         # ... then attack on the way down
        else:
            n.spy_key(pid, "w", ms=90)         # raise the sword to the pre-throw pose ...
            time.sleep(0.20)
            n.spy_key(pid, "f", ms=90)         # ... and throw
        held["keys"] = "w/f"
        if len(log) < 24:
            log.append({"t": round(time.time() - t0, 1), "dx": round(dx, 1)})
        time.sleep(0.45)
    if down:
        n.spy_keyup(pid, down)
    return {"killed": killed, "opp_id0": opp_id0, "dx_log": log, "cycles": cycle}


def enter_stage_select(iid: int = 0, tries: int = 3) -> bool:
    """Get to the stage-select screen from READY by parking on the pads and then nudging.

    `enter_match_v2` parks both fighters and then waits up to `stand+1.8` s for the stage-select
    screen without touching a key; two attempts today parked correctly (`yellow=True orange=True`)
    and saw no stage select. So this repeats the park and then nudges each fighter in turn (the
    screen fired during the walk on the attempts that worked), checking `on_stage_select` after
    every nudge, and presses Return once it appears.
    """
    for attempt in range(tries):
        wx = s._wall_x(iid, f"es{attempt}")
        fr = s.frame(iid, f"esf{attempt}")
        if wx is None or fr is None:
            print("  no wall/frame for park", flush=True)
            continue
        off = s.PAD_OFFSET_FRAC * fr.shape[1]
        ok1 = s._walk_to_x(iid, "yellow", wx - off)
        ok2 = s._walk_to_x(iid, "orange", wx + off)
        print(f"  attempt {attempt}: parked yellow={ok1} orange={ok2}", flush=True)
        for step in range(8):
            if s.on_stage_select(iid, f"es_{attempt}_{step}"):
                print(f"  stage select after nudge {step}", flush=True)
                n.spy_key(s.pid_of(iid), "Return", ms=120)
                time.sleep(3.0)
                for _ in range(10):
                    if s.live_match(iid):
                        print("  live match", flush=True)
                        return True
                    time.sleep(0.4)
                break
            pid = s.pid_of(iid)
            n.spy_key(pid, "d" if step % 4 < 2 else "Left", ms=70)
            time.sleep(0.8)
    return s.live_match(iid)


def goal_recipe(pid: int, actor: int, seconds: float, held: dict) -> dict:
    """Run right and jump the walls: hold `d`, and press `g` whenever x stops advancing.

    Measured at the wall the earlier run died on: holding `d` alone pins the fighter at x=1262,
    and ONE `g` press carried it to x=1615 and on to 1786+ (y 180 -> 160), so the wall is a jump,
    not a dead end. The earlier "hold d with g every second" run failed because it jumped on a
    fixed cadence rather than when the fighter was actually stopped.
    """
    t0 = time.time()
    n.spy_keydown(pid, "d")
    held["keys"] = "d"
    xs, jumps, stalls = [], 0, 0
    last_x, last_change, respawns = None, time.time(), 0
    while time.time() - t0 < seconds:
        f = fields(pid, actor)
        if f:
            x = round(f["x"], 1)
            if last_x is not None and x < last_x - 300:      # x collapsed: died and respawned
                respawns += 1
                print(f"RESPAWN at t={time.time()-t0:.1f}s x {last_x} -> {x}", flush=True)
            if last_x is None or abs(x - last_x) >= 3.0:
                last_x, last_change = x, time.time()
            xs.append(x)
        if time.time() - last_change > 1.0:
            n.spy_key(pid, "g", ms=90)                        # stuck against something: jump
            jumps += 1
            last_change = time.time()
            stalls += 1
        time.sleep(0.2)
    n.spy_keyup(pid, "d")
    held["keys"] = ""
    return {"x_start": xs[0] if xs else None, "x_max": max(xs) if xs else None,
            "x_end": xs[-1] if xs else None, "jumps": jumps, "stalls": stalls,
            "respawns": respawns, "n": len(xs)}


def winrun_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Fight, then run the goal: the two halves the earlier runs proved separately.

    Close-range chases lost (the opponent kills at 25-33 px, L108/L109), and running right dies on
    a wall unless the jump comes exactly when x stops advancing (measured: `d` alone pins at 1262,
    one `g` carries it to 1615 and on). So: swing at range while the opponent is there, and the
    moment its object changes, disappear or our x resets, switch to hold-`d`-and-jump-on-stall
    and do not stop until the room moves or the window ends.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    phase, down = "fight", None
    xs, jumps, log = [], 0, []
    last_change, last_x, respawns = time.time(), None, 0
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        t = time.time() - t0
        if phase == "fight":
            gone = f2 is None or (opp_id0 is not None and f2.get("id") != opp_id0)
            if gone and t > 3.0:
                phase = "run"
                print(f"PHASE run at t={t:.1f}s (opponent "
                      f"{'gone' if f2 is None else f2.get('id')})", flush=True)
                continue
            if not f1:
                time.sleep(0.1)
                continue
            dx = (f2["x"] - f1["x"]) if f2 else 0.0
            if abs(dx) < 70:                         # back off out of its reach
                away = "a" if dx > 0 else "d"
                n.spy_key(pid, away, ms=250)
                held["keys"] = away
                if len(log) < 20:
                    log.append({"t": round(t, 1), "dx": round(dx, 1)})
                time.sleep(0.15)
                continue
            n.spy_key(pid, "w", ms=90)
            n.spy_key(pid, "f", ms=90)
            held["keys"] = "w/f"
            if len(log) < 20:
                log.append({"t": round(t, 1), "dx": round(dx, 1)})
            time.sleep(0.45)
            continue
        # run: hold d, jump when x stops advancing
        if down != "d":
            n.spy_keydown(pid, "d")
            down = "d"
        held["keys"] = "d"
        if f1:
            x = round(f1["x"], 1)
            if last_x is not None and x < last_x - 300:
                respawns += 1
                print(f"RESPAWN at t={t:.1f}s x {last_x} -> {x}", flush=True)
            if last_x is None or abs(x - last_x) >= 3.0:
                last_x, last_change = x, time.time()
            xs.append(x)
        if time.time() - last_change > 1.0:
            n.spy_key(pid, "g", ms=90)
            jumps += 1
            last_change = time.time()
        time.sleep(0.2)
    if down:
        n.spy_keyup(pid, down)
    held["keys"] = ""
    return {"phase_end": phase, "x_start": xs[0] if xs else None,
            "x_max": max(xs) if xs else None, "x_end": xs[-1] if xs else None,
            "jumps": jumps, "respawns": respawns, "log": log}


def ledge_test(pid: int, actor: int, seconds: float = 11.0) -> list:
    """Which key clears the wall the fighter is pinned against?

    The goal-line run stops dead at a wall (`x_max == x_start` for 60 s while holding `d`, L109), so
    before any run-right recipe the question is mechanical: which key gets the fighter up or over.
    Each candidate gets the same treatment: back off ~1 s with `a` for a run-up, then hold `d` and
    repeat the key every 0.6 s; a key that clears the wall shows x_max > x_start.
    """
    from tools.p1_impact_probe import fields
    cands = ["w", "s", "space", "Up", "k", "j", "g", "w+g", "shift"]
    out = []
    for key in cands:
        n.spy_keydown(pid, "a")
        time.sleep(1.0)
        n.spy_keyup(pid, "a")
        time.sleep(0.3)
        f0 = fields(pid, actor)
        x0 = None if not f0 else round(f0["x"], 1)
        n.spy_keydown(pid, "d")
        t0 = time.time()
        xs = []
        while time.time() - t0 < seconds:
            if key == "w+g":
                n.spy_key(pid, "w", ms=60)
                n.spy_key(pid, "g", ms=90)
            else:
                n.spy_key(pid, key, ms=90)
            time.sleep(0.55)
            f = fields(pid, actor)
            if f:
                xs.append(round(f["x"], 1))
        n.spy_keyup(pid, "d")
        row = {"key": key, "x0": x0, "x_max": max(xs) if xs else None,
               "x_end": xs[-1] if xs else None, "n": len(xs),
               "cleared": bool(xs and x0 is not None and max(xs) > x0 + 5)}
        print(f"LEDGE {json.dumps(row)}", flush=True)
        out.append(row)
    return out


def mirror_recipe(pid: int, seconds: float, held: dict) -> None:
    """P2 walks left (the orange direction) for the whole window: wrong-direction control."""
    held["keys"] = "Left"
    n.spy_keydown(pid, "Left")
    time.sleep(seconds)
    n.spy_keyup(pid, "Left")
    held["keys"] = ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["idle", "play", "chase", "win", "throw", "mirror", "keys", "ledge", "enter", "goal", "winrun"],
                    required=True)
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--ident", action="store_true",
                    help="press-test the fighter records first and steer by the one that answers")
    a = ap.parse_args()

    pid = s.pid_of(IID)
    if not pid:
        print("NO LIVE INSTANCE: refusing to launch anything (briefs/README.md)")
        return 3
    OUT.mkdir(parents=True, exist_ok=True)
    if a.mode == "keys":
        key_channel_test(pid)
        return 0
    tag = a.tag or f"{a.mode}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    base = mr.exe_base(pid)
    if not (read_room(pid, base) in ARENA):
        ok = s.enter_match_v2(IID, verbose=True)
        print("enter_match_v2", ok, "room", read_room(pid, base))
        time.sleep(2.0)
    pid = s.pid_of(IID)
    base = mr.exe_base(pid)
    room0 = read_room(pid, base)

    actor = opp = None
    if a.ident:
        actor, opp = identify(pid)
        if a.mode in ("chase", "win", "throw", "goal", "winrun") and actor is None:
            print("REFUSING: no identified actor (fighter not drivable)")
            return 4
        pid = s.pid_of(IID)
        base = mr.exe_base(pid)

    held = {"keys": ""}
    sampler = Rooms(pid, base)                # clause 1: running BEFORE the first key press
    sampler.start()
    t0 = time.time()
    extra = None
    if a.mode == "enter":
        ok = enter_stage_select(IID)
        print("ENTER RESULT", ok, "room", read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID))), flush=True)
        return 0 if ok else 5
    if a.mode == "ledge":
        actor, opp = identify(pid)
        if actor is None:
            print("REFUSING: no identified actor")
            return 4
        pid = s.pid_of(IID)
        base = mr.exe_base(pid)
        rows = ledge_test(pid, actor)
        n.grab(IID, str(OUT / f"{a.tag or 'ledge'}_end.png"))
        with (OUT / "runs.jsonl").open("a") as f:
            f.write(json.dumps({"tag": a.tag or "ledge", "mode": "ledge", "pid": pid,
                                "rows": rows,
                                "room_end": read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID)))}) + "\n")
        return 0
    if a.mode == "play":
        play_recipe(pid, a.seconds, held)
    elif a.mode == "chase":
        chase_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "win":
        extra = win_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "throw":
        extra = throw_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "goal":
        extra = goal_recipe(pid, actor, a.seconds, held)
    elif a.mode == "winrun":
        extra = winrun_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "mirror":
        mirror_recipe(pid, a.seconds, held)
    else:
        time.sleep(a.seconds)
    tr = transitions(sampler.stop())
    wall = time.time() - t0
    n.grab(IID, str(OUT / f"{tag}_end.png"))
    row = {
        "tag": tag, "mode": a.mode, "pid": pid, "pid_end": s.pid_of(IID),
        "room_start": room0, "room_end": read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID))),
        "wall_s": round(wall, 1), "n_samples": len(sampler.samples),
        "rate_hz": round(len(sampler.samples) / wall, 1) if wall else None,
        "transitions": [{"t": round(t - t0, 3), "from": f, "to": to,
                         "kind": ("yellow_step" if (f, to) in YELLOW_PATH else
                                  "orange_step" if (f, to) in ORANGE_PATH else "other")}
                        for t, f, to in tr],
        "keys_held": held["keys"], "frame": str(OUT / f"{tag}_end.png"),
        "actor": None if actor is None else hex(actor),
        "opp": None if opp is None else hex(opp),
    }
    if a.mode in ("win", "throw", "goal", "winrun"):
        row["plan"] = extra
    with (OUT / "runs.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
