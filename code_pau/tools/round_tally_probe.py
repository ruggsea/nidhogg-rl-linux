#!/usr/bin/env python3
"""R1: does the READY-screen tally move with the winner?  Criterion: docs/PREREG-ROUND-TALLY.md.

This file executes the frozen test and decides nothing the criterion does not. One round = a read
pair on the READY/winner screen, the documented forfeit as P1 (yellow), a read pair once the round
has ended, and the READY screen that follows. Reads are Pau's, in his order of authority:

  1. scripts/tally.py        two documented digit rects in their text colours -> ready/yellow/orange
  2. scripts/score_state.py  tally bars from the SAME decoded frame (corroboration)
  3. four dwords in one batched spy read: 0xf3c6368 0xf3c63e8 0xf3c6468 0xd5f57c8
  4. the room index, int32 at exe_base + 0x1ace918, sampled every 20 ms across the forfeit

    python3 tools/round_tally_probe.py --check     # one read of the current screen, no round
    python3 tools/round_tally_probe.py --rounds 5  # the test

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
import nidstate as s                      # noqa: E402
import game_rounds_forfeit as ff          # noqa: E402
import tally as hud                       # noqa: E402
import score_state as bars_of             # noqa: E402

COPIES = (0xF3C6368, 0xF3C63E8, 0xF3C6468)
ADDRS = COPIES + (0xD5F57C8,)
MATCH_STATS = 20                          # rMatchStats: the winner screen
FORFEIT_TIMEOUT = 15.0                    # criterion: no transition within 15 s -> inadmissible
BAR_TOL = 1                               # criterion: tally vs bars may differ by at most 1
MIN_SAMPLES = 60                          # criterion: at least 60 room samples before the end
SAMPLE_S = 0.020
# The spy drains one command file per poll, so a key sent while a memory read is in flight is lost
# (nidmem.py header). Reads and keys take turns on this lock; without it, half the forfeits stall
# on the "YELLOW Forfeits?" dialog.
SPY_LOCK = threading.Lock()


def pid_of(inst: int) -> int | None:
    pid = n._game_pid(inst)
    return pid if pid and n.ping(pid) else None


def read_u32s(pid: int, tag: str) -> list[int | None]:
    """The four dwords in one batched spy round trip, as bare addresses (score_state.py reads
    them the same way). None where the read failed."""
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


class Rooms(threading.Thread):
    """Room index every 20 ms across the forfeit, so the transition time is known to 20 ms."""

    def __init__(self, pid: int, base: int):
        super().__init__(daemon=True)
        self.pid, self.base, self.samples, self.stop_flag = pid, base, [], False

    def run(self) -> None:
        while not self.stop_flag:
            with SPY_LOCK:
                room = read_room(self.pid, self.base)
            if room is None:
                now = pid_of(0)
                if now and now != self.pid:
                    self.pid, self.base = now, mr.exe_base(now)
            self.samples.append((time.time(), room))
            time.sleep(SAMPLE_S)

    def stop(self) -> list:
        self.stop_flag = True
        self.join(timeout=2.0)
        return self.samples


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


def wait_ready(inst: int, outdir: Path, tag: str, tries: int = 60) -> dict:
    """The READY screen as this build shows it: both fighters on their pads, tally drawn."""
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


def judge(row: dict, prev_end: int | None, prev_delta: int | None) -> tuple[bool, list[str]]:
    """PREREG-ROUND-TALLY-R1c's admissibility list, mechanically. Returns (admissible, reasons).

    Every gate of R1 as frozen; the one change is when the end read happens (on the READY screen
    after the round end), so the checks are evaluated where R1c says: room checks on the 20 ms
    sampler, tally and bar checks on the two READY frames, the transition on the sampler."""
    why = []
    st, en = row["start"], row["end"]
    if not (st.get("ready") and en.get("ready")):
        why.append("ready:true is not on both reads (tally.py does not see the HUD on both frames)")
    room_start = row.get("room_start")
    if room_start not in mr.ARENA_ROOMS:
        why.append(f"round did not start in an arena by the 20 ms sampler (room {room_start})")
    if row["room_at_forfeit"] != room_start:
        why.append(f"room at the forfeit {row['room_at_forfeit']} is not the round's start room "
                   f"{room_start} (not the same round)")
    if not row.get("ready_reached"):
        why.append("no READY screen within 15 s of round end (tally.py has nothing to read)")
    f_start, f_end = row["wall"]["forfeit_start"], row["wall"]["forfeit_end"]
    if f_start is None:
        why.append("no forfeit was sent")
    tr = row["transitions"]
    if f_start is not None:
        if [t for t in tr if f_start - 5.0 <= t[0] < f_start]:
            why.append("transition before the forfeit keys (spontaneous)")
        win = [t for t in tr if f_start <= t[0] <= f_end + 3.0]
        if len(win) > 1:
            why.append(f"{len(win)} transitions within 3 s of the keys (exactly one required)")
        elif not win:
            late = [t for t in tr if t[0] > f_end + 3.0]
            why.append("no transition to the stats screen within 3 s of the keys"
                       + (f" (first at +{late[0][0] - f_end:.1f}s)" if late else " (none recorded)"))
        elif win[0][2] != MATCH_STATS:
            why.append(f"round end is room {win[0][2]}, not {MATCH_STATS} rMatchStats")
        else:
            row["after"] = win[0][2]
    if row["n_samples"] < MIN_SAMPLES:
        why.append(f"only {row['n_samples']} room samples up to the forfeit")
    if row["pid_changed"]:
        why.append("game pid changed inside the round")
    for who in ("yellow", "orange"):
        a, b = st.get(who), (st.get("bars") or {}).get(who)
        if a is not None and b is not None and abs(a - b) > BAR_TOL:
            why.append(f"tally and bars disagree on {who} at start ({a} vs {b})")
        a, b = en.get(who), (en.get("bars") or {}).get(who)
        if a is not None and b is not None and abs(a - b) > BAR_TOL:
            why.append(f"tally and bars disagree on {who} at the end read ({a} vs {b})")
    if prev_end is not None and st.get("yellow") is not None:
        want_y = prev_end + (prev_delta or 0)
        if st["yellow"] != want_y:
            why.append(f"start tally yellow {st['yellow']} != previous end {want_y}")
    return (not why), why


def one_round(inst: int, k: int, outdir: Path, prev: dict | None) -> dict:
    pid = pid_of(inst)
    if not pid:
        raise SystemExit("no live game; nothing measured")
    base = mr.exe_base(pid)
    t0 = time.time()
    start = wait_ready(inst, outdir, f"r{k}_start")
    row = {"round": k, "pid": pid, "forfeiting": "yellow", "start": start,
           "wall": {"start_read": start["t"]}, "round_started": False, "room_at_forfeit": None,
           "transitions": [], "after": None, "n_samples": 0, "pid_changed": False}
    try:
        row["round_started"] = bool(s.enter_match_v2(inst, verbose=True)) or bool(s.live_match(inst))
    except Exception as e:
        row["enter_error"] = repr(e)
    pid2 = pid_of(inst)
    if pid2 and pid2 != pid:
        row["pid_changed"] = True
        pid, base = pid2, mr.exe_base(pid2)
    sampler = Rooms(pid, base)
    sampler.start()                       # first sample after Return into the match = round start
    time.sleep(2.5)                       # past the round intro, where Escape is ignored
    time.sleep(0.4)
    row["room_at_forfeit"] = read_room(pid, base)
    row["wall"]["forfeit_start"] = time.time()
    with SPY_LOCK:
        ff.forfeit(inst)                  # Escape, Down, Down, Return, Return (documented)
    row["wall"]["forfeit_end"] = time.time()

    def live() -> bool:
        try:
            return bool(s.live_match(inst))
        except Exception:
            return True

    # the documented sequence sometimes stops on the "YELLOW Forfeits? NO/YES" dialog: recover by
    # confirming YES, and record that the frozen input did not finish by itself
    t_try = time.time()
    while time.time() < t_try + 6.0 and live():
        time.sleep(0.05)
    if live():
        row["dialog_recovered"] = True
        with SPY_LOCK:
            ff._press(inst, "Down", ms=120)
            time.sleep(0.4)
            ff._press(inst, "Return", ms=120)
        row["wall"]["forfeit_end"] = time.time()
    # R1c: forfeit -> exactly one transition to 20 rMatchStats within 3 s -> Return -> READY read
    win_from, win_to = row["wall"]["forfeit_start"], row["wall"]["forfeit_end"] + 3.0
    deadline = row["wall"]["forfeit_end"] + FORFEIT_TIMEOUT
    t_end = None
    while time.time() < deadline:
        if not live() or any(win_from <= t[0] <= win_to for t in transitions(sampler.samples)):
            t_end = time.time()
            break
        time.sleep(0.05)
    row["wall"]["round_end_seen"] = t_end
    samples = sampler.stop()
    row["transitions"] = transitions(samples)
    row["room_start"] = next((r for _, r in samples if r is not None), None)
    row["n_samples"] = sum(1 for ts, _ in samples if ts <= win_from)
    row["wall"]["transition"] = row["transitions"][0][0] if row["transitions"] else None
    row["after"] = row["transitions"][0][2] if row["transitions"] else None
    with SPY_LOCK:
        n.key(inst, "Return", hold=0.12)  # leave rMatchStats / "To continue"
    time.sleep(1.5)
    row["end"] = wait_ready(inst, outdir, f"r{k}_end")     # R1c's 15 s window
    row["ready_reached"] = bool(row["end"].get("on_ready_screen"))
    row["wall"]["end_read"] = row["end"]["t"]
    row["duration_s"] = round(row["end"]["t"] - t0, 1)
    row["deltas"] = _delta(start, row["end"])
    row["bars_deltas"] = _delta_bars(start, row["end"])
    row["admissible"], row["why"] = judge(
        row, prev["end"]["yellow"] if prev else None, prev["deltas"]["yellow"] if prev else None)
    return row


def _delta(a: dict, b: dict) -> dict:
    return {w: (None if a.get(w) is None or b.get(w) is None else b[w] - a[w])
            for w in ("yellow", "orange")}


def _delta_bars(a: dict, b: dict) -> dict:
    out = {}
    for w in ("yellow", "orange"):
        ab, bb = (a.get("bars") or {}).get(w), (b.get("bars") or {}).get(w)
        out[w] = None if ab is None or bb is None else bb - ab
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", type=int, default=0)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--check", action="store_true", help="one read of the current screen, no round")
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
        out = {"pid": pid, "room": r.get("room"), "ready": r.get("ready"), "displayed": shown,
               "bars": r.get("bars"), "copies": copies,
               "pau_d5f57c8": (r.get("dwords") or [None])[-1], "copies_in_0_2": in_range,
               "copies_equal_yellow": in_range and all(c == shown["yellow"] for c in copies),
               "copies_equal_orange": in_range and all(c == shown["orange"] for c in copies),
               "shot": r.get("shot")}
        print(json.dumps(out, indent=1))
        (outdir / "check.json").write_text(json.dumps(out, indent=1))
        return 0 if (out["copies_equal_yellow"] or out["copies_equal_orange"]) else 1

    rows, attempts = [], 0
    while sum(1 for r in rows if r["admissible"]) < a.rounds and attempts < 3 * a.rounds:
        k = len(rows) + 1
        attempts += 1
        row = one_round(a.inst, k, outdir, rows[-1] if rows else None)
        rows.append(row)
        print(json.dumps({"round": k, "admissible": row["admissible"], "why": row["why"],
                          "start": {w: row["start"].get(w) for w in ("ready", "yellow", "orange", "room")},
                          "end": {w: row["end"].get(w) for w in ("ready", "yellow", "orange", "room")},
                          "room_start": row["room_start"], "room_at_forfeit": row["room_at_forfeit"],
                          "transition_to": row["after"], "deltas": row["deltas"],
                          "bars_deltas": row["bars_deltas"]}, default=str), flush=True)
        with (outdir / "rounds.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")

    adm = [r for r in rows if r["admissible"]]
    dy = [r["deltas"]["yellow"] for r in adm]
    do = [r["deltas"]["orange"] for r in adm]
    passed = sum(1 for y, o in zip(dy, do) if y == 0 and o == 1)
    copies_agree = {hex(x): sum(1 for r in adm
                                if (r["start"]["dwords"] or [None] * 4)[i] is not None
                                and (r["end"]["dwords"] or [None] * 4)[i] is not None
                                and (r["end"]["dwords"][i] - r["start"]["dwords"][i]) == 1)
                    for i, x in enumerate(COPIES)}
    verdict = ("PASS" if len(adm) >= a.rounds and passed == len(adm) else
               "FAIL" if adm else "DISPLAY-UNUSABLE")
    summary = {"stamp": stamp, "n_rounds": len(rows), "n_admissible": len(adm), "n_passed": passed,
               "deltas_winner": do, "deltas_loser": dy, "copies_agreeing": copies_agree,
               "bars_deltas": {w: [r["bars_deltas"][w] for r in rows] for w in ("yellow", "orange")},
               "mapping": "swapped" if dy and all(y == 1 and o == 0 for y, o in zip(dy, do)) else "correct",
               "verdict": verdict,
               "rows": [{"round": r["round"], "admissible": r["admissible"], "why": r["why"],
                         "start": {w: r["start"].get(w) for w in ("ready", "yellow", "orange", "room")},
                         "end": {w: r["end"].get(w) for w in ("ready", "yellow", "orange", "room")},
                         "start_bars": r["start"].get("bars"), "end_bars": r["end"].get("bars"),
                         "deltas": r["deltas"], "bars_deltas": r["bars_deltas"],
                         "room_start": r["room_start"], "room_at_forfeit": r["room_at_forfeit"],
                         "transition_to": r["after"], "ready_reached": r["ready_reached"],
                         "dialog_recovered": bool(r.get("dialog_recovered")),
                         "round_end_seen": bool(r["wall"].get("round_end_seen"))} for r in rows]}
    (outdir / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: summary[k] for k in ("n_admissible", "n_passed", "deltas_winner",
                                              "deltas_loser", "verdict")}), flush=True)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
