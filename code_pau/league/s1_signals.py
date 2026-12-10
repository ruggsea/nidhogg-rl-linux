"""league/s1_signals.py - S-1 trials on the live game: kills each way, kill-free intervals.

  python3 -m league.s1_signals trials --plan 1,2,1,2 --out DIR     (slot numbers = who attacks)
  python3 -m league.s1_signals free --count 3 --out DIR

Keys (measured 2026-12-10, `tools/s1_keys` scan in docs/STATE.md): P1 a/d walk, w/s sword height,
f attack, g jump; P2 Left/Right walk, Up/Down sword height, m attack, n jump.
Ground truth for a kill is the screen, not the records: the GO arrow at the top of the frame takes
the colour of the fighter who last killed (yellow = P1's slot, orange = P2's). It is read BEFORE
the trial and ~2.5 s after the attack; a kill by the attacker is "the arrow is now the attacker's
colour and was not before". Records are only what the signals are tested against afterwards.
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np

from league import fsm
from league.sampler import Sampler

n = fsm.n
KEYS = {1: dict(left="a", right="d", up="w", down="s", attack="f", jump="g"),
        2: dict(left="Left", right="Right", up="Up", down="Down", attack="m", jump="n")}
COLOUR = {1: "yellow", 2: "orange"}
STAB_GAP = float(os.environ.get("S1_GAP", "50"))     # px between x of the two records, sword high


def arrow_colour(path):
    """('yellow'|'orange'|None, side) from the GO arrow in the top 55 rows of a 320x200 grab."""
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)[:55]
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    yel = (r > 230) & (g > 230) & (b < 60)
    ora = (r > 230) & (g > 135) & (g < 175) & (b > 40) & (b < 90)
    cy, co = int(yel.sum()), int(ora.sum())
    if max(cy, co) < 150:
        return None, None, cy, co
    m, name = (yel, "yellow") if cy >= co else (ora, "orange")
    xs = np.nonzero(m)[1]
    return name, ("left" if xs.mean() < 160 else "right"), cy, co


def grab_label(iid, tag):
    p = "/tmp/s1_%s.png" % tag
    n.grab(iid, p)
    return arrow_colour(p)


class Rig:
    def __init__(self, iid=0):
        self.iid = iid
        self.sm = Sampler(iid)
        self.sm.start()
        self.pid = self.sm.pid
        self.type_of = {}
        self.addr = {}

    def close(self):
        for s in (1, 2):
            for k in KEYS[s].values():
                n.keyup(self.iid, k)
        self.sm.stop()

    def bind_roles(self, pair):
        """Prove which object type answers P1 ('d'/'a') vs P2 ('Left'/'Right') by live key response."""
        x0 = {t: fsm.read_record(self.pid, pair[t]["addr"])["x"] for t in (155, 244)}
        n.key(self.iid, "d", hold=0.14); time.sleep(0.06)
        xd = {t: fsm.read_record(self.pid, pair[t]["addr"])["x"] for t in (155, 244)}
        n.key(self.iid, "a", hold=0.14); time.sleep(0.06)
        xa = {t: fsm.read_record(self.pid, pair[t]["addr"])["x"] for t in (155, 244)}
        mv1 = {t: abs(xd[t] - x0[t]) + abs(xa[t] - xd[t]) for t in (155, 244)}
        t1 = max((155, 244), key=lambda t: mv1[t])
        if mv1[t1] < 2.0:
            raise RuntimeError(f"P1 key d/a moved neither record: {mv1}")
        t2 = 244 if t1 == 155 else 155
        xr0 = fsm.read_record(self.pid, pair[t2]["addr"])["x"]
        n.key(self.iid, "Left", hold=0.14); time.sleep(0.06)
        xl = fsm.read_record(self.pid, pair[t2]["addr"])["x"]
        n.key(self.iid, "Right", hold=0.14); time.sleep(0.06)
        xr = fsm.read_record(self.pid, pair[t2]["addr"])["x"]
        if abs(xl - xr0) + abs(xr - xl) < 1.0:
            raise RuntimeError(f"P2 key Left/Right did not move {t2}: {xr0}->{xl}->{xr}")
        self.type_of = {1: t1, 2: t2}

    def census_pair(self, timeout=15.0):
        """Newest-id floor records per type (y 150..230); waits until both have stopped moving in y."""
        from tools import identity as ident
        t0 = time.time()
        while time.time() - t0 < timeout:
            recs = [r for r in ident.census(self.pid) if 150 <= r["y"] <= 230]
            out = {}
            for t in (155, 244):
                c = [r for r in recs if r["type"] == t]
                if c:
                    out[t] = max(c, key=lambda r: r["id"])
            if len(out) == 2:
                time.sleep(0.4)                     # settled = same y 0.4 s later (spawn drop is over)
                again = {t: fsm.read_record(self.pid, out[t]["addr"]) for t in out}
                if all(again[t] and abs(again[t]["y"] - out[t]["y"]) < 0.5 and again[t]["id"] == out[t]["id"]
                       for t in out):
                    return out
            time.sleep(0.3)
        return None

    def slot_x(self, slot):
        r = self.sm.latest.get(self.addr[slot])
        return None if r is None else r["x"]

    def arm(self, timeout=15.0):
        """Find both fighters, bind slot->type by key response if needed, and arm the sampler."""
        pair = self.census_pair(timeout)
        if not pair:
            return None
        if not self.type_of:
            self.bind_roles(pair)
        self.addr = {s: pair[self.type_of[s]]["addr"] for s in (1, 2)}
        self.sm.addrs = [self.addr[1], self.addr[2]]
        time.sleep(0.3)
        return {s: pair[self.type_of[s]] for s in (1, 2)}

    def walk_to_gap(self, att, vic, gap, limit=14.0):
        """Walk the attacker toward the victim until |dx| <= gap; jump when the x stops advancing (steps)."""
        k = KEYS[att]
        t0 = time.time()
        xa0 = self.slot_x(att)
        cur, last_x, last_t, jumps = None, xa0, t0, 0
        while time.time() - t0 < limit:
            xa, xv = self.slot_x(att), self.slot_x(vic)
            if xa is None or xv is None:
                break
            key = k["right"] if xv > xa else k["left"]
            if abs(xv - xa) <= gap:
                if cur:
                    n.keyup(self.iid, cur)
                return True, abs(xv - xa), abs(xa - xa0), jumps
            if key != cur:
                if cur:
                    n.keyup(self.iid, cur)
                n.keydown(self.iid, key)
                cur = key
            if abs(xa - last_x) >= 3.0:
                last_x, last_t = xa, time.time()
            elif time.time() - last_t > 0.5:           # blocked: a step or a wall - hop
                n.key(self.iid, k["jump"], hold=0.05)
                jumps += 1
                last_t = time.time()
            time.sleep(0.02)
        if cur:
            n.keyup(self.iid, cur)
        xa = self.slot_x(att)
        return False, None, abs((xa or 0) - (xa0 or 0)), jumps

    def stage(self, xs=(1000.0, 1100.0), limit=14.0):
        """Walk both fighters onto the flat floor on the right (x ~1000-1100), keeping their order."""
        r = {s_: self.sm.latest.get(self.addr[s_]) for s_ in (1, 2)}
        if not all(r.values()):
            return False
        left, right = (1, 2) if r[1]["x"] <= r[2]["x"] else (2, 1)
        target = {left: xs[0], right: xs[1]}
        held, last, t0 = {}, {}, time.time()
        while time.time() - t0 < limit:
            done = True
            for s_ in (1, 2):
                rec = self.sm.latest.get(self.addr[s_])
                if rec is None:
                    return False
                dx = target[s_] - rec["x"]
                want = None if abs(dx) < 14 else (KEYS[s_]["right"] if dx > 0 else KEYS[s_]["left"])
                if held.get(s_) != want:
                    if held.get(s_):
                        n.keyup(self.iid, held[s_])
                    if want:
                        n.keydown(self.iid, want)
                    held[s_] = want
                if want:
                    done = False
                    lx, lt = last.get(s_, (rec["x"], time.time()))
                    if abs(rec["x"] - lx) >= 3.0:
                        last[s_] = (rec["x"], time.time())
                    elif time.time() - lt > 0.5:
                        n.key(self.iid, KEYS[s_]["jump"], hold=0.05)
                        last[s_] = (rec["x"], time.time())
                    else:
                        last[s_] = (lx, lt)
            if done:
                break
            time.sleep(0.04)
        for s_, k_ in held.items():
            if k_:
                n.keyup(self.iid, k_)
        time.sleep(0.6)
        ys = [(self.sm.latest.get(self.addr[s_]) or {}).get("y") for s_ in (1, 2)]
        return all(y is not None for y in ys) and abs(ys[0] - ys[1]) <= 3.0

    def kill_trial(self, att, vic, tag, out):
        vic_col, att_col = COLOUR[vic], COLOUR[att]
        pair = self.arm()
        if not pair:
            print(json.dumps({"tag": tag, "att": att, "error": "no pair"}), flush=True)
            return {"tag": tag, "att": att, "error": "no pair"}
        leveled = self.stage()
        before = grab_label(self.iid, tag + "_before")
        ids0 = {s: pair[s]["id"] for s in (1, 2)}
        self.sm.record = True
        t_start = time.time()
        k = KEYS[att]
        presses, ok, gap, moved, jumps, after = [], False, None, 0.0, 0, before
        for attempt, taps in enumerate((("up",), ("up",), ("down", "down"))):
            if attempt:                           # a failed stab leaves them tangled: stand them up again
                self.sm.record = False
                self.sm.rows = []                 # drop prior failed-attempt segment before recording next
                self.stage()
                presses.clear()
                t_start = time.time()
                self.sm.record = True
            for tp in taps:                       # up: high; down,down: low (the idle victim holds mid)
                n.key(self.iid, k[tp], hold=0.1)
                time.sleep(0.1)
            ok, gap, moved, jumps = self.walk_to_gap(att, vic, STAB_GAP, limit=10.0)
            if not ok:
                break
            presses.append({"t": time.time(), "gap": gap, "taps": taps,
                            "y": {s_: (self.sm.latest.get(self.addr[s_]) or {}).get("y") for s_ in (1, 2)}})
            n.key(self.iid, k["attack"], hold=0.1)
            time.sleep(1.6)
            after = grab_label(self.iid, tag + "_after")
            if after[0] not in (None, before[0]):
                break
        time.sleep(1.5)
        self.sm.record = False
        rows = self.sm.rows
        self.sm.rows = []
        valid_arr = (np.array([[r["valid"].get(self.addr[s], False) for s in (1, 2)] for r in rows], dtype=bool)
                     if rows else np.zeros((0, 2), dtype=bool))
        raw_arr = (np.array([[np.frombuffer(r["raw"].get(self.addr[s], b"\0" * fsm.REC), dtype="<u4")
                              for s in (1, 2)] for r in rows])
                   if rows else np.zeros((0, 2, fsm.REC // 4), dtype=np.uint32))
        np.savez_compressed(
            os.path.join(out, tag + ".npz"),
            t=np.array([r["t"] for r in rows]), room=np.array([r["room"] or -1 for r in rows]),
            raw=raw_arr, valid=valid_arr)
        res = {"tag": tag, "att": att, "vic": vic, "ids0": ids0, "addr": {s: self.addr[s] for s in (1, 2)},
               "reached": ok, "leveled": leveled, "presses": presses, "gap_at_press": gap, "att_moved": moved,
               "jumps": jumps, "x_at_start": {s_: pair[s_]["x"] for s_ in (1, 2)},
               "y_at_start": {s_: pair[s_]["y"] for s_ in (1, 2)}, "t_start": t_start,
               "arrow_before": before[:2], "arrow_after": after[:2],
               "colours_after": after[2:], "samples": len(rows), "all_valid": bool(valid_arr.all())}
        res["killer"] = after[0] if after[0] not in (None, before[0]) else None   # the arrow flipped to its colour
        res["killed"] = res["killer"] == att_col
        res["attacker_died"] = res["killer"] == vic_col
        json.dump(res, open(os.path.join(out, tag + ".json"), "w"))
        print(json.dumps({k2: v for k2, v in res.items() if k2 != "addr"}), flush=True)
        return res

    def free_interval(self, tag, out, seconds=5.5, far=105.0):
        """Movement and whiffs with the fighters never nearer than `far` px: no kill should occur."""
        pair = self.arm()
        if not pair:
            print(json.dumps({"tag": tag, "error": "no pair"}), flush=True)
            return {"tag": tag, "error": "no pair"}
        self.stage(xs=(1000.0, 1140.0))
        before = grab_label(self.iid, tag + "_before")
        self.sm.record = True
        t_start = time.time()
        k = KEYS[1]
        t0 = time.time()
        while time.time() - t0 < seconds:
            xa, xv = self.sm.latest.get(self.addr[1]), self.sm.latest.get(self.addr[2])
            g = abs(xa["x"] - xv["x"]) if xa and xv else 0
            if g > far + 5:
                n.key(self.iid, k["attack"], hold=0.1)       # whiff at a distance
            n.key(self.iid, KEYS[2]["jump"] if int((time.time() - t0) * 2) % 3 == 0 else k["jump"], hold=0.05)
            time.sleep(0.5)
        after = grab_label(self.iid, tag + "_after")
        self.sm.record = False
        rows = self.sm.rows
        self.sm.rows = []
        valid_arr = (np.array([[r["valid"].get(self.addr[s], False) for s in (1, 2)] for r in rows], dtype=bool)
                     if rows else np.zeros((0, 2), dtype=bool))
        raw_arr = (np.array([[np.frombuffer(r["raw"].get(self.addr[s], b"\0" * fsm.REC), dtype="<u4")
                              for s in (1, 2)] for r in rows])
                   if rows else np.zeros((0, 2, fsm.REC // 4), dtype=np.uint32))
        np.savez_compressed(
            os.path.join(out, tag + ".npz"),
            t=np.array([r["t"] for r in rows]), room=np.array([r["room"] or -1 for r in rows]),
            raw=raw_arr, valid=valid_arr)
        res = {"tag": tag, "kind": "free", "addr": {s: self.addr[s] for s in (1, 2)}, "t_start": t_start,
               "arrow_before": before[:2], "arrow_after": after[:2], "samples": len(rows),
               "all_valid": bool(valid_arr.all()), "kill_seen_on_screen": before[0] != after[0]}
        json.dump(res, open(os.path.join(out, tag + ".json"), "w"))
        print(json.dumps({k2: v for k2, v in res.items() if k2 != "addr"}), flush=True)
        return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["trials", "auto", "free"])
    ap.add_argument("--plan", default="1,2")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--kills", type=int, default=20)
    ap.add_argument("--max-trials", type=int, default=40)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="k")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rig = Rig()
    try:
        if a.mode == "trials":
            for i, att in enumerate(int(x) for x in a.plan.split(",")):
                rig.kill_trial(att, 3 - att, "%s%02d_p%d" % (a.prefix, i, att), a.out)
        elif a.mode == "auto":
            # the attacker is whoever does NOT hold the arrow, so every kill flips it and is visible
            kills = {"yellow": 0, "orange": 0}
            for i in range(a.max_trials):
                col = grab_label(rig.iid, "auto_now")[0]
                if col is None:
                    att = 1 if kills["yellow"] <= kills["orange"] else 2
                else:
                    att = 2 if col == "yellow" else 1
                res = rig.kill_trial(att, 3 - att, "%s%02d_p%d" % (a.prefix, i, att), a.out)
                if res.get("killer"):
                    kills[res["killer"]] += 1
                print("KILLS so far", kills, flush=True)
                if min(kills.values()) >= a.kills // 2:
                    break
        else:
            for i in range(a.count):
                rig.free_interval("%s%02d" % (a.prefix, i), a.out)
        json.dump(rig.sm.events, open(os.path.join(a.out, "events_%s.json" % a.prefix), "w"))
    finally:
        rig.close()


if __name__ == "__main__":
    main()
