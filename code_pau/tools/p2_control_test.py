"""Decisive P2 test (gemini-judge 01:15Z): direct object watches on 155 / 244.

Not the bridge file. `score_hunt.set_watch` watches raw addresses in the game process and
writes `/tmp/nid_watch_<pid>`, so `nid_state_bridge.py` cannot overwrite it and we are not
reading the named 242/154 records again (LIMITATIONS 63).

Phase A: 5 s with no key pressed.
  both fighters move          -> attract demo, not a match
  P1 flat, P2 walks itself    -> P1-vs-CPU
  both flat                   -> 2P local versus (no CPU AI)
Phase B: P2 Left / Right / Left, 1.0 s each with 0.4 s settle, watching p1_x, p2_x, ids.
  p2_x follows the key and p1_x stays put -> arrows drive orange (2P local versus)
  p2_x ignores the key and p1_x stays put -> arrows inert for orange

Offsets on a player object: +0xEC x (f32), +0xF0 y (f32), +0xB4 instance id (u32).
Exit 0 when a verdict was produced, 1 when the match could not be read.
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import tools.score_hunt as sh                 # noqa: E402
from tools import death_detector as dd        # noqa: E402
from tools import room_sequence_proof as rsp  # noqa: E402

IDLE_S = 5.0
HOLD_S = 1.0
SETTLE_S = 0.4
MIN_MOVE = 10.0
FLAT = 2.0


def f32(u):
    return struct.unpack("<f", struct.pack("<I", u & 0xFFFFFFFF))[0]


def sample(pid):
    """(p1x, p1y, p1id, p2x, p2y, p2id) or None."""
    w = sh.watch_file(pid)
    if not w or len(w[1]) < 6:
        return None
    v = w[1]
    return (f32(v[0]), f32(v[1]), v[2], f32(v[3]), f32(v[4]), v[5])


def collect(pid, seconds):
    out, t0 = [], time.time()
    while time.time() - t0 < seconds:
        s = sample(pid)
        if s:
            out.append(s)
        time.sleep(0.03)
    return out


def hold(key, seconds, iid=0):
    """Press `key` repeatedly. `grep -c "press ignored"` in a trainer log shows a mapped key."""
    t0 = time.time()
    while time.time() - t0 < seconds:
        n.key(iid, key, hold=0.10)
        time.sleep(0.02)


def span(xs):
    return (max(xs) - min(xs)) if xs else None


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how} trace={trace})")
        return 1
    objs = dd.find_player_objects(pid)
    if not objs:
        print(f"FAIL no 155/244 pair found on pid {pid}")
        return 1
    p1, p2 = objs[244][0], objs[155][0]
    if not sh.set_watch(pid, [p1 + 0xEC, p1 + 0xF0, p1 + 0xB4,
                              p2 + 0xEC, p2 + 0xF0, p2 + 0xB4]):
        print("FAIL watch not accepted")
        return 1
    print(f"pid={pid} how={how} p1(244)@{p1:#x} p2(155)@{p2:#x} "
          f"ids p1={objs[244][1]} p2={objs[155][1]}")

    a = collect(pid, IDLE_S)
    if len(a) < 20:
        print(f"FAIL only {len(a)} samples in phase A")
        return 1
    p1a, p2a = [s[0] for s in a], [s[3] for s in a]
    p1_ids, p2_ids = {s[2] for s in a}, {s[5] for s in a}
    print(f"PHASE A idle {IDLE_S:.0f}s n={len(a)} "
          f"p1_x {min(p1a):.1f}..{max(p1a):.1f} (range {span(p1a):.1f}) "
          f"p2_x {min(p2a):.1f}..{max(p2a):.1f} (range {span(p2a):.1f}) "
          f"p1_ids={sorted(p1_ids)} p2_ids={sorted(p2_ids)}")

    p1moves, p2moves = span(p1a) > MIN_MOVE, span(p2a) > MIN_MOVE
    if p1moves and p2moves:
        a_verdict = "ATTRACT-DEMO (both move with no input)"
    elif p2moves and not p1moves:
        a_verdict = "P1-vs-CPU (P1 flat, P2 walks itself)"
    elif not p1moves and not p2moves:
        a_verdict = "2P local versus (neither moves)"
    else:
        a_verdict = "P1 MOVED WITHOUT INPUT (neither pattern)"
    print(f"PHASE A verdict: {a_verdict}")

    marks = []
    for key in ("Left", "Right", "Left"):
        hold(key, HOLD_S)
        s_hold = collect(pid, 0.0)
        time.sleep(SETTLE_S)
        seg = collect(pid, 0.15)
        s = seg[-1] if seg else s_hold
        marks.append((key, s))
    print("PHASE B (p1_x, p2_x, ids after each hold):")
    for key, s in marks:
        if s is None:
            print(f"  {key}: no sample")
            continue
        print(f"  {key}: p1_x={s[0]:.1f} p2_x={s[3]:.1f} p1_id={s[2]} p2_id={s[5]}")
    xs = [m[1][3] for m in marks if m[1] is not None]
    ids = {m[1][5] for m in marks if m[1] is not None}
    if len(xs) == 3:
        d1, d2 = xs[1] - xs[0], xs[2] - xs[1]
        follows = abs(d1) >= MIN_MOVE and abs(d2) >= MIN_MOVE and d1 * d2 < 0
        print(f"p2 deltas {d1:+.1f} then {d2:+.1f} -> "
              f"{'P2 FOLLOWS KEYS' if follows else 'P2 IGNORES KEYS'}; "
              f"p2 ids during reversals={sorted(ids)}")
        b_verdict = "2P local versus" if follows else "arrows do not drive orange"
    else:
        b_verdict = "no verdict"
    print(f"PHASE B verdict: {b_verdict}")
    print(f"RESULT: phase A = {a_verdict} | phase B = {b_verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
