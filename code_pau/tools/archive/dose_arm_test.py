#!/usr/bin/env python3
"""The DOSE ARM in train_win.ident_measure: does a longer hold move the fighter further?

WHY (orchestrator 04:47Z: this hour, work only on why episodes are not live). The entry's 0.30 s
press moves our fighter 15-18 px (50-60 px/s). A 45 s window with the decision HELD at duty 0.99
moves 14-101 px (0.3-2.2 px/s) - a fiftyfold gap. Two arms over the same 2.00 s separate the worlds
and the second is the candidate fix: hold2 = one keydown left down (sustained -> ~100-120 px, one
impulse -> ~18 px); pulse2 = the key re-pressed every ~0.1 s for 2.00 s (if the game
answers presses and not holds, this is what the window's actuator must become). This test pins the arms'
required behaviours so a number they did not measure can never be published: each records its own
px, a measured zero is 0.0 (not None), nothing is pressed outside an arena, the pulse arm really
presses repeatedly, and the whole arm runs once per process.

cmd:      cd ~/nf-p/pau86 && source env.sh && ~/nf-p/venv/bin/python3 ~/nf-p/code_pau/tools/dose_arm_test.py
falsifier: with the arena guard removed, case 3 shows a 2.00 s hold in room 3 (a menu), i.e. a
           held D/A in a menu - the slider defect rule 2 exists to prevent. With `_DOSE_DONE` never
           set, case 4 shows two 2.00 s holds in one process (the arm perturbing every episode).
           With the pulse loop replaced by a single key call, case 1 shows one 0.05 s press instead
           of 10-25, pulse2_n disagrees with the presses actually issued, and pulse2_px would be a
           number the actuator never produced.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import train_win as tw  # noqa: E402
import nidlinux as nl  # noqa: E402


class Recs:
    """A scripted census: each read pops the next x, then holds the last one."""

    def __init__(self, xs):
        self.xs = list(xs)
        self.i = 0
        self.n = 0

    def __call__(self, pid=-1):
        x = self.xs[self.i] if self.i < len(self.xs) else (self.xs[-1] if self.xs else 0.0)
        self.i += 1
        self.n += 1
        return {"244@0x1": {"x": x, "id": 1, "type": 244}}


def make_env(keylog, xs):
    recs = Recs(xs)
    mod = type(sys)("ip")
    mod.records = lambda pid: recs(pid)
    mod.drawn = lambda: {"yellow xc": 0.0}
    mod.deltas = lambda a, b: {k: (b["recs"][k]["x"] - a["recs"][k]["x"])
                               for k in a["recs"] if k in b["recs"]}
    sys.modules["tools.identity_press_pixels"] = mod
    nl.key = lambda iid, k, hold=0.12: keylog.append((k, hold))
    return recs


def run(xs, room=29, dose_done=False, calls=1, tag="t"):
    keylog, out = [], []
    recs = make_env(keylog, xs)
    tw.read_room_now = lambda iid=0: room
    tw._DOSE_DONE = dose_done
    for _ in range(calls):
        out.append(tw.ident_measure(4242, log=lambda *a: None, tag=tag))
    return keylog, out, recs


def main():
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {name}{(' - ' + detail) if detail else ''}")
        ok = cond and ok

    # reads per ident_measure: a0,a1 idle | a2 after d | a3 after a | hold q0,q1 | pulse q0,q1
    # case 1: hold moves 120 px, pulse moves 280 px -> both arms measured, in the row fields
    keylog, outs, _ = run([0, 0, 18, 0, 0, 120, 120, 400]); out = outs[0]
    holds = [h for _, h in keylog if h >= 2.0]
    pulses = [h for _, h in keylog if h <= 0.05]
    check("one 2.00 s hold happened", holds == [2.00], f"holds={holds}")
    check("the pulse arm re-pressed the key, 10-25 times", 10 <= len(pulses) <= 25, f"n_pulses={len(pulses)}")
    check("pulse2_n reports those presses", out.get("pulse2_n") == len(pulses), f"{out.get('pulse2_n')}")
    check("hold2_px is the hold's own excursion", out.get("hold2_px") == 120.0, f"{out.get('hold2_px')}")
    check("pulse2_px is the pulse's own excursion", out.get("pulse2_px") == 280.0, f"{out.get('pulse2_px')}")
    check("hold2_key names the record", bool(out.get("hold2_key")), f"{out.get('hold2_key')}")
    check("the 0.30 s press is still reported", out.get("key_d_delta") == 18.0, f"{out.get('key_d_delta')}")

    # case 2: neither arm moves anything -> a measured zero, never None
    keylog, outs, _ = run([0, 0, 18, 0, 0, 0, 0, 0]); out = outs[0]
    check("a blocked hold reports 0.0, not None", out.get("hold2_px") == 0.0, f"{out.get('hold2_px')}")
    check("a blocked hold names no record", out.get("hold2_key") is None, f"{out.get('hold2_key')}")
    check("a blocked pulse reports 0.0, not None", out.get("pulse2_px") == 0.0, f"{out.get('pulse2_px')}")

    # case 3: outside an arena the arm presses nothing (rule 2)
    keylog, outs, _ = run([0, 0, 18, 0], room=3); out = outs[0]
    holds = [h for _, h in keylog if h >= 2.0 or h <= 0.05]
    check("no arm press outside an arena", not holds, f"presses={holds}")
    check("hold2_px is None when the arm is skipped", out.get("hold2_px") is None, f"{out.get('hold2_px')}")
    check("pulse2_px is None when the arm is skipped", out.get("pulse2_px") is None, f"{out.get('pulse2_px')}")

    # case 4: once per process, so an episode's own window is never perturbed twice
    keylog, outs, recs = run([0, 0, 18, 0, 0, 150, 150, 400] * 2, calls=2)
    holds = [h for _, h in keylog if h >= 2.0]
    pulses = [h for _, h in keylog if h <= 0.05]
    check("the arm ran once in two episodes", len(holds) == 1, f"holds={holds}")
    check("the pulse arm ran once too", 10 <= len(pulses) <= 25, f"n_pulses={len(pulses)}")
    check("first episode measured it", outs[0].get("hold2_px") == 150.0, f"{outs[0].get('hold2_px')}")
    check("second episode did not re-measure", outs[1].get("hold2_px") is None, f"{outs[1].get('hold2_px')}")

    print("dose_arm_test: 17/17 ok" if ok else "dose_arm_test: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
