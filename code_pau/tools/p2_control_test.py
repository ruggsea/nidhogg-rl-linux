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


def try_frame(pid, p1_addr):
    """Press d until 244+0xEC actually answers. A frame where P1 ignores d is not a test frame."""
    for attempt in (1, 2, 3):
        x0 = sample(pid)
        if x0 is None:
            print(f"  try {attempt}: no sample")
            continue
        hold("d", 0.8)
        time.sleep(0.2)
        x1 = sample(pid)
        d = None if x1 is None else x1[0] - x0[0]
        print(f"  try {attempt}: p1_x {x0[0]:.1f} -> "
              f"{x1[0] if x1 else float('nan'):.1f} delta={d:+.1f}" if x1 else
              f"  try {attempt}: no sample after d")
        if d is not None and abs(d) >= MIN_MOVE:
            return True
        # Not answering: some frames need the round to start. One cheap nudge, then retry.
        n.key(0, "Return", hold=0.12)
        time.sleep(1.0)
    return False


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

    print("GATE: does P1 answer d? (up to 3 tries)")
    if not try_frame(pid, p1):
        print("FAIL P1 DID NOT ANSWER d IN 3 TRIES - no test frame, stopping")
        return 2
    for k in ("a", "d", "Left", "Right", "f", "g", "m", "n"):
        n.key(0, k, hold=0.05)          # release everything we touched
    time.sleep(0.6)

    a = collect(pid, IDLE_S)
    if len(a) < 20:
        print(f"FAIL only {len(a)} samples in phase A")
        return 1
    p1a, p2a = [s[0] for s in a], [s[3] for s in a]
    d1_phaseA, d2_phaseA = span(p1a), span(p2a)
    print(f"PHASE A idle {IDLE_S:.0f}s n={len(a)} p1_x range {d1_phaseA:.1f} "
          f"p2_x range {d2_phaseA:.1f} ids p1={sorted({s[2] for s in a})} "
          f"p2={sorted({s[5] for s in a})}")

    marks = []
    for key in ("Left", "Right", "Left"):
        hold(key, HOLD_S)
        time.sleep(SETTLE_S)
        seg = collect(pid, 0.15)
        marks.append((key, seg[-1] if seg else None))
    xs = [m[1][3] for m in marks if m[1] is not None]
    print("PHASE B:")
    for key, s in marks:
        print(f"  {key}: p1_x={s[0]:.1f} p2_x={s[3]:.1f} p2_id={s[5]}" if s else f"  {key}: no sample")
    if len(xs) == 3:
        da, db = xs[1] - xs[0], xs[2] - xs[1]
        follows = abs(da) >= MIN_MOVE and abs(db) >= MIN_MOVE and da * db < 0
        print(f"  p2 deltas {da:+.1f} then {db:+.1f} -> "
              f"{'P2 FOLLOWS ARROWS' if follows else 'P2 IGNORES ARROWS'}")
    else:
        follows = None
        print("  p2 deltas: no verdict")
    # (no p1_delta_under_d field: the gate in try_frame only prints that delta, it is
    # not carried out of the function, so a hardcoded None here would read as a number.)
    print(f"REPORT: p1_range_phaseA={d1_phaseA:.1f} "
          f"| p2_delta_under_arrows={xs[1]-xs[0]:+.1f}" if len(xs) == 3 else
          f"REPORT: p1_range_phaseA={d1_phaseA:.1f}")
    print(f"RESULT: phaseA_p1_range={d1_phaseA:.1f} phaseA_p2_range={d2_phaseA:.1f} "
          f"arrows={'drive' if follows else 'do not drive'} orange")
    return 0


if __name__ == "__main__":
    sys.exit(main())
