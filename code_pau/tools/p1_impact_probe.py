"""Does OUR swing cause the 244 id change? One row per id-change event, critic's table.

Rules are the critic's, written at 2026-11-30T10:14Z (DECISIONS) before this run:
one row per id-change event with, at t and t-1, the distance from direct +0xEC reads, our
attack key state / swing frame, x244 and x155 before and after, both ids, both drawn
centroids. PASS = >= 2 events with distance <= 60 px, our attack active within the preceding
200 ms, 244 x jump >= 100 px, 155 id and x unchanged. FAIL = any event without an attack,
distance > 60 px, 155 jumping too, or no x jump. No interpretation beyond those numbers.

Budget (fixed so it cannot overrun): 3 episodes x 60 s, 600 s hard deadline, one bounded
entry attempt, no relaunch loop, no instrumentation beyond the fields named above.

Roles (L76): P1 = object 155, the fighter our a/d keys move, drawn yellow; P2 = object 244,
the opponent, drawn orange. Offsets: +0xB4 id, +0xB8 type, +0xBC sprite, +0xEC x, +0xF0 y.
"""
import json
import os
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import pair_frame_table as pft     # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

P1, P2 = 155, 244
EPISODES, EPISODE_S, DEADLINE_S = 3, 60.0, 600.0
CONTACT_PX, WALK_PX, ATTACK_MS = 60.0, 55.0, 200.0
WALK_HOLD = 0.30        # a 0.10 s tap can be swallowed; 0.30 s survives a frame
GATE_PX = 15.0          # an episode counts as drivable only if a walk moves us this far
REC = 0x200
# The arena is 0..1943 px wide (docs/LAYOUT.md, L91) and a fighter's y sits in the floor band; a
# read outside that is a failed read, not a position. Attempt 22 steered on plan.x_max =
# 7.212844466726573e+22 because every recipe took whatever float it got (critic 16:02Z pt 5).
SANE_X, SANE_Y = (0.0, 1943.0), (-50.0, 300.0)
# Stricter than the bounds, because a freed or half-reused record reads as a small number inside
# them: measured 2026-12-02T18:5xZ in `tools/defect_checks.py`, the record the run was steering by
# read `(1.0, -1.0)` before a key press - inside both bounds, so `sane()` accepted it and the key
# check reported 1007 px of movement that was only the record becoming real. These are the numbers
# Pau's own `nidstate._all_record_xs` (origin/main nidstate.py:1113) uses to decide that a 0x200
# record is a candidate at all: `x > 0`, `15 < y < 300`. Match the code we steer with.
SANE_X_HARD, SANE_Y_HARD = (0.0, 2200.0), (15.0, 300.0)


def sane(x, y):
    """Is this a possible fighter position? False for NaN, inf, an off-screen read, and a dead record.

    Three failure classes are rejected, all of them measured here: NaN/inf (attempt 22's `7.2e22`),
    a position off the arena, and a freed record - `(0.0, 0.0)` twelve seconds after a press
    (`docs/reviews/R2-holdtest-20261202.md`, where it became -1025 px of movement) and `(1.0, -1.0)`
    in `tools/defect_checks.py`. The origin and negative-y cases sit inside the coarse bounds by
    construction, so both are explicit here and the y floor matches `nidstate._all_record_xs`.
    """
    try:
        return (x == x and y == y and SANE_X[0] < x <= SANE_X[1]
                and SANE_Y_HARD[0] < y < SANE_Y_HARD[1]
                and SANE_X_HARD[0] < x < SANE_X_HARD[1])
    except TypeError:
        return False


def fields(pid, addr):
    """id, type, sprite, x, y from a direct 0x200 read of one object, or None.

    A read whose x/y is off the screen returns None, so no recipe can steer on garbage: the same
    rule the accounting uses (`rig_gate.plausible`, 0..1943) now binds the per-tick reads too.
    """
    raw = n.memory(pid, addr, REC, "/tmp/p1i_%x.bin" % (addr & 0xFFFF))
    if not raw or len(raw) < REC:
        return None
    u = struct.unpack("<128I", raw)
    x = struct.unpack("<f", raw[0xEC:0xF0])[0]
    y = struct.unpack("<f", raw[0xF0:0xF4])[0]
    if not sane(x, y):
        return None
    return {"id": u[0xB4 // 4], "type": u[0xB8 // 4], "spr": u[0xBC // 4],
            "x": x, "y": y, "addr": addr}


def norm(pair):
    """{155:(addr,id,spr),244:(...)} either from find_player_objects or find_player_pair_near."""
    if not pair:
        return None
    out = {}
    for k in (P1, P2):
        v = pair.get(k)
        if not v:
            return None
        out[k] = v[0] if isinstance(v, (tuple, list)) else v
    return out


def bind_pair(pid):
    """Bind 155 to the record whose x ANSWERS OUR KEYS, then take the nearest 244 to it.

    A full scan can offer several 155 records; find_player_objects picks the nearest pair, and
    on 2026-11-30 that landed on one whose x stayed at 658.0 through d, a and f for two whole
    episodes (L79), so the probe measured nothing. Nothing else is read here: hold each way once
    and keep the instance that moves.
    """
    # Bounded, three tests: the entry can sit a few seconds in the stage-select/live state where
    # keys are ignored and start answering afterwards (2026-11-30 10:59Z run: the bind test read
    # 0.0 px, then 35 attacks landed at min |dx| = 0 px in the same episode). One 4 s wait, then
    # one Return (that stage's own confirmation key), then give up.
    best_moved = 0.0
    for attempt, wait in ((0, 0.0), (1, 4.0), (2, 2.0)):
        if attempt == 1:
            print("  bind test 0.0 px; waiting 4 s and re-testing", flush=True)
        if attempt == 2:
            print("  still no 155 answering; pressing Return once and re-testing", flush=True)
            n.key(0, "Return", hold=0.12)
        if wait:
            time.sleep(wait)
        got, moved = _bind_once(pid)
        best_moved = max(best_moved, moved)
        if got:
            return got, best_moved
    return None, best_moved


def _bind_once(pid):
    cands = dd.find_player_candidates(pid)
    if not cands.get(P1):
        return None, 0.0
    for addr, rid, spr in cands[P1]:
        f0 = fields(pid, addr)
        if f0 is None:
            continue
        n.key(0, "d", hold=WALK_HOLD)
        f1 = fields(pid, addr)
        n.key(0, "a", hold=WALK_HOLD)
        f2 = fields(pid, addr)
        if f1 is None or f2 is None:
            continue
        moved = max(abs(f1["x"] - f0["x"]), abs(f2["x"] - f1["x"]))
        print(f"  candidate 155@{addr:#x} id={rid} x {f0['x']:.1f} -> {f1['x']:.1f} -> "
              f"{f2['x']:.1f} (moved {moved:.1f} px)", flush=True)
        if moved >= GATE_PX:
            if not cands.get(P2):
                return None, moved
            near = min(cands[P2], key=lambda c: abs(c[0] - addr))
            return {P1: (addr, rid, spr), P2: near}, moved
    return None, 0.0


def resolve(pid, near):
    got = norm(dd.find_player_pair_near(pid, near) if near else None)
    if got:
        return got
    return norm(dd.find_player_objects(pid))


def drawn(disp):
    """Centroid of each drawn fighter in the floor band, or (None, None)."""
    px = pft.grab(disp)
    if not px:
        return None, None
    y = pft.fighter(px, "yellow")
    o = pft.fighter(px, "orange")
    return (None if not y else round(y["xc"], 1)), (None if not o else round(o["xc"], 1))


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    pair = resolve(pid, None)
    if not pair:
        print(f"FAIL no 155/244 pair on pid {pid}")
        return 1
    disp = (n._pids().get("0") or {}).get("display") or ":88"
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    outdir = f"/home/ruggsea/nf-p/pau86/results/runs/p1_impact_{stamp}"
    os.makedirs(outdir, exist_ok=True)
    print(f"start pid={pid} how={how} display={disp} pair={pair} out={outdir}", flush=True)

    rows, t_begin = [], time.time()
    for ep in range(EPISODES):
        if time.time() - t_begin > DEADLINE_S:
            print("deadline reached, stopping", flush=True)
            break
        a1, a2 = pair[P1], pair[P2]
        prev, last_atk, t_ep, n_tick = None, 0.0, time.time(), 0
        last1 = last2 = None
        n_atk, n_close, dmin = 0, 0, 1e9
        # DRIVABILITY GATE. Twice now the entry accepted a pair the keys do not move
        # (L52/L78: 155+0xEC frozen through d, a and f while 244 moved), and an episode in
        # that state measures nothing. Hold each way once and say what happened.
        bound, moved = bind_pair(pid)
        if bound:
            pair = bound
            a1, a2 = pair[P1][0], pair[P2][0]
        print(f"episode {ep}: 155@{a1:#x} 244@{a2:#x} moved {moved:.1f} px, "
              f"drivable={moved >= GATE_PX}", flush=True)
        while time.time() - t_ep < EPISODE_S and time.time() - t_begin <= DEADLINE_S:
            f1, f2 = fields(pid, a1), fields(pid, a2)
            if f1 is None or f2 is None:
                pair = resolve(pid, a1) or pair
                a1, a2 = pair[P1], pair[P2]
                time.sleep(0.05)
                continue
            now, n_tick = time.time(), n_tick + 1
            last1, last2 = f1["id"], f2["id"]
            dx = f2["x"] - f1["x"]
            if abs(dx) > WALK_PX:                       # close the distance
                n.key(0, "d" if dx > 0 else "a",
                      hold=0.50 if abs(dx) > 400 else WALK_HOLD)
                if abs(dx) <= 3 * WALK_PX:              # swing on the way in, so a change
                    n.key(0, "f", hold=0.12)            # inside 200 ms is never orphaned
                    last_atk = time.time()
            else:                                       # inside the criteria's range: swing
                n.key(0, "f", hold=0.12)
                last_atk, n_atk, n_close = time.time(), n_atk + 1, n_close + 1
            dmin = min(dmin, abs(dx))

            if prev and (f1["id"] != prev[0]["id"] or f2["id"] != prev[1]["id"]):
                ms_atk = (now - last_atk) * 1000.0
                time.sleep(0.15)                        # let the respawn instance settle
                pair = resolve(pid, a1) or pair
                a1, a2 = pair[P1], pair[P2]
                p1a, p2a = fields(pid, a1), fields(pid, a2)
                dy, do = drawn(disp)
                b1, b2 = prev[0], prev[1]
                row = {"ep": ep, "t": round(time.time() - t_begin, 2),
                       "tick": prev[2],
                       "d_t": round(abs(b2["x"] - b1["x"]), 1),
                       "d_prev": prev[3],
                       "ms_since_attack": round(ms_atk, 0),
                       "x155_before": round(b1["x"], 1), "x155_after": None if not p1a else round(p1a["x"], 1),
                       "x244_before": round(b2["x"], 1), "x244_after": None if not p2a else round(p2a["x"], 1),
                       "id155_before": b1["id"], "id155_after": None if not p1a else p1a["id"],
                       "id244_before": b2["id"], "id244_after": None if not p2a else p2a["id"],
                       "jump244": None if not p2a else round(abs(p2a["x"] - b2["x"]), 1),
                       "jump155": None if not p1a else round(abs(p1a["x"] - b1["x"]), 1),
                       "drawn_yellow": dy, "drawn_orange": do,
                       "addr244": None if not p2a else hex(p2a["addr"]),
                       "addr155": None if not p1a else hex(p1a["addr"])}
                rows.append(row)
                print("EVENT " + json.dumps(row, sort_keys=True), flush=True)
                prev = None
                continue
            prev = (f1, f2, n_tick, round(abs(dx), 1))
        print(f"episode {ep}: {n_tick} ticks, {n_atk} attacks pressed in range, "
              f"min |dx155-244|={dmin:.0f} px, ids 155={last1} 244={last2}, "
              f"events so far {len(rows)}", flush=True)

    ok = [r for r in rows
          if r["d_t"] <= CONTACT_PX and r["ms_since_attack"] <= ATTACK_MS
          and (r["jump244"] or 0) >= 100.0
          and r["id155_before"] == r["id155_after"] and (r["jump155"] or 0) < 100.0]
    bad = [r for r in rows if r not in ok]
    verdict = "PASS" if (len(ok) >= 2 and not bad) else "FAIL"
    print(f"\nSUMMARY events={len(rows)} pass={len(ok)} fail={len(bad)} "
          f"verdict={verdict} of={EPISODES} episodes", flush=True)
    for r in rows:
        why = "pass" if r in ok else "fail:" + ",".join(
            ([f"d_t={r['d_t']}>{CONTACT_PX:.0f}"] if r["d_t"] > CONTACT_PX else [])
            + ([f"attack={r['ms_since_attack']:.0f}ms"] if r["ms_since_attack"] > ATTACK_MS else [])
            + ([f"jump244={r['jump244']}"] if (r["jump244"] or 0) < 100.0 else [])
            + (["155 too"] if r["id155_before"] != r["id155_after"] or (r["jump155"] or 0) >= 100.0 else []))
        print(f"  t={r['t']:6.1f}s d_t={r['d_t']:6.1f} d_prev={r['d_prev']} "
              f"atk={r['ms_since_attack']:5.0f}ms x244 {r['x244_before']}->{r['x244_after']} "
              f"jump={r['jump244']} x155 {r['x155_before']}->{r['x155_after']} "
              f"ids {r['id155_before']}/{r['id244_before']}->{r['id155_after']}/{r['id244_after']} "
              f"drawn y/o {r['drawn_yellow']}/{r['drawn_orange']} {why}", flush=True)
    with open(os.path.join(outdir, "events.json"), "w") as fh:
        json.dump({"pid": pid, "display": disp, "verdict": verdict, "criteria": {
            "contact_px": CONTACT_PX, "attack_ms": ATTACK_MS, "jump_px": 100,
            "episodes": EPISODES, "episode_s": EPISODE_S}, "rows": rows}, fh, indent=1)
    return 0 if verdict == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
