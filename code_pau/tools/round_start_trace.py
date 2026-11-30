"""Is the rig gate testing inside a PRE-ROUND window? Pure logging, no patch, no kill probe.

The cleaned-init gate failed in the same state five times: room 29, one 155 record at
`0x190da00` id 102642, `x = 1112.0`, `y = 192.0`, identical across fresh pids -- a fighter that
never moves at all. A live round with a delivery fault would still show the idle animation or the
opponent drifting; a byte-identical x every launch reads like an arena before the round starts.

So: enter exactly as the gate does (`enter_bound`, relaunch=True), then for 40 s log every 0.5 s
`room, id155, x155, id244, x244` for every 155/244 record found. If nothing has moved by t=10 s,
press `Return` once; if still nothing by t=20 s, press `Escape` once (pause menu) and close it at
t=26 s. The script reports the earliest second at which EITHER fighter moved at all, and whether
that moment needed a key press from us.

No `d`/`a` anywhere (a movement key in a menu changes the game's settings); only Return/Escape,
and only while the room index is an arena room.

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
RETURN_AT, ESC_AT, ESC_CLOSE_AT = 10.0, 20.0, 26.0
MOVE_PX, SCAN_GAP = 1.0, 2.0      # re-enumerate at most this often, and only when a read breaks
RUN = Path("/home/ruggsea/nf-p/pau86/results/runs")


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"TRACE FAIL no bound pair (how={how} trace={trace})")
        return 1
    print(f"TRACE pid={pid} how={how} entry={trace} samples every {DT}s for {SECONDS:.0f}s",
          flush=True)
    tracks, samples = {}, []                  # (type, id) -> {"x0", "move_s", "key"}
    pressed = {"Return": False, "Escape": False, "Escape-close": False}
    last_key, last_key_t = None, -9.0
    t0, cands, t_scan = time.time(), None, -9.0
    while True:
        t = time.time() - t0
        if t >= SECONDS:
            break
        if t_scan < 0:
            cands = dd.find_player_candidates(pid)
            t_scan = t
        room = rsp.room_index(0)
        row, need_scan = {"t": round(t, 2), "room": room, "recs": []}, False
        for typ in (P1, P2):
            for addr, rid, _spr in (cands.get(typ) or [])[:4]:
                f = fields(pid, addr)
                if not f:                      # record gone: 155 hopped to a new 0x200 slot (L82)
                    need_scan = True
                    row["recs"].append({"type": typ, "addr": f"{addr:#x}", "id": rid,
                                        "x": None, "y": None})
                    continue
                row["recs"].append({"type": typ, "addr": f"{addr:#x}", "id": f["id"],
                                    "x": round(f["x"], 1), "y": round(f["y"], 1)})
                if f["id"] == 0 or not -1e6 < f["x"] < 1e6 or f["x"] <= 1.0:
                    need_scan = True
                    continue
                tr = tracks.setdefault((typ, f["id"]), {"x0": f["x"], "move_s": None, "key": None})
                if tr["move_s"] is None and abs(f["x"] - tr["x0"]) >= MOVE_PX:
                    tr["move_s"] = round(t, 2)
                    tr["key"] = last_key if t - last_key_t <= 2.0 else None
        samples.append(row)
        shown = " | ".join(f"{r['type']}@{r['addr']} id={r['id']} x={r['x']} y={r['y']}"
                           for r in row["recs"]) or "no record"
        print(f"t={t:5.1f} room={room} {shown}", flush=True)

        moved = any(v["move_s"] is not None for v in tracks.values())
        if room in ARENA_ROOMS:                       # never press outside an arena
            if not moved and not pressed["Return"] and t >= RETURN_AT:
                pressed["Return"] = True
                n.key(0, "Return", hold=0.12)
                last_key, last_key_t = "Return", t
                print(f"t={t:5.1f} PRESS Return", flush=True)
            elif not moved and pressed["Return"] and not pressed["Escape"] and t >= ESC_AT:
                pressed["Escape"] = True
                n.key(0, "Escape", hold=0.12)
                last_key, last_key_t = "Escape", t
                print(f"t={t:5.1f} PRESS Escape (pause menu)", flush=True)
        if pressed["Escape"] and not pressed["Escape-close"] and t >= ESC_CLOSE_AT:
            pressed["Escape-close"] = True
            n.key(0, "Escape", hold=0.12)
            print(f"t={t:5.1f} PRESS Escape (close menu)", flush=True)
        if need_scan and t - t_scan >= SCAN_GAP:
            cands = dd.find_player_candidates(pid)
            t_scan = t
        time.sleep(max(0.0, DT - (time.time() - t0 - t)))

    moved = [(f"type{k[0]} id={k[1]}", v["move_s"], v["key"]) for k, v in tracks.items()
             if v["move_s"] is not None]
    earliest = min((m[1] for m in moved), default=None)
    keyed = [m for m in moved if m[2]]
    out = {"pid": pid, "how": how, "entry": trace, "seconds": SECONDS, "pressed": pressed,
           "tracks": {f"type{k[0]} id={k[1]}": v for k, v in tracks.items()},
           "earliest_move_s": earliest, "moved_on_a_key": keyed, "samples": samples}
    path = RUN / f"round_start_trace_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
    RUN.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    print(f"TIMELINE records={len(tracks)} earliest_move_s={earliest} "
          f"moved_on_a_key={[(m[0], m[1], m[2]) for m in keyed]} presses={pressed} json={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
