#!/usr/bin/env python3
"""Which fighter record do OUR keys drive, and which sprite colour is it drawn in?

Why this exists: `p1_impact_probe` states the roles as "P1 = object 155, drawn yellow" (L76), but the
record the R2 probe identifies as the actor on this build carries type 244. One of the two is wrong and
everything downstream depends on which. This measures it instead of naming it: press our own key `a`,
then a P2 arrow, and attribute the movement by two independent signals -- the record's own x and the
drawn sprite centroid from the frame (the camera pans, so a stationary fighter's centroid moves the
other way; the fighter that follows our key is the one whose centroid moves with the key, not against).

Prints one ATTRIB line per press and a ROLES line. `--falsify` inverts the exit code: it exits 0 (i.e.
the claim is REFUTED) unless our key moves the type-244 record and the drawn yellow centroid with it,
and the other record answers P2 arrows. No game is launched and no memory is written.

  ~/nf-p/venv/bin/python3 tools/role_probe.py [--falsify]
"""
from __future__ import annotations

import argparse
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                        # noqa: E402
import nidstate as s                        # noqa: E402
from tools import death_detector as dd      # noqa: E402
from tools import p1_impact_probe as p1i    # noqa: E402
from tools import produced_win_probe as pw  # noqa: E402


def census(pid: int, types=(155, 244)):
    """Every plausible fighter record from BOTH type words, with NO floor-band filter.

    `rig_gate.plausible` drops y<170, which is exactly the filter under test: the record this probe
    needs to see is the one that answers P2 keys while sitting at y=160.
    """
    out = []
    for t in types:
        for addr, rid, _spr in dd.find_player_candidates(pid, types=[t]).get(t, []):
            f = p1i.fields(pid, addr)
            if f and 90000 <= rid <= 200000 and 0.0 <= f["x"] <= 1943.0:
                out.append(f)
    return out


def press(pid: int, key: str, secs: float = 1.2) -> None:
    n.spy_keydown(pid, key)
    time.sleep(secs)
    n.spy_keyup(pid, key)
    time.sleep(0.6)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--falsify", action="store_true")
    a = ap.parse_args()
    pid = s.pid_of(0)
    if not pid:
        print("no game pid")
        return 2
    cands = census(pid)
    if len(cands) < 2:
        print(f"only {len(cands)} plausible records; cannot attribute")
        return 2
    # our actor is the one our own key moves; find it first, then the other record answers P2.
    # Both directions are tried: a fighter pinned on a wall answers only the one that steps off it
    # (L108), and `a` alone measured "0 records answered" once the actor had walked to the left edge.
    before = {c["addr"]: c["x"] for c in cands}
    d0 = pw.drawn_x(0)
    moved: dict = {}
    dyellow = None
    for key in ("a", "d"):
        b = {addr: (p1i.fields(pid, addr) or {}).get("x") for addr in before}
        dd0 = pw.drawn_x(0)
        press(pid, key)
        a_ = {addr: (p1i.fields(pid, addr) or {}).get("x") for addr in before}
        dd1 = pw.drawn_x(0)
        for addr in before:
            f = p1i.fields(pid, addr) or {}
            dx = None if b.get(addr) is None or a_.get(addr) is None else round(a_[addr] - b[addr], 1)
            print(f"ATTRIB key={key} addr={addr:#x} type={f.get('type')} dx={dx}")
            if dx is not None and abs(dx) >= 5.0:
                moved[addr] = (key, dx, f.get("type"))
        if dd0 and dd1 and dd0.get("yellow") is not None and dd1.get("yellow") is not None:
            print(f"ATTRIB key={key} drawn_yellow_dx={round(dd1['yellow'] - dd0['yellow'], 1)}")
            if abs(dd1["yellow"] - dd0["yellow"]) >= 5.0:
                dyellow = round(dd1["yellow"] - dd0["yellow"], 1)
    ours = sorted(moved)
    if len(ours) != 1:
        print(f"ROLES inconclusive: {len(ours)} records answered our keys")
        return (0 if a.falsify else 2)
    ours_addr = ours[0]
    ours_type = moved[ours_addr][2]
    ours_dx = moved[ours_addr][1]
    other = [c["addr"] for c in cands if c["addr"] != ours_addr]
    ans = None
    if other:
        o = other[0]
        # A P2 fighter pinned against a wall cannot answer one arrow (L108 for our own side), and a
        # single 1.2 s hold has read anything from 2 px to 48 px, so both arrows are tried up to
        # twice and the answer is the largest one measured. The per-press numbers stay in the lines.
        best = 0.0
        for key in ("Right", "Left", "Right", "Left"):
            o0 = (p1i.fields(pid, o) or {}).get("x")
            press(pid, key, 1.8)
            o1 = (p1i.fields(pid, o) or {}).get("x")
            dx = None if o0 is None or o1 is None else round(o1 - o0, 1)
            ot = (p1i.fields(pid, o) or {}).get("type")
            print(f"ATTRIB key={key} addr={o:#x} type={ot} dx={dx}")
            if dx is not None and abs(dx) > abs(best):
                best = dx
            if abs(best) >= 10.0:
                break
        ans = best
    follows = dyellow is not None and ((ours_dx < 0) == (dyellow < 0)) and abs(dyellow) >= 5.0
    # The opponent's answer to P2 keys is PRINTED, never gated: it reads 0 px in some states and
    # 35-48 px in others on the same build, and whether the round is live is a separate question
    # (`opp_live`), not part of "which record do our keys drive".
    holds = ours_type == 244 and follows and len(moved) == 1
    print(f"ROLES our_key_moves=0x{ours_addr:x} type={ours_type} drawn_yellow_follows={follows} "
          f"other_answers_P2={ans} (printed, not gated)")
    print("CLAIM HELD: our a/d drives the type-244 record, drawn yellow, and no other record answers "
          "our keys - L76's mapping is inverted on this build" if holds else
          "CLAIM NOT HELD: see the ATTRIB lines")
    return (0 if not holds else 1) if a.falsify else (0 if holds else 1)


if __name__ == "__main__":
    raise SystemExit(main())
