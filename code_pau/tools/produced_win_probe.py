#!/usr/bin/env python3
"""R2: can this rig produce ONE stage advance out of arena 29, read as an event?

Implements `docs/PREREG-OPTION2-PRODUCED-WIN.md` and nothing else: the room index is the only
signal (`code_pau/tools/outcome_events.py:37` round_boundary semantics), sampled at 20 ms by
`round_tally_probe.Rooms`, so an advance is timestamped rather than guessed between frames.

  --mode idle  no keys at all (the control: zero advances must be seen)
  --mode play  the documented recipe, held for the whole window
  --mode chase P1 closes on P2 by the identified record and swings in range
  --mode win   close, swing, and run right as soon as the opponent's object changes
  --mode throw stay outside the opponent's reach and attack at range (sword throw, dive)
  --mode mirror the wrong-direction recipe (P2 keys only), for the direction control
  --mode keys  compare the two key channels (xdotool vs in-game spy) in the same round
  --mode ledge which key clears the wall the goal-line run is pinned against
  --mode enter READY -> stage select -> live match, parking on the pads then nudging
  --mode goal  run right and jump only when x stops advancing (clears the walls)
  --mode winrun fight at range, then run the goal the moment the opponent is gone
  --mode samprate prove the sampler split: sample rate and gaps under a 10 presses/s load
  --mode sprint  run right on a fast fixed jump rhythm (the goal is a race, L114)
  --mode duel    fight for the exchange, and run only when the GO arrow is ours

Reports: sample count and rate, every transition with from->to and its timestamp, whether keys
were held at that moment, the pid before/after, and a final frame. Never launches the game; it
requires a live instance and says so.
"""
from __future__ import annotations

import argparse
import json
import threading
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
os.environ.setdefault("NIDFARM", "/home/ruggsea/nf-p/pau86")
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                       # noqa: E402
import nidstate as s                       # noqa: E402
import nidmem_room as mr                   # noqa: E402
from tools.round_tally_probe import Rooms, transitions, read_room   # noqa: E402
from tools.rig_gate import plausible                                 # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
OUT = Path(os.environ.get("NID_R2_OUT", "/home/ruggsea/nf-p/pau86/results/runs/r2_produced_win"))
ARENA = range(26, 78)
YELLOW_PATH = {(29, 30), (30, 31), (31, 32), (32, 20)}
ORANGE_PATH = {(29, 28), (28, 27), (27, 26), (26, 20)}


def play_recipe(pid: int, seconds: float, held: dict) -> None:
    """P1 plays: walk toward the far side, attack on the way, jump over the fence on contact.
    The exact keys are the ones PROVEN.md gives for P1 (a/d, w/s, f attack, g jump)."""
    t0 = time.time()
    step = 0
    while time.time() - t0 < seconds:
        held["keys"] = "d"
        n.spy_keydown(pid, "d")
        time.sleep(1.0)
        held["keys"] = "f"
        n.spy_key(pid, "f", ms=80)
        time.sleep(0.25)
        step += 1
        if step % 3 == 0:                     # every third cycle: jump + a swing the other way
            held["keys"] = "g"
            n.spy_key(pid, "g", ms=80)
            time.sleep(0.3)
            held["keys"] = "a"
            n.spy_key(pid, "a", ms=400)
            time.sleep(0.2)
        n.spy_keyup(pid, "d")
        held["keys"] = ""
        time.sleep(0.2)


def confirmed_transitions(samples: list, min_run: int = 3) -> tuple:
    """[(t, from, to, run)] for changes that persisted, and the blips that did not.

    The critic's second order (8b1d683): a one-sample change is not evidence — a single misread
    room would otherwise be reported as a step of the documented walk. A change counts only when
    the new value holds for `min_run` consecutive samples; anything shorter is returned separately
    as a blip so it can be printed and never counted.
    """
    out, blips, prev = [], [], None
    i = 0
    while i < len(samples):
        t, v = samples[i]
        if prev is not None and v != prev:
            run = 0
            j = i
            while j < len(samples) and samples[j][1] == v:
                run += 1
                j += 1
            if run >= min_run:
                out.append((t, prev, v, run))
                prev = v
            else:
                blips.append((t, prev, v, run))
                i = j
                continue
        elif prev is None:
            prev = v
        i += 1
    return out, blips


def gap_ms(samples):
    """Gap distribution between consecutive samples, ms. The bar in
    docs/PREREG-OPTION2-ADVANCE.md is a MAX gap: no gap above 100 ms across the window, at least
    60 samples. A mean rate cannot show a hole, and a hole is where a 29->30 would hide.
    """
    if len(samples) < 2:
        return None
    g = sorted((samples[i][0] - samples[i - 1][0]) * 1000.0 for i in range(1, len(samples)))
    return {"p50": round(g[len(g) // 2], 1), "p95": round(g[int(0.95 * (len(g) - 1))], 1),
            "max": round(g[-1], 1)}


def measure_window(samples, pad=2.0):
    """The pre-registered resolution test (§2): gaps over the window from 2 s before the first
    distinct change to 2 s after the last, or over the whole run when nothing changed. A mean rate
    cannot show a hole; a max gap can, and a hole is where a 29->30 would hide.
    """
    if not samples:
        return {"measured": False, "max_gap_ms": None, "n": 0, "reason": "no samples"}
    idx = [i for i in range(1, len(samples)) if samples[i][1] != samples[i - 1][1]]
    if idx:
        t_from, t_to = samples[idx[0]][0] - pad, samples[idx[-1]][0] + pad
    else:
        t_from, t_to = samples[0][0], samples[-1][0]
    win = [sm for sm in samples if t_from <= sm[0] <= t_to]
    g = gap_ms(win)
    ok = bool(g) and len(win) >= 60 and g["max"] <= 100.0
    return {"t_from_s": round(t_from - samples[0][0], 2),
            "t_to_s": round(t_to - samples[0][0], 2), "n_window": len(win),
            "gap_ms_window": g, "max_gap_ms": None if not g else g["max"],
            "measured": ok,
            "reason": None if ok else ("gap above 100 ms" if g and g["max"] > 100.0
                                       else "fewer than 60 samples in the window")}


def filter_reads(raw):
    """Split raw samples into kept ones and dropped failed reads.

    A failed read is a DROPPED sample, never a same-value one (critic 6732a82 point 4): keeping it
    would put a 29 next to a 29 that was never read, and a hole would read as evidence that the
    room did not change. Dropping it leaves the two real timestamps adjacent, so the hole shows up
    in the gap statistics where it belongs.
    """
    kept = [(t, r) for t, r, _tk in raw if r is not None and 0 <= r < 82]
    return kept, len(raw) - len(kept)


def tick_ok(tick_addr, raw, quarters: int = 4):
    """Is this row really on the game clock, and did that clock run for the whole window?

    Point 1 (critic 6732a82): without a tick address the publisher runs on its 8 ms fallback
    (~125 Hz), and a row on that clock can pass a max-gap gate while sampling a different clock
    than the pre-registration names. Point 2: a cached tick address is never re-validated, so a
    counter that is right at the start and stale by the end would be trusted to the end. The
    counter is therefore checked per quarter of the window: every quarter needs at least two
    distinct values.
    """
    out = {"tick_addr": None if not tick_addr else hex(tick_addr), "ok": False, "distinct": 0,
           "quarter_distinct": []}
    if not tick_addr:
        out["reason"] = "no tick address passed (publisher on its 125 Hz fallback)"
        return out
    ticks = [tk for _t, _r, tk in raw]
    out["distinct"] = len(set(ticks))
    if len(ticks) < 2:
        out["reason"] = "fewer than two samples, tick cannot be validated"
        return out
    # Balanced quarters, not fixed-size chunks. `step = len(ticks) // quarters` with
    # `range(0, len(ticks), step)` leaves a trailing fragment of `len % quarters` samples, and when
    # that remainder is 1 the fragment is a single read, which can never hold two distinct ticks: a
    # live address was reported stale (row 29, `r2_attempt3b`, 10797 samples and 10797 distinct
    # ticks gave quarter_distinct [2699, 2699, 2699, 2699, 1] -> ok:false). The quarters are now the
    # four equal spans of the run, so the gate still catches a tick that freezes part-way through.
    edges = [round(i * len(ticks) / quarters) for i in range(quarters + 1)]
    q = [len(set(ticks[edges[i]:edges[i + 1]])) for i in range(quarters)]
    out["quarter_distinct"] = q
    if any(x < 2 for x in q):
        out["reason"] = (f"tick did not advance in every quarter {q} - stale address or a "
                         f"stalled game")
        return out
    out["ok"] = True
    out["first"] = ticks[0]
    out["last"] = ticks[-1]
    return out


def biggest_hole(samples, ticks=None):
    """Where the largest gap sits and whether the game's tick advanced across it.

    A gap with tick +0 is either a stalled game or a starved publisher thread; a gap with a tick
    jump inside it is a starved publisher. Measured 2026-12-01T15:4xZ: an in-run screen grab costs
    0.24 s of publishing (hole exactly at the grab, tick +0), so a measured attempt takes no
    grabs inside its window.
    """
    if len(samples) < 2:
        return None
    best = max(range(1, len(samples)), key=lambda i: samples[i][0] - samples[i - 1][0])
    out = {"at_s": round(samples[best][0] - samples[0][0], 2),
           "gap_ms": round((samples[best][0] - samples[best - 1][0]) * 1000, 1)}
    if ticks and len(ticks) == len(samples):
        def _tv(x):
            return x[1] if isinstance(x, tuple) else x
        out["tick_delta"] = _tv(ticks[best]) - _tv(ticks[best - 1])
    return out


def kept_ticks(raw):
    """The tick of every KEPT read, in the order `filter_reads` keeps them.

    A hole is made of dropped reads, so pairing the kept samples with the ticks of ALL raw reads
    puts the two lists out of step by exactly the drops and `biggest_hole` then omits tick_delta
    where it matters most (critic 16:02Z pt 3).
    """
    return [tk for _t, r, tk in raw if r is not None]


def row_is_measured(sampler_mode, mw, tk):
    """§2 of the pre-registration: a row on the fallback clock is not measured.

    The 125 Hz publisher fallback has clean 8 ms gaps and no tick address, so it would pass the
    gap test and be counted; only the state-file sampler driven by the game tick is a clock
    (critic 6732a82 pt 1, 16:02Z pt 3).
    """
    return (sampler_mode == "state-file" and bool(mw.get("measured"))
            and bool(tk.get("ok")))


def judge_forward(seq, hold=3):
    """Judge the RAW distinct-value sequence by §3, not the 3-sample gated list.

    The gate collapses a walk whose legs are shorter than three samples into a single 29 -> 20,
    which is indistinguishable from a direct jump to the stats screen; the raw sequence keeps the
    legs, so it is what decides whether an advance happened.
    """
    vals = [d["room"] for d in seq]
    counts = [d["n"] for d in seq]
    changes = [(vals[i - 1], vals[i]) for i in range(1, len(vals))]
    out = {"raw_values": vals, "holds": counts, "changes": [list(c) for c in changes],
           "final": vals[-1] if vals else None, "final_hold": counts[-1] if counts else 0,
           "advance": False, "rule": None}
    if not changes:
        out["rule"] = "no distinct change in the window"
        return out
    nxt = {30: (31, 20), 31: (32, 20), 32: (20,)}
    if changes[0] != (29, 30):
        out["rule"] = f"first change is {changes[0][0]}->{changes[0][1]}, not 29->30"
        return out
    for k, (f, t) in enumerate(changes[1:], start=1):
        if t == 29:
            out["rule"] = f"returned to 29 at change {k}"
            return out
        if t not in nxt.get(f, ()):
            out["rule"] = f"change {k} is {f}->{t}, not an allowed step"
            return out
    if out["final_hold"] < hold:
        out["rule"] = f"final value {out['final']} held {out['final_hold']} samples, needs {hold}"
        return out
    out["advance"] = True
    out["rule"] = "29->30 then allowed steps, no return to 29, final value held"
    return out


def room_seq(samples):
    """Every distinct room value in order with how many samples held it.

    `blips: []` plus `transitions: []` says the gate saw nothing; it does not say the room was
    read 5,497 times, which is the statement the pre-registration is about.
    """
    out = []
    for _t, r in samples:
        if out and out[-1]["room"] == r:
            out[-1]["n"] += 1
        else:
            out.append({"room": r, "n": 1})
    return out


def drawn_x(iid: int = 0):
    """Drawn yellow/orange centroid x, px. Inference about WHICH record is ours is not settled by
    the record moving in the held direction alone, because the chaser also moves that way; the
    centroid at both ends is the independent check the critic asked for.
    """
    import os
    from tools.pair_frame_table import grab, fighter
    disp = ":" + str(int(os.environ.get("NID_DISPLAY_BASE", "88")) + iid)
    px = grab(disp)
    if not px:
        return None
    y, o = fighter(px, "yellow"), fighter(px, "orange")
    return {"yellow": None if not y else round(y["xc"], 1),
            "orange": None if not o else round(o["xc"], 1)}


def arrow_colour(iid: int = 0, band=(140, 236)):
    """Which side the game's GO arrow is drawn in: "yellow", "orange" or None.

    The arrow is the game's own statement of who won the exchange, and therefore of who is being
    asked to run to the goal; when it is orange, pressing `d` on the yellow cannot advance the
    room at all (measured 2026-12-01: 90 s, x flat at 1262, drawn yellow standing at the left of
    a frame whose arrow was orange and pointed left). Read from the top band of the raw frame,
    where the arrow is the only large block of either colour and the HUD score bars are ~8x16 px.
    It is a recipe input only -- the outcome stays the room index, as the pre-registration says.
    """
    import os
    from tools.pair_frame_table import W, grab
    disp = ":" + str(int(os.environ.get("NID_DISPLAY_BASE", "88")) + iid)
    raw = grab(disp)
    if not raw or len(raw) < W * 480 * 3:
        return None
    # Rows 140-236 of the SCREEN grab: the game window is at (160,149) and is 320x200 drawn 2x,
    # so the GO arrow sits at y 160..199 while the fighters are at 255..338 (BAND). Measured on
    # 2026-12-01 in 20-row slices: orange 221+524 in 160..199, yellow 2125+3339+3122+1318 in
    # 280..359 -- nothing of either colour above row 160.
    y_n = o_n = 0
    for y in range(band[0], band[1]):
        row = y * W * 3
        for x in range(0, W):
            o = row + x * 3
            cr, cg, cb = raw[o], raw[o + 1], raw[o + 2]
            if cr > 200 and cg > 190 and cb < 110:
                y_n += 1
            elif cr > 205 and 120 < cg < 195 and 25 < cb < 110:
                o_n += 1
    if max(y_n, o_n) < 300:                       # no arrow drawn (mid-duel)
        return None
    return "yellow" if y_n > o_n * 1.3 else ("orange" if o_n > y_n * 1.3 else None)


def attempt_no(path) -> int:
    n_ = 0
    if path.exists():
        with path.open() as f:
            for line in f:
                if line.strip():
                    n_ += 1
    return n_ + 1


class TrackRoom(threading.Thread):
    """Room and fighter positions from the spy's PUSHED state file, never the command channel.

    The critic's finding (8b1d683): every sample was a spy round trip on the same command file the
    recipe's key presses use, so a recipe issuing 10-15 commands a second starved the sampler to
    9.5 Hz on win_240s (42.4 Hz on the idle control), and a real 29->30->31->32->20 walk could be
    recorded as 29->31 and rejected by a sound criterion. The spy publishes a per-tick snapshot
    (1 kHz sampling, one write per game tick) whose two u32 "score" fields are read at
    caller-chosen addresses, so pointing one at the room counter gives the sampler its own path:
    a 128-byte file read, with the keypress channel left entirely to the recipe.
    """

    def __init__(self, pid: int, actor: int = 0, opp: int = 0, room_addr: int = 0,
                 tick_addr: int = 0):
        super().__init__(daemon=True)
        self.pid, self.actor, self.opp = pid, actor, opp
        self.room_addr, self.tick_addr = room_addr, tick_addr
        self.samples, self.raw, self.frames, self.stop_flag = [], [], [], False
        self.dropped = 0
        self.last_seq, self.mode, self.t0 = 0, "undecided", time.time()
        self.anchor = "unknown"

    def run(self) -> None:
        # The anchor must be a STATIC address, not the fighter record: the spy only publishes while
        # its tracked region check passes, and the fighter's record stops passing it a few seconds
        # in -- measured 2026-12-01 in 5 s buckets: actor as p1 gave 118.2, 49.6, 2.4 Hz then
        # silence, while the room counter as p1 held 118.2, 118.2, 118.2 Hz through 45 presses.
        # So the anchor is the room counter itself; the room is also read from the score field, and
        # fighter positions keep coming from the spy dump path the recipes already use.
        # Score-only first: the spy accepts flag_score as a reason to publish since
        # 2026-12-01, so p1/p2 stay 0 and no snapshot claims a fighter it does not have. A spy
        # built before that line still needs p1 in range, so fall back to the room-as-p1 anchor
        # and say so in the row (p1_fields_valid stays false).
        # §2 of the pre-registration: the tick address goes to the spy, so a sample exists on
        # every game tick whether or not anything moves. Without it the publisher runs on its
        # 8 ms fallback and the ceiling is 125 Hz, which is a different (and unmeasured) clock.
        def _publishing(wait_s: float):
            """Wait for the spy to PUBLISH AGAIN, not merely for the file to exist.

            Measured 2026-12-01T16:37Z, the hard way: the handshake used to accept any non-empty
            state file, and a file left by an earlier configuration is non-empty forever, so the
            score-only anchor looked healthy while the spy had stopped writing on the new track
            call. Attempt 3 then ran 180 s on ONE sample (`n_samples: 1`, seq frozen at 48150).
            Two different `seq` values are the only evidence that this configuration publishes.
            """
            first, deadline = None, time.time() + wait_s
            while time.time() < deadline:
                st = n.state(self.pid)
                if st and st.seq:
                    if first is None:
                        first = st.seq
                    elif st.seq != first:
                        return st
                time.sleep(0.05)
            return None

        n.track(self.pid, 0, 0, self.room_addr, self.tick_addr)
        st = _publishing(1.2)
        if st:
            self.anchor = "score-only"
        else:
            # This spy build does not accept flag_score as a reason to publish (measured: p1=p2=0
            # freezes after one write, p1=room publishes continuously), so anchor the room counter
            # in the p1 slot and say so: p1/p2 coordinates in the snapshot are .data, not fighters.
            n.track(self.pid, self.room_addr, 0, self.room_addr, self.tick_addr)
            self.anchor = "room-as-p1"
            st = _publishing(1.5)
        if not st:
            self.mode = "unavailable"                 # caller falls back to the spy sampler
            return
        self.mode = "state-file"
        while not self.stop_flag:
            st = n.state(self.pid)
            if st and st.seq != self.last_seq:
                self.last_seq = st.seq
                room = st.score_orange if (st.flags & n.FLAG_SCORE) else None
                if room is not None and not (0 <= room < 82):
                    room = None                      # a nonsense value is a failed read too
                self.raw.append((time.time(), room, st.tick))
                if room is not None:
                    self.frames.append((st.seq, st.tick, st.t_ns / 1e9,
                                        st.p1_x, st.p1_y, st.p2_x, st.p2_y))
            time.sleep(0.002)

    def stop(self) -> list:
        self.stop_flag = True
        self.join(timeout=2.0)
        if self.raw:
            self.samples, self.dropped = filter_reads(self.raw)
        try:
            n.untrack(self.pid)
        except Exception:
            pass
        return self.samples


def identify(pid: int):
    """Ask which record our keys actually move, before steering by any record at all (the chase
    loop's first version drove the wrong one and P1 stayed at the arena's right edge).

    Reuses `rig_gate.identity`, the press-test already proven on this rig: one `d` press per
    plausible fighter record, 1.6 s settle, actor = the record that moved +x, cross-checked
    against the drawn yellow centroid. It does not launch anything.
    """
    from tools.rig_gate import identity as press_test
    from tools.p1_impact_probe import fields as _f
    from tools.rig_gate import plausible as _plaus
    # Shortest honest route first: a single candidate that a real 800 ms press moves is the actor,
    # by the same rule (a record our keys move), measured rather than named. The 0.30 s press of
    # rig_gate's test and even its 2.5 s `a` step have both read 0.0 on records an 800 ms press
    # moves by 80 px, so the long press is what this rig answers to.
    cands = _plaus(pid)
    if len(cands) == 1:
        c = cands[0]
        prev = (_f(pid, c["addr"]) or {}).get("x")
        for key, ms in (("d", 800), ("a", 800), ("a", 1600), ("d", 1600)):
            n.spy_key(pid, key, ms=ms)
            time.sleep(0.45)
            now = (_f(pid, c["addr"]) or {}).get("x")
            if prev is not None and now is not None and abs(now - prev) >= 5.0:
                print(f"IDENT actor={c['addr']:#x} id={c['id']} by_{key}_{ms}ms="
                      f"{now-prev:+.1f} (single candidate)", flush=True)
                return c["addr"], None
            prev = now
        print(f"IDENT NOT DRIVABLE: single candidate {c['addr']:#x} id={c['id']} answered no "
              f"press of d/a at 0.8/1.6 s", flush=True)
        return None, None
    # A fighter pinned against the right wall cannot answer `d` (L108), so step off the wall with a
    # 2.5 s `a` and measure who answered it: a record that moved >= 5 px left is the actor, by the
    # same press-test rule, just in the direction that is available.
    before = {c["addr"]: (_f(pid, c["addr"]) or {}).get("x") for c in _plaus(pid)}
    n.spy_keydown(pid, "a")
    time.sleep(2.5)
    n.spy_keyup(pid, "a")
    time.sleep(0.5)
    after = {a: (_f(pid, a) or {}).get("x") for a in before}
    moved = [(a, round(after[a] - before[a], 1)) for a in before
             if before[a] is not None and after[a] is not None and abs(after[a] - before[a]) >= 5.0]
    for a, dx in moved:
        print(f"  ident[a] {hex(a)} dx={dx}", flush=True)
    if len(moved) == 1:
        actor = next(c for c in _plaus(pid) if c["addr"] == moved[0][0])
        print(f"IDENT actor={actor['addr']:#x} id={actor['id']} by_a={moved[0][1]:+.1f}", flush=True)
        others = [c for c in _plaus(pid) if c["addr"] != actor["addr"]]
        opp = min(others, key=lambda c: abs(c["x"] - actor["x"])) if others else None
        print(f"IDENT opp={'none' if not opp else hex(opp['addr'])}", flush=True)
        return actor["addr"], (opp["addr"] if opp else None)
    actor, rows = press_test(pid)
    for c, dx, dy in rows:
        print(f"  ident type{c['type']}@{c['addr']:#x} id={c['id']} key_d={dx} drawn_yellow={dy}",
              flush=True)
    if not actor:
        actor = press_test_any(pid, "a", -1)
        if not actor:
            print("IDENT FAIL no record answered d or a", flush=True)
            return None, None
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    others = [c for c in plausible(pid) if c["addr"] != actor["addr"]]
    opp = min(others, key=lambda c: abs(c["x"] - actor["x"])) if others else None
    print(f"IDENT actor={actor['addr']:#x} id={actor['id']} opp="
          f"{'none' if not opp else hex(opp['addr'])}", flush=True)
    return actor["addr"], (opp["addr"] if opp else None)


def key_channel_test(pid: int) -> None:
    """Which key channel still reaches the game: xdotool on the display, or the in-game spy.

    Not a guess and not a preference: the first chase run moved the fighter (so keys work), the
    next press-test saw every record static (so that channel stopped working). This prints the
    delta per plausible record for both channels, in the same round, one press each.
    """
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    recs = plausible(pid)
    for rec in recs:
        print(f"rec type{rec['type']}@{rec['addr']:#x} id={rec['id']} x={rec['x']:.1f}", flush=True)
    for channel in ("xdotool", "spy"):
        before = {r["addr"]: (fields(pid, r["addr"]) or {}).get("x") for r in recs}
        if channel == "xdotool":
            n.key(0, "a", hold=0.30)
        else:
            n.spy_key(pid, "a", ms=300)
        time.sleep(1.4)
        after = {r["addr"]: (fields(pid, r["addr"]) or {}).get("x") for r in recs}
        deltas = {hex(a): (None if before[a] is None or after[a] is None
                           else round(after[a] - before[a], 1)) for a in before}
        print(f"channel={channel} dx_by_record={deltas}", flush=True)


def press_test_any(pid: int, key: str, want_sign: int):
    """The press-test, but with the direction given: actor = the record that moved the way the
    key should (rig_gate.identity only offers `d`, and a fighter pinned at the right wall cannot
    move further +x, which is exactly the state the first chase run left the game in)."""
    from tools.p1_impact_probe import fields
    from tools.rig_gate import plausible
    rows = []
    for c in plausible(pid):
        f0 = fields(pid, c["addr"])
        n.key(0, key, hold=0.30)
        time.sleep(1.6)
        f1 = fields(pid, c["addr"])
        dx = round(f1["x"] - f0["x"], 1) if f0 and f1 else None
        rows.append((c, dx))
        print(f"  ident[{key}] type{c['type']}@{c['addr']:#x} id={c['id']} dx={dx}", flush=True)
    actor = next((r for r in rows if r[1] is not None and want_sign * r[1] >= 2.0), None)
    return actor[0] if actor else None


def chase_recipe(pid: int, seconds: float, held: dict, actor=None, opp=None) -> None:
    """P1 closes on P2 and swings: the only recipe that can give P1 the lead a kill gives.

    Positions come from the spy state file (`p1_x`, `p2_x`), never from pixels: the colour masks
    are what the recolour broke (L107) and are not needed here.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    down = None
    while time.time() - t0 < seconds:
        if actor is not None:                  # steered by the pressed-and-proven record
            f1 = fields(pid, actor)
            f2 = fields(pid, opp) if opp else None
            if not f1 or (opp and not f2):
                time.sleep(0.1)
                continue
            dx = (f2["x"] - f1["x"]) if f2 else 0.0
        else:
            st = n.state(pid)
            if st is None:
                time.sleep(0.1)
                continue
            dx = st.p2_x - st.p1_x
        want = "d" if dx > 0 else "a"
        if down != want:                       # hold the walk key only while it points the right way
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, want)
            down = want
        held["keys"] = want
        if abs(dx) < 40:                       # in sword range: swing, twice
            n.spy_keyup(pid, want)
            down = None
            held["keys"] = "f"
            n.spy_key(pid, "f", ms=90)
            time.sleep(0.35)
            n.spy_key(pid, "f", ms=90)
        time.sleep(0.15)
    if down:
        n.spy_keyup(pid, down)


def win_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Close, swing, and the moment the opponent's object changes, run right through the goal.

    The match machine only advances when the winner runs (`docs/STATE.md:17`), so a kill without a
    run cannot move the room — which is exactly what the first chase run left on screen: the yellow
    body down, the orange GO arrow up, the room still 29. The opponent's id at `+0xB4` is the cue
    to run; the room index stays the only signal that counts.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    log, killed, down = [], False, None
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        if not f1:
            time.sleep(0.1)
            continue
        if not killed and f2 and opp_id0 is not None and f2.get("id") != opp_id0:
            killed = True
            print(f"OPP OBJECT CHANGED id {opp_id0} -> {f2.get('id')} at t={time.time()-t0:.1f}s", flush=True)
        if killed:                              # run right for the goal
            if down != "d":
                n.spy_keydown(pid, "d")
                down = "d"
            held["keys"] = "d"
            time.sleep(0.15)
            continue
        dx = (f2["x"] - f1["x"]) if f2 else 0.0
        want = "d" if dx > 0 else "a"
        if down != want:
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, want)
            down = want
        held["keys"] = want
        if abs(dx) < 55:
            n.spy_key(pid, "f", ms=90)
            held["keys"] = "f"
            if len(log) % 8 == 0:
                log.append({"t": round(time.time() - t0, 1), "dx": round(dx, 1)})
        time.sleep(0.12)
    if down:
        n.spy_keyup(pid, down)
    return {"killed": killed, "opp_id0": opp_id0, "dx_log": log[:20]}


def identify_by_motion(pid: int, hold: float = 1.6) -> int | None:
    """The record our `d` actually moves, across the WHOLE census (any y, either type word).

    `rig_gate.plausible` keeps y in 170..260 and the press probe needs a 0.8-1.6 s answer, and in
    the post-defeat states neither holds: on 2026-12-01T15:2xZ the single candidate sat at x=1262
    for 75 s while the drawn yellow stood at the left edge, so the run recorded a record nobody
    was driving. This drives `d` once, for `hold` seconds, and returns whichever candidate's x
    moved by >= 5 px; None when nothing moved, which is a reportable state rather than a guess.
    """
    from tools import death_detector as dd
    from tools.p1_impact_probe import P1, P2, fields
    cands = []
    for t in (P1, P2):
        for addr, rid, _spr in dd.find_player_candidates(pid, types=(t,)).get(t, []):
            f = fields(pid, addr)
            if f and 90000 <= rid <= 200000 and 5.0 <= f["x"] <= 1943.0:
                cands.append((addr, rid, f["x"]))
    if not cands:
        print("CENSUS EMPTY: no fighter-shaped record with a readable x", flush=True)
        return None
    n.spy_key(pid, "a", ms=int(hold * 1000))
    time.sleep(0.4)
    moved = []
    for addr, rid, x0 in cands:
        f = fields(pid, addr)
        if f and abs(f["x"] - x0) >= 5.0:
            moved.append((abs(f["x"] - x0), addr, rid, round(f["x"] - x0, 1)))
    moved.sort(reverse=True)
    print(f"CENSUS {len(cands)} candidates, {len(moved)} answered the a hold: "
          f"{[(hex(m[1]), m[2], m[3]) for m in moved[:3]]}", flush=True)
    return moved[0][1] if moved else None


def find_opponent(pid: int, actor: int) -> int | None:
    """The other fighter's record, selected by the rule the critic wrote at 14:32Z.

    Three conditions, each measured, none inferred from a name:
      1. the candidate is the OPPOSITE type to the actor (`fields` returns the type word; the type
         is not a stable label, L88/L89, so it is read, not assumed);
      2. it is not the actor and does not share its instance id;
      3. it stands in the live floor band (y 170..260). A record at y = 160 is the park/platform
         position; if that is the only candidate, the round is not live (L83) and this returns
         None rather than binding a fighter that a stale coordinate was mistaken for.
    Candidates and rejects are printed, so a wrong pick is visible in the log.
    """
    from tools import death_detector as dd
    from tools.p1_impact_probe import P1, P2, fields
    fa = fields(pid, actor)
    if not fa:
        print("OPP: actor unreadable, no selection", flush=True)
        return None
    want = P2 if fa["type"] == P1 else P1 if fa["type"] == P2 else None
    if want is None:
        print(f"OPP: actor type {fa['type']} is neither {P1} nor {P2}, no selection", flush=True)
        return None
    best, rejected, out_of_band = None, [], []
    for addr, rid, _spr in dd.find_player_candidates(pid, types=(want,)).get(want, []):
        if addr == actor or rid == fa["id"] or not (90000 <= rid <= 200000):
            rejected.append((addr, rid, "actor/duplicate/implausible id"))
            continue
        f = fields(pid, addr)
        if not f or f["type"] != want:
            rejected.append((addr, rid, "unreadable or wrong type"))
            continue
        if not (170.0 <= f["y"] <= 260.0):
            # Kept, not rejected: the floor band was a proxy for "the round is live", and that
            # question is now answered directly by the key test (`round_live`). Prefer an in-band
            # candidate; fall back to this one only when there is none (row 29 refused here, the
            # only type-155 record sat at y=160, and the run then measured 180 s of a round with
            # no opponent in it at all).
            out_of_band.append((abs(f["x"] - fa["x"]), addr, rid, round(f["x"], 1),
                                round(f["y"], 1)))
            continue
        gap = abs(f["x"] - fa["x"])
        if best is None or gap < best[0]:
            best = (gap, addr, rid, round(f["x"], 1), round(f["y"], 1))
    print(f"OPP want_type={want} actor={actor:#x} id={fa['id']} candidates_kept="
          f"{0 if best is None else 1} rejected={len(rejected)}", flush=True)
    for addr, rid, why in rejected:
        print(f"  opp reject {addr:#x} id={rid} ({why})", flush=True)
    if best is None and out_of_band:
        out_of_band.sort()
        best = out_of_band[0]
        print(f"OPP by opposite type, OFF the floor band (no in-band candidate): {best[1]:#x} "
              f"id={best[2]} x={best[3]} y={best[4]} gap={best[0]:.1f}", flush=True)
        return best[1]
    if best:
        print(f"OPP by opposite type: {best[1]:#x} id={best[2]} x={best[3]} y={best[4]} "
              f"gap={best[0]:.1f}", flush=True)
        return best[1]
    if rejected:
        print("OPP none: no live opposite-type fighter - round not live (L83)", flush=True)
    return None


def throw_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Keep out of the opponent's sword range and attack from where it cannot reach.

    Close-range recipes lose: the opponent kills at 25-33 px (L79-L81) and every one of our chases
    ended with the yellow body down (L108). Two ranged options exist and neither has been tried
    here: the sword throw (PROVEN.md:69, `f` in the pre-throw pose) and the dive (jump then attack).
    So: hold distance >= 60 px, raise the sword (`w`), throw (`f`); every third cycle jump then
    attack. If the opponent's object changes, run right for the goal.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    log, killed, down, cycle = [], False, None, 0
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        if not f1:
            time.sleep(0.1)
            continue
        if not killed and f2 and opp_id0 is not None and f2.get("id") != opp_id0:
            killed = True
            print(f"OPP OBJECT CHANGED id {opp_id0} -> {f2.get('id')} at t={time.time()-t0:.1f}s", flush=True)
        if killed:
            if down != "d":
                n.spy_keydown(pid, "d")
                down = "d"
            held["keys"] = "d"
            time.sleep(0.15)
            continue
        dx = (f2["x"] - f1["x"]) if f2 else 0.0
        if abs(dx) < 70:                       # too close: the opponent's reach is 25-33 px
            away = "a" if dx > 0 else "d"
            if down:
                n.spy_keyup(pid, down)
            n.spy_keydown(pid, away)
            time.sleep(0.35)
            n.spy_keyup(pid, away)
            down = None
            held["keys"] = away
            time.sleep(0.15)
            continue
        cycle += 1
        if cycle % 3 == 0:
            n.spy_key(pid, "g", ms=90)         # dive: jump ...
            time.sleep(0.25)
            n.spy_key(pid, "f", ms=90)         # ... then attack on the way down
        else:
            n.spy_key(pid, "w", ms=90)         # raise the sword to the pre-throw pose ...
            time.sleep(0.20)
            n.spy_key(pid, "f", ms=90)         # ... and throw
        held["keys"] = "w/f"
        if len(log) < 24:
            log.append({"t": round(time.time() - t0, 1), "dx": round(dx, 1)})
        time.sleep(0.45)
    if down:
        n.spy_keyup(pid, down)
    return {"killed": killed, "opp_id0": opp_id0, "dx_log": log, "cycles": cycle}


def enter_stage_select(iid: int = 0, tries: int = 3) -> bool:
    """Get to the stage-select screen from READY by parking on the pads and then nudging.

    `enter_match_v2` parks both fighters and then waits up to `stand+1.8` s for the stage-select
    screen without touching a key; two attempts today parked correctly (`yellow=True orange=True`)
    and saw no stage select. So this repeats the park and then nudges each fighter in turn (the
    screen fired during the walk on the attempts that worked), checking `on_stage_select` after
    every nudge, and presses Return once it appears.
    """
    for attempt in range(tries):
        wx = s._wall_x(iid, f"es{attempt}")
        fr = s.frame(iid, f"esf{attempt}")
        if wx is None or fr is None:
            print("  no wall/frame for park", flush=True)
            continue
        off = s.PAD_OFFSET_FRAC * fr.shape[1]
        ok1 = s._walk_to_x(iid, "yellow", wx - off)
        ok2 = s._walk_to_x(iid, "orange", wx + off)
        print(f"  attempt {attempt}: parked yellow={ok1} orange={ok2}", flush=True)
        for step in range(8):
            if s.on_stage_select(iid, f"es_{attempt}_{step}"):
                print(f"  stage select after nudge {step}", flush=True)
                n.spy_key(s.pid_of(iid), "Return", ms=120)
                time.sleep(3.0)
                for _ in range(10):
                    if s.live_match(iid):
                        print("  live match", flush=True)
                        return True
                    time.sleep(0.4)
                break
            pid = s.pid_of(iid)
            n.spy_key(pid, "d" if step % 4 < 2 else "Left", ms=70)
            time.sleep(0.8)
    return s.live_match(iid)


def sprint_recipe(pid: int, actor: int, seconds: float, held: dict, period: float = 0.45) -> dict:
    """Sprint to the goal on a fast jump rhythm instead of waiting for a detected stall.

    `--mode goal` jumps only after x has been flat for 1.0 s, and `goal_yellowarrow` was killed at
    x 1467 during exactly that pause (L114). Here the jump comes on a fixed fast rhythm while `d` is
    held, so the fighter never sits still, and every respawn (x collapsing by >300 px) is counted
    and printed rather than silently averaged in.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    n.spy_keydown(pid, "d")
    held["keys"] = "d"
    xs, jumps, respawns, events = [], 0, 0, []
    last_jump = last_x = 0.0
    while time.time() - t0 < seconds:
        f = fields(pid, actor)
        if f:
            x = round(f["x"], 1)
            if last_x and x < last_x - 300:
                respawns += 1
                events.append({"t": round(time.time() - t0, 1), "what": "respawn",
                               "x_from": last_x, "x_to": x})
                print(f"RESPAWN at t={time.time()-t0:.1f}s x {last_x} -> {x}", flush=True)
            last_x = x
            xs.append(x)
        if time.time() - last_jump >= period:
            n.spy_key(pid, "g", ms=70)
            jumps += 1
            last_jump = time.time()
        time.sleep(0.12)
    n.spy_keyup(pid, "d")
    held["keys"] = ""
    return {"x_start": xs[0] if xs else None, "x_max": max(xs) if xs else None,
            "x_end": xs[-1] if xs else None, "jumps": jumps, "respawns": respawns,
            "events": events, "n": len(xs), "period_s": period}


def duel_recipe(pid: int, actor: int, opp: int, seconds: float, held: dict,
                close: float = 55.0, jump_after: float = 1.0) -> dict:
    """Play the exchange with no screen grabs inside the measured window.

    Every earlier attempt either held `d` forever (L114) or read the GO arrow from a frame, and a
    frame grab costs 0.24 s of publishing (measured 2026-12-01T15:4xZ: hole exactly at the grab,
    game tick +0), which alone breaks the 100 ms bar. So the arrow is replaced by a memory signal
    that means the same thing: hold `d` for half a second and see whether OUR x grows by >= 20 px.
    Only the winner is free to run; when we are not free, we close the distance and swing instead.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    xs, events, swings, jumps, runs = [], [], 0, 0, 0
    last_jump, last_x, mode = 0.0, None, None
    while time.time() - t0 < seconds:
        f = fields(pid, actor)
        fx = round(f["x"], 1) if f else None
        g = fields(pid, opp) if opp else None
        if fx is not None:
            xs.append(fx)
            if last_x and fx < last_x - 300:
                events.append({"t": round(time.time() - t0, 1), "what": "respawn", "x": fx})
                print(f"RESPAWN t={time.time()-t0:.1f}s -> x {fx}", flush=True)
            last_x = fx
        dx = None if (fx is None or g is None) else round(g["x"] - fx, 1)
        if mode != "run" and fx is not None:
            # probe: is the yellow free to move right? one 0.5 s hold, no grab
            n.spy_keydown(pid, "d")
            time.sleep(0.5)
            f2 = fields(pid, actor)
            free = f2 is not None and round(f2["x"], 1) - fx >= 20.0
            if not free:
                n.spy_keyup(pid, "d")
            fx = round(f2["x"], 1) if f2 else fx
            want = "run" if free else "fight"
            if want != mode:
                print(f"MODE {want} (d probe {'moved' if free else 'pinned'} "
                      f"{0 if f2 is None else round(f2['x'] - (xs[-1] if xs else fx), 1)} px) "
                      f"at t={time.time()-t0:.1f}s", flush=True)
                mode = want
            if mode == "run":
                runs += 1
                held["keys"] = "d"
        if mode == "run":
            n.spy_keydown(pid, "d")
            held["keys"] = "d"
            if time.time() - last_jump > jump_after:
                n.spy_key(pid, "g", ms=90)
                jumps += 1
                last_jump = time.time()
        else:
            if dx is not None and abs(dx) <= close:
                n.spy_keyup(pid, "d")
                n.spy_keyup(pid, "a")
                held["keys"] = ""
                n.spy_key(pid, "f", ms=90)
                swings += 1
            elif dx is not None:
                key = "d" if dx > 0 else "a"
                n.spy_keyup(pid, "a" if key == "d" else "d")
                n.spy_keydown(pid, key)
                held["keys"] = key
            if time.time() - last_jump > 2.0:
                n.spy_key(pid, "g", ms=90)
                jumps += 1
                last_jump = time.time()
        time.sleep(0.2)
    for k in ("a", "d"):
        try:
            n.spy_keyup(pid, k)
        except Exception:
            pass
    held["keys"] = ""
    return {"x_start": xs[0] if xs else None, "x_max": max(xs) if xs else None,
            "x_end": xs[-1] if xs else None, "swings": swings, "jumps": jumps,
            "run_entries": runs, "grabs_in_window": 0,
            "respawns": len([e for e in events if e["what"] == "respawn"]), "n": len(xs)}


def goal_recipe(pid: int, actor: int, seconds: float, held: dict,
                jump_after: float = 1.0, jump_keys: str = "g",
                verified: bool = True) -> dict:
    """Run right and jump the walls: press `d` repeatedly, and jump whenever x stops advancing.

    Measured at the wall the earlier run died on: `d` alone pins the fighter at x=1262, and ONE `g`
    press carried it to x=1615 and on to 1786+ (y 180 -> 160), so the wall is a jump, not a dead
    end. The earlier "hold d with g every second" run failed because it jumped on a fixed cadence
    rather than when the fighter was actually stopped.

    Two changes from 2026-12-02, both this project's, both about not trusting one binding:
      * `d` is re-sent every 0.3 s with the SPY press, `n.spy_key(pid, "d", ms=300)`, which is the
        path this round was measured with: in `tools/defect_checks.py --only keys`, one 1.0 s interval
        of key presses moved the fighter **+128 px** for a spy hold, **+130 px** for `n.key` hold 1.0 s,
        **+112 px** for three spy presses of 300 ms, and only **+14 px** for three `n.key` presses of
        0.12 s - and Pau's `nidstate.held` is the last of those. `n.key` also takes the INSTANCE
        INDEX, not a pid: `n.key(pid, ...)` builds DISPLAY from a pid and xdotool then cannot open it,
        so it sends nothing, silently (measured: 0.0 px against 40.0 px for the same press). The spy
        press takes the pid and is what rows 31 and 33 drove with.
      * the fighter address is **re-resolved during the run** (`actor_stale` + `resolve_pair`,
        Pau's `find_players_by_input`), because the address `identify()` binds before the window can
        go stale inside it: rows 31 and 33 then recorded a constant x while the drawn sprite moved.
    """
    from tools.p1_impact_probe import fields
    keys = [k.strip() for k in jump_keys.split(",") if k.strip()] or ["g"]

    def census_owns(addr):
        """Does the floor-band type-word census still list this address as a fighter record?"""
        try:
            from tools.rig_gate import plausible
            return any(c["addr"] == addr for c in plausible(pid))
        except Exception:
            return False

    t0 = time.time()
    actor_cur, addresses, resolves = actor, [hex(actor)], 0
    n.spy_key(pid, "d", ms=300)
    held["keys"] = "d (spy press 300 ms, re-sent every 0.3 s)"
    next_press = time.time() + 0.3
    last_resolve = time.time()
    xs, jumps, stalls = [], 0, 0
    last_x, last_change, respawns = None, time.time(), 0
    while time.time() - t0 < seconds:
        now = time.time()
        if now >= next_press:
            n.spy_key(pid, "d", ms=300)
            next_press = now + 0.3
        f = fields(pid, actor_cur)
        x = None
        if f:
            x = round(f["x"], 1)
            if last_x is not None and x < last_x - 300:      # x collapsed: died and respawned
                respawns += 1
                print(f"RESPAWN at t={now-t0:.1f}s x {last_x} -> {x}", flush=True)
            if last_x is None or abs(x - last_x) >= 3.0:
                last_x, last_change = x, now
            xs.append(x)
        if actor_stale(x, now - last_change, now - last_resolve):
            pair = resolve_pair()
            last_resolve = time.time()
            if pair and pair.get("P1") and pair["P1"] != actor_cur:
                print(f"ACTOR re-resolved at t={now-t0:.1f}s {actor_cur:#x} -> {pair['P1']:#x} "
                      f"(tracked x went stale)", flush=True)
                actor_cur = pair["P1"]
                addresses.append(hex(actor_cur))
                resolves += 1
                last_x, last_change = None, time.time()
        # A flat x with a verified actor is a fighter pinned against a wall (it answered a press
        # before the run started), and jumping is exactly what that state needs; the guard is for
        # the unverified case, where a flat x means we are recording a record nobody drives. Measured
        # 2026-12-02T19:4xZ: the guard aborted a run that was driving correctly, because the fighter
        # had reached the L109 ledge at x=1262 where no walk key is answered - a census record that is
        # simply pinned. So before aborting, ask the census whether this address is still one of its
        # floor-band fighters; if it is, stop doubting it and keep jumping.
        if not verified and len(xs) > 20 and max(xs) - xs[0] < 5.0:
            if census_owns(actor_cur):
                print(f"FLAT at the wall, census still owns {actor_cur:#x}: jumping, not aborting",
                      flush=True)
                verified = True
            else:
                held["keys"] = ""
                print(f"ABORT at t={time.time()-t0:.1f}s: pressing d moved the record "
                      f"{max(xs)-xs[0]:+.1f} px and it is not a census fighter record", flush=True)
                return {"aborted": "not drivable under d", "x_start": xs[0], "n": len(xs),
                        "jumps": jumps}
        if time.time() - last_change > jump_after:            # stuck against something: jump
            # Which key clears a wall is not constant between walls: measured at the 1262 wall
            # `g` alone carried the fighter to 1615, and the walls after that answered k, j,
            # shift and w+g (L110, the ledge sweep). So rotate the candidates on successive
            # stalls instead of pressing `g` forever at a wall that wants something else.
            key = keys[jumps % len(keys)]
            if key == "w+g":
                n.spy_key(pid, "w", ms=60)
                time.sleep(0.08)
                n.spy_key(pid, "g", ms=90)
            else:
                n.spy_key(pid, key, ms=90)
            jumps += 1
            last_change = time.time()
            stalls += 1
        time.sleep(0.2)
    held["keys"] = ""
    return {"x_start": xs[0] if xs else None, "x_max": max(xs) if xs else None,
            "x_end": xs[-1] if xs else None, "jumps": jumps, "stalls": stalls,
            "respawns": respawns, "n": len(xs), "jump_after_s": jump_after,
            "jump_keys": keys, "actor_addresses": addresses, "re_resolved": resolves}


def winrun_recipe(pid: int, seconds: float, held: dict, actor, opp) -> dict:
    """Fight, then run the goal: the two halves the earlier runs proved separately.

    Close-range chases lost (the opponent kills at 25-33 px, L108/L109), and running right dies on
    a wall unless the jump comes exactly when x stops advancing (measured: `d` alone pins at 1262,
    one `g` carries it to 1615 and on). So: swing at range while the opponent is there, and the
    moment its object changes, disappear or our x resets, switch to hold-`d`-and-jump-on-stall
    and do not stop until the room moves or the window ends.
    """
    from tools.p1_impact_probe import fields
    t0 = time.time()
    opp_id0 = (fields(pid, opp) or {}).get("id") if opp else None
    phase, down = "fight", None
    xs, jumps, log = [], 0, []
    last_change, last_x, respawns = time.time(), None, 0
    while time.time() - t0 < seconds:
        f1 = fields(pid, actor)
        f2 = fields(pid, opp) if opp else None
        t = time.time() - t0
        if phase == "fight":
            gone = f2 is None or (opp_id0 is not None and f2.get("id") != opp_id0)
            if gone and t > 3.0:
                phase = "run"
                print(f"PHASE run at t={t:.1f}s (opponent "
                      f"{'gone' if f2 is None else f2.get('id')})", flush=True)
                continue
            if not f1:
                time.sleep(0.1)
                continue
            dx = (f2["x"] - f1["x"]) if f2 else 0.0
            if abs(dx) < 70:                         # back off out of its reach
                away = "a" if dx > 0 else "d"
                n.spy_key(pid, away, ms=250)
                held["keys"] = away
                if len(log) < 20:
                    log.append({"t": round(t, 1), "dx": round(dx, 1)})
                time.sleep(0.15)
                continue
            n.spy_key(pid, "w", ms=90)
            n.spy_key(pid, "f", ms=90)
            held["keys"] = "w/f"
            if len(log) < 20:
                log.append({"t": round(t, 1), "dx": round(dx, 1)})
            time.sleep(0.45)
            continue
        # run: hold d, jump when x stops advancing
        if down != "d":
            n.spy_keydown(pid, "d")
            down = "d"
        held["keys"] = "d"
        if f1:
            x = round(f1["x"], 1)
            if last_x is not None and x < last_x - 300:
                respawns += 1
                print(f"RESPAWN at t={t:.1f}s x {last_x} -> {x}", flush=True)
            if last_x is None or abs(x - last_x) >= 3.0:
                last_x, last_change = x, time.time()
            xs.append(x)
        if time.time() - last_change > 1.0:
            n.spy_key(pid, "g", ms=90)
            jumps += 1
            last_change = time.time()
        time.sleep(0.2)
    if down:
        n.spy_keyup(pid, down)
    held["keys"] = ""
    return {"phase_end": phase, "x_start": xs[0] if xs else None,
            "x_max": max(xs) if xs else None, "x_end": xs[-1] if xs else None,
            "jumps": jumps, "respawns": respawns, "log": log}


def ledge_test(pid: int, actor: int, seconds: float = 11.0) -> list:
    """Which key clears the wall the fighter is pinned against?

    The goal-line run stops dead at a wall (`x_max == x_start` for 60 s while holding `d`, L109), so
    before any run-right recipe the question is mechanical: which key gets the fighter up or over.
    Each candidate gets the same treatment: back off ~1 s with `a` for a run-up, then hold `d` and
    repeat the key every 0.6 s; a key that clears the wall shows x_max > x_start.
    """
    from tools.p1_impact_probe import fields
    cands = ["w", "s", "space", "Up", "k", "j", "g", "w+g", "shift"]
    out = []
    for key in cands:
        n.spy_keydown(pid, "a")
        time.sleep(1.0)
        n.spy_keyup(pid, "a")
        time.sleep(0.3)
        f0 = fields(pid, actor)
        x0 = None if not f0 else round(f0["x"], 1)
        n.spy_keydown(pid, "d")
        t0 = time.time()
        xs = []
        while time.time() - t0 < seconds:
            if key == "w+g":
                n.spy_key(pid, "w", ms=60)
                n.spy_key(pid, "g", ms=90)
            else:
                n.spy_key(pid, key, ms=90)
            time.sleep(0.55)
            f = fields(pid, actor)
            if f:
                xs.append(round(f["x"], 1))
        n.spy_keyup(pid, "d")
        row = {"key": key, "x0": x0, "x_max": max(xs) if xs else None,
               "x_end": xs[-1] if xs else None, "n": len(xs),
               "cleared": bool(xs and x0 is not None and max(xs) > x0 + 5)}
        print(f"LEDGE {json.dumps(row)}", flush=True)
        out.append(row)
    return out


def mirror_recipe(pid: int, seconds: float, held: dict) -> None:
    """P2 walks left (the orange direction) for the whole window: wrong-direction control."""
    held["keys"] = "Left"
    n.spy_keydown(pid, "Left")
    time.sleep(seconds)
    n.spy_keyup(pid, "Left")
    held["keys"] = ""


def round_live(iid: int = IID, verbose: bool = True):
    """Is this a LIVE round with two drivable fighters, tested on Pau's own code?

    Why this exists and why it is a gate: row 29 (`r2_attempt3b`, 2026-12-01T17:21:21Z) opened a
    180 s window in the L83 state - `OPP for duel: None`, the only type-155 record at y=160 - and
    measured the room of a round nobody was fighting. The measurement side was fine (10,797
    samples, 59.7 Hz, max gap 25.2 ms) and the row still said nothing about the round.

    The test is not mine. `nidstate.find_fighters_verified` was the first candidate and is NOT
    usable here: it groups `find_fighters` by the object-type pointer at +0x88 and skips any group
    without exactly two members, and Pau's own comment on it records that "in a live match P2's
    records were in a different type group than P1's", so it returns None on a live round
    (measured 2026-12-02: three fresh entries, room 29, two records on the floor, `match_state`
    "ready"/"unknown" every time). What is used instead is the pair test Pau builds on top of it,
    `nidstate.find_players_by_input` (origin/main nidstate.py:1096): press each player's own key,
    and a record counts only if it moves WHILE the key is held and STOPS when it is released - the
    stop half is what separates control from the attract demo's AI. Both fighters must answer their
    own key for the round to count as live here.

    What is used instead is a press test on the fighter RECORDS, which is what the round question is
    about: our own key must move the plausible fighter record, and a P2 key must move the record of
    the opposite type. `nidstate.find_players_by_input` is not enough on its own - measured
    2026-12-02: it returned a full pair (P1/P2 addresses and a move-and-stop trace) on a round whose
    two fighter records were both frozen at the L109 ledge and answered none of `d`, `a`, `Right`
    (the records it had paired were not the fighters - the 0.4 -> 1552.0 x sweep in its trace is the
    camera, which also moves while a key is held and stops when it is released). And a round left
    alone freezes after ~10 minutes, which is Pau's own note on `ensure_match`.

    Returns {"live": bool, "why": [...], "p1": addr, "p2": addr, "trace": {...}}.
    """
    import nidstate as ns
    from tools.p1_impact_probe import P1, P2, fields
    from tools import death_detector as dd
    out = {"live": False, "why": [], "p1": None, "p2": None, "type": None, "trace": {}}
    pid = s.pid_of(iid)
    if not pid:
        out["why"].append("no game pid")
        return out
    if not ns.in_match(iid):
        out["why"].append("nidstate.in_match False (menu geometry, READY wall, or a key moves "
                          "no record)")
        return out

    def answers(addr: int, keys) -> float:
        """Best |dx| from pressing each key in turn on one record. 0.0 when it never answers.

        The keys are tried INWARD first (in the direction of the arena centre for the record's
        current x). The outward press is what broke the 14:51Z gate: our fighter answered `d` by
        walking 30 px into the L109 ledge at x=1262 (y 192 -> 180) and then answered nothing at all,
        so the second gate 30 s later read it frozen and refused a round that had just been live.
        """
        x_now = (fields(pid, addr) or {}).get("x")
        inward = "a" if (x_now or 0.0) > 1000.0 else "d"
        if keys[0] in ("a", "d"):
            # `g` (jump) is in the list because the L109 ledge at x=1262/y=180 answers neither walk
            # key: a fighter standing on the ledge is live and needs a timed jump to leave it
            # (L113: "the wall at 1262 cleared with one g"), and a gate that reads only x would call
            # that round frozen when nothing is wrong with it.
            keys = (inward,) + tuple(k for k in keys if k != inward) + ("g", "f")
        else:
            keys = (("Left",) + tuple(k for k in keys if k != "Left")) if (x_now or 0.0) > 1000.0 \
                else (("Right",) + tuple(k for k in keys if k != "Right"))
            keys = keys + ("Up", "Down")
        best = 0.0
        for key in keys:
            f0 = fields(pid, addr) or {}
            n.spy_key(pid, key, ms=1200)
            time.sleep(0.5)
            f1 = fields(pid, addr) or {}
            if "x" not in f0 or "x" not in f1:
                continue
            dx = round(f1["x"] - f0["x"], 1)
            dy = round(f1["y"] - f0["y"], 1)
            out["trace"][f"{addr:#x}:{key}"] = dx if abs(dx) >= abs(dy) else dy
            if verbose:
                print(f"GATE press {key} on {addr:#x}: x {f0['x']} -> {f1['x']} (dx={dx}, "
                      f"dy={dy})", flush=True)
            if max(abs(dx), abs(dy)) > abs(best):
                best = dx if abs(dx) >= abs(dy) else dy
            if abs(best) >= 5.0:
                break
        return best

    cands = plausible(pid)
    if not cands:
        out["why"].append("no plausible fighter record in the floor band")
        return out
    ours = None
    for c in cands:
        if abs(answers(c["addr"], ("d", "a"))) >= 5.0:
            ours = c
            break
    if ours is None:
        out["why"].append("no plausible record answered our own d/a press (frozen round?)")
        return out
    fa = fields(pid, ours["addr"])
    want = P2 if fa["type"] == P1 else P1 if fa["type"] == P2 else None
    out.update(p1=ours["addr"], type=fa["type"])
    if want is None:
        out["why"].append(f"our type word {fa['type']} is neither {P1} nor {P2}")
        return out
    theirs = None
    for addr, rid, _spr in dd.find_player_candidates(pid, types=[want]).get(want, []):
        if addr == ours["addr"] or rid == fa["id"] or not (90000 <= rid <= 200000):
            continue
        if abs(answers(addr, ("Right", "Left"))) >= 5.0:
            theirs = (addr, rid)
            break
    if theirs is None:
        out["why"].append(f"no type-{want} record answered a P2 arrow press")
        return out
    out.update(live=True, p2=theirs[0], opponent_id=theirs[1])
    if verbose:
        print(f"ROUND LIVE p1={ours['addr']:#x} type={fa['type']} id={fa['id']} "
              f"p2={theirs[0]:#x} id={theirs[1]} trace={json.dumps(out['trace'])}", flush=True)
    return out


def actor_stale(x, last_move_ago: float, since_resolve: float, idle_s: float = 4.0,
                gap_s: float = 5.0) -> bool:
    """Should the run re-resolve the fighter address it is steering by?

    `x` is the tracked record's x, or None when the read failed (`fields()` returns None for a
    degenerate (0.0, 0.0) read, so a freed record arrives here as None). `last_move_ago` is the
    seconds since x last changed by >= 1 px; `since_resolve` the seconds since the address was last
    re-found. Pure, so the rule can be tested on planted cases without a game, which is what the
    protocol requires before any run may use it.

    Why the rule exists (measured 2026-12-02, L122 and the critic's `docs/reviews/R2-holdtest-20261202.md`):
    `identify()` binds one address before the window and the window then trusts it for 180 s, and that
    address reads (0.0, 0.0) twelve seconds after a press - in rows 31 and 33 the tracked x stayed
    constant while the drawn sprite was fine, so the row said "the fighter did not run" when the truth
    was "the probe could not see it".
    """
    if x is None:
        return True
    if since_resolve < gap_s:
        return False                    # just re-found it; do not press keys every iteration
    return last_move_ago >= idle_s


def resolve_pair(iid: int = IID, verbose: bool = True):
    """{'P1': addr, 'P2': addr, 'trace': …} — the floor-band census plus our own key press.

    NOT `nidstate.find_players_by_input`. Measured 2026-12-02T19:0xZ, `tools/defect_checks.py --only
    ident`, three calls in a row inside one live round returned `0x7bf7c46b1400`, `0x7bf7c4614e00`
    and `0x7bf7c4643c00`: none of them in the floor-band census, all with type word `4294967295`
    (0xFFFFFFFF, uninitialised memory), ids in the billions, and one call with no P1 at all. Steering
    by one of those addresses is why the first two runs of the key check reported 895 px of LEFTWARD
    movement and a y of 50 px: the reads were heap, not a fighter. Its `_all_record_xs` scan
    (nidstate.py:1106) is the broken part, and `round_live` already carries the test that works:
    `rig_gate.plausible`'s type-word census in the floor band, then our own key must move a record
    while held and the record must stop when the key is released.

    Cost, which matters inside a window: the press test is ~1.7 s per record tried, so a re-resolution
    pauses the drive for a few seconds. Cheaper to get right than to be wrong about.
    """
    gate = round_live(iid, verbose=verbose)
    if not gate.get("live"):
        if verbose:
            print(f"RESOLVE: not live ({gate['why']})", flush=True)
        return None
    if verbose:
        print(f"RESOLVE P1={gate['p1']:#x} P2={gate['p2']:#x} trace={json.dumps(gate.get('trace'))}",
              flush=True)
    return {"P1": gate["p1"], "P2": gate["p2"], "trace": gate.get("trace")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["idle", "play", "chase", "win", "throw", "mirror", "keys", "ledge", "enter", "goal", "winrun", "samprate",
                     "sprint", "duel"],
                    required=True)
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--jump-keys", default="g",
                    help="goal mode: keys rotated on successive stalls (comma separated)")
    ap.add_argument("--jump-after", type=float, default=1.0,
                    help="goal mode: seconds of no forward progress before a jump")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--ident", action="store_true",
                    help="press-test the fighter records first and steer by the one that answers")
    ap.add_argument("--require-live", action="store_true",
                    help="gate on Pau's find_fighters_verified before the window: no live round, no row")
    a = ap.parse_args()

    pid = s.pid_of(IID)
    if not pid:
        print("NO LIVE INSTANCE: refusing to launch anything (briefs/README.md)")
        return 3
    gate = None
    if a.require_live:
        gate = round_live(IID, verbose=True)
        if not gate["live"]:
            print(f"ROUND NOT LIVE: {gate['why']} - window not opened, no row written", flush=True)
            return 5
    OUT.mkdir(parents=True, exist_ok=True)
    if a.mode == "keys":
        key_channel_test(pid)
        return 0
    tag = a.tag or f"{a.mode}_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    base = mr.exe_base(pid)
    if not (read_room(pid, base) in ARENA):
        ok = s.enter_match_v2(IID, verbose=True)
        print("enter_match_v2", ok, "room", read_room(pid, base))
        time.sleep(2.0)
    pid = s.pid_of(IID)
    base = mr.exe_base(pid)
    room0 = read_room(pid, base)

    actor = opp = None
    verified_actor = False
    if a.ident:
        actor, opp = identify(pid)
        verified_actor = actor is not None
        if actor is not None and opp is None and a.mode in ("win", "throw", "winrun"):
            opp = find_opponent(pid, actor)
        if actor is None and a.mode in ("goal", "sprint"):
            # The goal run verifies itself: it records the x of one record while OUR key is held,
            # so a record that does not move shows up as a flat x_max rather than a false step.
            # Identity by press is therefore not required here, but the row says so.
            actor = identify_by_motion(pid)
            if actor is not None:
                print(f"ACTOR BY MOTION (full census): {actor:#x}", flush=True)
                opp = find_opponent(pid, actor)
            else:
                cands = plausible(pid)
                if len(cands) == 1:
                    actor = cands[0]["addr"]
                    print(f"ACTOR UNVERIFIED, census also silent: {actor:#x} "
                          f"id={cands[0]['id']}", flush=True)
                    opp = find_opponent(pid, actor)
        if a.mode in ("chase", "win", "throw", "goal", "winrun", "sprint", "duel") and actor is None:
            print("REFUSING: no identified actor (fighter not drivable)")
            return 4
        pid = s.pid_of(IID)
        base = mr.exe_base(pid)

    held = {"keys": ""}
    # clause 1: a sampler running BEFORE the first key press. With a known actor it reads the
    # spy's pushed state file (its own path, no command traffic); without one the spy round trip
    # is the only channel that can publish, so label the row accordingly.
    tick_addr = 0
    try:
        cpath = Path(os.environ.get("NIDFARM", "/home/ruggsea/nf-p/pau86")) / f"tick_{pid}.txt"
        tick_addr = int(cpath.read_text().strip() or "0", 16) if cpath.exists() else 0
        if not tick_addr:
            tick_addr = s.find_tick(pid) or 0
            if tick_addr:
                cpath.write_text(f"{tick_addr:x}")
        print(f"TICK {tick_addr:#x}" if tick_addr else "TICK not found (fallback clock)",
              flush=True)
    except Exception as exc:                      # a missing tick must not abort a run
        print(f"TICK lookup failed: {exc}", flush=True)
    anchor_room_as_p1 = True          # corrected to the sampler's own anchor after it starts
    drawn_start = drawn_x(IID) if a.mode in ("goal", "sprint", "winrun", "duel") else None
    if actor is not None:
        sampler = TrackRoom(pid, actor, opp or 0, base + mr.ROOM_OFF, tick_addr)
        sampler.start()
        time.sleep(0.35)
        anchor_room_as_p1 = getattr(sampler, "anchor", "room-as-p1") != "score-only"
        if sampler.mode == "unavailable":
            sampler = Rooms(pid, base)
            sampler.start()
    else:
        sampler = Rooms(pid, base)
        sampler.start()
    t0 = time.time()
    extra = None
    if a.mode == "samprate":
        # The critic's requirement (8b1d683): the sampler must not share the keypress channel.
        # Measured here under a load harsher than any recipe (10 presses/s for the whole window),
        # reporting the rate and the gap distribution, because aliasing is about the worst gap,
        # not the average.
        cands = plausible(pid)
        who = actor if actor is not None else (cands[0]["addr"] if cands else 0)
        tr = TrackRoom(pid, who, 0, base + mr.ROOM_OFF, tick_addr)
        tr.start()
        time.sleep(0.6)
        print("sampler mode", tr.mode, flush=True)
        t0 = time.time()
        while time.time() - t0 < a.seconds:
            n.spy_key(pid, "f", ms=40)
            time.sleep(0.06)
        samples = tr.stop()
        wall = time.time() - t0
        gaps = [round((samples[i][0] - samples[i - 1][0]) * 1000, 1) for i in range(1, len(samples))]
        gaps.sort()
        def pct(q):
            return gaps[min(len(gaps) - 1, int(q * len(gaps)))] if gaps else None
        row = {"tag": a.tag or "samprate", "mode": "samprate", "pid": pid,
               "sampler": tr.mode, "wall_s": round(wall, 1), "n_samples": len(samples),
               "tick": tick_ok(tick_addr, getattr(tr, "raw", [])),
               "dropped_reads": getattr(tr, "dropped", 0),
               "biggest_hole": biggest_hole(samples,
                                            [tk_ for _t, _r, tk_ in getattr(tr, "raw", [])]),
               "rate_hz": round(len(samples) / wall, 1) if wall else None,
               "gap_ms": {"p50": pct(0.50), "p95": pct(0.95), "max": gaps[-1] if gaps else None},
               "room_values": sorted({r for _, r in samples if r is not None}),
               "actor": None if not who else hex(who)}
        with (OUT / "runs.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)
        return 0
    if a.mode == "enter":
        ok = enter_stage_select(IID)
        print("ENTER RESULT", ok, "room", read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID))), flush=True)
        return 0 if ok else 5
    if a.mode == "ledge":
        actor, opp = identify(pid)
        if actor is None:
            print("REFUSING: no identified actor")
            return 4
        pid = s.pid_of(IID)
        base = mr.exe_base(pid)
        rows = ledge_test(pid, actor)
        n.grab(IID, str(OUT / f"{a.tag or 'ledge'}_end.png"))
        with (OUT / "runs.jsonl").open("a") as f:
            f.write(json.dumps({"tag": a.tag or "ledge", "mode": "ledge", "pid": pid,
                                "rows": rows,
                                "room_end": read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID)))}) + "\n")
        return 0
    if a.mode == "play":
        play_recipe(pid, a.seconds, held)
    elif a.mode == "chase":
        chase_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "win":
        extra = win_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "throw":
        extra = throw_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "goal":
        extra = goal_recipe(pid, actor, a.seconds, held, a.jump_after, a.jump_keys,
                            verified=verified_actor)
    elif a.mode == "duel":
        # select the opponent by the 14:32Z rule, never by whatever identify happened to return
        opp = find_opponent(pid, actor) if actor is not None else None
        print(f"OPP for duel: {None if opp is None else hex(opp)}", flush=True)
        extra = duel_recipe(pid, actor, opp, a.seconds, held)
    elif a.mode == "sprint":
        extra = sprint_recipe(pid, actor, a.seconds, held)
    elif a.mode == "winrun":
        extra = winrun_recipe(pid, a.seconds, held, actor, opp)
    elif a.mode == "mirror":
        mirror_recipe(pid, a.seconds, held)
    else:
        time.sleep(a.seconds)
    samples = sampler.stop()
    tr_stable, blips = confirmed_transitions(samples)      # persistence gate
    tr = [(t, f, to) for t, f, to, _ in tr_stable] if samples and len(samples[0]) == 2 \
        else transitions(samples)
    wall = time.time() - t0
    n.grab(IID, str(OUT / f"{tag}_end.png"))
    raw = getattr(sampler, "raw", []) or [(t, r, 0) for t, r in sampler.samples]
    g = gap_ms(sampler.samples)
    seq = room_seq(sampler.samples)
    mw = measure_window(sampler.samples)
    tk = tick_ok(tick_addr, raw)
    # The critic's 17:10Z ask: a row carries the folded sequence and gap statistics but not the raw
    # sample times, so its 100 ms bar can only be taken on faith by someone who did not run the
    # probe. Write every kept sample (t relative to t0, room, game tick) beside the row and point
    # the row at it, so §2 is recomputable from the file rather than checked for consistency.
    samples_path = OUT / f"{tag}_samples.json"
    try:
        samples_path.write_text(json.dumps({
            "tag": tag, "pid": pid, "t0": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
            "columns": ["t_rel_s", "room", "tick"],
            "dropped_reads": getattr(sampler, "dropped", 0),
            "samples": [[round(t - t0, 4), r, tk_] for t, r, tk_ in raw if r is not None]}))
    except Exception as exc:                        # a row must not be lost to a disk error
        print(f"SAMPLES dump failed: {exc}", flush=True)
    drawn_end = drawn_x(IID) if drawn_start is not None else None
    drew = None
    if drawn_start and drawn_end and (extra or {}).get("x_start") is not None:
        dx_rec = (extra.get("x_max") or 0) - (extra.get("x_start") or 0)
        dy_draw = ((drawn_end["yellow"] or 0) - (drawn_start["yellow"] or 0)) \
            if drawn_start["yellow"] is not None and drawn_end["yellow"] is not None else None
        drew = {"consistent": (dy_draw is not None and abs(dx_rec) >= 5.0
                               and (dx_rec > 0) == (dy_draw > 0)),
                "drawn_dx": None if dy_draw is None else round(dy_draw, 1),
                "record_dx": round(dx_rec, 1)}
    row = {
        "tag": tag, "mode": a.mode, "pid": pid, "pid_end": s.pid_of(IID),
        "t_start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
        "attempt": attempt_no(OUT / "runs.jsonl"),
        "room_start": room0, "room_end": read_room(s.pid_of(IID), mr.exe_base(s.pid_of(IID))),
        "round_live": None if gate is None else {"live": gate["live"], "p1": None if not gate["p1"]
                                                else hex(gate["p1"]), "p2": None if not gate["p2"]
                                                else hex(gate["p2"]), "trace": gate["trace"],
                                                "why": gate["why"]},
        "wall_s": round(wall, 1), "n_samples": len(sampler.samples),
        "rate_hz": round(len(sampler.samples) / wall, 1) if wall else None,
        "sampler": getattr(sampler, "mode", "spy-20ms"),
        "max_gap_ms": mw["max_gap_ms"],
        "gap_ms": mw["gap_ms_window"],
        "gap_ms_whole_run": g,
        "window": mw,
        "room_seq": seq,
        "samples_path": str(samples_path),
        "samples_n": len(sampler.samples),
        "raw_walk": judge_forward(seq),
        # measured again AFTER the tick check: a row on the fallback clock, or on a counter that
        # stopped advancing, is not measured however clean its gaps look (critic 6732a82 pt 1, 2)
        "tick": tk,
        "dropped_reads": getattr(sampler, "dropped", 0),
        # the hole is reported with the game tick either side of it, so it is a measured gap and
        # not an estimate over an unknown clock (critic 6732a82 point 3)
        "biggest_hole": biggest_hole(sampler.samples, kept_ticks(raw)),
        # The anchor writes the room counter into the p1 slot, so a snapshot claims a tracked
        # fighter whose coordinates are .data (critic 14:42Z). True only after the spy accepts
        # flag_score and p1/p2 can be left at 0.
        "anchor": getattr(sampler, "anchor", None),
        "p1_fields_valid": not anchor_room_as_p1,
        # pre-registration §2: a max gap above 100 ms makes the row NOT MEASURED, and a row that
        # cannot be evaluated is not evidence either way.
        "measured": row_is_measured(getattr(sampler, "mode", None), mw, tk),
        "transitions_gate": "confirmed (>=3 consecutive samples) - one-sample changes are blips",
        "blips": [{"t": round(t - t0, 3), "from": f, "to": to, "run": r} for t, f, to, r in blips],
        "transitions": [{"t": round(t - t0, 3), "from": f, "to": to,
                         "kind": ("yellow_step" if (f, to) in YELLOW_PATH else
                                  "orange_step" if (f, to) in ORANGE_PATH else "other")}
                        for t, f, to in tr],
        "keys_held": held["keys"], "frame": str(OUT / f"{tag}_end.png"),
        "actor": None if actor is None else hex(actor),
        "opp": None if opp is None else hex(opp),
    }
    if a.mode in ("win", "throw", "goal", "winrun", "sprint", "duel"):
        row["plan"] = extra
    if drew is not None:
        row["drawn"] = {"start": drawn_start, "end": drawn_end, **drew}
    with (OUT / "runs.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
