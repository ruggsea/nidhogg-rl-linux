"""Is there a match on screen to read at all? 30 seconds of census count + room number, written down.

Supervisor 2026-12-03T16:0xZ, the narrow question: the read comes back None rather than (0,0), so either
the game never presents a match to read (an instance sitting in a lobby/pause state that no drive sequence
leaves) or it does and the read is at fault. This probe answers it with two numbers per sample - the census
record count and the room counter - and writes them to a file, so the answer is a record and not a
recollection. No drive is applied in the passive phase; the second phase presses Return twice so "never
presented" cannot be confused with "presented only after a key".

Each census read is guarded by SIGALRM: on this rig a read in the menu/no-match state has been measured to
block for minutes, and a probe that blocks says nothing.
"""
import json
import os
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import nidlinux as n                                       # noqa: E402
from tools.enter_live import census                        # noqa: E402

READ_LIMIT = 20.0


class _Blocked(Exception):
    pass


def _alarm(signum, frame):
    raise _Blocked()


signal.signal(signal.SIGALRM, _alarm)


def room_of(iid=0):
    try:
        import train_win as TW
        return TW.read_room_now(iid)
    except Exception as e:
        return f"err:{e!r}"[:40]


def read_once(pid, iid=0):
    """(room, count, ids, blocked) - one read, with a deadline."""
    signal.setitimer(signal.ITIMER_REAL, READ_LIMIT)
    t0 = time.time()
    try:
        recs = census(pid)
        dt = time.time() - t0
        signal.setitimer(signal.ITIMER_REAL, 0)
        return room_of(iid), len(recs), [(r["id"], r["type"], round(r["x"]), round(r["y"]))
                                         for r in recs], None, round(dt, 2)
    except _Blocked:
        signal.setitimer(signal.ITIMER_REAL, 0)
        return room_of(iid), None, None, f"BLOCKED > {READ_LIMIT:.0f}s", round(READ_LIMIT, 2)
    except Exception as e:
        signal.setitimer(signal.ITIMER_REAL, 0)
        return room_of(iid), None, None, f"error {e!r}"[:60], round(time.time() - t0, 2)


def main() -> int:
    iid = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    pid = n._game_pid(iid)
    if not pid:
        print("no game pid: nothing to probe")
        return 2
    try:
        ping = n.ping(pid)
    except Exception as e:
        ping = f"err {e!r}"
    out = os.path.join("results", f"match_present_{time.strftime('%Y%m%dT%H%M%SZ')}.txt")
    os.makedirs("results", exist_ok=True)
    fh = open(out, "w")
    def w(line):
        print(line, flush=True)
        fh.write(line + "\n")
        fh.flush()
    w(f"# match_present_probe {time.strftime('%Y-%m-%dT%H:%M:%SZ')} game_pid={pid} spy={ping} "
      f"phase=passive seconds={seconds}")
    t0 = time.time()
    n_pass = n_rec = 0
    while time.time() - t0 < seconds:
        room, cnt, ids, blocked, dt = read_once(pid, iid)
        n_pass += 1
        if cnt:
            n_rec += 1
        w(f"t={time.time()-t0:5.1f}s room={room} census={cnt} {ids or ''} read_s={dt}"
          f"{' ' + blocked if blocked else ''}")
    w(f"# passive: {n_pass} reads in {seconds:.0f}s, {n_rec} with records")
    w("# phase=drive: two Returns, 3 s apart, then 10 s of sampling")
    for k in range(2):
        n.spy_key(pid, "Return", ms=250)
        time.sleep(3.0)
        room, cnt, ids, blocked, dt = read_once(pid, iid)
        w(f"after Return {k+1}: room={room} census={cnt} {ids or ''} read_s={dt}"
          f"{' ' + blocked if blocked else ''}")
    t1 = time.time()
    while time.time() - t1 < 10.0:
        room, cnt, ids, blocked, dt = read_once(pid, iid)
        w(f"drive+{time.time()-t1:5.1f}s room={room} census={cnt} read_s={dt}"
          f"{' ' + blocked if blocked else ''}")
    w("# verdict written; file=" + out)
    fh.close()
    print("file", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
