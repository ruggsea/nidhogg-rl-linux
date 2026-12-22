"""Is instance 0 in a live, drivable match? One line: the ACTOR's x over 30 s.

No record name is trusted. The type word is not a stable label for our fighter: today the record
the old gate pressed (`+0xB8 == 155`) is either a parked READY leftover at y = 160.0, or absent, or
a small-integer look-alike at x = 0, y = 0 — while the record our keys move was `+0xB8 == 244`
(L88/L89, pixels). So every launch first runs an IDENTITY step and only then key-tests what it found:

  IDENT  one `d` press per plausible fighter record (either type, instance id 90000..200000,
         x in 0..1943, y in 170..260 — the arena floor band, so a parked y = 160 record is out),
         each followed by a 1.6 s settle, because a press takes 0.5-1.1 s to move a record (L87).
         actor = the record whose x moved +x. The drawn yellow centroid is read in the same
         window and printed beside it, so the actor can be checked against pixels, not names.
         Neither record moving = fail with the deltas printed; no guess.

  GATE   d 10 s, a 10 s on the actor, then P2 Left/Right on the nearest other plausible record;
         re-identify (press-test) if the actor's read clears or goes non-finite.

  ~/nf-p/venv/bin/python tools/rig_gate.py
"""
import os
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import death_detector as dd            # noqa: E402
from tools import room_sequence_proof as rsp      # noqa: E402
from tools.p1_impact_probe import fields, P1, P2, WALK_HOLD  # noqa: E402
from tools.pair_frame_table import grab, fighter  # noqa: E402

SECONDS, KEY_S = 30.0, 10.0
CHECK_S, STALE_X, MIN_PX = 5.0, 1.0, 2.0
SETTLE = 1.6            # a press lands 0.5-1.1 s later (L87); never read before this
MAX_REBIND = 4
KEYS = ["w", "space", "s", "Up", "Down", "k", "j", "shift", "ctrl", "x", "Return"]
ANIM_KEYS = ["w", "space", "s", "Up", "Down", "k", "j", "shift", "ctrl", "x",
             "l", "o", "q", "e", "z"]
GOAL_S = 60.0           # goal-line walk window inside a passing launch
STALL_N = 12            # ~4 s without 1 px of forward progress = pinned at a wall
FLOOR = 150.0           # d/a span that counts as driven. Not invented: it is the liveness gate the
                        # project already uses (`docs/OUTCOME_MANIFEST.md`, p1x_range >= 150 px), and
                        # it sits in the gap between the eight d/a spans measured so far --
                        # 1370, 1117, 201, 182 (driven) against 121 (one press per probe), 7, 0, 0.
                        # Our actor's answer is the ONLY gate; the opponent is printed, not gated.


def plausible(pid, types=(P1, P2)):
    """Fighter-slot candidates from BOTH type words: plausible instance id, arena-floor y."""
    c = dd.find_player_candidates(pid, types=types)
    out = []
    for t in types:
        for addr, rid, spr in c.get(t, []):
            f = fields(pid, addr)
            if f and 90000 <= rid <= 200000 and 0.0 <= f["x"] <= 1943.0 and 170.0 <= f["y"] <= 260.0:
                out.append({"addr": addr, "type": t, "id": rid, "spr": spr,
                            "x": round(f["x"], 1), "y": round(f["y"], 1)})
    return out


def yellow_xc():
    px = grab(":88")
    c = fighter(px, "yellow") if px else None
    return c["xc"] if c else None


def identity(pid):
    """Actor = the plausible record a `d` press moves +x, checked against the drawn yellow."""
    rows = []
    for c in plausible(pid):
        f0, y0 = fields(pid, c["addr"]), yellow_xc()
        n.key(0, "d", hold=0.30)
        time.sleep(SETTLE)
        f1, y1 = fields(pid, c["addr"]), yellow_xc()
        dx = round(f1["x"] - f0["x"], 1) if f0 and f1 else None
        dy = round(y1 - y0, 1) if y0 is not None and y1 is not None else None
        rows.append((c, dx, dy))
        print(f"  ident type{c['type']}@{c['addr']:#x} id={c['id']} y={c['y']:.1f} "
              f"key_d={'None' if dx is None else f'{dx:+.1f}'} "
              f"drawn_yellow={'None' if dy is None else f'{dy:+.1f}'}", flush=True)
    actor = next((r for r in rows if r[1] is not None and r[1] >= MIN_PX), None)
    if not actor:
        return None, rows
    c, dx, dy = actor
    consistent = dy is not None and (dx > 0) == (dy > 0) and abs(dy) >= 0.5
    print(f"IDENT actor={c['addr']:#x} id={c['id']} type={c['type']} key_d={dx:+.1f} "
          f"drawn_yellow={'None' if dy is None else f'{dy:+.1f}'} consistent={consistent}",
          flush=True)
    return c, rows


def enumerate_keys(pid, a1):
    """Which key lifts the fighter off its y? One launch, fixed 1.5 s gaps, d released.

    y is smaller upward in this record, so a jump shows as y_min < y_before; both bounds and the x
    the key moved are printed per key. `d` is released first so a walk cannot mask an arc. Return
    goes last: it is the menu key and costs the launch.
    """
    n.keyup(0, "d")
    found = []
    for k in KEYS:
        f0 = fields(pid, a1)
        if not f0:
            print(f"KEY {k:<7} actor read gone, stopping", flush=True)
            break
        y0, x0 = round(f0["y"], 1), round(f0["x"], 1)
        n.key(0, k, hold=0.12)
        ys = []
        for _ in range(5):
            time.sleep(0.2)
            f = fields(pid, a1)
            if f:
                ys.append(round(f["y"], 1))
        f1 = fields(pid, a1)
        dx = round(f1["x"] - x0, 1) if f1 else None
        lifted = bool(ys) and min(ys) < y0 - 4.0
        print(f"KEY {k:<7} y_before={y0} y_min={min(ys) if ys else None} "
              f"y_max={max(ys) if ys else None} x_moved={dx} lifted={lifted}", flush=True)
        if lifted:
            found.append((k, round(y0 - min(ys), 1)))
        time.sleep(1.5)
    print(f"KEYS_RESULT lifts={found}", flush=True)
    f0 = fields(pid, a1)                                  # positive control: were keys received AT ALL?
    if f0:
        n.key(0, "d", hold=0.30)
        time.sleep(SETTLE)
        f1 = fields(pid, a1)
        print(f"KEY d_control x_before={round(f0['x'], 1)} "
              f"x_after={None if not f1 else round(f1['x'], 1)} "
              f"dx={None if not f1 else round(f1['x'] - f0['x'], 1)} "
              f"keys_received={bool(f1 and abs(f1['x'] - f0['x']) >= 2)}", flush=True)
    return found[0][0] if found else None


def raw_window(pid, addr, size):
    b = n.memory(pid, addr, size, "/tmp/wj_%x.bin" % (addr & 0xFFFF))
    return b if b and len(b) >= size else None


def anim_probe(pid, a1):
    """Which key drives the animation index out of the walk range? A jump shows as a NEW index.

    y stays 192.0 whatever we press, so the index at +0x058 (which moves 33..49 during a w press,
    L93) is the tell: the sprite's animation is what changes when a fighter does something. Each
    key is held 600 ms with seven 0.1 s samples taken INSIDE the hold, so a two-frame animation
    cannot slip between samples. d is released first, and a d control at the end shows the same
    launch was receiving keys. The 4-byte words 0x48..0x78 are printed when any of them moves.
    """
    n.keyup(0, "d")
    LO, HI = 33, 49

    def sample():
        w = raw_window(pid, a1, 0x80)
        if not w:
            return None, None
        return struct.unpack("<I", w[0x58:0x5C])[0], struct.unpack("<12I", w[0x48:0x78])

    hits = []
    for k in ANIM_KEYS:
        n.keydown(0, k)
        vals, friends = [], []
        for _ in range(7):
            time.sleep(0.1)
            i, fr = sample()
            if i is not None:
                vals.append(i)
                friends.append(fr)
        n.keyup(0, k)
        outside = sorted({v for v in vals if v < LO or v > HI})
        print(f"ANIM key={k:<6} idx_min={min(vals) if vals else None} "
              f"idx_max={max(vals) if vals else None} outside_33_49={outside} vals={vals}",
              flush=True)
        if outside:
            hits.append((k, outside))
        if friends:
            b = friends[0]
            moved = [hex(0x48 + 4 * j) for j in range(len(b))
                     if any(f[j] != b[j] for f in friends)]
            if moved:
                print(f"  friends_moved={moved}", flush=True)
        time.sleep(1.0)

    f0 = fields(pid, a1)
    n.keydown(0, "d")
    time.sleep(0.6)
    n.keyup(0, "d")
    time.sleep(SETTLE)
    f1 = fields(pid, a1)
    print(f"ANIM d_control dx={None if not (f0 and f1) else round(f1['x'] - f0['x'], 1)} "
          f"keys_received={bool(f0 and f1 and abs(f1['x'] - f0['x']) >= 2)}", flush=True)
    print(f"ANIM_RESULT jump_key={hits[0][0] if hits else 'none'}", flush=True)
    return hits[0][0] if hits else None


def jump_diagnose(pid, a1, key="w"):
    """Is the jump (a) visible but in another field, or (b) not reachable from our injection?

    (1) Four frames around one press: before, +150 ms, +400 ms, +800 ms. If the sprite leaves the
        ground in any of them while the record's y stays 192.0, y is the floor position and the
        height lives elsewhere.
    (2) The raw record window (+0x00..+0x140) during repeated presses: every 4-byte offset whose
        value changes during a press and returns to its pre-press value afterwards, with int and
        float ranges. A jump needs a height or a vertical velocity to oscillate; that offset is it.
    """
    n.keyup(0, "d")
    time.sleep(0.5)
    n.grab(0, "/tmp/wjump_0_before.png")
    n.key(0, key, hold=0.12)
    t0 = time.time()
    for name, tgt in (("1_150ms", 0.15), ("2_400ms", 0.40), ("3_800ms", 0.80)):
        while time.time() - t0 < tgt:
            time.sleep(0.01)
        n.grab(0, "/tmp/wjump_%s.png" % name)
    print(f"VISUAL key={key} frames=/tmp/wjump_0_before.png /tmp/wjump_1_150ms.png "
          f"/tmp/wjump_2_400ms.png /tmp/wjump_3_800ms.png", flush=True)

    SZ = 0x140
    time.sleep(1.0)
    a = raw_window(pid, a1, SZ)
    time.sleep(0.6)
    base = raw_window(pid, a1, SZ)
    noisy = {o for o in range(0, SZ, 4) if a and base and a[o:o + 4] != base[o:o + 4]}
    series = {}
    for _ in range(4):
        n.key(0, key, hold=0.12)
        for _ in range(6):
            time.sleep(0.1)
            w = raw_window(pid, a1, SZ)
            if not w:
                continue
            for o in range(0, SZ, 4):
                series.setdefault(o, []).append(w[o:o + 4])
    time.sleep(1.5)
    final = raw_window(pid, a1, SZ)
    rows = []
    for o in range(0, SZ, 4):
        vals = series.get(o)
        if o in noisy or not vals or not base or not final:
            continue
        if len(set(vals)) > 1 and final[o:o + 4] == base[o:o + 4]:
            ints = [struct.unpack("<I", v)[0] for v in vals]
            flts = [struct.unpack("<f", v)[0] for v in vals]
            rows.append((o, struct.unpack("<I", base[o:o + 4])[0], min(ints), max(ints),
                         round(min(flts), 3), round(max(flts), 3)))
    print(f"WINDOW size=0x{SZ:x} noisy_offsets={len(noisy)} oscillating_and_returned={len(rows)}",
          flush=True)
    for o, b, lo, hi, flo, fhi in rows[:24]:
        print(f"  off=0x{o:03x} base_int={b} int_range={lo}..{hi} "
              f"float_range={flo}..{fhi} returned=True", flush=True)


def goal_walk(pid, a1, jump_key="w", other_x=None):
    """Hold d to the goal line; at contact, jump with d still held.

    The ceiling is the opponent, not a wall: three processes stop at x 1262 (L90), about one
    contact range short of the opponent record at 1236, in an arena that runs 0..1943. So the walk
    is walk -> jump at contact -> keep walking, and a room change out of 29 is the outcome. Which
    key jumps is not assumed: the animation probe holds each candidate 600 ms and prints the index
    at +0x058 per key, so the key is shown by the sprite's own animation, not by a mapping. Same for the idle control (a
    no-key window, so the travel can be attributed to the key) and the direction-flip count.
    """
    if os.environ.get("DIAG") == "1":
        jump_diagnose(pid, a1)
    found = anim_probe(pid, a1) if os.environ.get("ENUM") != "1" else enumerate_keys(pid, a1)
    if n.in_menu(0):
        n.grab(0, "/tmp/menu_controls.png")   # the pause menu is where the controls are shown
        print("WALK skipped: Return left a menu up; frame -> /tmp/menu_controls.png", flush=True)
        return
    jump_key, moved = (found, True) if found else (None, False)   # an index outside the walk
                        # range is the jump even when y never moves (L93)

    t_idle, idle_x = time.time(), []
    while time.time() - t_idle < 3.0:                     # idle control: no key at all
        time.sleep(0.3)
        f = fields(pid, a1)
        if f:
            idle_x.append(f["x"])
    print(f"WALK idle x_range={round(max(idle_x) - min(idle_x), 1) if len(idle_x) > 1 else None} "
          f"over {len(idle_x)} samples in 3 s", flush=True)

    t0, xs, ys, rooms, left_to, t_left, stall, last, jumps = time.time(), [], [], [], None, None, 0, None, 0
    while time.time() - t0 < GOAL_S:
        n.key(0, "d", hold=WALK_HOLD)
        f, r = fields(pid, a1), rsp.room_index(0)
        if f:
            xs.append(round(f["x"], 1))
            ys.append(round(f["y"], 1))
            stall = stall + 1 if last is not None and abs(f["x"] - last) < 1.0 else 0
            last = f["x"]
        rooms.append(r)
        print(f"WALK tick t={time.time() - t0:5.1f}s x={None if not f else round(f['x'], 1)} "
              f"y={None if not f else round(f['y'], 1)} room={r}", flush=True)
        if r is not None and r != 29:
            left_to, t_left = r, round(time.time() - t0, 1)
            break
        if stall >= STALL_N:
            near = other_x is None or last is None or abs(other_x - last) <= 60.0
            if near and jumps < 6 and moved:      # only a key shown to lift y is used
                jumps += 1
                print(f"JUMP at t={time.time() - t0:5.1f}s x={last} contact_range={near} "
                      f"(other_x={other_x}) key={jump_key}", flush=True)
                n.keydown(0, "d")                    # d stays held through the whole jump
                try:
                    time.sleep(0.08)
                    n.key(0, jump_key, hold=0.10)
                    for _ in range(10):
                        time.sleep(0.14)
                        f, r = fields(pid, a1), rsp.room_index(0)
                        if f:
                            xs.append(round(f["x"], 1))
                            ys.append(round(f["y"], 1))
                        rooms.append(r)
                        print(f"WALK tick t={time.time() - t0:5.1f}s "
                              f"x={None if not f else round(f['x'], 1)} "
                              f"y={None if not f else round(f['y'], 1)} room={r} (d held)", flush=True)
                        if r is not None and r != 29:
                            left_to, t_left = r, round(time.time() - t0, 1)
                            break
                finally:
                    n.keyup(0, "d")
                stall, last = 0, xs[-1] if xs else last
                if left_to is not None:
                    break
                continue
            break

    d = [round(b - a, 1) for a, b in zip(xs, xs[1:]) if abs(b - a) >= 1.0]
    flips = sum(1 for a, b in zip(d, d[1:]) if a * b < 0)
    tail = xs[-30:]
    print(f"WALK actor={a1:#x} x_start={xs[0] if xs else None} "
          f"x_max={max(xs) if xs else None} x_end={xs[-1] if xs else None} "
          f"y_min={min(ys) if ys else None} jumps={jumps} samples={len(xs)} "
          f"room_29_in={sum(1 for r in rooms if r == 29)}/{len(rooms)} "
          f"room_left={'none' if left_to is None else f'29->{left_to} at t={t_left}s'} "
          f"dir_flips={flips}/{len(d)} tail_range={round(max(tail) - min(tail), 1) if tail else None}",
          flush=True)


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"GATE FAIL no bound pair (how={how} trace={trace})")
        return 1
    actor, rows = identity(pid)
    if not actor:
        print(f"GATE FAIL no record answered d at entry (deltas={[(hex(r[0]['addr']), r[1]) for r in rows]})")
        return 2
    a1 = actor["addr"]
    others = [c for c in plausible(pid) if c["addr"] != a1]
    opp = min(others, key=lambda c: abs(c["x"] - actor["x"])) if others else None
    a2 = opp["addr"] if opp else None
    other_s = f"{a2:#x} id={opp['id']}" if opp else "none"
    print(f"bound pid={pid} how={how} actor={a1:#x} id={actor['id']} other={other_s} "
          f"walk starts now", flush=True)

    xs1, xs2, rooms, rebinds, t_check = [], [], [], 0, 0.0
    t0 = time.time()
    while time.time() - t0 < SECONDS:
        t = time.time() - t0
        f1 = fields(pid, a1)
        stale = f1 is None or f1["x"] <= STALE_X
        if stale and rebinds < MAX_REBIND:      # re-identify only on a cleared read (L82),
            t_check = time.time()               # never on a cadence: a press costs 1.6 s
            got, _ = identity(pid)
            if got:
                actor, a1, rebinds = got, got["addr"], rebinds + 1
                others = [c for c in plausible(pid) if c["addr"] != a1]
                a2 = min(others, key=lambda c: abs(c["x"] - actor["x"]))["addr"] if others else a2
            continue
        n.key(0, "d" if t < KEY_S else "a", hold=WALK_HOLD)
        f1 = fields(pid, a1)
        f2 = fields(pid, a2) if a2 else None
        if f1:
            xs1.append(f1["x"])
        if f2:
            xs2.append(f2["x"])
        rooms.append(rsp.room_index(0))
    sp1 = max(xs1) - min(xs1) if xs1 else 0.0

    p2xs = []
    if a2:
        for k in ("Left", "Right"):
            n.key(0, k, hold=1.0)
            time.sleep(0.2)
            f2 = fields(pid, a2)
            if f2:
                p2xs.append(f2["x"])
    sp2 = max(p2xs) - min(p2xs) if len(p2xs) > 1 else 0.0
    read_rooms = [r for r in rooms if r is not None]
    bad_room = sum(1 for r in read_rooms if r != 29)
    ok = sp1 >= FLOOR and bad_room == 0 and len(xs1) >= 20
    print(f"GATE actor type{actor['type']}@{a1:#x} id={actor['id']} span={sp1:.0f} px over "
          f"{len(xs1)} samples under d/a (drivable={sp1 >= FLOOR}, floor={FLOOR:.0f}) "
          f"room=29 in {len(read_rooms) - bad_room}/{len(read_rooms)}  "
          f"other={a2 and hex(a2)} span={sp2:.0f} px under P2 keys (drivable={sp2 >= FLOOR}, "
          f"information only)  rebinds={rebinds}  => {'LIVE' if ok else 'NOT LIVE'}", flush=True)
    if ok:                                  # passing launch: walk to the goal line in this process
        ox = fields(pid, a2)["x"] if a2 else None
        goal_walk(pid, a1, jump_key=os.environ.get("JUMP_KEY", "w"), other_x=ox)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
