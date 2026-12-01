#!/usr/bin/env python3
"""R1: does the READY-screen tally move with the winner?  Criterion: docs/PREREG-ROUND-TALLY.md.

This file executes the frozen test; it does not decide anything the criterion does not. One round
= one read pair on the READY/winner screen, the documented forfeit, one read pair when the winner
screen is up. Reads are Pau's, in his order of authority:

  1. scripts/tally.py        two documented digit rects in their text colours -> ready/yellow/orange
  2. scripts/score_state.py  tally bars from the SAME decoded frame (corroboration)
  3. four dwords in one batched spy read: 0xf3c6368 0xf3c63e8 0xf3c6468 0xd5f57c8
  4. the room index, int32 at exe_base + 0x1ace918, sampled every 20 ms across the forfeit

    python3 tools/round_tally_probe.py --check             # precondition: no round played
    python3 tools/round_tally_probe.py --rounds 5          # the test

Output: results/runs/round_tally_<UTC>/rounds.jsonl and summary.json. Nothing is re-read.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import threading
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, os.environ.get("CODE_PAU", str(_REPO)))
sys.path.insert(0, str(_REPO / "scripts"))
sys.path.insert(0, str(_REPO / "tools"))

import nidlinux as n                      # noqa: E402
import nidmem_room as mr                  # noqa: E402
import game_rounds_forfeit as ff          # noqa: E402
import tally as hud                       # noqa: E402
import score_state as bars_of             # noqa: E402
import nidstate as s                      # noqa: E402

COPIES = (0xF3C6368, 0xF3C63E8, 0xF3C6468)
ADDRS = COPIES + (0xD5F57C8,)
MATCH_STATS = 20                          # rMatchStats: the winner screen
FORFEIT_TIMEOUT = 15.0                    # criterion §inadmissible 2
BAR_TOL = 1                               # criterion §inadmissible 5
MIN_SAMPLES = 60                          # criterion §inadmissible 6
SAMPLE_S = 0.020


def pid_of(inst: int) -> int | None:
    pid = n._game_pid(inst)
    return pid if pid and n.ping(pid) else None


def read_u32s(pid: int, tag: str) -> list[int | None]:
    """The four dwords in one batched spy round trip, as bare addresses (score_state.py:60-63
    reads them the same way). None where the read failed."""
    reqs = [(a, 4, f"/tmp/rt_{tag}_{a:x}.bin") for a in ADDRS]
    raw = n.memory_many(pid, reqs)
    return [int.from_bytes(b, "little") if b and len(b) == 4 else None for b in raw]


def read_room(pid: int, base: int) -> int | None:
    raw = n.memory(pid, base + mr.ROOM_OFF, 4, "/tmp/rt_room.bin")
    if not raw or len(raw) != 4:
        return None
    v = struct.unpack("<i", raw)[0]
    return v if 0 <= v < 82 else None


def read_pair(inst: int, pid: int, base: int, shot: Path, tag: str) -> dict:
    """One grab, decoded once, read by both of Pau's readers; plus the four dwords."""
    t0 = time.time()
    p = n.grab(inst, str(shot))
    img = hud.load(p) if p else None
    out = {"t": t0, "shot": str(shot), "frame": img is not None}
    if img is None:
        out.update(ready=False, yellow=None, orange=None, bars=None, dwords=None, room=None)
        return out
    r = hud.read(img)
    out.update(ready=bool(r["ready"]), yellow=int(r["yellow"]), orange=int(r["orange"]))
    out["bars"] = {k: int(v) for k, v in bars_of.bars(img).items()}
    out["dwords"] = read_u32s(pid, tag)
    out["room"] = read_room(pid, base)
    return out


def wait_start(inst: int, pid: int, base: int, outdir: Path, tag: str, tries: int = 30) -> dict:
    """The READY screen, as the stack can see it: fighters on their pads (Pau's on_ready_screen)
    or an arena room. Read the pair as soon as one of them holds; the criterion judges the rest."""
    last = {}
    for k in range(tries):
        try:
            ready_screen = bool(s.on_ready_screen(inst))
        except Exception:
            ready_screen = False
        if ready_screen or read_room(pid, base) in mr.ARENA_ROOMS:
            r = read_pair(inst, pid, base, outdir / f"{tag}_{k}.png", f"{tag}{k}")
            r["on_ready_screen"] = ready_screen
            return r
        last = read_pair(inst, pid, base, outdir / f"{tag}_{k}.png", f"{tag}{k}")
        last["on_ready_screen"] = ready_screen
        time.sleep(0.3)
    return last


class Rooms(threading.Thread):
    """Room index every 20 ms through the forfeit, so the transition time is known to 20 ms."""

    def __init__(self, pid: int, base: int):
        super().__init__(daemon=True)
        self.pid, self.base, self.samples, self.stop_flag = pid, base, [], False

    def run(self) -> None:
        while not self.stop_flag:
            room = read_room(self.pid, self.base)
            if room is None:
                now = pid_of(0)
                if now and now != self.pid:
                    self.pid, self.base = now, mr.exe_base(now)
                    room = read_room(self.pid, self.base)
            self.samples.append((time.time(), room))
            time.sleep(SAMPLE_S)

    def stop(self) -> list:
        self.stop_flag = True
        self.join(timeout=2.0)
        return self.samples


def ready_pair(inst: int, pid: int, base: int, outdir: Path, tag: str,
               rooms, tries: int = 40) -> dict:
    """Wait for the HUD to be drawn in one of `rooms`, then read. READY is an arena, the winner
    screen is rMatchStats; nothing else is a valid instant for a read pair."""
    last = {}
    for k in range(tries):
        r = read_pair(inst, pid, base, outdir / f"{tag}_{k}.png", f"{tag}{k}")
        last = r
        if r["frame"] and r["ready"] and r["room"] in rooms:
            return r
        time.sleep(0.25)
    return last


def transitions(samples: list) -> list:
    """[(t, from, to)] for every change of a readable room value."""
    out, prev = [], None
    for t, room in samples:
        if room is None:
            continue
        if prev is not None and room != prev:
            out.append((t, prev, room))
        prev = room
    return out


def judge(row: dict, prev_end: int | None, prev_delta: int | None) -> tuple[bool, list[str]]:
    """The criterion's admissibility list, mechanically. Returns (admissible, reasons)."""
    why = []
    st, en = row["start"], row["end"]
    if not (st.get("ready") and en.get("ready")):
        why.append("read pair without ready:true (HUD not drawn on both rects)")
    if st.get("room") not in mr.ARENA_ROOMS:
        why.append(f"round did not start in an arena (room {st.get('room')})")
    if row["room_at_forfeit"] not in mr.ARENA_ROOMS:
        why.append(f"room left the arena before the forfeit (room {row['room_at_forfeit']})")
    tr = row["transitions"]
    f_start, f_end = row["wall"]["forfeit_start"], row["wall"]["forfeit_end"]
    if f_start is None:
        why.append("no forfeit was sent")
    if not tr:
        why.append(f"no room transition recorded within {FORFEIT_TIMEOUT:.0f}s of the forfeit keys")
    else:
        first = tr[0][0]
        if first < f_start - 5.0:
            why.append("transition more than 5 s before the forfeit keys (spontaneous)")
        if first > f_end + FORFEIT_TIMEOUT:
            why.append(f"first transition {first - f_end:.1f}s after the keys")
        same_kind = [x for x in tr if x[0] - first <= 3.0]
        if len(same_kind) > 1:
            why.append(f"{len(same_kind)} transitions within 3 s of the first")
        row["after"] = tr[-1][2]
        if tr[-1][2] != MATCH_STATS:
            why.append(f"round end is room {tr[-1][2]}, not {MATCH_STATS} rMatchStats")
    if row["n_samples"] < MIN_SAMPLES:
        why.append(f"only {row['n_samples']} room samples before the transition")
    if st.get("room") != row["room_at_forfeit"] or st.get("room") != row["room_before_forfeit"]:
        why.append("room changed between the start read and the forfeit (not the same round)")
    if row["pid_changed"]:
        why.append("game pid changed inside the round")
    for who in ("yellow", "orange"):
        a, b = st.get("yellow" if who == "yellow" else "orange"), st["bars"]
        if a is None or b is None:
            continue
        if abs(a - b.get(who, -99)) > BAR_TOL:
            why.append(f"tally and bars disagree on {who} at start ({a} vs {b.get(who)})")
    for who in ("yellow", "orange"):
        a, b = en.get(who), en["bars"]
        if a is None or b is None:
            continue
        if abs(a - b.get(who, -99)) > BAR_TOL:
            why.append(f"tally and bars disagree on {who} at end ({a} vs {b.get(who)})")
    if prev_end is not None and row["start"].get("yellow") is not None:
        want_y = prev_end + (prev_delta or 0)
        if abs(row["start"]["yellow"] - want_y) > 0:
            why.append(f"start tally yellow {row['start']['yellow']} != previous end {want_y}")
    return (not why), why


def wait_ready(inst: int, outdir: Path, tag: str, tries: int = 40) -> dict:
    """The READY/winner screen as this build shows it: both fighters on their pads."""
    for k in range(tries):
        try:
            up = bool(s.on_ready_screen(inst))
        except Exception:
            up = False
        if up:
            pid = pid_of(inst)
            if pid:
                r = read_pair(inst, pid, mr.exe_base(pid), outdir / f"{tag}_{k}.png", f"{tag}{k}")
                r["on_ready_screen"] = True
                return r
        time.sleep(0.25)
    pid = pid_of(inst)
    r = read_pair(inst, pid, mr.exe_base(pid), outdir / f"{tag}_last.png", f"{tag}last") if pid \
        else {"ready": False, "yellow": None, "orange": None, "bars": None, "dwords": None,
              "room": None, "frame": False, "shot": None, "t": time.time()}
    r["on_ready_screen"] = False
    return r


def one_round(inst: int, k: int, outdir: Path, prev: dict | None) -> dict:
    """One round, tightly: read pair on the READY/winner screen, the documented forfeit as P1
    (yellow), read pair once the winner screen is up, then the READY screen that follows."""
    pid = pid_of(inst)
    if not pid:
        raise SystemExit("no live game; nothing measured")
    base = mr.exe_base(pid)
    t0 = time.time()
    start = wait_ready(inst, outdir, f"r{k}_start")
    row = {"round": k, "pid": pid, "forfeiting": "yellow", "start": start,
           "wall": {"start_read": start["t"]}, "round_started": False,
           "room_at_forfeit": None, "transitions": [], "after": None, "n_samples": 0,
           "pid_changed": False}
    try:
        row["round_started"] = bool(s.enter_match_v2(inst, verbose=True)) or bool(s.live_match(inst))
    except Exception as e:
        row["enter_error"] = repr(e)
    pid2 = pid_of(inst)
    if pid2 and pid2 != pid:
        row["pid_changed"] = True
        pid, base = pid2, mr.exe_base(pid2)
    sampler = Rooms(pid, base)
    sampler.start()
    time.sleep(0.4)
    row["room_at_forfeit"] = read_room(pid, base)
    row["wall"]["forfeit_start"] = time.time()
    ff.forfeit(inst)                     # Escape, Down, Down, Return, Return (documented)
    row["wall"]["forfeit_end"] = time.time()
    deadline = row["wall"]["forfeit_end"] + FORFEIT_TIMEOUT
    while time.time() < deadline:
        tr = transitions(sampler.samples)
        if tr and tr[0][0] >= row["wall"]["forfeit_start"] - 5.0:
            break
        if read_room(pid, base) == MATCH_STATS:
            break
        time.sleep(0.05)
    samples = sampler.stop()
    row["transitions"] = transitions(samples)
    if row["transitions"]:
        first_t = row["transitions"][0][0]
        row["n_samples"] = sum(1 for ts, _ in samples if ts <= first_t)
        row["wall"]["transition"] = first_t
        row["after"] = row["transitions"][-1][2]
    else:
        row["n_samples"] = len(samples)
        row["wall"]["transition"] = None
        row["after"] = read_room(pid, base)
    # the round end: grab the instant the room leaves the arena, and again a second later
    t_end = None
    while time.time() < deadline:
        r = read_room(pid, base)
        if r is not None and r != row["room_at_forfeit"]:
            t_end = time.time()
            break
        time.sleep(0.02)
    row["wall"]["round_end_seen"] = t_end
    e1 = read_pair(inst, pid, base, outdir / f"r{k}_end_a.png", f"r{k}enda")
    time.sleep(1.0)
    e2 = read_pair(inst, pid, base, outdir / f"r{k}_end_b.png", f"r{k}endb")
    row["end_immediate"], row["end_late"] = e1, e2
    end = e1 if e1.get("room") == MATCH_STATS else (e2 if e2.get("room") == MATCH_STATS else e2)
    row["end"] = end
    row["wall"]["end_read"] = end["t"]
    # and the READY screen that follows, which is the next round's start and carries the score
    nxt = wait_ready(inst, outdir, f"r{k}_next", tries=40)
    row["next_ready"] = nxt
    row["duration_s"] = round(nxt["t"] - t0, 1)
    row["deltas"] = _delta(start, end)
    row["deltas_next_ready"] = _delta(start, nxt)
    row["bars_deltas"] = _delta_bars(start, end)
    row["bars_deltas_next_ready"] = _delta_bars(start, nxt)
    prev_end = prev["end"]["yellow"] if prev else None
    prev_delta = prev["deltas"]["yellow"] if prev else None
    row["admissible"], row["why"] = judge(row, prev_end, prev_delta)
    return row


def _delta(a: dict, b: dict) -> dict:
    out = {}
    for who in ("yellow", "orange"):
        out[who] = None if (a.get(who) is None or b.get(who) is None) else b[who] - a[who]
    return out


def _delta_bars(a: dict, b: dict) -> dict:
    out = {}
    for who in ("yellow", "orange"):
        ab, bb = a.get("bars") or {}, b.get("bars") or {}
        out[who] = None if (who not in ab or who not in bb) else bb[who] - ab[who]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", type=int, default=0)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--check", action="store_true", help="precondition read only, no round played")
    ap.add_argument("--out")
    a = ap.parse_args()

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    outdir = Path(a.out or _REPO / "results" / "runs" / f"round_tally_{stamp}")
    outdir.mkdir(parents=True, exist_ok=True)
    pid = pid_of(a.inst)
    if not pid:
        print(json.dumps({"error": "no live game", "inst": a.inst}))
        return 2
    base = mr.exe_base(pid)

    if a.check:
        r = read_pair(a.inst, pid, base, outdir / "check.png", "check")
        shown = {"yellow": r.get("yellow"), "orange": r.get("orange")}
        copies = (r.get("dwords") or [None, None, None])[:3]
        in_range = all(c is not None and 0 <= c <= 2 for c in copies)
        as_yellow = in_range and all(c == shown["yellow"] for c in copies)
        as_orange = in_range and all(c == shown["orange"] for c in copies)
        repro = as_yellow or as_orange
        out = {"pid": pid, "room": r.get("room"), "ready": r.get("ready"), "displayed": shown,
               "bars": r.get("bars"), "copies": copies, "pau_d5f57c8": (r.get("dwords") or [None])[-1],
               "copies_in_0_2": in_range, "copies_equal_yellow": as_yellow,
               "copies_equal_orange": as_orange, "copies_reproduce_display": repro,
               "shot": r.get("shot")}
        print(json.dumps(out, indent=1))
        (outdir / "check.json").write_text(json.dumps(out, indent=1))
        return 0 if repro else 1

    rows, attempts = [], 0
    while sum(1 for r in rows if r["admissible"]) < a.rounds and attempts < 3 * a.rounds:
        k = len(rows) + 1
        attempts += 1
        row = one_round(a.inst, k, outdir, rows[-1] if rows else None)
        rows.append(row)
        print(json.dumps({"round": k, "admissible": row["admissible"], "why": row["why"],
                          "start": {w: row["start"].get(w) for w in ("ready", "yellow", "orange", "room")},
                          "end": {w: row["end"].get(w) for w in ("ready", "yellow", "orange", "room")},
                          "deltas": row["deltas"]}, default=str), flush=True)
        with (outdir / "rounds.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        # between rounds: Return on the winner screen brings the READY screen back
        n.key(a.inst, "Return", hold=0.12)
        time.sleep(2.0)
        for _ in range(2):
            pid_now = pid_of(a.inst) or pid
            if read_room(pid_now, mr.exe_base(pid_now)) in mr.ARENA_ROOMS:
                break
            s.enter_match_v2(a.inst, verbose=True)
            time.sleep(1.5)
        time.sleep(1.0)

    adm = [r for r in rows if r["admissible"]]
    dy = [r["deltas"]["yellow"] for r in adm]
    do = [r["deltas"]["orange"] for r in adm]
    bars_dy = [r["bars_deltas"]["yellow"] for r in rows]
    bars_do = [r["bars_deltas"]["orange"] for r in rows]
    ready_dy = [r["deltas_next_ready"]["yellow"] for r in rows]
    ready_do = [r["deltas_next_ready"]["orange"] for r in rows]
    ready_bars_dy = [r["bars_deltas_next_ready"]["yellow"] for r in rows]
    ready_bars_do = [r["bars_deltas_next_ready"]["orange"] for r in rows]
    copies_agree = {hex(x): sum(1 for r in adm
                                if (r["start"]["dwords"] or [None] * 4)[i] is not None
                                and (r["end"]["dwords"] or [None] * 4)[i] is not None
                                and (r["end"]["dwords"][i] - r["start"]["dwords"][i]) == 1)
                    for i, x in enumerate(COPIES)}
    passed = sum(1 for y, o in zip(dy, do) if y == 0 and o == 1)
    verdict = ("PASS" if len(adm) >= a.rounds and passed == len(adm) else
               "FAIL" if adm else "DISPLAY-UNUSABLE")
    summary = {"stamp": stamp, "n_rounds": len(rows), "n_admissible": len(adm), "n_passed": passed,
               "deltas_winner": do, "deltas_loser": dy, "copies_agreeing": copies_agree,
               "bars_deltas_start_to_winner": {"yellow": bars_dy, "orange": bars_do},
               "deltas_start_to_next_ready": {"yellow": ready_dy, "orange": ready_do},
               "bars_deltas_start_to_next_ready": {"yellow": ready_bars_dy, "orange": ready_bars_do},
               "start_rooms": [r["start"].get("room") for r in rows],
               "end_rooms": [r["end"].get("room") for r in rows],
               "mapping": "swapped" if dy and all(y == 1 and o == 0 for y, o in zip(dy, do)) else "correct",
               "verdict": verdict,
               "rows": [{"round": r["round"], "admissible": r["admissible"], "why": r["why"],
                         "deltas": r["deltas"], "deltas_next_ready": r["deltas_next_ready"],
                         "bars_deltas_start_to_winner": r["bars_deltas"],
                         "bars_deltas_next_ready": r["bars_deltas_next_ready"],
                         "start_room": r["start"].get("room"), "end_room": r["end"].get("room"),
                         "next_room": r["next_ready"].get("room")} for r in rows]}
    (outdir / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: summary[k] for k in ("n_admissible", "n_passed", "deltas_winner",
                                              "deltas_loser", "verdict")}), flush=True)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
