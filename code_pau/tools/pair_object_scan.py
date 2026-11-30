"""Object-table scan for the DRAWN pair (critic route (i), 2026-11-30T07:21Z).

One capture of ~15 s, >=6 frames, holding `d` then `a` (P2 idle). At every grab: snapshot
`+0xB4` (id) and `+0xEC` (x) of EVERY 0x200 record in the object table, plus the drawn yellow and
orange centroids. Then test every ordered candidate pair (A = yellow role, B = orange role):

  * z = (orange_scr - yellow_scr) / (B_x - A_x) has ONE positive value, spread <= 5%;
  * A does not move in the idle window, and its sign of travel matches `d` (+x) / `a` (-x);
  * sign(B_x - A_x) == sign(orange_scr - yellow_scr) on every frame (both sides of a crossover);
  * A's instance id is stable while the fighter is drawn.

The 244/155 pair is evaluated on the SAME frames as the control: it must fail, reproducing the
sign flip in L75. Zero passing pairs in two episodes -> route (ii), the renderer transform list.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/pair_object_scan.py [episodes] [frames]
"""
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

CODE = os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau")
sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                       # noqa: E402
import nidstate as s                       # noqa: E402
from tools import death_detector as dd     # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402
from tools.pair_frame_table import grab, fighter   # noqa: E402

REC, TYPE_OFF, ID_OFF, X_OFF, Y_OFF = 0x200, 0x88, 0xB4, 0xEC, 0xF0
IID = 0
SPREAD_MAX = 0.05
IDLE_MAX_PX = 3.0   # centroid noise is 0-2 px; "zero" is 3 px or less
# "candidate instance" = a record that could be a fighter: non-zero type, aimed at the arena
# (x 0..2200 = PROVEN castle width) and standing or swinging near the floor band (measured live
# fighters at y 157..257, arena ground 192..257), present in every frame of the capture.
CAND_X = (-100.0, 2250.0)
CAND_Y = (60.0, 340.0)


def snapshot(pid):
    """[(addr, type, id, x, y)] for every record with a readable type and a finite x."""
    heaps = s._cached_heaps(pid) or [r for r in s.regions(pid) if r[1] - r[0] >= 1 << 20]
    reqs = [(a, b - a, f"/tmp/pos_{a:x}.bin") for a, b in heaps]
    out = []
    for (a, _b), raw in zip(heaps, n.memory_many(pid, reqs)):
        if not raw:
            continue
        u = np.frombuffer(raw[: len(raw) // 4 * 4], "<u4")
        if len(u) < Y_OFF // 4 + 2:
            continue
        f = u.view("<f4")
        idx = np.arange(0, len(u) - Y_OFF // 4 - 1, REC // 4)
        ty, ids = u[idx + TYPE_OFF // 4], u[idx + ID_OFF // 4]
        xs, ys = f[idx + X_OFF // 4], f[idx + Y_OFF // 4]
        with np.errstate(invalid="ignore"):
            ok = ((ty != 0) & (ids != 0) & (ids < 0x20000000)
                  & np.isfinite(xs) & np.isfinite(ys)
                  & (xs > CAND_X[0]) & (xs < CAND_X[1])
                  & (ys > CAND_Y[0]) & (ys < CAND_Y[1]))
        for j in np.nonzero(ok)[0]:
            out.append((a + int(idx[j]) * 4, int(ty[j]), int(ids[j]), float(xs[j]), float(ys[j])))
    return out


def capture(ep):
    pid, how, trace = rsp.enter_bound(iid=IID, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair how={how} trace={trace}")
        return None
    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 244/155 records")
        return None
    ctrl = (objs[244][0], objs[155][0])
    print(f"ep{ep} pid={pid} how={how} room={s.room_index(IID)} control 244@{ctrl[0]:#x} "
          f"155@{ctrl[1]:#x}", flush=True)
    frames = []
    try:
        n.keydown(IID, "d")
        t0 = time.time()

        def grab_frame(phase):
            px = grab(f":{88 + IID}")
            snap = snapshot(pid)
            y, o = (fighter(px, "yellow"), fighter(px, "orange")) if px else (None, None)
            if not y or not o or not snap:
                print(f"  {phase}: no drawn pair / empty snapshot -- skipped", flush=True)
                return
            frames.append({"phase": phase, "t": round(time.time() - t0, 2),
                           "y_scr": round(y["xc"], 1), "o_scr": round(o["xc"], 1),
                           "objects": snap, "room": s.room_index(IID)})
            print(f"  {phase} t={frames[-1]['t']:5.2f} yellow {y['xc']:.0f} orange {o['xc']:.0f}"
                  f" candidates {len(snap)}", flush=True)

        while time.time() - t0 < 6.2:
            grab_frame("D")
            time.sleep(0.7)
        n.keyup(IID, "d")
        t1 = time.time()
        while time.time() - t1 < 2.2:
            grab_frame("idle")
            time.sleep(0.7)
        n.keydown(IID, "a")
        t2 = time.time()
        while time.time() - t2 < 6.2:
            grab_frame("A")
            time.sleep(0.7)
    finally:
        for k in ("d", "a", "w", "s", "f", "g", "Left", "Right"):
            try:
                n.keyup(IID, k)
            except Exception:
                pass
    if len(frames) < 6:
        print(f"FAIL only {len(frames)} frames")
        return None
    return {"pid": pid, "ctrl": ctrl, "frames": frames}


def evaluate(cap):
    frames = cap["frames"]
    addrs = set(a for f in frames for a, _t, _i, _x, _y in f["objects"])
    meta = {}
    for f in frames:
        for a, t, i, x, y in f["objects"]:
            meta.setdefault(a, {"type": t, "ids": set(), "x": {}, "y": {}})
            meta[a]["ids"].add(i)
            meta[a]["x"][f["t"]] = x
            meta[a]["y"][f["t"]] = y
    # candidates present in EVERY frame
    cand = [a for a in addrs if all(f["t"] in meta[a]["x"] for f in frames)]
    cand = [a for a in cand if meta[a]["type"] != 0]
    # pair search
    d_scr = np.array([f["o_scr"] - f["y_scr"] for f in frames])
    ts = [f["t"] for f in frames]
    phases = [f["phase"] for f in frames]
    idle_t = [f["t"] for f in frames if f["phase"] == "idle"]
    d_t = [f["t"] for f in frames if f["phase"] == "D"]
    a_t = [f["t"] for f in frames if f["phase"] == "A"]

    def score(A, B):
        ax = np.array([meta[A]["x"][t] for t in ts])
        bx = np.array([meta[B]["x"][t] for t in ts])
        den = bx - ax
        if np.any(den == 0):
            return None
        z = d_scr / den
        fails = []
        if not np.all(z > 0):
            fails.append("z<=0")
        spread = float((z.max() - z.min()) / abs(z.mean())) if z.mean() else 9e9
        if spread > SPREAD_MAX:
            fails.append(f"spread {spread:.3f}")
        if len(meta[A]["ids"]) != 1:
            fails.append("A id unstable")
        idle_ok = None
        if len(idle_t) >= 2:
            idle_ok = abs(meta[A]["x"][idle_t[-1]] - meta[A]["x"][idle_t[0]]) <= IDLE_MAX_PX
            if not idle_ok:
                fails.append("A moves when idle")
        if len(d_t) >= 2:
            dd_ = meta[A]["x"][d_t[-1]] - meta[A]["x"][d_t[0]]
            if not dd_ > 0:
                fails.append(f"D delta {dd_:+.1f}")
        if len(a_t) >= 2:
            da_ = meta[A]["x"][a_t[-1]] - meta[A]["x"][a_t[0]]
            if not da_ < 0:
                fails.append(f"A delta {da_:+.1f}")
        order = all((meta[B]["x"][t] - meta[A]["x"][t] > 0) == (d_scr[i] > 0)
                    for i, t in enumerate(ts))
        if not order:
            fails.append("order mismatch")
        cross = sum(1 for i in range(1, len(d_scr)) if (d_scr[i] > 0) != (d_scr[i - 1] > 0))
        return {"A": A, "B": B, "z": z, "spread": spread, "fails": fails,
                "crossovers": cross, "idle_ok": idle_ok,
                "typeA": meta[A]["type"], "typeB": meta[B]["type"], "idA": sorted(meta[A]["ids"])}

    results = []
    print(f"  scanning {len(cand)} candidate instances -> {len(cand) * (len(cand) - 1)} pairs",
          flush=True)
    t_scan = time.time()
    for ai, A in enumerate(cand):
        if len(meta[A]["ids"]) != 1:      # cheap prune first: A must be one live instance
            continue
        ax = np.array([meta[A]["x"][t] for t in ts])
        if len(d_t) >= 2 and not ax[ts.index(d_t[-1])] > ax[ts.index(d_t[0])]:
            continue
        if len(a_t) >= 2 and not ax[ts.index(a_t[-1])] < ax[ts.index(a_t[0])]:
            continue
        for B in cand:
            if A == B:
                continue
            r = score(A, B)
            if r:
                results.append(r)
        if ai % 25 == 0:
            print(f"    {ai}/{len(cand)} A done, {len(results)} scored, "
                  f"{time.time() - t_scan:.1f}s", flush=True)
    results.sort(key=lambda r: (len(r["fails"]), r["spread"]))
    passing = [r for r in results if not r["fails"]]
    # control on the same frames
    cA, cB = cap["ctrl"]
    ctrl = score(cA, cB) if cA in meta and cB in meta else None
    print(f"\n{len(cand)} candidates present in all {len(frames)} frames; "
          f"{len(results)} pairs tested; {len(passing)} PASS")
    print("control 244/155:")
    if ctrl:
        for t, zz in zip(ts, ctrl["z"]):
            print(f"  t={t:5.2f} z={zz:+.3f}  mem244={meta[cA]['x'][t]:8.1f} "
                  f"mem155={meta[cB]['x'][t]:8.1f} den={meta[cB]['x'][t] - meta[cA]['x'][t]:8.1f}"
                  f" dscr={d_scr[ts.index(t)]:6.1f}")
        print(f"  control fails: {ctrl['fails'] or 'NONE (control passes!)'} spread={ctrl['spread']:.3f}")
    else:
        print("  control address absent in every frame")
    for r in passing:
        print(f"PASS A {r['A']:#x} type {r['typeA']} id {r['idA']} / B {r['B']:#x} type {r['typeB']}"
              f" spread {r['spread']:.3f} crossovers {r['crossovers']}")
    print("next best (diagnostic):")
    for r in results[:5]:
        print(f"  A {r['A']:#x} t{r['typeA']} / B {r['B']:#x} t{r['typeB']} spread {r['spread']:.3f}"
              f" fails {r['fails']}")
    return {"control": ctrl and {k: (v if k not in ("z",) else [round(float(x), 3) for x in v])
                                 for k, v in ctrl.items()},
            "passing": [{k: (v if k not in ("z",) else [round(float(x), 3) for x in v])
                         for k, v in r.items()} for r in passing],
            "n_candidates": len(cand), "n_pairs": len(results),
            "idle_frames": len(idle_t), "crossovers_scr": int(sum(
                1 for i in range(1, len(d_scr)) if (d_scr[i] > 0) != (d_scr[i - 1] > 0)))}


def main():
    eps = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    outdir = Path(os.path.expanduser("~/nf-p/pau86/results/pairing"))
    outdir.mkdir(parents=True, exist_ok=True)
    all_pass = 0
    for ep in range(1, eps + 1):
        cap = capture(ep)
        if not cap:
            continue
        res = evaluate(cap)
        all_pass += len(res["passing"])
        stamp = time.strftime("%Y%m%dT%H%M%SZ")
        json.dump({"episode": ep, "pid": cap["pid"], "result": res,
                   "frames": [{k: v for k, v in f.items() if k != "objects"} for f in cap["frames"]],
                   "objects_first_frame": cap["frames"][0]["objects"]},
                  open(outdir / f"pair_scan_ep{ep}_{stamp}.json", "w"), indent=1)
    print(f"\nTOTAL passing pairs over {eps} episode(s): {all_pass}")
    return 0 if all_pass else 2


if __name__ == "__main__":
    sys.exit(main())
