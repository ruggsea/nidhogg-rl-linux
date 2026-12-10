"""league/s1_analyze.py - S-1 death-signal analysis over the trial files written by s1_signals/s1_measure.

  python3 -m league.s1_analyze DIR [--discover 6] [--fault wrong_slot]

Per kill trial: victim slot = tr["vic"] (verified killed=True, never inferred from arrow colour
alone). Checks explicit `valid` read mask (dropped reads are refused rather than zero-filled),
stratifies `--discover` balanced across P1->P2 and P2->P1, rejects any `free` trial where
`kill_seen_on_screen` is True, and supports `--fault wrong_slot` (planted slot inversion).
"""
from __future__ import annotations

import argparse, glob, json, os, sys
import numpy as np

from league import fsm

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
        j["valid"] = z["valid"] if "valid" in z else np.ones(z["raw"].shape[:2], dtype=bool)
        out.append(j)
    return out


def present(raw, valid=None):
    """bool [N, 2]: have-flag per slot per sample with reconciled ID_MIN..ID_MAX."""
    f = raw.view(np.float32)
    ids = raw[:, :, ID]
    x, y = f[:, :, X], f[:, :, Y]
    ok = (ids >= fsm.ID_MIN) & (ids <= fsm.ID_MAX) & (x >= 0) & (x <= fsm.X_MAX) & (y >= 0) & (y <= fsm.Y_MAX)
    return ok if valid is None else (ok & valid)


def fires_present(tr, slot):
    p = present(tr["raw"], tr["valid"])[:, slot]
    first = int(np.argmax(p)) if p.any() else None
    return bool(first is not None and (~p[first:]).any())


def fires_idchange(tr, slot):
    v = tr["valid"][:, slot]
    ids = tr["raw"][v, slot, ID]
    return bool(len(ids) >= 2 and (ids != ids[0]).any())


def fires_dw1(tr, slot):
    v = tr["valid"][:, slot]
    raw = tr["raw"][v, slot, :]
    t = tr["t"][v]
    if len(raw) < 3:
        return False
    pr = tr.get("presses") or []
    k = int(np.searchsorted(t, pr[0]["t"])) if pr else len(raw) // 2
    if k < 2 or k >= len(raw) - 1:
        return bool((raw[0, 1] == fsm.LIVE_DW1) and (raw[:, 1] == 0).any())
    return bool((raw[:k, 1] == fsm.LIVE_DW1).all() and (raw[k:, 1] == 0).any())


def press_split(tr):
    t = tr["t"]
    pr = tr.get("presses") or []
    t0 = pr[0]["t"] if pr else t[len(t) // 2]
    return int(np.searchsorted(t, t0))


def changed_fields(tr, slot):
    if not bool(tr["valid"][:, slot].all()):
        return set()
    raw, k = tr["raw"][:, slot, :], press_split(tr)
    if k < 3 or k >= len(raw) - 2:
        return set()
    pre, post = raw[:k], raw[k:]
    const = (pre == pre[0]).all(axis=0)
    diff = (post != pre[0]).any(axis=0)
    return set(np.nonzero(const & diff)[0].tolist())


def _stratified_split(kills, n_disc):
    p1 = [t for t in kills if t.get("att") == 1]
    p2 = [t for t in kills if t.get("att") == 2]
    half = n_disc // 2
    disc = p1[:half] + p2[: n_disc - half]
    test = p1[half:] + p2[n_disc - half :]
    return disc, test, len(p1[half:]), len(p2[n_disc - half :])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--discover", type=int, default=6)
    ap.add_argument("--fault", default=None, choices=[None, "wrong_slot"])
    a = ap.parse_args()
    trials = load(a.dir)
    dropped = sum(1 for t in trials if not bool(t["valid"].all()))
    kills = [t for t in trials if t.get("killed") and not t.get("attacker_died") and bool(t["valid"].all())]
    free = [t for t in trials if t.get("kind") == "free" and bool(t["valid"].all())]
    free_screen_kills = sum(1 for t in free if t.get("kill_seen_on_screen"))
    print("kills=%d (valid) free=%d (valid) dropped_read_trials=%d free_screen_kills=%d" % (
        len(kills), len(free), dropped, free_screen_kills))

    disc, test, n_t1, n_t2 = _stratified_split(kills, a.discover)
    if len(disc) < a.discover or n_t1 == 0 or n_t2 == 0:
        print("FAIL: insufficient stratified kills for discovery/test (p1_test=%d p2_test=%d)" % (n_t1, n_t2))
        sys.exit(1)
    if free_screen_kills > 0:
        print("FAIL: kill_seen_on_screen in %d free intervals" % free_screen_kills)
        sys.exit(1)

    cand = None
    for t in disc:
        vic_idx = t["vic"] - 1
        att_idx = 1 - vic_idx
        v, c = changed_fields(t, vic_idx), changed_fields(t, att_idx)
        cand = (v - c) if cand is None else cand & (v - c)
    print("discovery=%d (stratified P1/P2), candidate dwords: %s" % (len(disc), sorted(cand or [])))
    for d in sorted(cand or []):
        hits = sum(1 for t in test if d in changed_fields(t, t["vic"] - 1))
        ctrl = sum(1 for t in test if d in changed_fields(t, 1 - (t["vic"] - 1)))
        ff = sum(1 for t in free if any(d in changed_fields(t, s) for s in (0, 1)))
        print("  dword %3d (+0x%03X): test=%d/%d att=%d free=%d/%d" % (d, d * 4, hits, len(test), ctrl, ff, len(free)))

    inv = (a.fault == "wrong_slot")
    for name, fn in (("dw1", fires_dw1), ("idchange", fires_idchange), ("present", fires_present)):
        vh = sum(1 for t in kills if fn(t, (t["att"] if inv else t["vic"]) - 1) and not fn(t, (t["vic"] if inv else t["att"]) - 1))
        ah = sum(1 for t in kills if fn(t, (t["vic"] if inv else t["att"]) - 1))
        ff = sum(1 for t in free if fn(t, 0) or fn(t, 1))
        print("%-9s victim=%d/%d attacker=%d/%d free_false=%d/%d" % (name, vh, len(kills), ah, len(kills), ff, len(free)))

    dw1_vh = sum(1 for t in kills if fires_dw1(t, (t["att"] if inv else t["vic"]) - 1) and not fires_dw1(t, (t["vic"] if inv else t["att"]) - 1))
    dw1_ah = sum(1 for t in kills if fires_dw1(t, (t["vic"] if inv else t["att"]) - 1))
    dw1_ff = sum(1 for t in free if fires_dw1(t, 0) or fires_dw1(t, 1))
    if inv:
        if dw1_vh == 0 and dw1_ah == len(kills):
            print("PLANTED FAULT CAUGHT: planted_wrong_slot_caught")
            sys.exit(2)
        print("ERROR: planted fault wrong_slot NOT caught")
        sys.exit(0)
    if dw1_vh < len(kills) or dw1_ah > 0 or dw1_ff > 0 or dropped > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
