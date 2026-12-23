#!/usr/bin/env python3
"""R1d warm-up: can one yellow round be WON on this stack? 15-minute cap, room sampler only.

The critic's ruling (`6edc69b`, docs/PREREG-ROUND-TALLY-R1d.md @ c38948f) makes a yellow warm-up
the precondition of the R1c rerun: the 20 ms room sampler must read 29 -> 30 -> 31 -> 32 -> 20, and
the READY screen after it must show yellow >= 1 with both digit rects drawn. This tool measures
exactly that and nothing else. The five counted rounds are `round_tally_probe.py`, run afterwards
and unchanged if the warm-up is proven.

What it does, in order:
  1. cold entry through `enter_bound` (relaunch -> settle_ready -> enter_match_v2), the only entry
     that has ever worked (`state/mail/engineer.md` §02:30Z);
  2. a role test before any play: one `d` press and one `Right` press, each with the drawn yellow
     and orange centroids and every 155/244 record x before and after, because roles swap between
     rounds;
  3. drive our fighter toward the opponent and attack, with the frozen sampler running underneath,
     until a room transition appears or the cap expires;
  4. on room 20: `Return` out of the stats screen, wait for READY, read `tally.py` and
     `score_state.py` there.

Writes `<out>/warmup.jsonl` (per-sample trace) and `<out>/summary.json`. Exit 0 only when the
precondition is met.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/warmup_win_probe.py --cap 900
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import identity_press_pixels as ipp     # noqa: E402
from tools import round_tally_probe as rtp         # noqa: E402
from tools import room_sequence_proof as rsp       # noqa: E402
from tools.outcome_events import ARENA_ROOMS       # noqa: E402
from tools.pair_frame_table import grab, fighter   # noqa: E402

HOLD_S = 0.45                 # a 0.10 s tap is swallowed on this build (L79)
WIN_ROOM = rtp.MATCH_STATS    # 20
YELLOW_PATH = (29, 30, 31, 32, 20)


def centroid(kind):
    px = grab(":88")
    c = fighter(px, kind) if px else None
    return None if not c else {"xc": round(c["xc"], 1), "x0": round(c["x0"], 1),
                               "x1": round(c["x1"], 1), "n": int(c["n"])}


def roles(pid, log):
    """One d press, one Right press: whichever key moves the drawn yellow is the key set we own."""
    base = {"drawn": {"yellow": centroid("yellow"), "orange": centroid("orange")}, "recs": ipp.records(pid)}
    out = {"base": base}
    for name, key in (("d", "d"), ("Right", "Right")):
        n.spy_key(pid, key, ms=int(HOLD_S * 1000))
        time.sleep(0.35)
        after = {"drawn": {"yellow": centroid("yellow"), "orange": centroid("orange")},
                 "recs": ipp.records(pid)}
        out[name] = {"after": after, "delta": ipp.deltas(base, after)}
        log.write(json.dumps({"k": "role", "key": key, "delta": out[name]["delta"]}) + "\n")
        print(f"role {key:5s} -> {out[name]['delta']}", flush=True)
    dy_d = (out["d"].get("delta") or {}).get("drawn yellow xc", 0) or 0
    dy_r = (out["Right"].get("delta") or {}).get("drawn yellow xc", 0) or 0
    keys = ("a", "d") if abs(dy_d) > abs(dy_r) and abs(dy_d) >= 2.0 else \
           ("Left", "Right") if abs(dy_r) >= 2.0 else None
    return keys, out, {"d": dy_d, "Right": dy_r}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", type=int, default=0)
    ap.add_argument("--cap", type=float, default=900.0, help="seconds of attempts (critic: 900)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    outdir = Path(a.out or f"/home/ruggsea/nf-p/pau86/results/runs/r1d_warmup_{stamp}")
    outdir.mkdir(parents=True, exist_ok=True)
    log = (outdir / "warmup.jsonl").open("w")
    t_start = time.time()

    print(f"R1d warm-up attempt inst={a.inst} cap={a.cap:.0f}s out={outdir}", flush=True)
    pid, how, trace = rsp.enter_bound(iid=a.inst, relaunch=True, verbose=True)
    log.write(json.dumps({"k": "entry", "pid": pid, "how": how, "trace": trace,
                          "t": round(time.time() - t_start, 2)}) + "\n")
    if not pid:
        return _finish(outdir, log, t_start, {"precondition": False, "why": "no bound pair at entry",
                                             "entry": trace})
    print(f"entered pid={pid} how={how} room={rsp.room_index(a.inst)}", flush=True)

    keys, role_data, moves = roles(pid, log)
    if keys is None:
        return _finish(outdir, log, t_start, {"precondition": False, "pid": pid,
                                             "why": "no key moved the drawn yellow fighter",
                                             "role_deltas": moves, "role": role_data})
    attack = ("f",) if keys == ("a", "d") else ()
    t_play = time.time()                       # the critic's cap is on win attempts, not on entry
    print(f"we own {keys} attack={attack or 'none proven for this player'}", flush=True)

    base = rtp.mr.exe_base(pid)
    rooms = rtp.Rooms(pid, base)
    rooms.start()
    held, last_attack, tick = None, 0.0, 0
    try:
        while time.time() - t_play < a.cap:
            me, them = centroid("yellow"), centroid("orange")
            room = rooms.samples[-1][1] if rooms.samples else None
            if room is not None and room != 29 and room not in ARENA_ROOMS:
                break                                    # left the arena: state machine says what happened
            if room == WIN_ROOM:
                break
            if me and them:
                want = keys[1] if them["xc"] > me["xc"] else keys[0]
                if want != held:
                    if held:
                        n.spy_keyup(pid, held)
                    n.spy_keydown(pid, want)
                    held = want
            if attack and time.time() - last_attack > 0.35:
                n.spy_key(pid, attack[0], ms=120)
                last_attack = time.time()
            if tick % 20 == 0:
                line = {"k": "play", "t": round(time.time() - t_start, 2), "room": room,
                        "yellow": me, "orange": them, "held": held,
                        "recs": ipp.records(pid) if tick % 100 == 0 else None}
                log.write(json.dumps(line) + "\n")
                print(f"t={line['t']:6.1f} room={room} yellow={me and me['xc']} "
                      f"orange={them and them['xc']} held={held} samples={len(rooms.samples)}", flush=True)
            tick += 1
            time.sleep(0.25)
    finally:
        if held:
            n.spy_keyup(pid, held)
        samples = rooms.stop()

    seq = [r for _, r in samples if r is not None]
    distinct, steps = sorted(set(seq)), [(round(t - t_start, 2), f, to) for t, f, to in rtp.transitions(samples)]
    print(f"rooms distinct={distinct} transitions={steps}", flush=True)
    log.write(json.dumps({"k": "sampler", "distinct": distinct, "transitions": steps,
                          "n": len(seq)}) + "\n")

    got_win = WIN_ROOM in [s[2] for s in steps] and 31 in distinct
    summary = {"precondition": False, "pid": pid, "rooms_distinct": distinct,
               "room_steps": steps, "samples": len(seq), "role_deltas": moves,
               "key_set": list(keys) if keys else None, "attack_proven": bool(attack)}
    if got_win:
        n.spy_key(pid, "Return", ms=150)
        ready = rtp.wait_ready(a.inst, outdir, "warmup")
        summary["warmup_ready"] = ready
        summary["precondition"] = bool(ready.get("ready")) and int(ready.get("yellow") or 0) >= 1
        summary["why"] = "win reached; READY read recorded" if summary["precondition"] \
            else "win reached but the READY read is not ready:true"
    else:
        summary["play_s"] = round(time.time() - t_play, 1)
        summary["why"] = ("no room advance within the cap" if steps else
                          "no room advance and no arena exit within the cap")
    return _finish(outdir, log, t_start, summary)


def _finish(outdir: Path, log, t0: float, summary: dict) -> int:
    summary["wall_s"] = round(time.time() - t0, 1)
    summary["stamp"] = outdir.name
    log.write(json.dumps({"k": "summary", **summary}) + "\n")
    log.close()
    (outdir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"PRECONDITION {'MET' if summary.get('precondition') else 'NOT MET'} "
          f"wall={summary['wall_s']}s why={summary.get('why')} out={outdir}", flush=True)
    return 0 if summary.get("precondition") else 1


if __name__ == "__main__":
    sys.exit(main())
