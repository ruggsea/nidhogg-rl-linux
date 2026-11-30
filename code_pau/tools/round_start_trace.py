"""START-OF-ROUND GATE (critic 2026-11-30T13:4xZ): staged 40 s timeline, key-locked signed dx.

The identical triple `155@0x190da00 id=102642 x=1112.0` on three fresh pids proves a deterministic
room-29 spawn, not a pre-round window: a live-but-idle round with dropped input looks the same, and
"movement with no key held" is not a round-start marker (idle fighters do not move either, while
attract demos and camera pans do). The only valid round-live observable is therefore a
**key-locked signed dx**: `sign(dx) == sign(key)` on the bound 155 in room 29, after a no-key
baseline of dx = 0, with y ~ 192.

Timeline (one launch, this round's only measurement):
  A  0-15 s   passive: samples only, plus d (on 155) and Right (on 244) probes at 2/6/10/14 s.
              A probe of 0 px at every stage A means no self-expiring countdown/intro lock.
  B 15-28 s   a single `Return` at 15 s, then the same probes at 18/22/26 s. 0 px => Return is
              not the starter.
  C 28-40 s   a single `Escape` at 28 s (pause menu) and `Escape` again at 36 s to close, probes at
              31/35/39 s, screenshots at 14.5 / 28.5 / 38.5 s. 0 px => the pre-round reading is dead.

Every sample logs room, the bound 155 and the 244 (`id`, `x`, `y`), and the key state. The binding is
`(slot, id)`, validated every sample, re-enumerated and re-bound on a lost id or a failed read (L82);
each re-bind is printed. No `a` press anywhere, and no key at all outside an arena room.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/round_start_trace.py
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                             # noqa: E402
from tools import death_detector as dd           # noqa: E402
from tools import room_sequence_proof as rsp     # noqa: E402
from tools.outcome_events import ARENA_ROOMS     # noqa: E402
from tools.p1_impact_probe import fields, P1, P2  # noqa: E402

SECONDS, DT = 40.0, 0.5
PID = 0
PROBE_HOLD = 0.30            # a 0.10 s tap is swallowed on this build (L79)
PROBES = [(2, "d"), (6, "d"), (10, "d"), (14, "d"),
          (18, "d"), (22, "d"), (26, "d"),
          (31, "d"), (35, "d"), (39, "d")]          # key 155 is probed with d, 244 with Right
RETURN_AT, ESC_AT, ESC_CLOSE_AT = 15.0, 28.0, 36.0
SHOTS_AT = (14.5, 28.5, 38.5)
MOVE_PX = 2.0
RUN = Path("/home/ruggsea/nf-p/pau86/results/runs")


def stage_of(t):
    return "A-passive" if t < RETURN_AT else "B-Return" if t < ESC_AT else "C-Escape"


def plausible(cands, typ):
    """Records that are really objects: an instance id in 90000..200000, a finite x in 0..1943.
    The small-int look-alikes (ids 7, 23, 153, 21845, 32372) are dropped here, not in the scan."""
    out = []
    for addr, rid, spr in cands.get(typ) or []:
        f = fields(PID, addr)
        if f and 90000 <= rid <= 200000 and 0.0 <= f["x"] <= 1943.0:
            out.append((addr, rid, spr, f["x"], f["y"]))
    return out


def pick(cands, typ, last_x):
    """One candidate: take it. Several: nearest x to the last good read (L82 rule)."""
    lst = plausible(cands, typ)
    if not lst:
        return None
    return min(lst, key=lambda c: abs(c[3] - last_x)) if last_x is not None else lst[0]


def bind_by_key(cands):
    """155 = the plausible 155 record a `d` press moves; if none moves, the floor one nearest
    y = 192 (the arena ground), which is the record the gate has been failing on."""
    lst = plausible(cands, P1)
    for c in lst:
        f0 = fields(PID, c[0])
        n.key(0, "d", hold=PROBE_HOLD)
        time.sleep(0.15)
        f1 = fields(PID, c[0])
        dx = f1["x"] - f0["x"] if all((f0, f1)) else None
        print(f"BIND-TEST 155@{c[0]:#x} id={c[1]} y={c[4]:.1f} d -> dx={dx}", flush=True)
        if dx is not None and abs(dx) >= MOVE_PX:
            return c, f"key-test dx={dx:+.1f} px"
    if not lst:
        return None, "no plausible 155"
    return min(lst, key=lambda c: (abs(c[4] - 192.0), abs(c[3] - 1112.0))), "none-answered"


def valid(f):
    return bool(f) and f["id"] != 0 and 0.0 <= f["x"] <= 1943.0


def main():
    global PID
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    PID = pid
    if not pid:
        print(f"TRACE FAIL no bound pair (how={how} trace={trace})")
        return 1
    print(f"TRACE pid={pid} how={how} entry={trace}", flush=True)
    cands = dd.find_player_candidates(pid)
    b1, howbind = bind_by_key(cands)
    b2 = pick(cands, P2, b1[3] if b1 else None)
    if not b1 or not b2:
        print(f"TRACE FAIL no plausible pair cands={ {k: len(v) for k, v in cands.items()} }")
        return 1
    print(f"BOUND 155@{b1[0]:#x} id={b1[1]} y={b1[4]:.1f} 244@{b2[0]:#x} id={b2[1]} "
          f"how={howbind}", flush=True)

    probes, samples, rebinds, shots = [], [], 0, []
    t0, nxt, shot_i = time.time(), 0, 0
    presses = {"Return": False, "Escape": False, "Escape-close": False}
    while True:
        t = time.time() - t0
        if t >= SECONDS:
            break
        room = rsp.room_index(0)
        f1, f2 = fields(pid, b1[0]), fields(pid, b2[0])
        if not valid(f1) or not valid(f2):                 # stale binding (L82): re-enumerate
            cands = dd.find_player_candidates(pid)
            n1 = pick(cands, P1, (f1 or {}).get("x"))
            n2 = pick(cands, P2, (f2 or {}).get("x"))
            if n1 and n2 and (n1[0] != b1[0] or n2[0] != b2[0]):
                print(f"t={t:5.1f} REBIND 155 {b1[0]:#x}/id{b1[1]} -> {n1[0]:#x}/id{n1[1]}, "
                      f"244 {b2[0]:#x}/id{b2[1]} -> {n2[0]:#x}/id{n2[1]}", flush=True)
                b1, b2, rebinds = n1, n2, rebinds + 1
                f1, f2 = fields(pid, b1[0]), fields(pid, b2[0])
        samples.append({"t": round(t, 2), "room": room, "stage": stage_of(t),
                        "x155": f1 and round(f1["x"], 1), "y155": f1 and round(f1["y"], 1),
                        "id155": f1 and f1["id"],
                        "x244": f2 and round(f2["x"], 1), "y244": f2 and round(f2["y"], 1),
                        "id244": f2 and f2["id"]})
        print(f"t={t:5.1f} {stage_of(t):9s} room={room} "
              f"155 id={f1 and f1['id']} x={f1 and round(f1['x'], 1)} y={f1 and round(f1['y'], 1)}"
              f" | 244 id={f2 and f2['id']} x={f2 and round(f2['x'], 1)} "
              f"y={f2 and round(f2['y'], 1)}", flush=True)

        if room in ARENA_ROOMS:                            # never press outside an arena
            if not presses["Return"] and t >= RETURN_AT:
                presses["Return"] = True
                n.key(0, "Return", hold=0.12)
                print(f"t={t:5.1f} PRESS Return", flush=True)
            elif not presses["Escape"] and t >= ESC_AT:
                presses["Escape"] = True
                n.key(0, "Escape", hold=0.12)
                print(f"t={t:5.1f} PRESS Escape (pause menu)", flush=True)
            elif not presses["Escape-close"] and t >= ESC_CLOSE_AT:
                presses["Escape-close"] = True
                n.key(0, "Escape", hold=0.12)
                print(f"t={t:5.1f} PRESS Escape (close menu)", flush=True)

        if nxt < len(PROBES) and t >= PROBES[nxt][0] and room in ARENA_ROOMS:
            key = PROBES[nxt][1]
            nxt += 1
            before = fields(pid, b1[0])
            n.key(0, key, hold=PROBE_HOLD)
            time.sleep(0.15)
            after = fields(pid, b1[0])
            right_before = fields(pid, b2[0])
            n.key(0, "Right", hold=PROBE_HOLD)
            time.sleep(0.15)
            right_after = fields(pid, b2[0])
            d1 = round(after["x"] - before["x"], 1) if all((before, after)) else None
            d2 = round(right_after["x"] - right_before["x"], 1) if all((right_before,
                                                                       right_after)) else None
            probes.append({"t": round(t, 1), "stage": stage_of(t), "key": key, "dx155": d1,
                           "dx244_right": d2, "y155": before and before["y"]})
            print(f"t={t:5.1f} PROBE {stage_of(t):9s} d on 155 -> dx={d1} | "
                  f"Right on 244 -> dx={d2}", flush=True)

        if shot_i < len(SHOTS_AT) and t >= SHOTS_AT[shot_i]:
            p = f"/tmp/startgate_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}_{shot_i}.png"
            shots.append(n.grab(0, p) or p)
            print(f"t={t:5.1f} SHOT {shots[-1]}", flush=True)
            shot_i += 1
        time.sleep(max(0.0, DT - (time.time() - t0 - t)))

    locked = [p for p in probes if p["dx155"] is not None and abs(p["dx155"]) >= MOVE_PX]
    signed = [p for p in locked if p["dx155"] > 0]          # d is +x: sign must match the key
    out = {"pid": pid, "how": how, "entry": trace, "probes": probes, "presses": presses,
           "rebinds": rebinds, "shots": shots, "samples": samples}
    path = RUN / f"startgate_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    RUN.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    print(f"STARTGATE samples={len(samples)} rebinds={rebinds} probes={len(probes)} "
          f"moved={[(p['stage'], p['t'], p['dx155']) for p in locked]} "
          f"signed_d={[(p['stage'], p['t'], p['dx155']) for p in signed]} "
          f"shots={shots} json={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
