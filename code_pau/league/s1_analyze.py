"""league/s1_analyze.py - S-1 death-signal analysis over the trial files written by s1_signals.py.

  python3 -m league.s1_analyze DIR [--discover N]

Per kill trial: victim slot = the slot that did NOT take the arrow (ground truth = the screen, not the
records). Candidate signals, each read from the raw 0x200 series at the record address armed before
the trial:
  present   have-flag: the record reads with an id in 90000..400000 and x,y on the stage (the
            `have154/have242` rule of fast_state.read_direct)
  idchange  the id at +0xB4 differs from the id armed before the trial
  field d   any other dword that is constant before the attack and then changes
A signal "fires" on a slot when it goes from its armed value to something else inside the trial.
Rule selection uses only the first N kills (`--discover`, default 6); the remaining kills and every
kill-free interval are then a test the rule was not fitted on.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import struct

import numpy as np

ID, TYP, X, Y = 0xB4 // 4, 0xB8 // 4, 0xEC // 4, 0xF0 // 4


def load(d):
    out = []
    for jp in sorted(glob.glob(os.path.join(d, "*.json"))):
        if os.path.basename(jp).startswith("events"):
            continue
        j = json.load(open(jp))
        npz = jp[:-5] + ".npz"
        if not os.path.exists(npz):
            continue
        z = np.load(npz)
        j["t"], j["raw"] = z["t"], z["raw"]
        out.append(j)
    return out


def present(raw):
    """bool [N, 2]: the have-flag per slot per sample."""
    f = raw.view(np.float32)
    ids = raw[:, :, ID]
    x, y = f[:, :, X], f[:, :, Y]
    return (ids >= 90000) & (ids <= 400000) & (x >= 0) & (x <= 1943) & (y >= 0) & (y <= 260)


def fires_present(tr):
    p = present(tr["raw"])
    out = []
    for s in (0, 1):
        col = p[:, s]
        first = int(np.argmax(col)) if col.any() else None
        out.append(bool(first is not None and (~col[first:]).any()))
    return out


def fires_idchange(tr):
    ids = tr["raw"][:, :, ID]
    return [bool((ids[:, s] != ids[0, s]).any()) for s in (0, 1)]


def press_split(tr):
    """index of the first sample at/after the first attack press (kill trials), else the middle."""
    t = tr["t"]
    pr = tr.get("presses") or []
    t0 = pr[0]["t"] if pr else t[len(t) // 2]
    return int(np.searchsorted(t, t0))


def changed_fields(tr, slot):
    """set of dword indexes constant before the first press and different afterwards (slot 0/1)."""
    raw, k = tr["raw"][:, slot, :], press_split(tr)
    if k < 3 or k >= len(raw) - 2:
        return set()
    pre, post = raw[:k], raw[k:]
    const = (pre == pre[0]).all(axis=0)
    diff = (post != pre[0]).any(axis=0)
    return set(np.nonzero(const & diff)[0].tolist())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--discover", type=int, default=6)
    a = ap.parse_args()
    trials = load(a.dir)
    kills = [t for t in trials if t.get("killer")]
    free = [t for t in trials if t.get("kind") == "free"]
    print("kill trials with a flipped arrow: %d of %d; kill-free intervals: %d" % (len(kills), len(trials) - len(free), len(free)))
    rows = []
    for i, t in enumerate(kills):
        vic = 2 if t["killer"] == "yellow" else 1          # slot index of the one who died
        fp, fi = fires_present(t), fires_idchange(t)
        cf = [changed_fields(t, 0), changed_fields(t, 1)]
        rows.append((i, t["tag"], t["killer"], vic, fp, fi, cf))
        print("%2d %-10s killer=%-6s victim=P%d  present fires P1/P2=%s  idchange=%s  nfields v/a=%d/%d" % (
            i, t["tag"], t["killer"], vic, fp, fi, len(cf[vic - 1]), len(cf[2 - vic])))
    # field selection on the first N kills only
    disc = rows[: a.discover]
    cand = None
    for (_, _, _, vic, _, _, cf) in disc:
        v, c = cf[vic - 1], cf[2 - vic]
        cand = (v - c) if cand is None else cand & (v - c)
    print("\nfields changing on the victim in ALL %d discovery kills and not on the attacker in any of them: %s" % (
        len(disc), sorted(cand or [])))
    for d in sorted(cand or []):
        hits = sum(1 for (_, _, _, vic, _, _, cf) in rows[a.discover:] if d in cf[vic - 1])
        ctrl = sum(1 for (_, _, _, vic, _, _, cf) in rows[a.discover:] if d in cf[2 - vic])
        ff = sum(1 for t in free if any(d in changed_fields(t, s) for s in (0, 1)))
        print("  dword %3d (+0x%03X): test kills fired %d/%d, attacker-side fires %d, kill-free false fires %d/%d" % (
            d, d * 4, hits, len(rows) - a.discover, ctrl, ff, len(free)))
    for name, fn in (("present", fires_present), ("idchange", fires_idchange)):
        hit = sum(1 for (_, _, _, vic, fp, fi, _) in rows if (fp if name == "present" else fi)[vic - 1])
        att = sum(1 for (_, _, _, vic, fp, fi, _) in rows if (fp if name == "present" else fi)[2 - vic])
        ff = sum(1 for t in free if any(fn(t)))
        print("%-9s victim fired %d/%d kills, attacker slot fired %d, kill-free false fires %d/%d" % (
            name, hit, len(rows), att, ff, len(free)))


if __name__ == "__main__":
    main()
