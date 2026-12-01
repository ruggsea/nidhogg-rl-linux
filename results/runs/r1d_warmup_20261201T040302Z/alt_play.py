"""R1d alternate-key play attempt (one-off, kept in the run dir with its evidence).

The warm-up tool's role test used the drawn-centroid picker and both key sets moved it, so which
player we own is unknown. This drives BOTH sets in alternation with attack taps and samples the
room every 20 ms. Any room change ends it. No relaunch: attaches to the live room-29 match.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n
from tools import round_tally_probe as rtp

RUN = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
CAP = float(sys.argv[2] if len(sys.argv) > 2 else 240)
pid = rtp.pid_of(0)
base = rtp.mr.exe_base(pid)
print("pid", pid, "room", rtp.read_room(pid, base), "cap", CAP, flush=True)
rooms = rtp.Rooms(pid, base)
rooms.start()
LEGS = [(("d",), "f"), (("Left",), "f"), (("a",), "f"), (("Right",), "f")]
steps, held, t0, leg = [], None, time.time(), 0
try:
    while time.time() - t0 < CAP:
        keys, atk = LEGS[leg % len(LEGS)]
        for k in keys:
            if k != held:
                if held:
                    n.spy_keyup(pid, held)
                n.spy_keydown(pid, k)
                held = k
        n.spy_key(pid, atk, ms=110)
        r0 = rooms.samples[-1][1] if rooms.samples else None
        time.sleep(2.0)
        r1 = rooms.samples[-1][1] if rooms.samples else None
        if r1 != r0:
            steps.append((round(time.time() - t0, 2), r0, r1))
            print(f"ROOM {r0} -> {r1} at t={steps[-1][0]}", flush=True)
            if r1 in (30, 31, 32, 20):
                break
        if leg % 4 == 0:
            print(f"t={time.time()-t0:6.1f} held={keys} room={r1} samples={len(rooms.samples)}", flush=True)
        leg += 1
finally:
    if held:
        n.spy_keyup(pid, held)
    for k in ("Left", "Right", "a", "d", "f"):
        try:
            n.spy_keyup(pid, k)
        except Exception:
            pass
    samples = rooms.stop()

seq = [r for _, r in samples if r is not None]
steps = rtp.transitions(samples)
print("distinct", sorted(set(seq)), "transitions", [(round(t - t0, 2), a, b) for t, a, b in steps],
      "samples", len(seq), flush=True)
out = {"pid": pid, "cap_s": CAP, "play_s": round(time.time() - t0, 1), "distinct": sorted(set(seq)),
       "transitions": [[round(t - t0, 2), a, b] for t, a, b in steps], "samples": len(seq),
       "legs": len(LEGS)}
(RUN / "alt_play.json").write_text(json.dumps(out, indent=1) + "\n")
