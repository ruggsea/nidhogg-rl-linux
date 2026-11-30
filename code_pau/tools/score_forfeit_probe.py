"""Does a named variable move at a real round boundary (the game's own forfeit 29 -> 20)?

Control first (20 s, no input), then the game's own forfeit (Escape, Down, Down, Return), then
20 s more. Every 4-byte word of every name-table entry is compared between consecutive samples;
a word that moves only after the forfeit is the score/winner carrier. The room index is read
before and after so the boundary is not inferred from the counters themselves.
"""
import struct
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidmem_room as mr                      # noqa: E402
from tools import score_var_probe as svp      # noqa: E402

PID = int(sys.argv[1]) if len(sys.argv) > 1 else 2216428
CONTROL_S, AFTER_S = 20.0, 22.0


def main():
    pid = PID
    print(f"pid={pid} room_before={mr.read_room(0)}")
    entries, _ = svp.resolve_entries(pid)
    prev = svp.sample(pid, entries)
    changed, phase, t0 = {}, "CONTROL", time.time()
    forfeited_at = None
    while True:
        t = time.time() - t0
        if phase == "CONTROL" and t > CONTROL_S:
            phase = "AFTER"
            forfeited_at = round(t, 1)
            print(f"  [{t:6.1f}s] FORFEIT Escape/Down/Down/Return")
            n.key(0, "Escape", hold=0.15)
            time.sleep(0.8)
            n.key(0, "Down", hold=0.12)
            time.sleep(0.35)
            n.key(0, "Down", hold=0.12)
            time.sleep(0.35)
            n.key(0, "Return", hold=0.12)
        if t > CONTROL_S + AFTER_S:
            break
        cur = svp.sample(pid, entries)
        for key, raw in cur.items():
            old = prev.get(key)
            if not raw or not old or len(raw) != len(old):
                continue
            for i, (x, y) in enumerate(zip(svp.words(old), svp.words(raw))):
                if x != y:
                    ck = (key[0], key[1], -svp.W_LO + i * 4)
                    if ck not in changed:
                        changed[ck] = [phase, round(t, 1), x, y, 1]
                        print(f"  [{t:6.1f}s {phase}] {key[0].decode()}[{key[1]}] "
                              f"off{ck[2]:+d} {x} -> {y}")
                    else:
                        changed[ck][4] += 1
                        changed[ck][3] = y
        prev = cur
        time.sleep(0.05)
    print(f"\nroom_after={mr.read_room(0)} forfeit_at={forfeited_at}s")
    print(f"== {len(changed)} word(s) moved")
    for (nm, k, off), (ph, tt, v0, v1, cnt) in sorted(changed.items(),
                                                     key=lambda kv: (kv[0][0], kv[0][2])):
        print(f"  {nm.decode():11s}[{k}] off{off:+d} moved {cnt}x  {v0}->{v1}  first at {tt}s {ph}  now={v1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
