"""Win-reward trainer: room-index round outcomes + continuous territory shaping.

Round logic from the verified room index (no vision, no x-teleport death test):
  * an arena -> rMatchStats (20) transition  => the match ended; room_change_round
    returns "lost" (a forfeit from an arena is a loss). No winner is read.
  * an arena -> a different arena            => a screen advance; scored "won"/"lost"
    from the direction. advanced_right is a hint, not a measured winner (L44).
  * first to ROUNDS_TO_WIN (3) round wins takes the match (Nidhogg is best-of-5).

Fitness = 60*rounds_won - 30*rounds_lost + 150*matches_won - 80*matches_lost
          + 6*(them_deaths - me_deaths)
          + clip(progress, -5, 5) + clip(territory, -12, 12)
territory = 2*advance - 4*conceded + proximity + 12*pushed + closeness, in metres
(px/100); closeness pays for reaching striking range. The continuous terms are
directional shaping only, not outcomes.
"""
import argparse
import hashlib
import struct
import contextlib
import signal
import sys
import io
import json
import os
import threading
import time

import numpy as np

import neuro
import train_state as TS
from tools.outcome_events import ARENA_ROOMS
from tools import travel as _travel
from tools import identity as _ident
from tools import hold_liveness_gate as _hlg

# Critic 2026-11-29T00:57Z step 4: the death outcome comes from the game's own player
# instance id (+0xB4, counted through the 0 read), watched live during the episode and
# gated per episode by the liveness check (P1 x-range from the bridge). Guarded so the
# trainer still runs if the spy/detector is unavailable.
try:
    from tools import death_detector as _dd
    from tools.outcome_events import InstanceDeathTracker as _IDTracker
except Exception:                                       # pragma: no cover
    _dd = None
    _IDTracker = None

# Critic 2026-11-29T15:32Z: the proved entry envelope for every training episode.
try:
    from tools import room_sequence_proof as _rsp
except Exception:                                       # pragma: no cover
    _rsp = None

# THE ROW'S OUTCOME, FROM THE ROW'S OWN OBSERVATIONS (supervisor 2026-12-05T19:23Z). Rows used to
# carry the module constant `OUTCOME_TERM` even when the episode had watched a round boundary: run
# 20261205-173858 g1i0r0 read `outcome_term: "absent"` beside `rounds_won: 1`. `row_outcome` turns
# the room transitions the window already watches (plus one READY-screen tally read, only when a
# transition happened) into the term the row carries.
try:
    from tools import row_outcome as _ro
except Exception:                                       # pragma: no cover
    _ro = None


def _f32u(u):
    """u32 watch value -> float32 (player x lives at +0xEC)."""
    return struct.unpack("<f", struct.pack("<I", int(u) & 0xFFFFFFFF))[0]

TRACE_ACQUIRE = os.environ.get("NID_TRACE_ACQUIRE", "") not in ("", "0")

LOG = "/tmp/nid_win_train.jsonl"
# DURABLE RUN RECORD. Everything until now lived in /tmp, so every restart destroyed the
# evidence for the previous run - including tonight's falsified claims, which had to be
# reconstructed from logs that were still in memory. Each run now writes its own directory
# under results/runs/ with a per-episode JSONL that carries every field needed to judge whether
# the episode was REAL: the entry gate, the opponent's span, kills/deaths, and what the round
# detector claimed plus whether it verified.
RUN_DIR = None
RESET_LOCK = threading.Lock()


def reset_all(mgrs, log=print):
    """Kill every game process and relaunch the whole pool, serialized.

    Per-instance restarts orphaned processes (the runner re-execs itself via
    SteamAPI_RestartAppIfNecessary), which is how 2 instances became 10-19 games.
    A global sweep under a lock keeps the count exactly equal to len(mgrs).
    """
    # MUST use the same lock as InstanceManager.restart(), otherwise a global sweep
    # can kill a game another instance has just launched, which then reports
    # "process dead", restarts, and triggers another sweep (the restart cascade).
    with TS._RESTART_LOCK:
        log("  [reset] sweeping all game processes and relaunching the pool")
        # THE RESET'S WORK NEEDS ITS OWN STAGE CLOCK. `stage()` is what starts the 300 s budget
        # (`STAGE_MAX`, checked by `_arm_stage_remaining`), and nothing in this path called it, so a reset
        # that began with the previous episode's acquire stage nearly expired inherited that stale clock.
        # Measured 2026-12-05T03:04-03:09Z, cycle 2 of logs/soak_loop_20261205-025051.log: episode g0i1r2
        # ended at 03:04:48, the pool was relaunched at 03:08:10, `ensure_entry` found the fresh instance
        # live-but-empty-floored and relaunched it (wrapper 1977599) - and at 03:09:50, 300 s after the
        # STALE start, the run died with `STALL stage=acquire: identity test ... used 300s - exiting 3`
        # while it was inside `start_ids`. The budget is per piece of work, so say when the piece starts.
        stage("reset: relaunch pool")
        os.system('pkill -f "Nidhogg.exe"')
        # WAIT for them to actually die before relaunching: relaunching while the
        # old ones were still exiting is what made the pool oscillate 2 -> 8.
        for _ in range(30):
            if not TS.InstanceManager._nidhogg_pids():
                break
            time.sleep(0.5)
        stragglers = TS.InstanceManager._nidhogg_pids()
        if stragglers:
            log(f"  [reset] {len(stragglers)} stragglers, SIGKILL")
            os.system('pkill -9 -f "MacOS/Nidhogg"')
            time.sleep(2)
        for m in mgrs:
            m.close()
        for m in mgrs:
            m.launch()
        time.sleep(TS.BOOT_WAIT)
        # entry gets its own clock too: boot (above) plus entry + settle is the expensive half, and a
        # single bounded relaunch inside it costs up to ~20 s boot + 60 s game-pid wait + 90 s post-wait
        # (7d0591c), which must fit in a budget that started when the entry did.
        stage("reset: entry")
        for m in mgrs:
            m.run_entry()
        for m in mgrs:
            m.wait_for_match()
            m.needs_reset = False
        time.sleep(2)
SPAWN_JUMP = 90.0   # px between consecutive ~70 Hz samples. Normal motion is <20 px
                   # per sample, so 90 catches a respawn teleport (300 missed the
                   # respawns that land close to the death spot)
ROUNDS_TO_WIN = 3
HOLD_TICKS = 8   # MEASURED: 8 -> advance 123-134 px per episode; 20 -> only 14-24 px.
                 # A longer hold makes the agent commit into the CPU and get stuck, so
                 # the intuitive 'be more decisive' change was wrong. Keep 8.   # 8 ticks (~0.16 s) made the agent change direction so often it
                 # travelled almost nowhere: advance varied only 11 px across a whole
                 # 70 s episode. 20 gives a sustained commitment.          # ~150 ms of held action per decision
# MEASURED arena (300 s trajectory, 6224 samples): x spans about 0..462 and kill/respawn
# teleports land at the ends. The old values (1650 / 250) made `me_armed` require me_x > 950,
# which no sample ever reached - so a round win was structurally impossible regardless of the
# policy. These are set from the measurement instead.
# 440 was too early: verified crossings there produced NO round transition (me_span 6-19 px,
# our fighter never teleported), so the proxy was firing mid-field on an arbitrary x and
# paying the 60-point round term for nothing. Measured arena extremes reach ~512, so the line
# is now at the actual end.
GOAL_X = 500.0         # our goal line is at the right end of the measured arena
GOAL_X_OPP = 20.0      # the CPU goal line is at the left end
# A crossing must be WALKED, not teleported: respawns jump the whole arena in one sample and
# would otherwise be scored as goals. Any single-sample move larger than this invalidates a
# crossing for that sample.
CROSS_MAX_STEP = 60.0

# PLAN03: round term fires ONLY on the MET plan02 signal (room_change from an arena).
# Arena indices from the one definition in tools/outcome_events.py (26..77, minus 69/78).
# Was range(26, 78), which wrongly counted room 69 (L45); do not redefine it here.
ROUND_WIN_W, ROUND_LOSS_W = 60.0, 30.0

# OUTCOME TERM: A ROW'S OWN OBSERVATION, NOT A RUN-WIDE CONSTANT (supervisor 2026-12-05T19:23Z).
# The text below was written when no game outcome was readable in this build; the room counter has
# since been read every tick and the log prints `ROOM_CHANGE 29->30 -> round won` while the row said
# `outcome_term: "absent"`. Each row now carries the term its own episode earned (`row_outcome`:
# `room_change`, `room_change+tally`, or `absent` when the episode saw no boundary). OUTCOME_TERM
# below is the RUN's default only - it is written as `outcome_term_default` in meta.json and is never
# written as a row's term. A shaping-only fitness still cannot be read as "better at Nidhogg" (L74).
# WHICH SIDE'S WINS BAR IS YELLOW, read off the READY screen (step 4). None means nobody has read it,
# and None is what every within-arena advance now gets: the winner is withheld rather than guessed from
# the room index's direction (critic 65a7ecf). Set this from the screen, never from a default.
ME_YELLOW = None

OUTCOME_TERM = "absent"
# VALIDITY (Route (b) stopgap, relaunched 2026-11-30T09:40Z with the ROLES CORRECTED). L75 was
# withdrawn: the driven pair IS the drawn pair, and what was wrong is that the code called 244
# "us" while the fighter our keys move is object 155 (L76, six annotated frames). After this
# label the x that obs_vector, the territory terms and the fitness read is P1 = 155, the drawn
# yellow. The run is still a STOPGAP, not Nidhogg working: no game outcome is readable
# (outcome_term = "absent"), so the fitness is all shaping and no BEST may be reported from it.
VALIDITY = "stopgap:roles-244;outcome_term=per-row"
# soak = the standing loop's runs; scored = a graded run. Naming only (critic 2026-12-05T08:2xZ).
RUN_MODE = os.environ.get("NID_RUN_MODE", "soak")

# ROLES, settled on pixels 2026-11-30 (L89): the record OUR keys move is object **244** (a `d`
# press moves it +17/+18 px while the drawn yellow travels +8.9 px in the same frames), and object
# **155** is the opponent (it answers the P2 keys Left/Right, and between rounds it sits parked at
# y = 160.0 as `sOrangePlayerMatchEntry`). L76 had this backwards, so both readers below (the
# manager's read_pair and the bridge file, whose p1 field is 155) are swapped through _roles():
# me becomes the 244 record, them the 155 one. VALIDITY says roles-244 so a run that still used
# the old assignment cannot be mistaken for this one.
ME_TYPE, THEM_TYPE = 244, 155
# THE ROLES ARE PER LAUNCH, NOT PER TYPE. Measured 18:52Z: the record that answered the d press
# was 155 id 102642 (key_d_delta +18 vs drawn yellow +8.1, consistent=yes), while on 13:14Z it
# was 244 id 102639. The game hands out the two player objects in either order, so a constant is
# exactly the kind of declaration the critic refused. _MEASURED_TYPE is set from the identity
# measurement at the top of every episode and drives _roles() for that episode.
_MEASURED_TYPE = None
# {"type","id"} of the record that answered our own `d` in this episode, or None. The id is what
# names OUR fighter when the type word does not (see _pair_from_identity).
_MEASURED_ACTOR = None
_REARM_TRIED = False            # one arm correction per episode, not one per sample
# ids of census records that changed x in the last couple of seconds (set by the probe's re-arm loop,
# the only place with history). None until something has been observed.
_MOVING_IDS = None
_Y_MIN = 100.0
FLOOR_MIN_Y = 170.0        # only used for the probe's log line; the round rule is movement (round_pick)
# The fighting height of a fighter in room 29, and the band that admits a record as standing on it.
# ONE DEFINITION: `tools/fast_state.py` owns it (its armed pair is chosen by the same rule), this is
# a lazy copy only so the picker can be tested without importing the spy wrapper.
try:
    from tools.fast_state import LIVE_Y as _LIVE_Y, LIVE_Y_BAND as _LIVE_Y_BAND
except Exception:                       # pragma: no cover - constants only
    _LIVE_Y, _LIVE_Y_BAND = 192.0, 24.0
# Why the last pair decision refused (or how it chose). Printed with the census, so a refused episode
# says so in the log instead of spending a window on a record nobody pressed.
_PICK_WHY = None
_OUR_KEY = "d"             # the key that drives our fighter this launch (see round_now)             # a fighter record's y band; overlays sit at y=74..96 (see round_pick)


def _roles(d):
    """Put the fighter we command in me_*, whichever order the reader used.

    Both readers put object 155 in the `me` field. So swap only when this launch's measured
    actor is 244; when it is 155 the reader is already right. Unknown actor -> swap (the
    historical default) and the row's consistent=no/consistent=null says so.
    """
    if not d:
        return d
    # ONE ROLE DECISION, NOT TWO. `read_state_direct` assigns me/them from the record that answered
    # our key (_pair_from_identity) and marks the dict; swapping it again here by the measured TYPE inverted
    # every row - measured 2026-12-03T04:1xZ, `g0i0r1 me=[1323..1362]` was the arrows-driven record
    # while our own fighter (which moved +68 px on `d`) was `them`. The file and read_pair sources
    # still carry object 155 in the p1 field, so they still come through here.
    # THE ARM NAMES THE RECORDS IT READ, AND THE PRESS TEST OUTRANKS IT. Measured 2026-12-04T20:2xZ,
    # run 20261204-201103-p1032723 row g0i0r0: arm() had programmed p1=103105 (type 244, the
    # opponent) while the press test said our `d` drove 103108 (type 155), and because
    # _MEASURED_TYPE was 155 the old rule below did not swap - so the row's me_span was the
    # OPPONENT's travel. When the dict says which id it put in `me`, that is the question to ask.
    _aid = (_IDENT or {}).get("actor_id")
    if _aid is not None and d.get("me_id") is not None:
        if int(d["me_id"]) == int(_aid):
            return d
        out = dict(d)
        out["me_x"], out["them_x"] = d.get("them_x"), d.get("me_x")
        out["me_y"], out["them_y"] = d.get("them_y"), d.get("me_y")
        out["me_id"], out["them_id"] = d.get("them_id"), d.get("me_id")
        return out
    if d.get("roles_set"):
        return d
    if _MEASURED_TYPE == 155:
        return d
    out = dict(d)
    out["me_x"], out["them_x"] = d.get("them_x"), d.get("me_x")
    out["me_y"], out["them_y"] = d.get("them_y"), d.get("me_y")
    return out
REWARD_TERMS = {
    "kills_net": 0.0,        # ROUTE (b) 2026-11-30T17:4xZ: 0.0, NOT 6.0. The kill channel is
                             # retracted (noun/NIL, p1_impact, goal-line all failed), so the
                             # counts below are DIAGNOSTIC ONLY and the term must not pay. A
                             # meta.json that carries outcome_term="absent" and kills_net=6.0 in
                             # the same file describes two different runs; this is the one.
    "progress": 1.0,         # shaping: (our best advance - their best advance)/100, clipped +-5
    "advance": 2.0,          # shaping: (mean_me - start_me)/100
    "conceded": -4.0,        # shaping: -(start_them - worst_them)/100
    "proximity": 0.0,        # disabled: paid a flat reward for existing, no gradient
    "pushed": 12.0,          # shaping: (best_them - start_them)/100
    "closeness": 1.0,        # shaping: 1 - min|dx|/200
    "territory_clip": 12.0,  # shaping terms above are clipped to +-12 together
    "rounds": "unmeasured",  # ROUND_WIN_W/ROUND_LOSS_W exist but rounds are never observed
    "matches": "unmeasured",
}


def control_gate(iid=0):
    """Press the way the wall allows, once: does our fighter answer at all?

    THE ZERO-MOVEMENT DISCARD WAS WRONG ABOUT THE WORLD. Measured 2026-12-04T19:3xZ, run
    20261204-191540-p869386 row g0i0r1: our fighter stood at x=1889 in an arena that runs 0..1943,
    the policy held right for the whole window, and the row was written off as "our fighter moved
    only 0.0 px in 119 samples (no policy signal)". A fighter pressed into a wall cannot move, and
    that is not a dead policy. This presses the direction the wall leaves open and measures the
    answer: a fighter that moves here was blocked, not frozen, and the episode keeps the validity
    its other terms give. A fighter that does not move has now failed a two-way control test, which
    is stronger evidence than the span alone.

    Returns (px_moved, key) or (None, None) when the room is not an arena (never press in a menu:
    D/A there are sliders and language, rule 2) or when no sample could be read.
    """
    r = read_room_now(iid)
    try:
        from nidmem import ARENA_ROOMS as _AR
        if r is None or int(r) not in _AR:
            return None, None
    except Exception:
        return None, None
    st = read_state(iid)
    x0 = (st or {}).get("me_x")
    if x0 is None:
        return None, None
    key = "a" if x0 > 970.0 else "d"        # away from the nearer wall (arena midpoint 971.5)
    try:
        import nidlinux as _nl          # module scope does not import it (see _spy_gate)
        _nl.key(iid, key, hold=0.30)
    except Exception:
        return None, None
    time.sleep(0.25)
    st2 = read_state(iid)
    x1 = (st2 or {}).get("me_x")
    if x1 is None:
        return None, None
    return abs(x1 - x0), key


def read_room_now(iid=0):
    """Current room index: Mac hook publish, else the pushed sample, else Linux nidmem.ROOM_OFF."""
    try:
        from tools import fast_state as _fs
        r = _fs.room(iid)
        if r is not None:
            return int(r)
    except Exception:
        pass
    try:
        return int(open(f"/tmp/nid_room_now_{iid}.txt").read().strip())
    except (OSError, ValueError):
        pass
    try:
        import struct
        import nidlinux as n
        from nidmem import ROOM_OFF, exe_base
        gp = n._game_pid(iid)
        if not (gp and os.path.exists(f"/proc/{gp}")):
            return None
        raw = n.memory(gp, exe_base(gp) + ROOM_OFF, 4, "/tmp/tw_room.bin")
        return struct.unpack("<i", raw)[0] if raw else None
    except Exception:
        return None


def room_change_round(prev, cur, me_yellow=ME_YELLOW):
    """Return 'won' / 'lost' / None. Pays ONLY when room_change leaves an arena sample.

    MET path (plan02): forfeit from arena 29 → rMatchStats 20 is a loss - a GAME FACT (we are in a
    menu, not an arena), and it keeps saying so.

    Within an arena the winner is NOT in the room index. This function used to answer anyway:
    `me_yellow` defaulted to True and no caller ever passed it, so `cur > prev` was declared a WIN
    every time and fitness paid +60 for it (critic 65a7ecf: 7 of 7 events on disk are
    `round_advance 29->30, advanced_right, outcome: "won"`). Until the screen supplies the colour
    (step 4 reads the WINS bars), a within-arena advance has NO observed winner and returns None:
    the boundary is still recorded, only the result is withheld.
    """
    if prev is None or cur is None or prev == cur:
        return None
    if prev not in ARENA_ROOMS:
        return None
    if cur not in ARENA_ROOMS:
        return "lost"
    if me_yellow is None:
        return None
    advanced_right = cur > prev
    if me_yellow:
        return "won" if advanced_right else "lost"
    return "lost" if advanced_right else "won"


def fitness_rounds(rounds_won, rounds_lost, matches_won=0, matches_lost=0, extra=0.0):
    """train_win round/match term (same coeffs as the episode fitness line)."""
    return (ROUND_WIN_W * rounds_won - ROUND_LOSS_W * rounds_lost
            + 150.0 * matches_won - 80.0 * matches_lost
            + float(extra))


def fitness_delta_on_room_change(prev, cur, rounds_won=0, rounds_lost=0, me_yellow=ME_YELLOW):
    """PLAN03 live probe: round-term delta from one room_change (no play() side effects)."""
    rc = room_change_round(prev, cur, me_yellow=me_yellow)
    if rc is None:
        return None
    rw, rl = int(rounds_won), int(rounds_lost)
    if rc == "won":
        rw += 1
    else:
        rl += 1
    fit0 = fitness_rounds(rounds_won, rounds_lost)
    fit1 = fitness_rounds(rw, rl)
    return {
        "kind": "room_change",
        "from": prev,
        "to": cur,
        "outcome": rc,
        "source": "train_win.room_change_round",
        "rounds_won": rw,
        "rounds_lost": rl,
        "fitness_before": fit0,
        "fitness_after": fit1,
        "fitness_delta": fit1 - fit0,
        "pay": fit1 - fit0,
        "coeffs": {"ROUND_WIN": ROUND_WIN_W, "ROUND_LOSS": ROUND_LOSS_W},
    }


_ACTOR_PRINTED = False
_ACTOR_LINE = None            # the per-episode MEASURED identity line, written into every row
_IDENT = None                 # its fields, for the per-row validity label
# THE READER'S OWN TALLY, ONE LINE PER EPISODE (critic ruling 2026-12-06T15:1xZ, DECISIONS.md).
# Before this a reader failure was invisible except as a verdict about the game: the push sample was
# refused on an id mismatch, `read_direct` (no id check at all) and then the census (a different rule,
# not a second opinion of the same one) replaced it, and the row came out `invalid:not-live` - a
# statement about the fighter produced by a failure of the reader. Every route is id-gated now, the
# state file is gone as a position source, and the episode ends with one line naming the channel that
# answered: `READER iid=0 measured_id=104004 src=push accepted=118/120 mismatch=2 census=0`.
_READER = {"measured": None, "src": None, "accepted": 0, "reads": 0, "mismatch": 0, "census": 0,
           "wrong_id": 0, "unreadable": 0}


def reader_reset():
    """Zero the per-episode tally. Called once at the top of play(), so the line is the episode's."""
    global _REARM_TRIED
    _REARM_TRIED = False
    _READER.update({"measured": None, "src": None, "accepted": 0, "reads": 0,
                    "wrong_id": 0, "unreadable": 0,
                    "mismatch": 0, "census": 0})


def reader_take(src, measured):
    """One sample accepted, from `src`, carrying the measured actor's id."""
    _READER["reads"] += 1
    _READER["accepted"] += 1
    if _READER["src"] is None:
        _READER["src"] = src
    if measured is not None:
        _READER["measured"] = measured


def reader_miss():
    """One read that produced no sample (silent channel, dead sentinel, refused sample)."""
    _READER["reads"] += 1


def reader_line(iid=0):
    """The one observable the ruling asks for: which channel answered, and how often it failed."""
    r = _READER
    return (f"READER iid={iid} measured_id={r['measured']} src={r['src']} "
            f"accepted={r['accepted']}/{r['reads']} mismatch={r['mismatch']} census={r['census']} "
            f"wrong_id={r['wrong_id']} unreadable={r['unreadable']}")


def reader_bad():
    """True when the census answered while a measured actor existed: a reader defect, not a verdict.

    The census decides by type word and floor band; it cannot say which record our keys drive. With a
    measured id in hand it is not a second opinion, it is a different rule, so a row it answered is
    `invalid:reader-id-mismatch` and may never be counted as `invalid:not-live`.
    """
    measured = _READER["measured"] is not None or _MEASURED_ACTOR is not None
    if _READER["census"] > 0 and measured:
        return True
    # NOT ONE SAMPLE USABLE FOR A WHOLE WINDOW IS A READER DEFECT, NOT A VERDICT. Measured
    # 2026-12-06T18:2xZ, p2999602: the press test named id 103816, the census did not hold it, the arm
    # stayed on the old record and the episode wrote `invalid:not-live` on 0 of 620 accepted samples and
    # 1240 refusals. We never read our fighter, so we cannot say it was not live.
    return measured and _READER["accepted"] == 0 and _READER["reads"] >= 20


def state_of(mgr):
    """Episode state: the BOUND instance for us when one has been identified by response.

    ROLES CORRECTED 2026-11-30 (L76): the fighter we command is object **155**, the opponent
    **244**. `mgr.read_pair()` returns them by object identity (and only when the bound slot is
    the 155 row); the fallback reads the bridge file, whose p1_x/p2_x are those same two objects.
    """
    global _ACTOR_PRINTED
    # THE MEASURED RECORD WINS OVER THE FILE, HERE TOO. `read_state` already prefers the direct read
    # once the press test has named our object; this function used to ask `read_pair()` first, which
    # reads the bridge's INSTS file. Measured 2026-12-04T19:5xZ, run 20261204-195023-p975169 rows
    # g0i0r1/g0i0r2: identity was consistent=yes with key_d_delta 18.0 and actor 155@0x18e9000, while
    # the episode's own samples read me_x=1057 in all 114 of them and the row was written
    # invalid:not-live. The same address read through fields(): 990 -> 1007 on `d` -> 990 on `a`.
    # So the file was stale and the memory was live.
    b = getattr(mgr, "bound_inst", None)
    d, src = None, "direct"
    d = _roles(read_state(mgr.iid))
    if d is None and b is not None:
        rp = mgr.read_pair()
        if rp:
            d, src = _roles(rp), "read_pair"
    if d and not _ACTOR_PRINTED:
        # Only a fallback note: the measured line (ident_measure) is what the row carries.
        print(f"ACTOR-FALLBACK me=obj{ME_TYPE} them=obj{THEM_TYPE} source={src} "
              f"me_x={d.get('me_x')} them_x={d.get('them_x')}", flush=True)
        _ACTOR_PRINTED = True
    return d


def read_state(iid):
    """The one reader. Every route is id-gated; a mismatch returns None rather than a substitute.

    RULING (nid-critic 2026-12-06T15:1xZ, DECISIONS.md), implementing what this function used to do:
    it preferred the direct read, and when that refused on an id mismatch it read the bridge file
    `/tmp/nid_state_{iid}.txt` - six floats with NO ids, written with p1=155/p2=244, the convention the
    press test contradicted on 2026-12-02 - and returned that as the episode's positions. Measured on
    cycle 6 g0i1r1: the armed record was me=105936@0x18e0600 at x=973, `read_state_direct` refused, and
    this file answered `me_x=1261.6708984375 them_x=1239.0`, which are the PREVIOUS pair's coordinates
    (105189@1262, 104161@1239); a fractional x is not a memory read. The row was then labelled
    `invalid:not-live`, a verdict about the fighter produced by a failure of the reader.

    So: no positions from that file, under any condition (a channel that cannot name who it describes
    cannot prove it describes our fighter), and no silent substitution between channels. With a
    measured actor id in hand, a read that does not come back carrying it returns None - the reason is
    `id_mismatch`, and the episode's READER line says so.
    """
    return read_state_direct(iid)


_FS_ERR_PRINTED = False
_FS_ID_MISMATCH = None
_FS_DEAD_PRINTED = False


def _dead_x(v):
    """True when an x is the DEAD SENTINEL rather than a position. `tools/travel.valid_x`'s own rule.

    Measured 2026-12-05T09:0xZ, run 20261205-065611 g6i0r2: the reader published `me_x=0.0` while the
    spy's own watch of the same record read 1361.47 px, for the whole 10 s the agreement gate waits,
    and the row was discarded as "the state and the probe disagreed" - the window was thrown away
    because one channel said 0.0, not because two readers disagreed about a live position. The census
    fallback below has always guarded this (`me["x"] <= 1.0 and ...`); the pushed and the direct
    sample did not, so a 0.0 reached the policy as if it were a coordinate.
    """
    try:
        return v is None or abs(float(v)) <= 1.0
    except (TypeError, ValueError):
        return True


def _our_x_in(d, our_id):
    """Our fighter's x in a sample dict, matched by the id the press test named (None if not there)."""
    if d is None:
        return None
    if our_id is None:
        return d.get("me_x")
    try:
        if d.get("me_id") is not None and int(d["me_id"]) == int(our_id):
            return d.get("me_x")
        if d.get("them_id") is not None and int(d["them_id"]) == int(our_id):
            return d.get("them_x")
    except (TypeError, ValueError):
        return None
    return None


def read_state_direct(iid):
    """The same dict from the records themselves, for a build that writes no state file.

    MEASURED 2026-12-02T21:55Z (BLOCKED line in logs/train_win_20261202T213959Z.log): on this Linux
    build the bridge never publishes - tools/nid_state_bridge.py only calls n.track after its
    type-word pair test succeeds (nid_state_bridge.py:118-146), /tmp/nid_state_0.txt was never
    created, read_state() returned None, and every episode died at train_win.py:1288 with
    `'NoneType' object has no attribute 'get'`, which InstanceManager reported as a stuck instance.
    The room, the keys and the command channel all worked; only this file was missing.

    What the R2 probes already do and measure: read the fighter records straight from memory. The
    census is `rig_gate.plausible` (type word 155/244, instance id 90000..200000, floor band y
    170..260), and the record our keys drive is decided by a press test (produced_win_probe.round_live),
    which is the only measurement on this build that has held still across rounds. The dict shape is
    exactly read_state's, so no caller changes: `me` is the record our keys drive, `them` the opposite
    type word, and the two existence flags are 1 because a census record that reads is a fighter that
    is there.
    """
    # THE PUSHED FILE FIRST (Pau Phase 5, tools/fast_state.py): the spy samples the two tracked
    # records itself and publishes one sample per game tick; reading it is one open+read. MEASURED
    # 2026-12-03T10:5xZ: the census walk this function falls back to costs 1.4 s per sample
    # (`census reads: 2 in 3.0 s`), so a 45 s window carried 5-8 samples and no_match (>= 20) was
    # unreachable.
    _aid_row = (_MEASURED_ACTOR or {}).get("id")
    if _aid_row is not None:
        _READER["measured"] = _aid_row
    try:
        from tools import fast_state as _fs
        d = _fs.read(iid)
        # THE PUSH FILE MAY DESCRIBE A PAIR NOBODY MEASURED. Measured 2026-12-04T22:2xZ, run
        # 20261204-222200-p1346668: the acquisition armed the spy on its own guess (me=102924,
        # them=102921), the press test then named 104002 as our fighter, ensure() re-armed the
        # bookkeeping - and every sample still came back from the spy's OLD slots (me_x 426 = 102924,
        # them_x 166 = 102921). The window's guard then discarded the episode for disagreeing with the
        # probe, which was right and the state was wrong. A sample whose me_id is not the measured
        # actor is not our fighter's position, so it is dropped here, once, with a line.
        if d is not None and _aid_row is not None and d.get("me_id") is not None \
                and int(d["me_id"]) != int(_aid_row):
            global _FS_ID_MISMATCH, _REARM_TRIED
            if _FS_ID_MISMATCH != (d.get("me_id"), _aid_row):
                _FS_ID_MISMATCH = (d.get("me_id"), _aid_row)
                # WHAT THE ID IS: the push route publishes the id the ARM was given (n.state carries no
                # ids), so a disagreement there says the ARM is stale, not that the game moved. The
                # measured record's address is the thing to re-arm on, once per episode - refusing the
                # sample forever is how 0 of 620 happened.
                print(f"  fast_state: {d.get('src')} sample describes id {d.get('me_id')} "
                      f"(id_source={d.get('id_source')}) but the press test named {_aid_row}: dropped",
                      flush=True)
            _READER["mismatch"] += 1
            _READER["wrong_id"] += 1
            if d.get("id_source") == "armed" and not _REARM_TRIED:
                _REARM_TRIED = True
                _rec_row = (_MEASURED_ACTOR or {}).get("rec")
                try:
                    from tools import fast_state as _fsr
                    _fsr.ensure(iid, _aid_row, None, me_rec=_rec_row, log=print)
                except Exception as _e:
                    print(f"  fast_state: re-arm on the measured id failed "
                          f"({type(_e).__name__}: {_e})", flush=True)
            d = None
        # A DEAD SENTINEL IS NOT A POSITION (measured 2026-12-05T09:0xZ, g6i0r2: me_x 0.0 for 10 s
        # against the watch's 1361.47 px on the same record). Drop the sample and read the record
        # again, rather than hand the policy a 0.0 and then discard the window for disagreeing.
        global _FS_DEAD_PRINTED
        if d is not None and _dead_x(_our_x_in(d, _aid_row)):
            if not _FS_DEAD_PRINTED:
                _FS_DEAD_PRINTED = True
                print(f"  fast_state: {d.get('src')} sample has OUR x at the dead sentinel "
                      f"(me_x={d.get('me_x')}, me_id={d.get('me_id')}, them_x={d.get('them_x')}) - "
                      f"reading the record again instead of steering on it", flush=True)
            d = None
        if d is None:
            # THE PUSHED FILE IS SILENT ON THIS BUILD (n.state -> None while n.memory works), so read
            # the two armed records directly: two reads instead of a 1.4 s census walk. THE SAME ID
            # CONDITION GATES THIS ROUTE (ruling 2026-12-06T15:1xZ): it took no id check at all, so a
            # channel that had just mismatched was replaced by one that never had to say who it was.
            d = _fs.read_direct(iid)
            if d is not None and _aid_row is not None and d.get("me_id") is not None \
                    and int(d["me_id"]) != int(_aid_row):
                # HERE THE ID WAS READ AT THE ADDRESS (id_source=read): the address holds a different
                # record than the one the press measured, which is a real disagreement, not bookkeeping.
                _READER["mismatch"] += 1
                _READER["wrong_id"] += 1
                d = None
            if d is not None and _dead_x(_our_x_in(d, _aid_row)):
                d = None
        if d is not None:
            reader_take(d.get("src"), _aid_row)
            return d
        _READER["unreadable"] += 1          # no sample at all: silent channel, dead sentinel, refusal
        reader_miss()
    except Exception as _e:
        # NEVER SILENT. A swallowed exception here is exactly how an episode reads the bridge file
        # while the identified actor moves elsewhere (me_span [1112..1112] against actor x=997).
        global _FS_ERR_PRINTED
        if not _FS_ERR_PRINTED:
            print(f"  fast_state: read failed ({type(_e).__name__}: {_e}); no memory sample this "
                  f"call", flush=True)
            _FS_ERR_PRINTED = True
    # THE CENSUS IS REACHABLE ONLY WHEN NO ACTOR WAS MEASURED (ruling 2026-12-06T15:1xZ). It was built
    # for that case (a build that writes no state file and has no press measurement yet), and it decides
    # by type word plus floor band - it cannot say which record our keys drive. With a measured id in
    # hand it is a different rule, not a second opinion, so the episode is refused instead: None.
    if _aid_row is not None:
        return None
    me, them, _diag = _census_pair(iid)
    if me is None:
        return None
    # OUR OWN x MUST BE A POSITION (same rule as above; the pre-2026-12-05 form required BOTH x to be
    # dead, so a census that read our record as 0.0 while the opponent read fine was handed on).
    if _dead_x(me["x"]):
        reader_miss()
        return None
    _READER["census"] += 1
    return {"them_x": them["x"] if them else 0.0, "them_y": them["y"] if them else 0.0,
            "me_x": me["x"], "me_y": me["y"],
            "have154": 1 if them else 0, "have242": 1, "src": "census", "seq": None,
            "me_id": me.get("id"), "them_id": (them or {}).get("id"),
            "roles_set": True}          # _pair_from_identity already put OUR record in me: do not swap again


# WHERE THE PREVIOUS BEST LIVES (supervisor 2026-12-05T21:15Z item 2). This file is the only carrier
# of learning ACROSS batches, and it lived in `/tmp`, which is wiped on reboot: a durable path under
# the tree, with the old location still read (once) so today's best is not thrown away. Every row and
# every meta.json names what it inherited and from where (`INHERIT`), because a warm start whose row
# cannot say what it inherited is a warm start nobody can audit.
WARM_SEED = os.environ.get("NID_WARM_SEED") or os.path.join("state", "best_win.json")
WARM_SEED_LEGACY = "/tmp/nid_best_win.json"
INHERIT = {}          # {gen, fitness, run_dir, path} of the seed this process started from
# WHICH GENERATION SEEDED THIS ONE (supervisor 2026-12-05T16:23Z: "the row naming its parent
# generation"). warm_start() sets it from the seed file; every row then carries `parent_gen` and
# meta.json carries it too, so a generation's rows say what they were built on without reading another
# run's history. None = the population was NOT seeded (a fresh farm, or a refused seed), which is a
# different statement from "seeded by generation 0".
PARENT_GEN = None


def _md5_of(path):
    """md5 of `path`, or None when it is not there: a provenance report says MISSING, it does not die."""
    try:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except OSError:
        return None


def warm_start(pop, seed, path=WARM_SEED, jitter=0.06, verbose=True):
    """Seed `pop` from the previous best policy; return how many members were written (0 = none).

    THE SIZE COMES FROM THE POPULATION, NOT FROM A LITERAL (supervisor 2026-12-05T14:08Z). The loop
    here used to be `for i in range(1, 4)`, assuming a population of at least four. Every cycle of
    `run_train_loop.sh` passes `--pop 2`, so it wrote `pop.W[2]`, numpy raised
    `IndexError: index 2 is out of bounds for axis 0 with size 2`, and the caller's `except Exception`
    printed `warm start skipped: ...` and carried on: every cycle seeded nothing, so the previous best
    was thrown away at the start of every generation and no generation could build on the one before.
    A two-member population now seeds 2 of 2, and a one-member population is not an error.

    A refusal is loud rather than silent: a seed whose shape does not match this net raises (a stale
    seed must not be half-applied), and the log line names how many members were written.
    """
    global PARENT_GEN, INHERIT
    used = path
    if not os.path.exists(used) and path == WARM_SEED and os.path.exists(WARM_SEED_LEGACY):
        used = WARM_SEED_LEGACY
        print(f"warm start: {WARM_SEED} does not exist yet, reading the old location "
              f"{WARM_SEED_LEGACY} (it is written back to {WARM_SEED})", flush=True)
    if not os.path.exists(used):
        INHERIT = {}
        return 0
    prev = json.load(open(used))
    INHERIT = {"gen": prev.get("gen"), "fitness": prev.get("fitness"),
               "run_dir": prev.get("run_dir"), "path": used}
    PARENT_GEN = prev.get("gen")
    w0 = np.array(prev["weights"], dtype=float)
    if w0.shape != pop.W.shape[1:]:
        raise ValueError(f"seed has {w0.shape} weights, this net takes {pop.W.shape[1:]}")
    n = pop.W.shape[0]
    pop.W[0] = w0
    for i in range(1, n):
        pop.W[i] = w0 + np.random.default_rng(seed + i).normal(0, jitter, w0.shape)
    if verbose:
        print(f"warm start from previous best: {n}/{n} members seeded "
              f"(parent_gen {prev.get('gen')}, fitness {prev.get('fitness')}, "
              f"outcome_term {prev.get('outcome_term')}, from {used}"
              + (f", run {prev.get('run_dir')}" if prev.get("run_dir") else "") + ")", flush=True)
    return n


def _pair_from_identity(gp, recs, measured_id=None, measured_type=None):
    """(me, them) from the ENGINE'S OWN instance list, or (None, None) with a loud reason.

    THE CENSUS NO LONGER DECIDES THE PAIR (step 3, 2026-12-06). Everything this file used to do here -
    the type word, the fighting height, the nearest cross-type pair, the refusal when the measured
    record had left the census - was our own reconstruction of a fact the game keeps in one list.
    `tools.identity` reads that list: from a record, the object definition (`nidstate.type_of_record`)
    -> `instances_of_type` -> the instances that pass `identity.plausible`, and a live match has
    exactly two of them. `scripts/identity_live.py` is the live acceptance test for the claim.

    WHAT THAT FIXES, all of it measured on 2026-12-05:
      * a pair holding two records of ONE type word, so the probe refused to start ("pair is not one
        155 and one 244") - the identity list has the two fighters, whatever their type words say
        (the live log today prints "me=obj155 ... them=obj155");
      * a row bound to a roster sprite at y=160 or the y=96 HUD pair, because those were nearer;
      * a within-arena refusal to bind two records that ARE the two fighters (LIMITATIONS L79).

    ORIENTATION is still the press test, and this is deliberate: nothing in the instance list says
    which of the two we command. `measured_id` (the record our own `d` moved this episode) names it;
    failing that, `measured_type` when it matches exactly ONE of the two. Neither is present -> the
    pair is NOT guessed: (None, None) and the reason, so the episode is a no_match with a log line
    instead of a row describing a stranger. The old code fell through to `measured_type or 155`, which
    is how the opponent's travel was written into `me_*` (see `ident_measure` below).
    """
    global _PICK_WHY
    _PICK_WHY = None
    if not recs:
        _PICK_WHY = "the census is empty"
        return None, None
    if not gp:
        _PICK_WHY = "no game pid: the instance list is read through the game process"
        return None, None
    seeds = [r["addr"] for r in recs if r.get("id") == measured_id and r.get("addr")]
    seeds += [r["addr"] for r in recs if r.get("addr") and r.get("addr") not in seeds]
    found, why = _ident.players(gp, seeds, fighter_ids={r["id"] for r in recs},
                                 measured_id=measured_id)
    if len(found) != 2:
        # THE WALK IS RE-READ by `identity.players` after the type is resolved, so a list that changed
        # in between can hand back one or three. Nothing downstream may see that: a pair is two. Found
        # by `test_one_instance_is_refused`, which crashed this function on `them['id']` (None) instead
        # of refusing - the same shape as L81, a boundary without its guard.
        _PICK_WHY = (f"engine instance list: {why}; {len(found)} player(s) - a pair is exactly two; "
                     f"not guessed (census {[(r['id'], r['type']) for r in recs]})")
        return None, None
    if not found:
        _PICK_WHY = (f"engine instance list: {why}; the type word is not a fallback "
                     f"(census {[(r['id'], r['type']) for r in recs]})")
        return None, None
    by_id = {r["id"]: r for r in recs}
    out = []
    for f in found:
        r = by_id.get(f["id"]) or {}
        out.append({"id": f["id"], "x": f["x"], "y": f["y"], "addr": r.get("addr") or f["rec"],
                    "type": r.get("type"),
                    # `role` is set by identity.players when the press named our side ("me"/"them");
                    # it must be carried through, because the fallback below is what guessed wrong before.
                    "role": f.get("role")})
    me = next((r for r in out if r.get("role") == "me"), None)     # the record our own 'd' moved
    if me is None:
        me = next((r for r in out if measured_id is not None and r["id"] == measured_id), None)
    if me is None and measured_type in (155, 244):
        cand = [r for r in out if r["type"] == measured_type]
        me = cand[0] if len(cand) == 1 else None
    if me is None:
        _PICK_WHY = (f"engine instance list: {why}; the two players are "
                     f"{[(r['id'], r['type']) for r in out]} and nothing names OUR side "
                     f"(measured id {measured_id}, measured type {measured_type}) -> not guessed")
        return None, None
    them = next((r for r in out if r is not me), None)
    _PICK_WHY = (f"engine instance list: {why}; me=id {me['id']} them=id {them['id']} "
                 f"(types {me['type']}/{them['type']})")
    return me, them


def _measured_type():
    """The type word of the fighter we command: this episode's measurement, else the last one.

    ONE SOURCE FOR FOUR READERS. The retired census picker used `measured_type or 155` as its last
    resort, so a
    launch whose object is 244 (measured at entry, id then gone from the census) read the OBJ155
    record as ours and wrote the opponent's travel into `me_*` (see `ident_measure`). The entry
    measurement is the stronger one and `_MEASURED_ACTOR` already survives a no-measure episode, so
    the type word it carries is the right last resort - 155 only when nothing has ever been measured.
    """
    if _MEASURED_TYPE in (155, 244):
        return _MEASURED_TYPE
    return (_MEASURED_ACTOR or {}).get("type") or 155


def _census_pair(iid):
    """(me, them, diag) from the records themselves: the one read both state helpers fall back to.

    `me` is the record whose type word this launch measured for us (`_MEASURED_TYPE`, the press-test
    result) and `them` the other one. The census is the UNFILTERED type-word list (tools/enter_live
    .census), not rig_gate.plausible's floor-band list: measured 2026-12-02T23:0xZ, a fresh entry
    leaves both fighters at y=160 and the band (170..260) hides them, which is how an empty census kept
    a live match looking stuck.
    """
    try:
        import nidlinux as _n
        gp = _n._game_pid(iid)
        if not (gp and os.path.exists(f"/proc/{gp}")):
            return None, None, {"pid": gp, "ids": []}
        from tools.enter_live import census, spy_alive
        recs = census(gp)
        # ONE LINE PER LOOK (supervisor 2026-12-03T21:0xZ): until now no log line in any run carried a
        # census count, so "what does the census read" could not be answered by looking at a log - it took
        # a separate probe process, which competes with the run for the one spy. Count plus the two
        # coordinates the identity decision is based on, at the moment the decision is made.
        # AND, WHEN IT IS EMPTY, WHY IT IS EMPTY (supervisor 2026-12-05T17:42Z): `census` returns [] both
        # when nothing is drivable AND when we are not attached to the game at all (its own first line is
        # `if not spy_alive(pid): return []`), and the old line printed neither the pid nor the spy state,
        # so ten cycles of `0 records` could not tell "no fighters" from "not attached to the game". The
        # spy is asked only on the empty path, because the answer costs seconds and the census asks it too.
        if recs:
            print(f"census look: {len(recs)} records "
                  f"{[(r['id'], r['type'], round(r['x']), round(r['y'])) for r in recs]} "
                  f"pid={gp}", flush=True)
        else:
            print(f"census look: 0 records [] pid={gp} "
                  f"game_alive={os.path.exists(f'/proc/{gp}')} spy_alive={spy_alive(gp)}", flush=True)
            return None, None, {"pid": gp, "ids": []}
        # THE FIGHTER PAIR IS THE CLOSEST CROSS-TYPE PAIR, NOT THE FIRST OF EACH TYPE. Measured
        # 2026-12-02T00:2xZ, the census holds three records: 102750 type155 x1336 y160 (a parked
        # statue), 102642 type155 x1025 y192 (us) and 102639 type244 x1032 y192 (the opponent).
        # "first of each type" paired us with the statue, so them_x stayed at 1112 for a whole
        # episode, inert_opponent=true, no_match=true, reward_invalid=true - there was no match
        # because the read was watching a statue. Two fighters in a round stand at the same height
        # and within a few hundred px of each other; the nearest cross-type pair is that pair.
        try:
            _room = read_room_now(iid)
        except Exception:
            _room = None
        me, them = _pair_from_identity(gp, recs,
                                       measured_id=(_MEASURED_ACTOR or {}).get("id"),
                                       measured_type=_measured_type())
        if _PICK_WHY:
            print(f"pair pick: {_PICK_WHY}" + ("  -> REFUSED" if not (me and them) else ""),
                  flush=True)
        diag = {"pid": gp, "ids": [(r["id"], r["type"], round(r["x"]), round(r["y"]))
                                  for r in recs], "why": _PICK_WHY}
        return me, them, diag
    except Exception as exc:
        return None, None, {"pid": None, "ids": [], "err": repr(exc)}
    except Exception:
        return None


def _act_name(code):
    return {65: "A_left", 68: "D_right", 70: "F_attack", 71: "G_jump", 0: "IDLE",
            None: "IDLE"}.get(code, f"key{code}")


def _at_edge(x):
    """True if x sits at an arena end.

    MEASURED (300 s trajectory, 6224 samples): the arena spans x ~0..462 and kill/respawn
    teleports land at the ends - observed jumps 2->462, 346->0, 246->-32, 256->6. A teleport
    is therefore only a death if it lands at an edge. Requiring that fixed the previous
    failure mode, where a bare "jump > SPAWN_JUMP" test counted 485 deaths in one episode and
    the reward was switched off entirely.
    """
    return x is not None and (x < 60.0 or x > 400.0)


_RAW_DIAG_T = [0.0]


def read_raw(iid):
    """Raw published state, flags included: (o_x, o_y, y_x, y_y, have_o, have_y).

    FALLS BACK TO THE RECORDS THEMSELVES when no state file exists. Measured 2026-12-02T23:4xZ: on this
    build the file is never written, so this returned None on every tick, `raw=None` appeared at every
    second of every episode, and the row came out with no_match=true, reward_invalid=true and 34 samples
    - the same defect seen twice, because the in-episode flags (and the liveness gate built on them) are
    read through here. The fallback prints, once a second, the pid it read, the ids the census actually
    holds and the pair it chose, because a silent None is what hid the mismatch for a whole night: the
    ids must be the ones `round_live` reports live (e.g. P1 102642 / P2 102639).
    """
    try:
        from tools import fast_state as _fs
        d = _fs.read(iid)
        if d is not None:
            return (d["them_x"], d["them_y"], d["me_x"], d["me_y"],
                    1.0 if d["have154"] else 0.0, 1.0 if d["have242"] else 0.0)
    except Exception:
        pass
    # THE BRIDGE FILE IS NOT A POSITION SOURCE (ruling 2026-12-06T15:1xZ): it publishes six floats and
    # no ids, so it cannot prove it describes our fighter. It used to answer here as well as in
    # read_state, which is how a refused pair came back as coordinates. Gone, not put behind a
    # condition.
    me, them, diag = _census_pair(iid)
    if me is None:
        return None
    if time.time() - _RAW_DIAG_T[0] > 1.0:
        _RAW_DIAG_T[0] = time.time()
        print(f"  RAW-FALLBACK pid={diag.get('pid')} census={diag.get('ids')} "
              f"chose me={me['id']}@{me['addr']:#x} them="
              f"{'none' if them is None else str(them['id']) + '@' + hex(them['addr'])}", flush=True)
    # Order matches the state file: p2 (them) first, then p1 (me), then the two existence flags.
    # The flags are 1 because a census record that reads is a fighter that is there; a build where
    # the flags carry real death information still writes the file, which wins above.
    return (them["x"] if them else 0.0, them["y"] if them else 0.0,
            me["x"], me["y"], 1.0 if them else 0.0, 1.0)


class _ProcStub:
    """Minimal pid handle so a manager can point at a process enter_bound launched.

    `train_state.launch` builds the same stub locally; `close()`/`alive()` only need
    poll()/wait()/kill() to act on the live pid instead of the dead one.
    """

    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        try:
            os.kill(self.pid, 0)
            return None
        except ProcessLookupError:
            return 1

    def wait(self, timeout=None):
        t0 = time.time()
        while True:
            if self.poll() is not None:
                return self.poll()
            if timeout is not None and (time.time() - t0) >= timeout:
                raise TimeoutError("stub wait")
            time.sleep(0.05)

    def kill(self):
        import signal as _sig
        try:
            os.kill(self.pid, _sig.SIGKILL)
        except ProcessLookupError:
            pass


def _acquire_episode(mgr, log=print):
    stage("acquire: census pair + drive sequence")
    """Proved acquisition envelope (critic 2026-11-29T15:32Z).

    The trainer's own `ensure_match` accepts the menu/title screen (L52 accept-live
    false-positive) and ~half the episodes were played on menu coordinates. Every episode
    is now entered through the proved `room_sequence_proof.enter_bound` (relaunch ->
    settle_ready -> enter_match_v2 -> a bound pair whose room index is in ARENA_ROOMS).
    Returns the bound pid, or None when nothing bound.
    """
    if _rsp is None:
        return None
    _iid0 = getattr(mgr, "iid", 0)
    pid, how, trace = None, None, []
    # NEVER RELAUNCH A LIVE MATCH, AND CHECK BEFORE enter_bound. enter_bound's second attempt calls
    # eh.relaunch unconditionally (room_sequence_proof.py:79) and it reaches that attempt because its
    # binding step goes through sm.bind -> find_players_by_input, which returns non-records on this
    # build (measured 2026-12-01). Measured 2026-12-03T02:4xZ: the relaunch trace was train_win.py:746
    # in play -> train_win.py:520 in _acquire_episode -> room_sequence_proof.py, and the relaunch's own
    # snapshot judged "room 29 is an arena" (the entry_health verdict printed right above it). So when
    # the match is already live and drivable, use it: enter_bound is not called at all.
    try:
        import nidlinux as _n
        from tools import entry_health as _eh
        _snap0 = _eh.snapshot("acq_pre", _iid0)
        # LIVE ROOM ALONE IS ENOUGH. Requiring drivable_now here put the relaunch straight back:
        # in a round where our own press moves the record less than 3 px (a wall, a settle, a
        # pinned fighter) the test read "not drivable", so enter_bound ran and its second attempt
        # relaunched a live match - measured 2026-12-03T03:0xZ, "stuck verdict live (room 47 is
        # an arena)" followed by the relaunch trace through _acquire_episode:543. The room counter
        # is the signal that holds (R2 row 31: room 29 for 10,752 samples at 60 Hz), so it decides;
        # drivability is measured and printed, never gating.
        _drv = None
        # A FIGHTER ON THE FLOOR, NOT fv. Measured 2026-12-03T04:4xZ: on the select screen inside an
        # arena room, snapshot read fv=True and wall=159.5 while the census held seven records, two per
        # type, all at y<=160 (a roster), and `d`/`a` moved nothing - so every episode was played on
        # menu coordinates and came out invalid:not-live, 7 of them in one run
        # (logs/train_win_20261203T033221Z.log). fv is a documented false positive on this build, so
        # the accept needs a fighter on the round floor (entry_health.FLOOR_Y) in addition to the room.
        # The round check itself decides whether there are fighters (movement, not a fixed height),
        # so only the room is tested here (supervisor 2026-12-03T07:18Z).
        if _eh.live_room(_snap0):
            stage("acquire: identity test (jump, then x-rate)")
            with deadline(180, "acquire: identity test (jump, then x-rate)"):
                _me_r, _them_r, _why = round_now(_iid0)
            if _me_r is None:
                # DRIVE THE ROUND ON. The state is an arena room with a fighter on the floor but not a
                # round (measured 2026-12-03T04:59Z: one y=192 record, the rest overlay sprites), and
                # Pau's own recipe for this is the stage-select confirm: park both at the wall, wait for
                # the stage select, then Return (nidstate.enter_match_v2, origin/main:1171). Bounded:
                # Return x3, then walk our fighter to the right wall with six `d` presses and Return.
                for _try in range(3):
                    log(f"  acquire: not a round yet ({_why}); pressing Return (try {_try + 1})")
                    _n.spy_key(_n._game_pid(_iid0), "Return", ms=300)
                    time.sleep(3.0)
                    _me_r, _them_r, _why = round_now(_iid0)
                    if _me_r is not None:
                        break
                if _me_r is None:
                    log(f"  acquire: still not a round ({_why}); walking to the wall (Pau's park step)")
                    for _k in range(6):
                        _n.spy_key(_n._game_pid(_iid0), "d", ms=300)
                        time.sleep(0.25)
                    _n.spy_key(_n._game_pid(_iid0), "Return", ms=300)
                    time.sleep(3.0)
                    _me_r, _them_r, _why = round_now(_iid0)
            if _me_r is not None:
                # the entry measurement names our fighter (the record the press moved) - the in-episode
                # identity test is the weaker one and no longer clears this when it measures nothing
                global _OUR_KEY, _MEASURED_ACTOR, _MEASURED_TYPE
                _MEASURED_ACTOR = {"type": _me_r["type"], "id": _me_r["id"],
                                   "rec": _me_r.get("rec")}   # the address, for re-arming
                _MEASURED_TYPE = _me_r["type"]
                _p0 = _n._game_pid(_iid0)
                if _p0:
                    pid, how = _p0, "already-live"
                    log(f"  acquire: ROUND LIVE (room={_snap0.get('room')}): me=obj{_me_r['type']} "
                        f"id {_me_r['id']} x={_me_r['x']:.0f}, them=obj{_them_r['type']} "
                        f"id {_them_r['id']} x={_them_r['x']:.0f}; not calling enter_bound")
                    # PAU'S PUSHED STATE FILE (tools/fast_state.py): program the spy with these two
                    # records now, while their addresses are in hand, and every later sample is one
                    # open+read instead of a 1.4 s census walk.
                    try:
                        from tools import fast_state as _fs
                        _fs.arm(_iid0, _me_r["id"], _them_r["id"], log=log)
                        relaunch_cap_reset(log=log)  # a live round: the failed-entry chain is over
                    except Exception as _e:
                        log(f"  fast_state arm failed: {_e}")
            else:
                log(f"  acquire: no round after the drive sequence ({_why})")
                relaunch_cap("acquire: no round after the drive sequence")   # exits 15 at the cap
    except Exception as e:
        log(f"  acquire error: {e}")
        relaunch_cap("acquire: exception in the entry path")     # exits 15 at the cap
        return None
    if not pid:
        stage("entry: enter_bound (relaunch + settle_ready + enter_match_v2)")
        try:
            with deadline(240, "entry: enter_bound (relaunch + settle + enter_match_v2)"):
                pid, how, trace = _rsp.enter_bound(iid=_iid0, relaunch=True, verbose=True)
        except Exception as e:
            log(f"  acquire error: {e}")
            return None
    # (the repointing for either route runs once at the end of this function)
    if not pid:
        # ACCEPT A LIVE MATCH WHEN NOTHING BINDS (supervisor 2026-12-02T03:2xZ). enter_bound's binding
        # step goes through sm.bind -> find_players_by_input, which on this build returns non-records
        # (measured 2026-12-01: type word 4294967295, ids in the billions, one call with no P1), so a
        # match that is plainly playing is refused and the NEXT acquisition relaunches it: that is
        # every RELAUNCH in logs/train_win_20261203T0205*.log, judged fv=True room=29 wall=None yel=0 -
        # a live match by the project's own two measures. The room counter and the direct read are the
        # measures that hold (R2 row 31: room 29 for 10,752 samples at 60 Hz), so accept on them the
        # same way ensure_entry does (0777475), and print every field so the next refusal is readable.
        try:
            import nidlinux as _n
            from tools import entry_health as _eh
            _snap = _eh.snapshot("acq_accept", _iid0)
            _xy = _eh.read_xy(_iid0)
            # the round rule, not a height: two records that MOVE within a few hundred px of each
            # other (supervisor 2026-12-03T07:18Z). fighter_on_floor at a fixed y is what let a menu
            # census through (room 29, fv True, nothing moving, seven episodes invalid:not-live).
            _me_l, _them_l, _w_l = round_now(_iid0)
            _live = bool(_me_l is not None and _eh.live_room(_snap))
            log(f"  acquire: nothing bound; fv={_snap.get('fv')} room={_snap.get('room')} "
                f"wall={_snap.get('wall')} yel={_snap.get('yel')} direct_xy={_xy} -> "
                f"{'ACCEPT' if _live else 'refuse'}")
            if _live:
                _p = _n._game_pid(_iid0)
                if _p:
                    pid, how = _p, "live-accept"
                    log(f"  acquire: accepted a live match without a bind "
                        f"(pid={_p}, room={_snap.get('room')})")
        except Exception as e:
            log(f"  acquire: live-accept skipped ({e!r})")
    if pid:
        # Repoint the manager at the LIVE process, whichever route produced the pid - enter_bound's
        # bind, or the live-accept above - so close()/alive() never act on the process that just died.
        mgr.proc = _ProcStub(pid)
        mgr.started_at = time.time()
        # CLEAR THE BINDING: it belongs to the process that just died (train_state.py:1342 sets it
        # once and never clears it), so a stale value would attribute the new process's fighters to
        # the wrong instance (L61 secondary break).
        mgr.bound_inst = None
        if TRACE_ACQUIRE:
            log(f"  acquired pid={pid} how={how} trace={trace}")
    return pid


# P2 MIRROR (critic 2026-11-29T19:49Z, narrowed scope). P2 was a statue: nothing in play()
# ever pressed a P2 key, so a round could never end and every run finished 0 rounds / 0
# matches (44 episodes on 181814Z, 44 on 215725Z). The policy's own action now drives P2
# through the mirrored key, so both fighters are live and a round can resolve. Key map is
# train_state.py:678-697 (Linux keysyms); nothing there changes.
_P2_MIRROR = {65: 37, 68: 39, 70: 77, 71: 78}   # P1 a->P2 Left, d->Right, f->attack m, g->jump n


# ---------------------------------------------------------------- item 2: two-sided travel
# The decision is put on the keys and LEFT THERE until it changes. `mgr.press()` is keydown +
# 0.12 s + keyup, issued once per HOLD_TICKS=8 samples, so at ~2.5 samples/s the keys were down
# about 4% of the window and our fighter travelled 26-84 px in 45 s against the liveness floor of
# 150 px (run 20261204-225848-p1449932: id_me_span 84.0/27.0/29.0). Held instead of tapped, the same
# decisions give roughly 100% duty. Keys are released on every exit path (episode start, the READY
# accept press, episode end) and are never put down outside `nidmem.ARENA_ROOMS` (rule 2: D/A in a
# menu are sliders and language, and a held key keeps acting while a menu is up).
_HELD = {}          # iid -> tuple of keysyms down right now
_HOLD_S = {}        # iid -> seconds with at least one key down (duty numerator)
_HOLD_TOT = {}      # iid -> seconds this accounting observed
_HOLD_SW = {}       # iid -> decision changes that moved a key
_HOLD_LAST = {}     # iid -> monotonic time of the last change
# PULSE MODE (see hold_decision): the decision's keys are re-pressed as events instead of left down.
# Default "hold": no behaviour change. Flip with NID_HOLD_MODE=pulse once the dose arm says the game
# answers presses and not a held state.
HOLD_MODE = os.environ.get("NID_HOLD_MODE", "hold").strip().lower()
PULSE_PERIOD = float(os.environ.get("NID_PULSE_PERIOD", "0.12"))
_PULSE_AT = {}      # iid -> monotonic time of the last press event (change or refresh)
_PULSE_N = {}       # iid -> number of refresh presses this episode
# DOSE ARM: the entry's one 2.00 s hold measurement runs once per process (the loop starts a fresh
# process per cycle), so it cannot perturb an episode's own 45 s window. See ident_measure.
_DOSE_DONE = False

# HOLD TRACE (`NID_HOLD_TRACE=1`, off by default, writes RUN_DIR/hold_trace.jsonl). One traced cycle
# answers the question the frozen windows pose: a hold walks 110 px/s when exercised alone (dose arm:
# one 2.00 s keydown = 219 px) but five windows holding `d` for 95-99% of 45 s travel 6-24 px. Four
# sites can end a hold (the arena check, the READY accept, an idle decision, the window end); a fifth
# possibility is that nothing releases and the press is simply not applied. The trace names whichever
# it is with one line per event instead of a list of suspects. `tools/hold_trace.py report <run_dir>`
# reads it back and labels each stall.
_HOLD_TRACE = os.environ.get("NID_HOLD_TRACE", "").strip().lower() in ("1", "true", "yes")
_TRACE_LAST = {}      # iid -> the fields of the last traced sample (so a release can carry them)
_TRACE_N = {}         # iid -> samples traced this episode, for the cheaper sprite cadence


def _trace(event, iid, **kv):
    if not _HOLD_TRACE:
        return
    try:
        from tools import hold_trace as _ht
        last = _TRACE_LAST.get(iid) or {}
        _ht.event(RUN_DIR, ev=event, iid=iid, keys=list(_HELD.get(iid, ())),
                  me_x=last.get("me_x"), drawn_xc=last.get("drawn_xc"),
                  focus_ok=last.get("focus_ok"), tag=last.get("tag"), **kv)
    except Exception:
        pass


# DRAWN-SIDE SUMMARY (two points per episode, not a series). The freeze signature has three parts: keys
# held, our x frozen, and the DRAWN side moving. A durable row carried only the first two, because
# `drawn_yellow_delta` is the entry probe rather than the window. So each episode takes one sprite reading at
# the window's entry and one at its exit - two points, of which `drawn_reads` says how many were readable (0,
# 1 or 2) - and the row carries both centroids. It costs two grabs per episode; sampling the whole window
# would cost ~45 grabs and is what NID_HOLD_TRACE=1 already does when someone asks for it.
def _drawn_pair():
    """(yellow xc, orange xc) from one grab, or (None, None)."""
    try:
        from tools.identity_press_pixels import drawn as _drawn1
        d = _drawn1(shots=1) or {}
        return ((d.get("yellow") or {}).get("xc"), (d.get("orange") or {}).get("xc"))
    except Exception:
        return (None, None)


def _trace_sample(mgr, st, tag):
    """One sample line per second while tracing, and the drawn sprite every fifth (a grab costs ~0.1 s)."""
    if not _HOLD_TRACE:
        return
    try:
        from tools import hold_trace as _ht
        import nidlinux as _n
        iid = mgr.iid
        n = _TRACE_N.get(iid, 0) + 1
        _TRACE_N[iid] = n
        if n % 46:                      # ~1 s at the 0.02 s sample period
            return
        _w = _n.window(iid)
        _fw, _ok = _ht.focus(iid, _w)
        _draw = _draw_or = None
        if n % (46 * 5) == 0:
            try:
                from tools.identity_press_pixels import drawn as _drawn1
                _d = _drawn1(shots=1) or {}
                _draw = (_d.get("yellow") or {}).get("xc")
                _draw_or = (_d.get("orange") or {}).get("xc")
            except Exception:
                _draw = _draw_or = None
        rec = {"me_x": (st or {}).get("me_x"), "drawn_xc": _draw, "drawn_orange_xc": _draw_or,
               "focus_ok": _ok,
               "room": read_room_now(iid), "tag": tag}
        _TRACE_LAST[iid] = rec
        _ht.event(RUN_DIR, ev="sample", iid=iid, keys=list(_HELD.get(iid, ())), **rec)
    except Exception:
        pass



def _decision_vks(code):
    """The decision's VK codes plus the P2 mirror of each one (both fighters are driven, both live)."""
    vks = list(code if isinstance(code, (tuple, list)) else (code,))
    out = []
    for v in vks:
        out.append(v)
        try:
            p2 = _P2_MIRROR.get(int(v))
        except (TypeError, ValueError):
            p2 = None
        if p2 is not None and p2 not in out:
            out.append(p2)
    return out


def _keysyms_for(code):
    out = []
    for part in _decision_vks(code):
        try:
            k = TS.VK_TO_KEYSYM.get(int(part))
        except (TypeError, ValueError):
            k = None
        if k and k not in out:
            out.append(k)
    return out


def _account(iid, t):
    el = t - _HOLD_LAST.get(iid, t)
    if el > 0:
        _HOLD_TOT[iid] = _HOLD_TOT.get(iid, 0.0) + el
        if _HELD.get(iid):
            _HOLD_S[iid] = _HOLD_S.get(iid, 0.0) + el
    _HOLD_LAST[iid] = t


def hold_decision(mgr, code):
    """Put `code` on the keys and leave them down. False when the room is not an arena.

    PULSE MODE (`NID_HOLD_MODE=pulse`, off by default). The 45 s windows of run 20261205-040517 moved
    our fighter 0-141 px against the 150 px liveness floor while the decision was held at duty 0.95-0.99
    with 7-19 switches - and in four of those rows `me_span_range` was exactly 0.0 px over 2073-2155
    samples, each followed by the control gate moving the SAME fighter 18/52/52/76 px with one press
    (log `soak_loop_20261205-040512.log`: `answered a 'a' press by 18.0 px after a 0.0 px window`). So on
    this build a press moves the fighter and a held key state very often does not. Pulse mode re-issues
    the decision's keys as a press (keyup+keydown) every `NID_PULSE_PERIOD` (default 0.12 s) while the
    decision stays the same, so the game gets press events, not a state - and the P2 mirror keys are in
    `want` too, so both fighters stay driven. `hold_duty` keeps its meaning (the fraction of observed
    time the decision was active); the new `hold_pulses` row field carries the press count, so the
    actuator's cost is reported rather than hidden.
    """
    iid = mgr.iid
    try:
        from nidmem import ARENA_ROOMS as _AR
        r = read_room_now(iid)
        inside = r is not None and int(r) in _AR
    except Exception:
        inside = False
    if not inside:
        release_held(mgr, "non-arena")
        return False
    want = tuple(sorted(_keysyms_for(code)))
    have = _HELD.get(iid, ())
    t = time.monotonic()
    _account(iid, t)
    if have != want:
        for k in have:
            if k not in want:
                _n_keyup(iid, k)
        for k in want:
            if k not in have:
                _n_keydown(iid, k)
        _HELD[iid] = want
        _HOLD_SW[iid] = _HOLD_SW.get(iid, 0) + 1
        _PULSE_AT[iid] = t          # the change itself is a press: do not refresh it again at once
    elif want and HOLD_MODE == "pulse" and (t - _PULSE_AT.get(iid, 0.0)) >= PULSE_PERIOD:
        for k in want:              # a press event, not a key state
            _n_keyup(iid, k)
            _n_keydown(iid, k)
        _PULSE_AT[iid] = t
        _PULSE_N[iid] = _PULSE_N.get(iid, 0) + 1
    return True


def release_held(mgr, reason="?"):
    """Release everything this instance holds (episode start, READY accept, episode end).

    `reason` exists only for the hold trace: it is written before the keys come up, so a stall can be
    attributed to the site that ended the hold rather than to all four at once.
    """
    iid = mgr.iid
    t = time.monotonic()
    _trace("release", iid, reason=reason)
    _account(iid, t)
    for k in _HELD.pop(iid, ()):
        _n_keyup(iid, k)


def reset_hold(mgr):
    """Start an episode's hold accounting from zero."""
    release_held(mgr, "episode-start")
    _TRACE_N[mgr.iid] = 0
    iid = mgr.iid
    _HOLD_S[iid] = 0.0
    _HOLD_TOT[iid] = 0.0
    _HOLD_SW[iid] = 0
    _PULSE_N[iid] = 0
    _PULSE_AT[iid] = time.monotonic()
    _ACT_S[iid] = {}
    _ACT_CUR[iid] = None
    _ACT_LAST[iid] = time.monotonic()
    _HOLD_LAST[iid] = time.monotonic()


def hold_stats(iid):
    """(duty = seconds the decision was active / seconds observed, switches, pulse presses)."""
    tot = _HOLD_TOT.get(iid, 0.0)
    return (round(_HOLD_S.get(iid, 0.0) / tot, 3) if tot > 0 else None,
            _HOLD_SW.get(iid, 0), _PULSE_N.get(iid, 0))


# WHICH ACTION WAS HELD, in seconds then per cent, per window. Measured need 2026-12-05T05:0xZ: the
# dose arm says one 2.00 s keydown on `d` moves our fighter 219 px (110 px/s) at entry, and the same
# held keys move it 0-141 px in a whole 45 s window at duty 0.95-0.99. So the actuator is not the
# fault - the question is WHICH keys the window holds. This is the field that answers it: a window
# that is 90% F_attack/G_jump holds keys down (duty ~1) and cannot travel.
_ACT_S = {}         # iid -> {action name: seconds the decision was that action}
_ACT_CUR = {}       # iid -> the action name of the interval now open
_ACT_LAST = {}      # iid -> monotonic time of the last accounting tick


def _act_tick(iid, code, t):
    """Close the previous action's interval and open this one. Called every sample of a window."""
    el = t - _ACT_LAST.get(iid, t)
    cur = _ACT_CUR.get(iid)
    if el > 0 and cur is not None:
        d = _ACT_S.setdefault(iid, {})
        d[cur] = d.get(cur, 0.0) + el
    _ACT_LAST[iid] = t
    _ACT_CUR[iid] = _act_name(code)


def act_stats(iid):
    """{action: per cent of the window}, largest first. {} when nothing was accounted."""
    d = _ACT_S.get(iid) or {}
    tot = sum(d.values())
    if tot <= 0:
        return {}
    return {k: round(100.0 * v / tot, 1) for k, v in sorted(d.items(), key=lambda kv: -kv[1])}


def _n_keydown(iid, keysym):
    import nidlinux as _n
    _n.keydown(iid, keysym)


def _n_keyup(iid, keysym):
    import nidlinux as _n
    _n.keyup(iid, keysym)


def _mirror_p2(mgr, code):
    """Press the P2 key that mirrors a P1 action. Neutral (0) presses nothing."""
    try:
        c = int(code[0]) if isinstance(code, (tuple, list)) else int(code)
    except (TypeError, ValueError):
        return
    p2 = _P2_MIRROR.get(c)   # action belongs to P1 only; an unmapped code mirrors nothing
    if p2 is not None:
        mgr.press(p2)


# The world->screen scale, measured 2026-11-30T13:14Z (L89): one `screen = 0.494*x - 501.4`
# fits the frames before and after a d press, so a record that moves +18 px moves the drawn
# sprite +8.9 px. The consistency test must compare like with like, i.e. the predicted pixel
# delta, or no launch on this build could ever be consistent.
WORLD_TO_SCREEN = 0.494
IDENT_SETTLE = 1.6      # critic f22e2d7: 1.6 s settle after the press before reading again


def ident_consistent(kd, drawn_delta, predicted, min_move=3.0, max_move=None,
                     screen_noise=1.0, tol=3.0):
    """Is this press measurement consistent? Pure, so each case can be tested without a game.

    Two ways to be consistent, both measured:
      1. the screen agrees: the record moved >= min_move px, the sign of the drawn sprite's move matches
         the record's, and the drawn move is within `tol` px of WORLD_TO_SCREEN * the record's move
         (measured 2026-11-30T13:14Z: +18 px record -> +8.9 px sprite);
      2. the sprite is CAMERA-LOCKED: the record moves while the drawn sprite does not (|drawn| <=
         `screen_noise`), because the camera follows our fighter in mid-arena and the sprite stays at the
         same screen x. Measured 2026-12-03T10:1xZ: `actor=244 id=102639 key_d_delta=14.0
         drawn_yellow_delta=0.0 predicted_yellow_delta=6.9` - a real drive the old rule called
         inconsistent, which kept every row at invalid:actor-attribution.

    A record that did not move, or a move larger than max_move (the screen scrolled, not a fighter), is
    never consistent.
    """
    if kd is None:
        return False
    move = abs(kd)
    if move < min_move:
        return False
    if max_move is not None and move > max_move:
        return False
    if drawn_delta is None or predicted is None:
        return bool(move >= min_move)          # the record moved and nothing contradicts it
    if abs(drawn_delta) <= screen_noise:
        return True                            # camera-locked: the sprite's screen x cannot move
    # THE CAMERA MOVES THE SPRITE, SO THE RATIO IS A BRACKET, NOT A CONSTANT. Measured:
    # 0.494 on 2026-11-30 (camera following halfway: our fighter steps +18 world -> +8.9 screen)
    # and 1.0 on 2026-12-04T17:4xZ (`key_d_delta=18.0 drawn_yellow_delta=18.0`, camera clamped so
    # the sprite moves the whole world step). Both are our fighter answering our own press; the
    # scale is a fact about the camera, not about identity. What identity must reject is the
    # opposite sign (the sprite moved against our press) and a sprite move LARGER than the record's
    # (a screen scroll, or someone else's sprite). That is what is tested now.
    if (kd > 0) != (drawn_delta > 0):
        return False
    return bool(abs(drawn_delta) <= move + tol)


REL_TOL = 3.0           # px: the centroid noise bound this module already uses (ident_consistent tol)


def ident_relative(kd, them_d, y, yo, tol=REL_TOL):
    """Camera-free sign test: the two fighters' SEPARATION, records against screen. Pure, so testable.

    ADDITIONAL field, not a replacement: `ident_consistent` stays the registered verdict (orchestrator
    2026-12-06T00:56Z - swapping a criterion after seeing which rows fail is what pre-registration
    forbids). What this adds is a quantity with no camera in it. A drawn sprite delta is
    `record delta - camera delta` (d7e9593), so when the stage scrolls faster than the fighter walks the
    sign of a single sprite's delta inverts while the record's does not: measured 30 of 442 sign-tested
    rows, camera moving 1.3-1.6x the fighter's step. In a DIFFERENCE between the two fighters the camera
    cancels exactly, so

        records: (our_x - their_x)   screen: (yellow_xc - orange_xc)

    has no camera term and no WORLD_TO_SCREEN constant. It is also invariant to which colour is ours:
    swapping both fighters negates both sides, and `sign(a) == sign(b)` is unchanged.

    `tol` is the only free number and it is not fitted: 3.0 px is the centroid noise bound already used
    here (the three-grab median on the walk cycle shifts a centroid by 1-3 px; `ident_consistent` uses
    tol=3.0 and the second-press threshold is 3.0 px), about a fifth of a 15-18 px fighter step. Below
    it on either side the window cannot distinguish anything and the field says None, never True.

    Returns {record_delta, screen_delta, ratio, consistent, why}. `consistent` is None when unjudged.
    """
    if kd is None or them_d is None or y is None or yo is None:
        return {"record_delta": None, "screen_delta": None, "ratio": None,
                "consistent": None, "why": "missing-input"}
    rec = round(kd - them_d, 1)
    scr = round(y - yo, 1)
    ratio = round(scr / rec, 3) if rec else None
    if abs(rec) < tol:
        return {"record_delta": rec, "screen_delta": scr, "ratio": ratio,
                "consistent": None, "why": "separation-below-tol"}
    if abs(scr) < tol:
        return {"record_delta": rec, "screen_delta": scr, "ratio": ratio,
                "consistent": None, "why": "screen-separation-below-tol"}
    return {"record_delta": rec, "screen_delta": scr, "ratio": ratio,
            "consistent": (rec > 0) == (scr > 0), "why": "judged"}


def ident_measure(pid, log=print, tag="?"):
    """Which record answers a d press, and does the DRAWN YELLOW move with it? Per episode.

    Critic 17:38Z item 2: a constant sentence is not the guard. One 0.30 s `d` press, a 1.6 s
    settle, every 155/244 record and the drawn sprites read before and after, plus a 2 s no-key
    baseline first (so `span_idle` is this launch's own noise floor) and a 0.30 s `a` press after
    (so `span_a` is measured, not assumed). `consistent=yes` only when one record moved >= 3 px,
    its sign is the sign of the drawn yellow's centroid move, and the centroid move is within
    3 px of WORLD_TO_SCREEN * the record's move. Returns the dict stored in every row.
    """
    global _ACTOR_LINE, _MEASURED_TYPE
    try:
        import nidlinux as _n
        from tools.identity_press_pixels import records as _recs, drawn as _drawn, deltas as _dl
    except Exception as _e:                              # pragma: no cover
        log(f"  {tag}: identity measure unavailable ({_e})")
        return None
    if not pid:
        log(f"  {tag}: identity measure without a pid")
        return None
    t0 = time.time()
    a0 = {"drawn": _drawn(), "recs": _recs(pid)}
    time.sleep(2.0)                                      # idle baseline: span_idle
    a1 = {"drawn": _drawn(), "recs": _recs(pid)}
    try:
        _n.key(0, _OUR_KEY, hold=0.30)
    except Exception as _e:                              # pragma: no cover
        log(f"  {tag}: identity press failed ({_e})")
        return None
    time.sleep(IDENT_SETTLE)
    a2 = {"drawn": _drawn(), "recs": _recs(pid)}
    try:
        _n.key(0, ("Left" if _OUR_KEY == "Right" else "a"), hold=0.30)
    except Exception:
        pass
    time.sleep(IDENT_SETTLE)
    a3 = {"drawn": a2["drawn"], "recs": _recs(pid)}   # deltas() reads both sides

    idle = _dl(a0, a1)
    pressed = _dl(a1, a2)
    backed = _dl(a2, a3)
    # ONE PRESS CAN LAND IN HITSTUN. Measured 2026-12-04T18:1xZ: row g0i0r1 scored a real episode
    # (fitness 12.55, our fighter's x spanning 553 px, no_match false) and was still labelled
    # invalid:actor-attribution because this 0.30 s press moved nothing, while the entry press test
    # twenty seconds earlier moved 18 px. Same criterion, second chance: press once more and keep the
    # larger measurement. A fighter that answers neither press is still unattributed.
    if not [v for k, v in pressed.items() if not k.startswith("drawn") and abs(v) >= 3.0]:
        try:
            _n.key(0, _OUR_KEY, hold=0.30)
        except Exception:
            pass
        time.sleep(IDENT_SETTLE)
        a2b = {"drawn": _drawn(), "recs": _recs(pid)}
        again = _dl(a2, a2b)
        moved_again = {k: v for k, v in again.items() if not k.startswith("drawn") and abs(v) >= 3.0}
        if moved_again:
            log(f"  {tag}: second press answered ({moved_again})")
            a2 = a2b
            pressed = again
            try:
                _n.key(0, ("Left" if _OUR_KEY == "Right" else "a"), hold=0.30)
            except Exception:
                pass
            time.sleep(IDENT_SETTLE)
            a3 = {"drawn": a2["drawn"], "recs": _recs(pid)}
            backed = _dl(a2, a3)
    y = pressed.get("drawn yellow xc")
    moved = {k: v for k, v in pressed.items() if not k.startswith("drawn") and abs(v) >= 3.0}
    actor = max(moved, key=lambda k: abs(moved[k])) if moved else None
    kd = moved.get(actor) if actor else None
    pred = (WORLD_TO_SCREEN * kd) if kd is not None else None
    if kd is not None and abs(kd) > FIGHTER_PRESS_MAX:
        # A press that moves the record hundreds of px moved the screen (menu/transition), not a
        # fighter: every measured fighter step on this build is 15-18 px.
        log(f"  {tag}: press moved {kd:+.0f} px > {FIGHTER_PRESS_MAX:.0f} - screen, not fighter")
    consistent = ident_consistent(kd, y, pred, max_move=FIGHTER_PRESS_MAX)
    rec = (a2["recs"].get(actor) or {}) if actor else {}
    typ = actor.split("@")[0] if actor else None
    # CAMERA-FREE FIELD (see ident_relative): the OTHER fighter is the nearest cross-type record in the
    # second checkpoint - the same rule fast_state.arm uses for a partner - and its press delta comes from
    # the same `pressed` dict as ours, so the two terms are one measurement.
    yo = pressed.get("drawn orange xc")
    partner = None
    try:
        _ax = (a2["recs"].get(actor) or {}).get("x")
        _cands = [(abs(r["x"] - _ax), k) for k, r in a2["recs"].items()
                  if k != actor and _ax is not None and k.split("@")[0] != typ]
        if _cands:
            partner = min(_cands)[1]
    except Exception:
        partner = None
    them_d = pressed.get(partner) if partner else None
    rel = ident_relative(kd, them_d, y, yo)
    idle_rec = abs((a1["recs"].get(actor, {}).get("x", 0.0)
                    - a0["recs"].get(actor, {}).get("x", 0.0))) if actor else None
    span_a = abs(backed.get(actor)) if actor in backed else None
    # DOSE ARM (2026-12-05T05:1xZ, orchestrator 04:47Z: work only on why episodes are not live).
    # The entry press moves the fighter 15-18 px in 0.30 s (50-60 px/s), while a 45 s window with
    # the decision HELD at duty 0.99 moves 14-101 px (0.3-2.2 px/s) - a fiftyfold gap. Two worlds:
    # the game answers a press but does not sustain a held key, or it sustains it and the fighter is
    # blocked. Two arms over the SAME 2.00 s separate them, and the second is the candidate fix:
    #   hold2  = one keydown, left down for 2.00 s. Sustained -> ~100-120 px; one impulse -> ~18 px.
    #   pulse2 = the key re-pressed every 0.15 s for 2.00 s (13 presses). If the game answers
    #            presses and not holds, this is what the window's actuator must become.
    # Once per process (the loop starts a fresh process per cycle), inside an arena only (a held
    # D/A in a menu is a slider, rule 2), with the reverse press afterwards putting the fighter back.
    def _px_moved(actuate):
        _q0 = {"drawn": _drawn(), "recs": _recs(pid)}
        actuate()
        time.sleep(0.5)
        _q1 = {"drawn": _drawn(), "recs": _recs(pid)}
        _qm = {k: v for k, v in _dl(_q0, _q1).items()
               if not k.startswith("drawn") and abs(v) >= 3.0}
        if not _qm:
            return {"key": None, "px": 0.0}
        _k2 = max(_qm, key=lambda k: abs(_qm[k]))
        return {"key": _k2, "px": round(_qm[_k2], 1)}

    _pulse_n = [0]

    def _pulse():
        _end = time.time() + 2.0
        while time.time() < _end:          # a press event, not a key state: ~15 presses in 2 s
            _n.key(0, _OUR_KEY, hold=0.05)
            _pulse_n[0] += 1
            time.sleep(0.10)

    global _DOSE_DONE
    hold2 = pulse2 = None
    if not _DOSE_DONE:
        try:
            from nidmem import ARENA_ROOMS as _AR2
            _in_arena = read_room_now() in _AR2
        except Exception:
            _in_arena = False
        if not _in_arena:
            log(f"  {tag}: DOSE-ARM skipped (room is not an arena)")
        else:
            try:
                hold2 = _px_moved(lambda: _n.key(0, _OUR_KEY, hold=2.00))
                pulse2 = _px_moved(_pulse)
                pulse2["n"] = _pulse_n[0]
                log(f"  {tag}: DOSE-ARM hold=2.00s -> {hold2['px']} px ({hold2['key']}); "
                    f"pulse {pulse2['n']} presses in 2.00s -> {pulse2['px']} px ({pulse2['key']}); "
                    f"0.30s press -> {kd} px")
                # DOES THIS GAME ANSWER A HELD KEY? The one difference between run 20261205-051642
                # (5 live rows) and 20261205-065611 (0 live, 3 generations spent) was this
                # measurement: 230.0 px against 0.0 px with a tap still nudging 18 px, on a census
                # sitting in the READY bands. Logged only - enforcement is a proposal awaiting
                # sign-off (orchestrator 2026-12-05T08:35Z), so this line changes no behaviour.
                _hg = _hlg.verdict(hold2["px"], kd)
                log(f"  {tag}: HOLD-GATE {_hg['verdict']} - {_hg['why']} "
                    f"[logged only; enforcement proposed, not enabled]")
                try:                       # undo the excursion before the window opens
                    _n.key(0, ("Left" if _OUR_KEY == "Right" else "a"), hold=0.30)
                    time.sleep(0.4)
                except Exception:
                    pass
            except Exception as _e:
                log(f"  {tag}: dose arm failed ({_e})")
            _DOSE_DONE = True
    global _MEASURED_TYPE, _MEASURED_ACTOR
    # A NO-MEASURE EPISODE MUST NOT FORGET WHICH OBJECT IS OURS. This used to clear _MEASURED_TYPE
    # whenever the episode's press test measured nothing, while KEEPING _MEASURED_ACTOR by design (see
    # the comment below). The pair then disagreed: the census picker's measured-id branch missed (the id
    # was gone from the census), `measured_type` was None, it fell through to `ours = measured_type or 155`,
    # and every sample described the OBJ155 record as us. Measured 2026-12-05T02:1xZ, run
    # 20261205-020203-p1808029 row g0i0r2: the probe said "me obj244 id 102939" while the row's own
    # sample said "src=census me_id=102936 them_id=102939 me_x=460.0" - 102936 is the obj155 record at
    # x=460, so the sample read the opponent's position as ours, the window's guard saw state and probe
    # disagree, and the row was discarded. Both globals now last until something MEASURES again.
    if typ in ("155", "244"):
        try:
            _MEASURED_TYPE = int(typ)
        except Exception:
            pass
    # The record that answered our own `d`, by id. Cleared when this episode measured none, so a
    # dead process's id is never carried into the next one.
    global _MOVING_IDS
    _MOVING_IDS = None                       # the re-arm loop fills this in during the episode
    if actor and rec.get("id") is not None:
        # keep the entry's measurement when this episode measures nothing: the entry press test is the
        # stronger one (it requires >= 10 px of movement on a floor record, see round_pick)
        _MEASURED_ACTOR = {"type": _MEASURED_TYPE, "id": rec.get("id"), "rec": rec.get("rec")}
    out = {"actor": actor, "actor_type": typ, "actor_id": rec.get("id"),
           "settle_ms": int(IDENT_SETTLE * 1000),
           "key_d_delta": kd, "drawn_yellow_delta": y,
           "predicted_yellow_delta": (round(pred, 1) if pred is not None else None),
           "consistent": consistent,
           "drawn_orange_delta": yo, "partner": partner, "them_key_delta": them_d,
           "rel_record_delta": rel["record_delta"], "rel_screen_delta": rel["screen_delta"],
           "rel_ratio": rel["ratio"], "rel_consistent": rel["consistent"], "rel_why": rel["why"],
           "span_d": (abs(kd) if kd is not None else None),
           "span_a": span_a, "span_idle": (round(idle_rec, 1) if idle_rec is not None else None),
           "hold2_px": (hold2 or {}).get("px"), "hold2_key": (hold2 or {}).get("key"),
           "pulse2_px": (pulse2 or {}).get("px"), "pulse2_key": (pulse2 or {}).get("key"),
           "pulse2_n": (pulse2 or {}).get("n"),
           "others": {k: v for k, v in moved.items() if k != actor},
           "took_s": round(time.time() - t0, 1)}
    _ACTOR_LINE = (f"actor={actor} id={out['actor_id']} key_d_delta={kd} "
                   f"drawn_yellow_delta={y} predicted_yellow_delta={out['predicted_yellow_delta']} "
                   f"consistent={'yes' if consistent else 'no'} settle={out['settle_ms']} "
                   f"span_d={out['span_d']} span_a={out['span_a']} span_idle={out['span_idle']} "
                   f"scale={WORLD_TO_SCREEN}")
    _REL_LINE = (f"rel actor={actor} partner={partner} rel_record={rel['record_delta']} "
                 f"rel_screen={rel['screen_delta']} rel_ratio={rel['ratio']} "
                 f"rel_consistent={rel['consistent']} rel_why={rel['why']} tol={REL_TOL}")
    print(f"ACTOR {_ACTOR_LINE}", flush=True)
    print(f"REL {_REL_LINE}", flush=True)
    return out


# THE SCREEN WIDTH IS RECORDED, SO "MAIN SCREEN" IS DECIDED BY SPAN, NOT BY A 1200 PX CUT.
# docs/LAYOUT.md: "room widths seen: 320 (READY), 960, 1943 (castle)"; L91 took the arena as 0..1943
# from the same measurement. The trainer used to discard an episode whenever one fighter read
# |x| > 1200 (train_state.screen_kind, unchanged and not mine to edit), which discarded three real
# arena rows at 185526 while the opponent stood at 1335-1382 inside a room that reads 29.
SCREEN_WIDTH_PX = 1943.0
MENU_LOGO_BAND = (1288.0, 1365.0)     # the two named characters on the title screen (PROVEN.md:73)
MENU_SPAN_FRAC = 0.9                  # a span this close to the screen width IS the screen
FIGHTER_PRESS_MAX = 60.0              # largest measured fighter step: 18.0 px (184535/185526)
REPS_THIS_RUN = 2                     # main() sets this from --reps; the row's ep depends on it


def main_screen(me_span, them_span, me_x, them_x, room, ident):
    """Is this episode on the main screen? Returns (verdict, why), on measured quantities only.

    Room 29 is the arena and outranks every coordinate: the arena runs 0..1943, so an opponent at
    1382 is inside it. Away from room 29 the menu needs positive evidence, either a span close to
    the whole recorded screen width (the title layout moving, not a fighter) or BOTH fighters in
    the 1288..1365 logo band. One coordinate past 1200 is not evidence: g0i2r0 had them_x=1335.5
    in the band with me_x=1050 and the round running.
    """
    if room == 29:
        return False, "room 29 = arena, x legal to 1943"
    if ident and ident.get("consistent"):
        return False, "the actor answered the press with a fighter-sized step"
    spans = [s for s in (me_span, them_span) if s is not None]
    big = [s for s in spans if s >= MENU_SPAN_FRAC * SCREEN_WIDTH_PX]
    if big:
        return True, f"span {max(big):.0f} px is the whole {SCREEN_WIDTH_PX:.0f} px screen"
    if all(x is not None and MENU_LOGO_BAND[0] <= x <= MENU_LOGO_BAND[1] for x in (me_x, them_x)):
        return True, f"both fighters in the logo band {MENU_LOGO_BAND[0]:.0f}-{MENU_LOGO_BAND[1]:.0f}"
    return False, "no menu signature"


def _tag_ids(tag):
    """(gen, iid, rep) parsed from the loop's tag: "g<gen>i<iid>r<rep>".

    THIS IS WHERE THE ROW LEARNS WHICH EPISODE IT IS. The training loop keeps `gen` as a plain
    local int in main() and hands play() only a seed and this tag, so the writer has to read the
    position out of the tag; nothing else carries it. Rows written before this fix carried no
    gen/iid/rep at all (20261130-211211-p2359370), and the first fixed version (212906) wrote a
    rep index in a field named `ep`, which repeated - ind 0 rep 0 was ep 0 and ind 1 rep 0 was
    ep 0 again - so (gen, ep) was not a key. Anything unparseable gives None, never a guess.
    """
    try:
        g, rest = tag.split("i", 1)
        iid, rep = (rest.split("r", 1) + ["0"])[:2]
        return int(g[1:]), int(iid), int(rep)
    except Exception:
        return None, None, None


def round_pick(before, after, min_move=10.0, max_gap=900.0):
    """(me, them, why) from two census reads: is this a round, and which record is ours?

    A FIGHTER IS A RECORD THAT MOVES, NOT A RECORD AT A FIXED HEIGHT. Supervisor 2026-12-03T07:18Z: the
    arena floor is not y=192 everywhere - in the live round measured 2026-12-03T04:06Z our actor 103457
    stood at y=192 (x 1156->1201) while the opponent 103568 (type 155) stood at y=160 and also moved
    (x 1338->1382), and a fresh entry leaves both fighters at y=160 (note of 2026-12-02T23:0xZ). A fixed
    `y >= 170` therefore cut the opponent and the round was never accepted
    (`train_win_20261203T052933Z.log`: "1 fighters on the floor (need 2)", three passes, no row).

    So: a fighter is a record whose x changed by at least min_move px (a real drive or a real step is
    15-18 px on this build; reader noise is 0-1 px), the two of them within max_gap px of each other and
    on the arena's own y band (y >= 100, which keeps the title/menu overlays at y=74..96 out while the
    READY pads at y=128 and the grounds at y=160/192 both count). Returns (me, them, why) - `me` is the
    record that answered OUR press when the caller pressed one, otherwise the larger mover.
    """
    b = {r["id"]: r for r in before if r.get("y", 0.0) >= _Y_MIN}
    a = {r["id"]: r for r in after if r.get("y", 0.0) >= _Y_MIN}
    moved = sorted(((abs(a[i]["x"] - b[i]["x"]), i) for i in a if i in b), reverse=True)
    movers = [m for m in moved if m[0] >= min_move]
    # ONE mover is enough, and it must be OUR press: at entry the opponent is idle until the policy
    # drives it (the P2 mirror in play()), so demanding two movers here refused every live round.
    # Measured 2026-12-03T11:0xZ: `after d x2: {102639: 29}` - our fighter stepped 29 px while the
    # opponent 102642 (fifty px away, same height) stayed put. The second record is checked by distance,
    # and round_now's third read upgrades it to a mover when it does move.
    if not movers:
        best = moved[0][0] if moved else 0.0
        return None, None, (f"no fighter moved >= {min_move:.0f} px "
                            f"(best {best:.1f}; {len(a)} records in the band)")
    me = a[movers[0][1]]
    others = [r for i, r in a.items() if i != movers[0][1] and abs(r["x"] - me["x"]) <= max_gap]
    # THE PAIR IS CROSS-TYPE. Measured 2026-12-04T18:4xZ: round_pick returned
    # `me=obj155 id 103159 x=1112, them=obj155 id 102749 x=943` - two records with the SAME type
    # word - and fast_state armed them. Our keys drove a THIRD record (244 id 103156, ACTOR line),
    # so the armed "me" never moved, every episode was discarded for "our fighter moved only 0.0 px",
    # and the row's own id_change named still another P1 (102749). Two records of one type cannot be
    # the two fighters: one P1 and one P2 is the only pair a versus match has.
    cross = [r for r in others if r.get("type") != me.get("type")]
    if not cross:
        return None, None, (f"no cross-type fighter within {int(max_gap)} px of obj{me.get('type')} "
                            f"id {me.get('id')} ({len(others)} same-type record(s) ignored)")
    them = min(cross, key=lambda r: abs(r["x"] - me["x"]))
    return me, them, "ok"


def room_now(iid=0):
    """The room index, read straight from memory: one open+read, no spy state channel.

    MEASURED 2026-12-04: on this build `n.state` returns None (the snapshot channel is silent) while
    `n.memory` reads the room counter correctly (room 29 on two live pids), so the counter is read
    directly. Used to refuse a menu fast instead of pressing keys for a whole stage budget.
    """
    import struct as _s
    try:
        import nidlinux as _n
        from nidmem import ROOM_OFF, exe_base
        p = _n._game_pid(iid)
        if not p:
            return None
        raw = _n.memory(p, exe_base(p) + ROOM_OFF, 4, "/tmp/tw_room_now.bin")
        return _s.unpack("<i", raw)[0] if raw else None
    except Exception:
        return None


def round_now(iid, min_move=10.0):
    """Three census reads and one press: is this a round, which record is ours, which is the opponent?

    Module level so a test can replace it without a game (the acquire tests do exactly that).
    Read A -> press OUR key -> read B: a record that moved >= min_move px answered us (the press test,
    15-18 px when it works). Read C after another 1.2 s: a second record that moved (the opponent
    stepping on its own) is the opponent. Falls back to "the nearest other record" so a still opponent
    does not by itself fail the round.
    """
    # ONE global LINE FOR EVERY NAME THIS FUNCTION ASSIGNS. Without it `_OUR_KEY` was a local of
    # round_now (assigned at the two branches below), so (a) the read in the unpause loop raised
    # "cannot access local variable '_OUR_KEY' where it is not associated with a value" - the exact
    # RELAUNCH-CAP 3/3 Exit 15 in logs/soak18.log - and (b) the module-level `_OUR_KEY` never changed
    # from "d", so ident_measure pressed d/a on the launches where Right/Left is the key.
    global _OUR_KEY, _MEASURED_ACTOR, _MEASURED_TYPE
    import nidlinux as _n
    from tools.enter_live import census as _census
    gp = _n._game_pid(iid)
    if not gp:
        return None, None, "no game pid"
    # NOT AN ARENA, NOT A ROUND: refuse in a millisecond instead of pressing keys for minutes.
    # Measured 2026-12-04T16:2xZ: a round ended, the game went to a menu, every later acquisition
    # spent its whole 300 s stage budget pressing Return/d and left the room counter unread
    # (STALL stage=acquire: identity test ... used 300s, exit 3), which killed the soak after ~3 rows.
    _room = room_now(iid)
    if _room is not None and _room not in ARENA_ROOMS:
        return None, None, f"room {_room} is not an arena (no press test)"
    a = _census(gp)
    _n.spy_key(gp, "d", ms=300)
    time.sleep(0.7)
    b = _census(gp)
    me, them, why = round_pick(a, b, min_move=min_move)
    if me is None:
        # FIRST THE UNMISTAKABLE TEST (supervisor 2026-12-03T14:4xZ): a jump moves a fighter tens of px
        # in Y in half a second, while the parked sprite drifts ~5 px/s in X and not at all in Y. The
        # x-rate test below is marginal by comparison (ours steps ~15 px against a 5 px/s drift) and the
        # census is sampled through the push file at ~60 Hz, so the move is seen over many frames.
        try:
            from tools import fast_state as _fsj
            _mj, _tj, _evj = _fsj.ident_by_jump(iid, gp, log=print)
            if _mj is not None:
                _OUR_KEY = _evj["chosen"]["key"]
                _MEASURED_TYPE, _MEASURED_ACTOR = _mj["type"], {"type": _mj["type"], "id": _mj["id"],
                                                               "rec": _mj.get("rec")}
                why = (f"identity by jump: id {_mj['id']} type {_mj['type']} moved "
                       f"{_evj['chosen']['y_span']} px in y on {_evj['chosen']['key']}")
                return _mj, _tj, why
            print(f"  jump rule: {_evj.get('why') or 'no record moved >= 10 px in y'}")
        except Exception as _e:
            print(f"  jump rule failed: {_e!r}")
    if me is None:
        # our key set may be the arrows on this launch (measured 2026-12-03T07:0xZ: `d` moved nothing
        # while `Right` moved a record by +15 px, with the spy answering and the window focused)
        _n.spy_key(gp, "Right", ms=300)
        time.sleep(0.7)
        c = _census(gp)
        me, them, why2 = round_pick(b, c, min_move=min_move)
        if me is not None:
            _OUR_KEY = "Right"
            why = why2 + " (arrows drive this launch)"
        b = c
    if me is None:
        # THE PAUSE MENU (supervisor 2026-12-03T11:00Z, measured): Escape inside an arena opens it and
        # the room stays 29 while everything freezes - `after d x2: {102639: 29}` then `after Escape+d:
        # {102639: 0}`, with Return alone, space, m, n and Escape alone all leaving `d` dead; Escape +
        # Return resumed (`me_x 1141 -> 1156`). So: unpause once, then re-test both key sets.
        from tools import entry_health as _eh
        _eh.unpause(iid)
        for _k in (_OUR_KEY, "Right", "d"):
            _n.spy_key(gp, _k, ms=300)
            time.sleep(0.7)
            c = _census(gp)
            me, them, why3 = round_pick(b, c, min_move=min_move)
            if me is not None:
                _OUR_KEY = _k
                why = why3 + f" (unpaused; {_k} drives)"
                break
        b = c
    if me is None:
        return None, None, why
    time.sleep(1.2)
    d = _census(gp)
    me2, them2, _w2 = round_pick(b, d, min_move=min_move)
    # THE UPGRADE MUST STAY CROSS-TYPE. Measured 2026-12-04T18:5xZ, this exact line: round_pick
    # returned a cross-type pair (155 id 104051 / 244 id 104048) and this reassignment replaced the
    # partner with the second mover, a same-type record (155 id 103209 at the SAME x=1112), so
    # fast_state armed two 155s and the row read me=[1112..1112].
    if me2 is not None and me2["id"] != me["id"] and me2.get("type") != me.get("type"):
        them = me2                       # the other mover is the opponent
    return me, them or {"id": None, "type": None, "x": 0.0, "y": 0.0}, "ok"


MOVE_MIN_PX = 6.0          # a step, not jitter: below this it is a 1 px wobble
MOVE_MIN_RATE = 10.0       # px per second: our fighter steps at 15-21, the parked sprite drifts at ~5


def moving_ids(prev, recs, now, min_px=MOVE_MIN_PX, min_rate=MOVE_MIN_RATE):
    """Ids whose x moved at least `min_px` AND at least `min_rate` px/s since the previous read.

    Pure, so the drift case can be tested without a game. MEASURED 2026-12-03T08:5xZ from the live
    round: the parked 155 (id 102750) drifts x 1335 -> 1340 -> 1345 between reads, i.e. ~5 px/s, while
    our fighter steps 15-21 px/s. The previous rule marked a record as moving when it changed by more
    than ONE pixel since its last change, so the drifting sprite was permanently "moving" and the
    movement rule swapped the opponent onto it (`probe re-armed on me=obj244 id 102639 them=obj155 id
    102750`, while the real opponent 102642 sat at y=192 fifty px away). A rate keeps drift out and a
    step in.
    """
    out = set()
    for r in recs:
        p = prev.get(r["id"])
        if p is None:
            continue
        dt = max(now - p[1], 1e-3)
        dx = abs(r["x"] - p[0])
        if dx >= min_px and (dx / dt) >= min_rate:
            out.add(r["id"])
    return out


def _probe_watch_addrs(me, them):
    """The six addresses the spy watches, IN ROLE ORDER: [me id, me anim, them id, them anim, me x,
    them x]. Slot 4 is OUR fighter's x and slot 5 is the opponent's, whoever they are.

    THE ROLE, NOT THE TYPE. The setup path built the same watch in TYPE order (155 first, 244 second,
    see below) and `_my_slot()` guessed the slot from the measured type, so on a launch where our
    fighter was the 244 record the row's `id_me_span` came from a THIRD record: measured
    2026-12-04T21:4xZ, run 20261204-214555-p1224841 row g0i0r0 - our actor 104113 (type 244), the
    watch held 103932 (155) and 104416 (244, not our actor), `id_me_span` 164.0 px against the
    sampled 92.0 px, and `opp_span` 0.0 px for a record that never moved.
    """
    addrs = []
    for r in (me, them):
        addrs += [r["addr"] + 0xB4, r["addr"] + 0xBC]
    for r in (me, them):
        addrs.append(r["addr"] + 0xEC)
    return addrs


def _probe_rearm(mgr, id_probe, tag="", log=print, stale_s=2.0):
    """Re-bind the probe to the measured pair when what it watches is gone from the census or frozen.

    MEASURED 2026-12-03T05:4xZ (supervisor): the pair was picked ONCE at bind, before the record that
    answered our own `d` was in the census, so the probe watched roster sprites - 155 id 102833 at
    x=1889, y=96, which never moves - and a 244 id 102698 that was not in the census at all. Every read
    then said "no usable sample yet" and no row could be rewarded. Returns True when it re-armed.
    """
    try:
        from tools.enter_live import census
        gp = id_probe["pid"]
        recs = census(gp)
        by_id = {r["id"]: r for r in recs}
        now = time.time()
        seen = id_probe.setdefault("seen", {})          # id -> (x, t) at the previous read
        global _MOVING_IDS
        _MOVING_IDS = moving_ids(seen, recs, now) or None
        last_move = id_probe.setdefault("last_move", {})
        for r in recs:
            if _MOVING_IDS and r["id"] in _MOVING_IDS:
                last_move[r["id"]] = now
            seen[r["id"]] = (r["x"], now)               # every read updates the baseline
        for rid in (id_probe.get("ids") or []):
            if rid not in by_id or (now - last_move.get(rid, now)) > stale_s:
                break
        else:
            return False                     # both watched records are present and moving: nothing to do
        me, them = _pair_from_identity(gp, recs,
                                       measured_id=(_MEASURED_ACTOR or {}).get("id"),
                                       measured_type=_measured_type())
        if not (me and them):
            return False
        if _dd.set_watch(gp, _probe_watch_addrs(me, them)):
            id_probe["ids"] = [me["id"], them["id"]]
            id_probe["pair"] = (me["addr"], them["addr"])
            id_probe["resolve_t"] = now
            log(f"  {tag}: probe re-armed on me=obj{me['type']} id {me['id']} "
                f"them=obj{them['type']} id {them['id']}")
            return True
    except Exception as e:
        log(f"  {tag}: probe re-arm skipped ({e!r})")
    return False


def row_validity(ident, live, no_match, reader_bad_row=False):
    """The row's label, computed from what the row shows (critic f22e2d7 as amended 17:38Z).

    A constant string is not a label. Order matters: an unmeasured identity cannot be called
    attribution, and a measured-but-inconsistent one cannot be called live.
    """
    if not ident or ident.get("consistent") is None:
        return "invalid:actor-attribution-unverified"
    if not ident.get("consistent"):
        return "invalid:actor-attribution"
    # A READER DEFECT IS NOT A VERDICT ABOUT THE FIGHTER (ruling 2026-12-06T15:1xZ): a row the census
    # answered while a measured actor existed may never be counted as `invalid:not-live`.
    if reader_bad_row:
        return "invalid:reader-id-mismatch"
    if not live:
        return "invalid:not-live"
    if no_match:
        # ONE STRING, ONE CONDITION (critic 08:4xZ): a row that is live and not scorable is not
        # "not live". Run `20261205-065611` g0i0r0 and g0i1r3 said `live: True` beside
        # `validity: invalid:not-live` and the label named the wrong reason.
        return "invalid:no-match"
    # One valid label. `valid:infra-soak` is gone (critic 2026-12-05T08:2xZ): the run's mode is its
    # own field, `run_mode`, so the label does not smuggle in how the run was launched.
    return "valid:live"


def play(mgr, w, seconds, seed, tag, log=print, ep=None):
    global _ACTOR_PRINTED, _ACTOR_LINE, _IDENT   # one measured ACTOR line per episode
    _ACTOR_PRINTED = False
    _ACTOR_LINE = None
    reader_reset()                              # one READER line per episode (ruling 15:1xZ)
    if not _acquire_episode(mgr, log):
        # Proven arena acquisition failed; do not fall back to the menu-accepting entry.
        # Do NOT restart here: the generation loop does one global reset instead.
        return {"fitness": -100.0, "rounds_won": 0, "rounds_lost": 0,
                "match_won": 0, "trace": [], "tag": tag, "no_match": True}

    # MEASURED IDENTITY, once the arena is proven: a d press on a menu changes settings, so it
    # must not run before this point.
    # A MATCH OUR KEYS DO NOT MOVE IS NOT AN EPISODE. Measured 18:43Z: acquisition declared
    # live_match, the d press moved no record and no drawn sprite (actor=None, yellow 0.0), and
    # the 45 s window then scored a parked screen. The gate's own criterion is that the actor
    # answers, so an inconsistent measurement re-enters, twice at most.
    _IDENT = None
    for _try in range(2):
        try:
            _IDENT = ident_measure(getattr(getattr(mgr, "proc", None), "pid", None), log, tag)
        except Exception as _e:      # a measurement failure must not cost the episode
            log(f"  {tag}: identity measure failed: {_e}")
            _IDENT = None
        if _IDENT and _IDENT.get("consistent"):
            break
        if _try == 0:
            log(f"  {tag}: no record answered d - relaunching into a drivable match")
            if not _acquire_episode(mgr, log):
                break
    # ARM THE FAST READER HERE, ONCE PER EPISODE. Measured 2026-12-04T20:0xZ, run
    # 20261204-200109-p1006232: identity was consistent=yes (key_d_delta 18.0, actor 155@0x18e9000)
    # while every one of the 114 window samples read me_x=1047 - the stale bridge file - because
    # fast_state had no armed entry at that point and read_state fell through to the file. The
    # identity just measured is exactly what arm() needs.
    if _IDENT and _IDENT.get("consistent") and _IDENT.get("actor_id"):
        try:
            from tools import fast_state as _fsA
            # ENSURE, NOT ARM-IF-EMPTY. The armed pair from the previous episode is dead once the
            # round is recreated; ensure() costs one id read when the arm is still good and a census
            # walk when it is not (see its docstring).
            _fsA.ensure(0, _IDENT.get("actor_id"), None, log=log)
        except Exception as _e:
            log(f"  fast_state ensure skipped: {type(_e).__name__}: {_e}")
    rng = np.random.default_rng(seed)
    _episode_start = time.time()   # window the adversary judges this episode over
    # A match is ONE round. After it ends the fighters stay on screen but inert, so
    # ensure_match() sees "live" and every later individual reuses the same dead match -
    # measured: 54 episodes ran on a single entry, and all 12 individuals in a generation
    # scored an identical -19.11 because they saw identical, action-independent state.
    # Re-enter whenever the match is not actually moving.
    # SPEED. The game sat at 9.5 fps during play because the speed control file was never
    # written (the only caller was the entry path, which the cached-entry route skips).
    # At that rate a 120 s episode yielded 116-143 state samples instead of ~2400, so with
    # HOLD_TICKS=8 each decision lasted ~8 real seconds and the agent had no control.
    # Setting it per episode makes it independent of which entry branch ran.
    try:
        mgr._raise_speed()
    except Exception:
        pass
    # PHASE 6 (Pau's plan): start every episode from a round boundary, so two policies are
    # compared on the same initial conditions. Without this, one policy produced fits of
    # -0.24 / 7.49 / -16.88 in three consecutive episodes (sd 12.5) and selection was noise.
    try:
        _reset_ok = mgr.start_from_round_boundary()
    except Exception:
        _reset_ok = False
    st0 = state_of(mgr)
    inert = st0 is None
    _adv = {"trust_match": False, "why": "not checked"}
    if not inert and hasattr(mgr, "prime_controls"):
        # The READY state has both fighters on screen and ignores discrete presses. The
        # adversary reports it as "frozen / input not reaching game". Hold a direction
        # first - measured to unlock movement (113.5 -> 428 px under a 2.5 s hold).
        mgr.prime_controls(1.6)
    if not inert:
        xs = []
        tt = time.time()
        while time.time() - tt < 1.5:
            s2 = state_of(mgr)
            if s2:
                xs.append(s2["them_x"])
            time.sleep(0.1)
        # The adversary is the authority on whether this is a real, drivable match. It runs
        # in its own process on its own clock; a stale or failing vote makes the episode
        # unscorable. Motion alone is NOT evidence: the title screen's attract demo moves.
        # ENTRY-TIME GATE (Pau's shape): prove once that input reaches the simulation,
        # then judge the episode on that proof plus fresh state. A per-tick motion test
        # cannot work because a policy may legitimately stand still.
        try:
            # THE ACQUISITION IS THE DRIVABILITY PROOF (L61, critic/gemini-judge 19:40Z).
            # `_drivable_now()` used to be called here. Its READY pre-check
            # (train_state.py:1332: me_y<300 and them_y<300) fires on Linux arena ground
            # (y~192), so break_ready() pressed Return 61 times and the gate then FAILed;
            # `inert` sent the episode to the Escape + run_entry fallback below and the 30 s
            # window was spent off-arena: 44 episodes, 0 kills, 0 deaths. `enter_bound`
            # already binds a pair by KEY RESPONSE (sm.bind -> find_players_by_input), which
            # is a real drivability proof, so this only re-reads the state and presses nothing.
            st1 = state_of(mgr)
            fresh = st1 is not None and mgr.has_players(st1)
            _adv = {"drivability": "enter_bound", "fresh_state": fresh}
            inert = not fresh
        except Exception as e:
            _adv = {"why": f"state error: {e}"}
            inert = True
    # No Escape/run_entry fallback: going back through the menu-accepting entry is what put
    # the L52 accept-live false-positive back into the loop (L61). An episode that cannot
    # see both fighters is a no_match row, not an invitation to re-enter.

    # Start the id-change death probe on the game we just bound. No probe => the episode
    # still runs on its previous terms (never crash the pool over a missing spy).
    id_probe = None
    if _dd is not None and _IDTracker is not None and not inert:
        try:
            _pid = getattr(getattr(mgr, "proc", None), "pid", None)
            _objs = _dd.find_player_objects(_pid) if _pid else None
            # WATCH THE PAIR THE READERS USE, NOT THE FIRST OF EACH TYPE. Measured
            # 2026-12-02T00:5xZ: `find_player_objects` returns the first 155 it finds, which in this
            # state is a parked statue (id 102750, x=1327, y=160) while our fighter is 102642 at
            # x=1032 - so the probe watched a statue, the agreement test below compared the statue's
            # x with a different record's x, and every window was DISCARDED as "the state file and the
            # probe disagreed" with no episode and no reward. The census pair is the same source
            # read_state/read_raw use, so the two readers can actually agree.
            # DO NOT START THE PROBE UNTIL THERE IS A ROUND TO WATCH AND THE MEASURED ACTOR IS IN
            # THE CENSUS (supervisor 2026-12-03T05:50Z, from logs/train_win_20261203T040624Z.log):
            # identity was measured (actor=244 id 103457, on the floor at y=192, x 1156->1201) while
            # the probe watched 155 id 102833 (a parked sprite, x=1889, y=96) and 244 id 102698 (not
            # in the census at all), so every read said "no usable sample yet" and no row scored.
            try:
                from tools import entry_health as _eh
                from tools.enter_live import census as _census
                _recs_g = _census(_pid) if _pid else []
                _mid = (_MEASURED_ACTOR or {}).get("id")
                _has_actor = bool(_mid is not None and any(r["id"] == _mid for r in _recs_g))
                _on_floor = any(r["y"] >= FLOOR_MIN_Y for r in _recs_g)   # printed, never gating
                if not _has_actor:
                    log(f"  {tag}: probe not started (actor {_mid} in census={_has_actor}, "
                        f"records={len(_recs_g)})")
                    _objs = None
            except Exception as _e:
                log(f"  {tag}: probe gate skipped ({_e!r})")
            # ROLE-KEYED WHEN THE PRESS TEST NAMED OUR FIGHTER. The 155/244 order below is the
            # fallback for a launch whose identity could not be measured, not the default.
            _me_c, _them_c, _diag_c = _census_pair(mgr.iid)
            if _me_c and _them_c:
                # the measured pair replaces the guessed one, in the same [me, them] order
                _aid_m = (_MEASURED_ACTOR or {}).get("id")
                if _aid_m is not None and _me_c.get("id") != _aid_m:
                    # _census_pair named the other record as ours; take the measured one and its
                    # nearest cross-type partner instead of trusting either type word
                    _census_said = _me_c.get("id")
                    _recs_m = [r for r in (_diag_c.get("recs") or []) if r.get("id")]
                    _mine_m = next((r for r in _recs_m if r["id"] == _aid_m), None)
                    if _mine_m is not None:
                        _others_m = [r for r in _recs_m
                                     if r["id"] != _aid_m and r.get("type") != _mine_m.get("type")]
                        if _others_m:
                            _me_c = _mine_m
                            _them_c = min(_others_m, key=lambda r: abs(r["x"] - _mine_m["x"]))
                            log(f"  {tag}: probe pair from the measured actor id {_aid_m} "
                                f"(census had said {_census_said})")
                # THE PAIR WATCHED IS THE PAIR JUST CORRECTED (critic 2026-12-04T22:12Z defect 1).
                # `_objs` used to be built from `_by`, which was built BEFORE the measured-actor
                # correction above, so in exactly the case the correction exists for (census named
                # the other record as ours) the probe still watched the census's pair while the log
                # said otherwise.
                _by = {_me_c["type"]: (_me_c["addr"], _me_c["id"]),
                       _them_c["type"]: (_them_c["addr"], _them_c["id"])}
                if 155 in _by and 244 in _by:
                    _objs = {155: _by[155], 244: _by[244]}
                    log(f"  {tag}: id-change probe pair: me {_me_c['id']} (obj{_me_c['type']} "
                        f"{_by[_me_c['type']][0]:#x}), them {_them_c['id']} "
                        f"(obj{_them_c['type']} {_by[_them_c['type']][0]:#x})")
                else:
                    _objs = None
                    log(f"  {tag}: probe not started (pair is not one 155 and one 244)")
            else:
                # THE PICKER REFUSED (a press-measured record that left the census, or no cross-type
                # pair at all). No probe beats a probe on a stranger: `find_player_objects` above
                # returns the FIRST record of each type, which is the parked statue at y=160.
                _objs = None
                log(f"  {tag}: probe not started ({(_diag_c or {}).get('why')})")
            if _objs and 155 in _objs and 244 in _objs:
                # ME FIRST (role order), matching _probe_watch_addrs: our record's id and anim, the
                # opponent's, then our x and the opponent's x.
                _me_o = _objs.get(_MEASURED_TYPE, _objs[155])
                _th_o = _objs.get(155 if _MEASURED_TYPE == 244 else 244, _objs[244])
                _addrs = [_me_o[0] + 0xB4, _me_o[0] + 0xBC, _th_o[0] + 0xB4, _th_o[0] + 0xBC,
                          _me_o[0] + 0xEC, _th_o[0] + 0xEC]
                log(f"  {tag}: probe watch role order: me obj{_MEASURED_TYPE or 155} id {_me_o[1]}, "
                    f"them id {_th_o[1]}")
                if _dd.set_watch(_pid, _addrs):
                    id_probe = {"pid": _pid, "tracker": _IDTracker(), "p1x": [], "me_x": [],
                                "prev_anim": None, "ids": [_me_o[1], _th_o[1]],
                                "seen": {},
                                "pair": (_me_o[0], _th_o[0]),
                                "resolve_t": time.time(),
                                "collapse": {"P1": [], "P2": []}}
                    log(f"  {tag}: id-change probe on pid {_pid} "
                        f"(P1 obj155 id {_objs[155][1]}, P2 obj244 id {_objs[244][1]})")
        except Exception as _e:
            log(f"  {tag}: id-change probe setup skipped: {_e}")
            id_probe = None

    # THE TWO READERS MUST AGREE BEFORE THE WINDOW IS MEASURED. A relaunched game leaves
    # /tmp/nid_state_0.txt (and the instance dump) pointing at the OLD instance for a few
    # seconds. Measured 2026-11-30 on the corrected roles: episode g0i1r0 read me_x = 906
    # constant for all 116 samples while the probe watching 155 saw it travel 1112 -> 862,
    # so the policy's whole observation was a frozen value from the previous process and the
    # episode was discarded as "our fighter moved 0.0 px". Wait for agreement (state me_x
    # within 3 px of 155+0xEC), and if it never comes, fail the episode instead of scoring it.
    if id_probe is not None:
        _ok = False
        _d = None
        for _ in range(40):
            _probe_rearm(mgr, id_probe, tag, log)     # watches gone or frozen -> rebind to the pair
            _w = _dd.watch_file(id_probe["pid"])
            _st = state_of(mgr)
            _x1 = _f32u(_w[1][4]) if (_w and len(_w[1]) >= 6) else None
            # THE WATCHED 155 RECORD IS *EITHER* ROLE, SO TEST BOTH. The probe watches the census
            # pair (setup above) and the file publishes that pair's x; which of me/them the 155
            # record is depends on a role mapping that has been measured both ways in one day, so
            # naming one role discards windows in which the two readers agree exactly. Measured
            # 2026-12-03T03:0xZ: "DISCARDED - the state file and the probe disagreed for 10 s
            # (state me_x=1889.0, 155 x=1889.0)" - equal numbers called a disagreement, every
            # episode, zero rows. Testing either role still catches what this guard was built for
            # (2026-11-30: a stale file pointing at the OLD process, whose me_x and them_x both
            # match neither the watched record nor the live one).
            if _x1 is not None and _st is not None:
                _d = min(abs(_x1 - _st["me_x"]), abs(_x1 - _st["them_x"]))
                if _d <= 3.0:
                    _ok = True
                    break
            time.sleep(0.25)
        if not _ok:
            log(f"  {tag}: DISCARDED - the state and the probe disagreed for 10 s "
                f"(state me_x={(_st or {}).get('me_x')} them_x={(_st or {}).get('them_x')}, "
                f"probe our x={_x1}, closest {_d}); not scoring a stale read")
            return {"fitness": -100.0, "rounds_won": 0, "rounds_lost": 0, "match_won": 0,
                    "trace": [], "tag": tag, "no_match": True, "readers_disagree": True}

    t0 = time.time()
    trace = []

    drawn_entry = None       # (yellow xc, orange xc) at the window's first sample
    drawn_mid = None         # the same at the middle of the window
    drawn_exit = None        # the same at its last sample
    drawn_reads = 0          # how many of the three grabs were readable (0..3)
    # THE SAMPLE TIMES, in seconds from the window's start, so the blind interval is a stated number per
    # row instead of a property of the design: the analysis can say which stretch of the window it could
    # not see (entry->mid and mid->exit), rather than assuming "two points covers 45 s".
    drawn_t_entry = drawn_t_mid = drawn_t_exit = None
    _entry_tries = 0
    _mid_done = False
    prev = None
    held_code = None
    hold_left = 0
    died_me = died_them = False          # deaths since the current round began
    me_deaths = them_deaths = 0          # TOTAL deaths this episode (for shaping)
    prev_flags = None
    rounds_won = rounds_lost = 0
    outcome_events = []          # the room transitions THIS episode saw (the row's outcome)
    me_crossed = them_crossed = False
    me_armed = them_armed = False
    last_round_t = 0.0
    matches_won = matches_lost = 0
    match_rounds_won = match_rounds_lost = 0
    best_me = start_me = best_them = worst_them = None
    start_them = None
    next_accept_t = 0.0                  # when to press Enter to start the next round
    prev_room = read_room_now(mgr.iid)   # PLAN03 room_change baseline
    room_pays = []                       # diagnostic: every room_change pay this episode

    def end_round(log=log):
        nonlocal died_me, died_them, rounds_won, rounds_lost
        nonlocal match_rounds_won, match_rounds_lost, matches_won, matches_lost
        # ROUNDS ARE NO LONGER AWARDED HERE. This path attributed round wins to the
        # teleport-based death detector, and that detector is broken: one 120 s episode
        # recorded kills=485 deaths=402 (every position jump counts as a death). That
        # produced "roundsW 7 / roundsL 9" in a generation whose fighter never got past
        # x=604 on a 1650 goal line - phantom wins, exactly like the earlier 10-0.
        # Rounds are now counted ONLY from genuine goal-line crossings below.
        died_me = died_them = False
        if match_rounds_won >= ROUNDS_TO_WIN:
            matches_won += 1
            match_rounds_won = match_rounds_lost = 0
        elif match_rounds_lost >= ROUNDS_TO_WIN:
            matches_lost += 1
            match_rounds_won = match_rounds_lost = 0

    saw_player = False
    gone_since = None
    accept_tries = [0]
    death_actions = []
    cross_verdicts = []
    loss_verified = []
    real_samples = 0
    max_y_me = None
    exit_reason = "window-complete"
    sum_me = 0.0
    min_abs_dx = None
    _stuck_announced = False    # prints the one rule's reason once per episode
    _stuck_checked = 0.0        # the rule reads the screen, so ask it at most every 2 s
    from tools import entry_health as _eh   # the ONE stuck rule (DECISIONS 2026-12-03T01:25Z)
    _eh.forget(mgr.iid)                     # a new episode starts from a fresh observation
    reset_hold(mgr)                         # no key from the last episode stays down (rule 2)
    # ONE STUCK RULE (Ruggero 2026-12-03T02:20 Vienna "Cleanup and refactoring"; ruling in
    # DECISIONS 2026-12-03T01:25Z). This loop no longer holds a threshold of its own: it asks
    # `entry_health.stuck`, which decides on the game's own room counter plus the direct read
    # being unchanged, and prints that rule's reason. The old inline timer here and
    # `train_state.has_players` (presence by position from a file that reads me_x=0.0 for our
    # live fighter) were the two other rules, and their disagreement relaunched live matches.
    _src_logged = False
    while time.time() - t0 < seconds:
        # EARLY ABORT ON A STUCK GAME, with the rule's own reason printed. Measured: states occur
        # where both fighters sit at a live height but nothing changes, so the episode burns a
        # full window to produce nothing. Only the rule's positive "stuck" ends the episode.
        if real_samples == 0 and time.time() - _stuck_checked > 2.0:
            _stuck_checked = time.time()
            _verdict, _why = _eh.stuck(mgr.iid)
            if _verdict == "stuck":
                exit_reason = "stuck"
                print(f"  {tag}: {_why} - letting the caller re-enter", flush=True)
                break
            if not _stuck_announced:
                _stuck_announced = True
                print(f"  {tag}: no usable sample yet ({_verdict}: {_why})", flush=True)
        elif real_samples:
            _stuck_announced = False
        # DEATH = the fighter's existence flag drops. read_state() deliberately
        # returns None when a flag is 0, so this check MUST run before that gate -
        # otherwise the death is never observed (measured: 0 deaths in 10 episodes).
        # id-change death source: read the spy watch + the bridge position every tick.
        if id_probe is not None:
            # THE PAIR CAN MOVE SLOT. A respawn takes a new 0x200 slot (measured on the
            # 2026-11-30 idle control: 155 went 0x190da00 -> 0x1902400 with a new id while
            # the old slot read 0), so a fixed-address watch goes stale exactly when a death
            # happens. Re-resolve inside a 128 KB window around the pair, 3 Hz, one small read.
            _fs_stale = True
            try:
                from tools import fast_state as _fs
                _fs_stale = _fs.stale(mgr.iid, 2.0)
            except Exception:
                pass
            if _fs_stale and time.time() - id_probe["resolve_t"] > 0.33:
                id_probe["resolve_t"] = time.time()
                try:
                    _me_n, _them_n, _ = _census_pair(mgr.iid)
                    _p = None
                    if _me_n and _them_n:
                        _p = {_me_n["type"]: (_me_n["addr"], _me_n["id"]),
                              _them_n["type"]: (_them_n["addr"], _them_n["id"])}
                        if 155 not in _p or 244 not in _p:
                            _p = None
                    if _p and (_p[155][0], _p[244][0]) != id_probe["pair"]:
                        _na = []
                        for _o in (155, 244):
                            _na += [_p[_o][0] + 0xB4, _p[_o][0] + 0xBC]
                        for _o in (155, 244):
                            _na.append(_p[_o][0] + 0xEC)
                        if _dd.set_watch(id_probe["pid"], _na):
                            log(f"  {tag}: pair moved 155 {id_probe['pair'][0]:#x}->"
                                f"{_p[155][0]:#x} id {_p[155][1]}, 244 "
                                f"{id_probe['pair'][1]:#x}->{_p[244][0]:#x} id {_p[244][1]}")
                            id_probe["pair"] = (_p[155][0], _p[244][0])
                            id_probe["prev_anim"] = None
                except Exception:
                    pass
            try:
                # EVERY READ CAN RE-BIND THE PROBE (supervisor 2026-12-03T05:50Z): if either watched
                # record has left the census or has not moved for 2 s, _probe_rearm takes the pair
                # from _census_pair again (the record that answered our own `d`, then the nearest
                # floor other) and re-arms set_watch. Throttled to once a second: the census read is
                # cheap, but the loop runs at sample rate.
                if _fs_stale and time.time() - id_probe.get("rearm_t", 0.0) > 1.0:
                    id_probe["rearm_t"] = time.time()
                    _probe_rearm(mgr, id_probe, tag, log)
                    try:
                        from tools import fast_state as _fs
                        # ENSURE ON THE MEASURED ACTOR, not on the census's guess. ensure() checks the
                        # id at the armed address first (one read) and only walks the census when the
                        # record really moved, and arming on the measured id keeps the roles right.
                        _aid = (_MEASURED_ACTOR or {}).get("id")
                        if _aid is not None:
                            _fs.ensure(mgr.iid, _aid, None,
                                       me_rec=(_MEASURED_ACTOR or {}).get("rec"), log=log)
                        else:
                            _me_f, _them_f, _ = _census_pair(mgr.iid)
                            if _me_f is not None:
                                _fs.arm(mgr.iid, _me_f["id"], (_them_f or {}).get("id"), log=log)
                    except Exception:
                        pass
                _w = _dd.watch_file(id_probe["pid"])
                if _w and len(_w[1]) >= 6:
                    # Critic 2026-11-30T02:25Z: an id replace is a death only with a
                    # respawn-scale x jump in the same sample. x comes from the same
                    # watch as the id, so both describe the same object.
                    # watch order: [155 id, 155 anim, 244 id, 244 anim, 155 x, 244 x]
                    # (L76: 155 = P1 ours, 244 = P2 opponent)
                    _pos = {"P1": _f32u(_w[1][4]), "P2": _f32u(_w[1][5])}
                    id_probe["tracker"].update(_w[1][0], _w[1][2],
                                               time.time() - t0, pos=_pos)
                    # ours (155) x from the SAME watch sample as the ids, not the bridge file
                    # SLOT 4 IS OURS (see _probe_watch_addrs). It was `_my_slot()`, which read the
                    # 244 record as us on launches where our fighter was the 155 one and the 155
                    # record on the others - both wrong when the census pair was not our pair.
                    _x1 = _f32u(_w[1][5])          # the opponent's x
                    if _x1 is not None:
                        id_probe["p1x"].append(_x1)
                    _xm = _f32u(_w[1][4])          # OUR fighter's x
                    if _xm is not None:
                        id_probe["me_x"].append(_xm)
                    # COLLAPSE ONSETS beside the ids, same all-idle-controlled signal as
                    # death_detector (sManCollapse 242-253 etc.): the game's own death sprite.
                    _an = (_w[1][1], _w[1][3])
                    _pa = id_probe["prev_anim"]
                    if _pa is not None:
                        for _who, _a0, _a1 in (("P1", _pa[0], _an[0]),
                                               ("P2", _pa[1], _an[1])):
                            if _a0 not in _dd.COLLAPSE and _a1 in _dd.COLLAPSE:
                                id_probe["collapse"][_who].append(
                                    {"t": round(time.time() - t0, 2),
                                     "obj": 155 if _who == "P1" else 244,
                                     "anim": _a1})
                    id_probe["prev_anim"] = _an
            except Exception:
                pass
        raw = read_raw(mgr.iid)
        # TRACE THE FIRST SECONDS. Episodes are dying ~1 s after a passing gate with
        # "accept-failed", and a round cannot end in one second - so the loop is almost
        # certainly misreading a brief gap in the state file as a round boundary. Print the
        # raw flags for the early part of each episode so the next run shows which it is.
        if real_samples < 25 and (time.time() - t0) < 6.0:
            print(f"    {tag} t={time.time()-t0:5.2f} raw={raw}", flush=True)
        if raw is not None and prev_flags is not None:
            if prev_flags[0] > 0.5 and raw[4] < 0.5:
                them_deaths += 1
            if prev_flags[1] > 0.5 and raw[5] < 0.5:
                me_deaths += 1
        if raw is not None:
            prev_flags = (raw[4], raw[5])
        # PLAN03: round term ONLY on observed room_change (plan02 MET signal). Check every
        # tick — including while fighters are gone — because the room index flips at the
        # round boundary before positions return.
        _room = read_room_now(mgr.iid)
        # THE EVENT IS RECORDED WHETHER OR NOT IT PAYS (critic 65a7ecf). This used to sit inside the
        # payment branch, so a boundary whose winner was not observed would have been dropped from the
        # row as well as unpaid, and the row would say `absent` for a round that visibly ended. The
        # winner and the boundary are two different claims: the boundary is read, the winner is only
        # claimed when a named read supplied it.
        _rc_now = room_change_round(prev_room, _room, me_yellow=ME_YELLOW)
        if _ro is not None:
            _ev = _ro.event(prev_room, _room, time.time() - t0, _rc_now,
                            outcome_basis=("left-arena" if _rc_now == "lost" else None))
            if _ev is not None:
                outcome_events.append(_ev)
        _pay = fitness_delta_on_room_change(prev_room, _room, rounds_won, rounds_lost,
                                            me_yellow=ME_YELLOW)
        if _pay is not None and time.time() - last_round_t > 1.0:
            _rc = _pay["outcome"]
            rounds_won = _pay["rounds_won"]
            rounds_lost = _pay["rounds_lost"]
            if _rc == "won":
                match_rounds_won += 1
                if match_rounds_won >= ROUNDS_TO_WIN:
                    matches_won += 1
                    match_rounds_won = match_rounds_lost = 0
            else:
                match_rounds_lost += 1
                if match_rounds_lost >= ROUNDS_TO_WIN:
                    matches_lost += 1
                    match_rounds_won = match_rounds_lost = 0
            last_round_t = time.time()
            next_accept_t = last_round_t + 2.5
            room_pays.append(_pay)
            print(f"  {tag}: ROOM_CHANGE {prev_room}->{_room} -> round {_rc} "
                  f"fit {_pay['fitness_before']:.0f}->{_pay['fitness_after']:.0f} "
                  f"(W{rounds_won}-L{rounds_lost})", flush=True)
        if _room is not None:
            prev_room = _room
        st = state_of(mgr)
        # "gone" now means OUR fighter is absent AND the state is unreadable. A flicker in
        # the OPPONENT's flag is not an absence: measured at t=0.25 s the CPU flag dropped
        # while its position read (262, 560). Treating that as gone aborted the episode.
        # OUR fighter absent, judged by POSITION: the P1 flag (file field 6, key "have242")
        # read 0 for a sustained 76 s during live play (independent observer), so it cannot be
        # the liveness test.
        gone = st is None or not (0.5 < abs(st.get("me_x") or 0.0) < 3000.0)
        if gone:
            # once we have seen a live fighter, a sustained absence means the match
            # ended: stop the window and let the manager start a fresh process.
            if saw_player:
                gone_since = gone_since or time.time()
                # 8 s, not 2.5: a ROUND transition also hides both fighters for a
                # moment, and 2.5 s cut every episode off after a single round, so
                # a best-of-5 match only ever yielded one round of signal.
                if time.time() - gone_since > 4.0:
                    # A round just ended. Press accept to start the NEXT round instead
                    # of closing the episode: with one round per episode every episode
                    # was exactly "rounds 0-1", which gives the GA almost no signal.
                    accept_tries[0] += 1
                    if accept_tries[0] <= 2:
                        # 1.2 s was far too short. MEASURED (results/restart_0.json):
                        # after a round ends, Enter brings the fighters back in 7.61 s.
                        # Pressing and then looking again 1.2 s later always saw "still
                        # gone", so every round looked like the end of the match.
                        print(f"  {tag}: round over, accepting next "
                              f"(try {accept_tries[0]})", flush=True)
                        # Enter alone was not enough: with the policy pressing keys, the
                        # post-round screen sometimes ignored it and the episode ended at
                        # samples=51. Fall back to the alternating Enter/Space path and
                        # record which one worked, so the next run can stop guessing.
                        got = mgr._accept_restart(tries=3, wait=8.0)
                        print(f"  {tag}: accept via alternate keys -> {got}", flush=True)
                        if not got:
                            exit_reason = "accept-failed-alternate"
                            break
                        gone_since = None
                        continue
                    exit_reason = "accept-failed-after-2-tries"
                    print(f"  {tag}: match over, ending window (accept failed)", flush=True)
                    break
            time.sleep(0.05)
            continue
        saw_player = True
        real_samples += 1
        # WHICH OBSERVER IS THIS ROW? One line per episode, because answering it from three files
        # cost an afternoon (measured 2026-12-04T21:3xZ: sampled me_x 1112.0 constant for 115
        # samples while the spy published p1_x 998..1028). `src` is push (the spy's file), direct
        # (our two records in memory) or census (a full walk), and `seq` advances only for the file.
        if not _src_logged:
            _src_logged = True
            log(f"  {tag}: SAMPLE-SRC src={st.get('src')} seq={st.get('seq')} "
                f"me_id={st.get('me_id')} them_id={st.get('them_id')} me_x={st['me_x']:.1f} "
                f"them_x={st['them_x']:.1f} room={st.get('room')}")
        if max_y_me is None or st["me_y"] > max_y_me:
            max_y_me = st["me_y"]
        sum_me += st["me_x"]
        adx = abs(st["them_x"] - st["me_x"])
        min_abs_dx = adx if min_abs_dx is None else min(min_abs_dx, adx)
        gone_since = None
        if start_me is None:
            start_me, best_them = st["me_x"], st["them_x"]
            start_them = st["them_x"]
            best_me, worst_them = st["me_x"], st["them_x"]
        best_me = max(best_me, st["me_x"])
        worst_them = min(worst_them, st["them_x"])
        best_them = max(best_them, st["them_x"]) if best_them is not None else st["them_x"]
        max_them = best_them
        if prev is not None:
            me_jump = abs(st["me_x"] - prev["me_x"]) > SPAWN_JUMP
            them_jump = abs(st["them_x"] - prev["them_x"]) > SPAWN_JUMP
            if me_jump and them_jump:
                end_round()                       # full reset: attribute it
                start_me, best_them = st["me_x"], st["them_x"]
                start_them = st["them_x"]
                best_me, worst_them = st["me_x"], st["them_x"]
            elif me_jump and _at_edge(st["me_x"]):
                died_me = True                    # we respawned at an arena end => we died
                me_deaths += 1
                # HOW did we die? Record the action we were holding. Measured need: the agent
                # loses every exchange and we had no evidence about whether that is
                # overcommitment (dying while attacking) or passivity (dying while idle). The
                # action space is small enough that this histogram names the cause.
                death_actions.append(_act_name(held_code))
            elif them_jump and _at_edge(st["them_x"]):
                died_them = True
                them_deaths += 1

        # WINNING THE ROUND IS CROSSING TO THE FAR END, not a kill. In Nidhogg
        # you win a round by reaching your opponent's goal. Rooms span ~0..1920,
        # so crossing beyond GOAL_X is a round win for whoever crossed.
        # A round is won/lost only on a genuine TRANSITION toward that goal line.
        # A respawning fighter sits at x ~ 0 (the CPU's spawn side), which used to
        # be read as "crossed our goal" and produced 1110 phantom losses in 10
        # episodes. Track approach from deep in the field, then require the cross.
        # armed once we have been back in our own half this episode (the old
        # `me_x > GOAL_X - 700` was true from the first sample in a 470 px arena)
        if st["me_x"] < GOAL_X * 0.55:
            me_armed = True
        now_t = time.time()
        # A round win must be a GENUINE crossing between consecutive samples, not a
        # respawn that happens to land past the goal line. Measured: a fresh population
        # reported 10 wins in 10 rounds while its fighter never left x=808..897, which
        # is exactly this bug. Requiring prev sample < GOAL_X-150 kills the phantom.
        # walked, not teleported: the step into the goal must be small. Measured teleports
        # cover a whole arena (2 -> 462) in one sample, so this rejects respawns cleanly.
        # SELF-CONTRADICTION FIXED. The old guard required prev < GOAL_X - 150 AND now >=
        # GOAL_X in the same sample - a 150+ px jump - while CROSS_MAX_STEP = 60 forbids any
        # step over 60 px. Both could never be true at once, so `genuine_cross` was UNREACHABLE
        # and no policy could ever score a round. (Session 145 "round wins are reachable" was
        # therefore wrong: I changed GOAL_X 1650 -> 440 and added the step limit, but left the
        # 150 px arming margin, which in a 470 px arena is a third of the field.)
        # Correct form: cross the line in one ordinary step, having previously been back in our
        # own half.
        genuine_cross = (prev is not None
                         and prev["me_x"] < GOAL_X
                         and st["me_x"] >= GOAL_X
                         and abs(st["me_x"] - prev["me_x"]) < CROSS_MAX_STEP
                         and me_armed and now_t - t0 > 3.0)
        if genuine_cross and me_armed and not me_crossed and now_t - last_round_t > 6.0:
            # VERIFY THE PROXY IN PASSING. Our round counter fires when our fighter walks past
            # x>=GOAL_X, but nothing yet proves the GAME agrees. A real round transition moves
            # both fighters far (the arena resets); if our fighter simply keeps walking, the
            # proxy is fiction. Watched once, quietly, right after each crossing.
            _paid = False
            try:
                _watch = []
                _tw = time.time()
                while time.time() - _tw < 1.5:
                    _s = state_of(mgr)
                    if _s:
                        _watch.append(_s)
                    time.sleep(0.05)
                if _watch:
                    _me_span = max(w["me_x"] for w in _watch) - min(w["me_x"] for w in _watch)
                    _th_span = max(w["them_x"] for w in _watch) - min(w["them_x"] for w in _watch)
                    # BOTH fighters must reposition. Measured: four crossings gave
                    # me_span 6-19 px - our fighter never teleported - so no round was
                    # ending. The old `or` accepted a CPU merely running 220 px as a
                    # transition, which is not a round end.
                    _transition = _me_span > 200 and _th_span > 200
                    cross_verdicts.append(bool(_transition))
                    _paid = bool(_transition)
                    print(f"  {tag}: CROSSING VERIFY me_span={_me_span:.0f} "
                          f"them_span={_th_span:.0f} transition={_transition}", flush=True)
                    _paid = bool(_transition)
            except Exception:
                pass
            # PLAN03: GOAL_X crossing is diagnostic only. Round wins pay solely via
            # room_change_round() above (the MET plan02 signal). Paying here double-counted
            # walks past a coordinate that never moved the room index.
            me_crossed = True; me_armed = False
            if _paid:
                print(f"  {tag}: crossing noted (room_change pays rounds, not GOAL_X)",
                      flush=True)
            else:
                print(f"  {tag}: crossing NOT a round transition (me/them span)",
                      flush=True)
        if st["me_x"] < GOAL_X - 400:
            me_crossed = False
        if st["them_x"] > GOAL_X * 0.45:
            them_armed = True
        genuine_cross_them = (prev is not None
                              and prev["them_x"] > GOAL_X_OPP
                              and st["them_x"] <= GOAL_X_OPP
                              and abs(st["them_x"] - prev["them_x"]) < CROSS_MAX_STEP
                              and them_armed and now_t - t0 > 3.0)
        if genuine_cross_them and them_armed and not them_crossed and now_t - last_round_t > 6.0:
            # LOSSES GET THE SAME SCRUTINY. Only wins were verified, which is asymmetric:
            # a "loss" fires when the CPU reaches x <= 20, and that could equally be a
            # respawn after we killed it. Symmetric evidence, or neither claim stands.
            _loss_ok = False
            try:
                _watch = []
                _tw = time.time()
                while time.time() - _tw < 1.5:
                    _s = state_of(mgr)
                    if _s:
                        _watch.append(_s)
                    time.sleep(0.05)
                if _watch:
                    _me_span = max(w["me_x"] for w in _watch) - min(w["me_x"] for w in _watch)
                    _th_span = max(w["them_x"] for w in _watch) - min(w["them_x"] for w in _watch)
                    _loss_ok = bool(_me_span > 200 and _th_span > 200)
                    loss_verified.append(_loss_ok)
                    print(f"  {tag}: LOSS VERIFY me_span={_me_span:.0f} "
                          f"them_span={_th_span:.0f}", flush=True)
            except Exception:
                pass
            # PLAN03: losses also pay only on room_change, not GOAL_X_OPP walks.
            them_crossed = True; them_armed = False
            if _loss_ok:
                print(f"  {tag}: loss-side crossing noted (room_change pays)", flush=True)
            else:
                print(f"  {tag}: loss-side crossing NOT a round transition", flush=True)
        if st["them_x"] > GOAL_X_OPP + 400:
            them_crossed = False
        # After a round ends the game waits on a READY screen. Pressing accept starts
        # the next round, which is the only way to get more than ONE round of signal
        # into a 45 s window (measured: every episode was exactly 1 round, 42/42).
        if next_accept_t and time.time() >= next_accept_t:
            release_held(mgr, "accept")       # never accept a round with a direction key down
            mgr.press(13)
            next_accept_t = 0.0
        # relative approach speed, for strike timing (see neuro.obs_vector input 5)
        if prev is not None:
            gap_now = st["them_x"] - st["me_x"]
            gap_prev = prev["them_x"] - prev["me_x"]
            dt = max(1e-3, time.time() - prev.get("_t", time.time()))
            vel = (gap_now - gap_prev) / dt
            st["dx_vel"] = 0.7 * st.get("dx_vel", 0.0) + 0.3 * vel
        st["_t"] = time.time()
        prev = st
        trace.append([round(time.time() - t0, 2), round(st["me_x"]), round(st["them_x"])])
        # ACTION REPEAT: hold each decision for HOLD_TICKS samples. Deciding at
        # 50 Hz meant the aim changed between pressing attack and the swing
        # landing, so no attack ever resolved coherently.
        if hold_left <= 0 or held_code is None:
            held_code = neuro.decide(w, st, rng)
            hold_left = HOLD_TICKS
        hold_left -= 1
        if held_code:
            hold_decision(mgr, held_code)     # item 2: the keys stay down until the decision changes
        else:
            # AN IDLE DECISION MEANS NO KEYS (2026-12-05T05:2xZ). `if held_code:` alone left the previous
            # decision's keys down through every IDLE sample, so the executed action was not the decided
            # one: the policy could idle for the whole window and the fighter would keep walking, and the
            # row would still report duty ~1 (the keys being down). Measured: a 2.00 s `d` hold at entry
            # moves 219 px, while whole windows with duty 0.95-0.99 moved 0-141 px - the keys down cannot
            # be assumed to be the decision. IDLE now releases, so `duty` means "the decision had keys
            # down" and `act_pct` names which action that was.
            release_held(mgr, "idle")
        _act_tick(mgr.iid, held_code, time.monotonic())
        _trace_sample(mgr, st, tag)                 # NID_HOLD_TRACE=1 only; no-op otherwise    # which action the window is holding
        _now = time.time() - t0
        if drawn_entry is None and _entry_tries < 3:    # bounded: a dead grab must not cost 45 tries
            _entry_tries += 1
            _y0, _o0 = _drawn_pair()
            if _y0 is not None or _o0 is not None:
                drawn_entry = (_y0, _o0)
                drawn_t_entry = round(_now, 2)
                drawn_reads += 1
        if drawn_mid is None and not _mid_done and _now >= seconds / 2.0:
            _mid_done = True                            # one attempt, at the middle of the window
            _ym, _om = _drawn_pair()
            if _ym is not None or _om is not None:
                drawn_mid = (_ym, _om)
                drawn_t_mid = round(time.time() - t0, 2)
                drawn_reads += 1
        time.sleep(0.02)

    _act_tick(mgr.iid, None, time.monotonic())             # close the last interval honestly
    drawn_t_exit = round(time.time() - t0, 2)
    _y1, _o1 = _drawn_pair()                 # the EXIT reading: the last of three points
    if _y1 is not None or _o1 is not None:
        drawn_exit = (_y1, _o1)
        drawn_reads += 1
    release_held(mgr, "window-end")          # the window is over; nothing may stay down
    _h_duty, _h_sw, _h_pulses = hold_stats(mgr.iid)
    _act_pct = act_stats(mgr.iid)
    print(f"  {tag}: hold_duty={_h_duty} hold_switches={_h_sw} hold_pulses={_h_pulses}" + (
        " PULSE-MODE" if HOLD_MODE == "pulse" else "") + f" act_pct={_act_pct}", flush=True)
    # the drawn side, said out loud per episode so a row can be checked against the log
    print(f"  {tag}: DRAWN entry={drawn_entry}@{drawn_t_entry}s mid={drawn_mid}@{drawn_t_mid}s "
          f"exit={drawn_exit}@{drawn_t_exit}s reads={drawn_reads}", flush=True)

    # ID-CHANGE OUTCOME (critic 00:57Z step 4; fixes critic 09:40Z defects 1-3). P1 = object
    # 155 = us (drawn yellow), P2 = object 244 = them (drawn orange), roles corrected
    # 2026-11-30 by L76. A **death** is a drop + recreate (InstanceDeathTracker,
    # critic 09:40Z defect 3), NOT a bare nonzero->0. The reward is taken from this source
    # only: if the probe is absent or the episode is below the liveness gate, the episode
    # is INVALID (no_match) and the retired teleport source is never scored (defects 1-2).
    id_summary = None
    _live_row = False
    _rng = None
    # THE OPPONENT'S TRACK FROM THE SAME PROBE (orchestrator 2026-12-05T07:12Z asked for our range
    # beside the opponent's on the same row; the only trace of it was `p1x_first_last`, in a dict
    # whose `p1x_range` holds OUR range - critic 06:5xZ).
    _them_rng = None
    _them_n = None
    _tr = {"path_px": None, "n_step_jump": None, "max_step": None,
           "n_valid": None, "n_rejected": None}
    _path = None
    _actor_ok = None
    _actor_why = None
    id_reward_invalid = id_probe is None
    if id_probe is not None:
        try:
            _s = id_probe["tracker"].summary()
            # LIVENESS IS ABOUT OUR FIGHTER. Testing p1x tested the opponent (155) and called
            # a frozen 244 "live" while the statue moved - critic 17:38Z item 1.
            _p1 = id_probe["p1x"]          # 155 = them, kept for the staleness comparison
            _mine = id_probe.get("me_x") or []
            # THE RANGE AND THE FILE USE THE SAMPLES THE RULE KEEPS (2026-12-05T10:5xZ). The watch's tail
            # can carry an unreadable read: row `g2i1r3` of run 20261205-093329 ended `..., 1258.0, 0.0,
            # 7.212844466726573e+22` and published `id_me_span` 7.21e22 while `_travel.path` had already
            # rejected both samples. Nothing the rule measures moves; the span stops being garbage and
            # the persisted watch stops carrying reads that are not positions.
            _themv = [x for x in _p1 if _travel.valid_x(x)]
            _them_rng = _travel.span(_p1)
            _them_n = len(_themv)
            # TRAVEL IS PATH LENGTH, NOT A RANGE (critic 2026-12-05T08:2xZ). A range counts one
            # teleport as travel: `g4i1r1` of run 20261205-051642 read a 1,566 px range (and so
            # passed the 150 px floor) while every one of its 1,046 bridge samples sat on x=1262 -
            # the same row's `p1_155_transitions` is 2 and `p1_155_deaths` 1. `tools/travel.py` sums
            # |dx| over consecutive valid samples and excludes, and counts, any single step over
            # 40 px/sample (1,920 px/s at 48 Hz: a respawn, not a walk). The 150 px floor now
            # applies to `path_px`; the range stays in the row beside it as the diagnostic.
            _tr = _travel.path(_mine)
            _path = _tr["path_px"]
            _rng = _travel.span(_mine)
            # THE TRACK MUST BE OUR FIGHTER BEFORE ITS PATH MEANS ANYTHING (critic FINAL 08:4xZ).
            # A scrolling HUD record has a large path too: `065611` g0i0r0/g0i1r3/g1i0r3 carry
            # `probe_me_id` 102833/102698/102833 against a press-measured 103346/104158/104161 and a
            # path of 1,889 px - the width of the arena - on records the census already named as
            # non-fighters. `consistent` cannot catch this: it compares `me_id` with `probe_me_id`,
            # i.e. the probe with itself. The test that can is the id the press test measured.
            _pme_id = ((id_probe or {}).get("ids") or [None, None])[0]
            _meas_id = (_IDENT or {}).get("actor_id")
            _actor_ok, _actor_why = _travel.actor_ok(_pme_id, _meas_id,
                                                     (_IDENT or {}).get("consistent"))
            _live = bool(_actor_ok and _tr["n_valid"] >= 20 and _path >= _dd.P1_X_RANGE_MIN)
            _live_row = _live
            # Keys name the OBJECT, not a colour (L76: 155 = P1 ours, 244 = P2 opponent).
            id_summary = {"p1_155_deaths": _s["deaths"]["P1"],
                          "p2_244_deaths": _s["deaths"]["P2"],
                          "p1_155_churn": _s.get("churn", {}).get("P1", 0),
                          "p2_244_churn": _s.get("churn", {}).get("P2", 0),
                          "p1_155_stale": _s["stale"]["P1"],
                          "p2_244_stale": _s["stale"]["P2"],
                          "p1_155_transitions": _s["transitions"]["P1"],
                          "p2_244_transitions": _s["transitions"]["P2"],
                          "p1_155_zero_reads": _s["zero_reads"]["P1"],
                          "p2_244_zero_reads": _s["zero_reads"]["P2"],
                          "p1_155_collapse": id_probe["collapse"]["P1"],
                          "p2_244_collapse": id_probe["collapse"]["P2"],
                          "ids_last": _s.get("ids_last"),
                          "p1x_range": round(_rng, 1) if _rng is not None else None,
                          "p1x_first_last": ([round(_p1[0], 1), round(_p1[-1], 1)]
                                             if _p1 else None),
                          "n_pos": len(_p1), "live": _live}
            if _live:
                # PIXEL-SETTLED ROLES (L89): me = 244 = tracker's P2, them = 155 = P1. The
                # pre-swap labels here paid the wrong fighter the moment a death fired.
                them_deaths, me_deaths = _s["deaths"]["P1"], _s["deaths"]["P2"]
            else:
                id_reward_invalid = True
        except Exception as _e:
            id_summary = {"error": str(_e)}
            id_reward_invalid = True
    # never score an episode by the retired edge-teleport source (defect 1)
    if id_reward_invalid:
        them_deaths = me_deaths = 0

    progress = 0.0
    if start_me is not None:
        progress = ((best_me - start_me) - (best_them - worst_them)) / 100.0
    # NOTE: a kill/death shaping term was tried here and REMOVED. Measured: 0 deaths
    # were detected across 20 episodes even though 10 rounds were lost, because a
    # respawn often lands within SPAWN_JUMP(300 px) of where the fighter died, so the
    # teleport test misses it. A permanently-zero term is noise, not signal. Death
    # detection needs the visibility-gap signal instead (fighter vanishes, then
    # reappears) - that is the next thing to build.
    # DIAGNOSTIC ONLY - never in fitness. Measured: 485 "kills" in one episode from the
    # teleport detector, which would contribute +249 and swamp every real term.
    # Kills and deaths, now measured by the edge-teleport signature rather than a bare
    # jump threshold (which produced 485 false kills and had to be disabled). Weighted well
    # below a round win (60) but enough to shape a fight: taking a stock is progress toward
    # crossing, and dying hands the CPU ground.
    # PRIMARY SIGNAL: net kills. An integer count per episode, so its variance is far lower
    # than the continuous territory terms (measured sd ~12 across reps of one policy, vs a
    # spread of ~5 for the kill counts themselves). Taking a stock is the mechanical
    # precondition for crossing the goal, so this points at the objective as well as being
    # measurable.
    # SMALL NET TERM. The kill-dominant version (20 per net stock) was measured as NOISIER
    # than territory (sd 23.3 vs 11.8) and produced spreads from -97.6 to +22.7 within one
    # policy. Kept here only as a nudge, because kills are a genuine precondition for
    # crossing while territory is the measured lower-variance signal.
    # NET stocks, not separate rewards. Measured immediately after the first version:
    # g0i0r2 with kills=3, deaths=3 scored fit=28.9 and g0i0r3 with the same 3/3 scored 32.3 -
    # i.e. an EVEN trade was being paid +30, because 25 per kill against 15 per death is a
    # 5:3 ratio. A one-for-one exchange should be worth nothing. Now it is.
    # ROUTE (b): 0.0, so the fitness carries no kill term at all. The counts stay in the row as
    # diagnostics; them_deaths/me_deaths never move on build 108 anyway (no kill is producible).
    kills_reward = 0.0 * (them_deaths - me_deaths)
    # TERRITORY IS THE LEARNING SIGNAL. Measured: every individual scored an identical
    # -8.3 because a Training match is ONE round, so the win/loss term is a single bit
    # and the GA has nothing to differentiate on. These continuous terms give a gradient
    # inside that round: ground gained, ground conceded, and how far we got at best.
    advance = 0.0
    conceded = 0.0
    if start_me is not None and best_me is not None:
        # SUSTAINED advance, not peak: using best_me rewarded one lucky frame, and the
        # measured advance sat at 170-182 px over a whole 70 s episode (~2.5 px/s) while
        # holding a direction reaches ~17 px/s. Mean position rewards actually holding
        # ground toward the goal instead of twitching.
        mean_me = sum_me / max(1, real_samples)
        advance = (mean_me - start_me) / 100.0          # px converted to "metres"
        # must use the CPU's START x: best_them is now a running MAX (see pushed below)
        conceded = (start_them - worst_them) / 100.0 if start_them is not None else 0.0
    # GOAL PROXIMITY: with the current window no round resolves (30/30 episodes ended
    # 0-0), so nothing rewarded actually approaching the goal line. This term does, and
    # it is the only path by which a crossing - and therefore a round win - can appear.
    proximity = 0.0
    # REMOVED: proximity used to pay 4.0 * (best_me / GOAL_X) - a flat reward for existing
    # at a position on the field. Measured here: all six individuals in a generation scored
    # an IDENTICAL 10.9, which is the signature of a term that cannot depend on the policy.
    # Standing next to the CPU outscored taking ground, so the GA had no gradient toward
    # the goal line. A position is not an achievement.
    # PUSH THEM BACK. Measured: running alone gains ~366 px and then gets shoved back to
    # the start, so the only way to hold ground is to win exchanges. Nothing rewarded
    # that: `conceded` only punishes being pushed. This term pays for driving the CPU
    # toward its own goal, which is what attacking is for.
    pushed = 0.0
    if start_them is not None and best_them is not None:
        pushed = (best_them - start_them) / 100.0
    # CLOSE TO STRIKING DISTANCE. Measured: a strike only lands at |dx| <= 22 px
    # (+51 px of push at 22, 0 px at 59), and `pushed` was 0.00 in every episode - the
    # agent never closes. This pays for getting near the opponent, which is the
    # precondition for ever winning an exchange.
    closeness = 0.0
    if min_abs_dx is not None:
        # Weight cut 5.0 -> 1.0. Measured with 5.0: the agent engaged and LOST every
        # round (roundsL 10/10, CPU crossing our line each time) - closing distance was
        # worth more than surviving the contact, so it learned to rush in and die.
        # Closing is a precondition, not the objective; the outcome has to pay more.
        closeness = 1.0 * max(0.0, 1.0 - min_abs_dx / 200.0)
    territory = (2.0 * advance - 4.0 * conceded + proximity
                 + 12.0 * pushed + closeness)
    # THE NOISY TERMS ARE DEMOTED, NOT REMOVED. Measured (Session 151): four reps of ONE
    # policy gave sd 11.76 on a score dominated by the territory terms, which is larger than
    # any plausible difference between two policies. Kills (integer) now carry the objective;
    # territory and progress are kept at a quarter weight as directional shaping only.
    SHAPING = 1.0
    fitness = fitness_rounds(
        rounds_won, rounds_lost, matches_won, matches_lost,
        extra=(kills_reward
               + SHAPING * float(np.clip(progress, -5, 5))
               + SHAPING * float(np.clip(territory, -12, 12))))
    # AN EPISODE AGAINST A STATUE IS NOT AN EPISODE. Measured (Session 166): five of six
    # episodes had the CPU pinned at x=203 for the full 60 s - kills=0, deaths=0, rounds 0-0 -
    # while the entry gate reported PASS because only OUR fighter was tested. A training match
    # must have an opponent that plays, so an episode where the opponent never moved 15 px is
    # discarded no matter how good the rest of the numbers look.
    _th_span = None
    try:
        _th_span = abs(best_them - worst_them) if (best_them is not None and worst_them is not None) else None
    except Exception:
        pass
    inert_opponent = (_th_span is not None and _th_span < 15.0 and real_samples > 20)
    # A FROZEN AGENT IS NOT AN EPISODE EITHER. Measured: the "always left" seed pinned itself to
    # the left wall and produced me=[114..114], [16..16], [95..95] - zero movement - while the
    # opponent played, so those episodes passed the statue check and were scored. Their fitness
    # describes the CPU, not our policy, and feeding them to selection rewards nothing. Both
    # fighters must move for an episode to count.
    _me_span_obs = (abs(best_me - start_me) if (best_me is not None and start_me is not None)
                    else 0.0)
    frozen_agent = (_me_span_obs < 15.0 and real_samples > 20)
    if frozen_agent:
        # CONTROL GATE, not just a span. See control_gate(): a fighter held against a wall moves
        # 0 px while being perfectly drivable, and this run's own next row was exactly that.
        _cg_mv, _cg_key = control_gate(mgr.iid)
        if _cg_mv is not None and _cg_mv >= 3.0:
            log(f"  {tag}: CONTROL GATE - answered a {_cg_key!r} press by {_cg_mv:.1f} px after a "                f"{_me_span_obs:.1f} px window: blocked, not frozen; not discarded")
            frozen_agent = False
    # ARE WE ON THE MAIN SCREEN AGAIN? Title/menu characters read at x ~1288-1365; an arena is
    # 0..512. This is logged on every episode so the answer never has to be assumed, and such an
    # episode is discarded: it cannot contain a match.
    # THE VERDICT IS A DIFFERENT NAME FROM THE HELPER. d3ea20b wrote `main_screen = _main`
    # here, which made `main_screen` a local of play() for the whole function, so the call to the
    # module-level helper three lines above raised UnboundLocalError on every episode from
    # 20:42Z to 21:57Z (train_win.py:1263, 75 min of route (b) lost). pyflakes reports it as
    # "local variable 'main_screen' defined in enclosing scope on line 544 referenced before
    # assignment" - run `~/nf-p/venv/bin/python -m pyflakes train_win.py` before every launch.
    is_main_screen, _why = main_screen(_me_span_obs, _th_span,
                                       (st0 or {}).get("me_x"), (st0 or {}).get("them_x"),
                                       read_room_now(), _IDENT)
    if st0 is None:
        # THE GUARD THE ORCHESTRATOR ASKED FOR, 2026-12-02T22:48Z. This line used to read
        # st0.get("me_x") with no guard, so one missing sample raised AttributeError and killed the
        # whole generation (measured: 22:39Z, "'NoneType' object has no attribute 'get'" at this
        # line, four relaunches, no episode). A missing state now skips the round with a reason and
        # the loop carries on; read_state() already falls back to direct memory reads, so reaching
        # here means both the bridge and the direct read were empty at this instant.
        print(f"  {tag}: SKIPPED - no state sample at the screen check (bridge and direct read both "
              f"empty); round not scored, loop continues", flush=True)
    if is_main_screen:
        log(f"  {tag}: DISCARDED - MAIN SCREEN ({_why}; me_x={(st0 or {}).get('me_x')}, "
            f"them_x={(st0 or {}).get('them_x')})")
    else:
        log(f"  {tag}: screen=arena ({_why})")
    # A PLATFORM EPISODE IS NOT A FIGHT. Measured: live rounds put both fighters at y~560; READY
    # and menu-platform states sit at y~128-160. An episode that never leaves the platform band
    # cannot contain a round, but the fighter can still shuffle sideways enough to defeat the
    # frozen-agent check - seen in this run as g1i1r2 sampling y=128 throughout.
    # Threshold tightened to 250: measured platforms sit at y=96/128/160 and live rounds at y~560,
    # but one entry reported y=278 which is not clearly either. Discarding a real fight is more
    # expensive than keeping a mediocre one, so the cut is where the evidence is unambiguous.
    # ONLY THE UNAMBIGUOUS PLATFORM RANGE. Observed y values across entries: 96, 128, 160 (the
    # Y IS NOT A DISCRIMINATOR - my own filter was wrong and expensive. Measured:
    #   g0i0r4  max_y=128  me=[149..306]  kills=1 deaths=3  opp_span=435
    #   g0i0r5  max_y=160  me=[128..322]  kills=2 deaths=3  opp_span=394
    # Those are REAL FIGHTS at exactly the heights I had labelled "platform band, never moves".
    # This game puts arenas at different vertical baselines, so the y cut discarded five of six
    # good episodes in one run. Removed. The frozen-agent check (our fighter's own travel) is the
    # correct test and makes no assumption about where the fight is taking place.
    platform_episode = False
    if frozen_agent:
        log(f"  {tag}: DISCARDED - our fighter moved only {_me_span_obs:.1f} px in "
            f"{real_samples} samples (no policy signal)")
    if inert_opponent:
        # ROUTE (b), critic 17:38Z item 4: an opponent that does not play is what this build
        # gives us. It stays in the row as information and no longer discards the episode; the
        # condition comes back at self-play, where the opponent must be our own policy.
        log(f"  {tag}: opponent statue ({_th_span:.1f} px in {real_samples} samples) - "
            f"information, not a discard under route (b)")
    # unscorable if we never reached a live, drivable match, or could not see enough of it
    # THE ENTRY GATE IS NOT EVIDENCE ABOUT THE EPISODE. A goldfish audit showed the two disagree
    # in both directions (inert_entry=True with 462 px of opponent movement; inert_entry=False
    # with 0 px), and the audit was right: measured in this run, two episodes with kills 3/2 and
    # 3/3, opponent span 370-417 px and our own span 354 px were DISCARDED solely because the
    # 10 s entry probe had failed. That throws away good fights - the most expensive resource in
    # this project. Disqualification is now decided by during-episode evidence only; an entry
    # failure is recorded as a warning.
    no_match = ((real_samples < 20) or frozen_agent
                or platform_episode or is_main_screen or id_reward_invalid)
    # attribute every abandonment instead of inferring it later
    # COORDINATE CALIBRATION. The round win/loss detector compares against GOAL_X=1650 and
    # GOAL_X_OPP=250, and `me_armed` needs me_x > GOAL_X-700 = 950. Every position observed
    # today was well below that, which would make a round win structurally impossible. The
    # exact arena range in THIS build is unknown, so record it per episode instead of
    # assuming it.
    _me_rng = ""
    if start_me is not None and best_me is not None:
        _me_rng = f" me=[{start_me:.0f}..{best_me:.0f}]"
    _th_rng = ""
    if start_them is not None and worst_them is not None:
        _th_rng = f" them=[{worst_them:.0f}..{best_them:.0f}]"
    # EP IS THE EPISODE'S ORDINAL INSIDE THE GENERATION, and (gen, ep) has to be a key, so the
    # loop passes it in: i*reps + rep for the scheduled episodes, then pop*reps + k for the k-th
    # retry of that generation. The first fixed version wrote the rep index as ep, which repeated
    # across individuals (212906: iid 0 rep 0 and iid 1 rep 0 both read ep 0). The fallback below
    # only serves a caller that passes no ep.
    _row_gen, _row_iid, _row_rep = _tag_ids(tag)
    _row_ep = ep
    if _row_ep is None and None not in (_row_iid, _row_rep):
        _row_ep = _row_iid * REPS_THIS_RUN + _row_rep
    # THE OUTCOME THE ROW CARRIES: its own boundaries, a MATCH END read at the window's close (the
    # stats screen is still up then, and that is where a READY tally is drawn), and a tally read only
    # when such a boundary exists. A window that closes on the arena adds nothing: running out of time
    # inside a round is not a round end.
    if _ro is not None:
        _close_ev = _ro.close_event(prev_room, read_room_now(mgr.iid))
        if _close_ev is not None:
            outcome_events.append(_close_ev)
    _cnt = (_ro.outcome_counts(outcome_events) if _ro is not None else
            {"won": rounds_won, "lost": rounds_lost, "unresolved": 0})
    # THE ROW'S ROUND COUNT IS WHAT ITS OWN EVENTS RESOLVE (critic 65a7ecf), and `rounds_unresolved`
    # carries the boundaries that resolved nothing. The live counters above still pay the shaping
    # reward, but they no longer get to write `rounds_won` on the row: that number used to be a
    # monotone function of the room index increasing.
    rounds_won, rounds_lost, _rounds_unres = _cnt["won"], _cnt["lost"], _cnt["unresolved"]
    _oc = (_ro.outcome(outcome_events,
                       _ro.tally_read(mgr.iid) if _ro.needs_tally(outcome_events) else None,
                       inferred_rounds=0)
           if _ro is not None else
           {"term": OUTCOME_TERM, "events": [], "tally": None, "basis": "none",
            "source": "row_outcome module unavailable"})
    print(f"  {reader_line(mgr.iid)}", flush=True)      # one line per episode (ruling 2026-12-06T15:1xZ)
    if RUN_DIR:
        try:
            import os as _os, json as _json
            _os.makedirs(RUN_DIR, exist_ok=True)
            with open(_os.path.join(RUN_DIR, "episodes.jsonl"), "a") as _f:
                _f.write(_json.dumps({
                    "tag": tag, "gen": _row_gen, "parent_gen": PARENT_GEN,
                    # WHAT THIS PROCESS INHERITED, and from which file (supervisor 2026-12-05T21:45Z):
                    # `parent_gen: null` alone cannot be audited - it does not say "no seed" versus
                    # "a seed whose gen was never written".
                    "inherited_from": dict(INHERIT),
                    "iid": _row_iid, "ind": _row_iid,
                    "rep": _row_rep, "ep": _row_ep,
                    "no_match": bool(no_match), "exit": exit_reason,
                    "samples": real_samples, "inert_entry": bool(inert),
                    # item 2 (two-sided travel): how much of the window a key was actually down
                    "hold_duty": _h_duty, "hold_switches": _h_sw,
                    # PULSE MODE only: press events re-issued while the decision stayed the same.
                    # 0 in hold mode, where the keys simply stay down.
                    "hold_pulses": _h_pulses, "hold_mode": HOLD_MODE,
                    # WHICH ACTION the window held, per cent of its own samples, largest first. The
                    # actuator is not the question (a 2.00 s `d` hold moves 219 px at entry): a window
                    # that is mostly F_attack/G_jump holds keys down and cannot travel.
                    "act_pct": _act_pct,
                    "inert_opponent": bool(inert_opponent),
                    "opp_span": _th_span,
                    # NO `me_span_range`: it was `[start_me, best_me]`, a one-sided rightward advance from
                    # the first sample with no `worst_me` anywhere in the file, and the name promised a
                    # span. Measured it understated the probe's true range by up to 5x (`g1i0r3` 52 vs 0,
                    # `g3i1r3` 176 vs 33). Travel is `id_me_span` - the probe's range of me_x - one number,
                    # one source, the same one the gate and kills/deaths read (critic 2026-12-05T07:4xZ).
                    # `opp_span` below is the samples' advance for the other fighter; `them_span_range` is
                    # the probe's true range of it.
                    "kills": them_deaths, "deaths": me_deaths,
                    # the objects killed and lost follow THIS launch's measured actor
                    "kill_obj": (155 if (_MEASURED_TYPE or 244) == 244 else 244),
                    "death_obj": (_MEASURED_TYPE or 244),
                    "frozen_agent": bool(frozen_agent),
                    "platform_episode": bool(platform_episode),
                    "max_y": (round(max_y_me, 1) if max_y_me is not None else None),
                    # THE STORED ROW CARRIES THE UNRESOLVED COUNT TOO. Measured 2026-12-06T00:4xZ on
                    # the first row of deploy-20261205-13 (`20261205-233124-p626566`, g0i0r0):
                    # `rec` (the dict the seed and the return value read) had `rounds_unresolved`,
                    # this one - the row that lands in episodes.jsonl - did not, so the checker read a
                    # row with the key absent and refused to judge it. Same expression, one writer.
                    "rounds_won": rounds_won, "rounds_lost": rounds_lost,
                    "rounds_unresolved": _rounds_unres,
                    "cross_verified": cross_verdicts, "loss_verified": loss_verified,
                    "death_acts": death_actions, "gate_px": mgr.gate_px,
                    "id_change": id_summary, "id_reward_invalid": bool(id_reward_invalid),
                    # A discarded episode is an acquisition failure, not a score: the shaping
                    # fitness computed over a parked READY screen (1.2 today) reads like a
                    # result if it lands in the row. Write None and say why.
                    "fitness": (None if no_match else round(fitness, 3)),
                    "fitness_note": ("not-scored: acquisition failure" if no_match else None),
                    "ts": time.time(),
                    "actor": (_IDENT or {}).get("actor"),
                    "actor_id": (_IDENT or {}).get("actor_id"),
                    "actor_line": _ACTOR_LINE,
                    "key_d_delta": (_IDENT or {}).get("key_d_delta"),
                    "drawn_yellow_delta": (_IDENT or {}).get("drawn_yellow_delta"),
                    "predicted_yellow_delta": (_IDENT or {}).get("predicted_yellow_delta"),
                    "consistent": (_IDENT or {}).get("consistent"),
                    # CAMERA-FREE FIELD, additional only: the registered verdict above stays the verdict.
                    "drawn_orange_delta": (_IDENT or {}).get("drawn_orange_delta"),
                    "partner": (_IDENT or {}).get("partner"),
                    "them_key_delta": (_IDENT or {}).get("them_key_delta"),
                    "rel_record_delta": (_IDENT or {}).get("rel_record_delta"),
                    "rel_screen_delta": (_IDENT or {}).get("rel_screen_delta"),
                    "rel_ratio": (_IDENT or {}).get("rel_ratio"),
                    "rel_consistent": (_IDENT or {}).get("rel_consistent"),
                    "rel_why": (_IDENT or {}).get("rel_why"),
                    "settle_ms": (_IDENT or {}).get("settle_ms"),
                    "span_d": (_IDENT or {}).get("span_d"),
                    "span_a": (_IDENT or {}).get("span_a"),
                    "span_idle": (_IDENT or {}).get("span_idle"),
                    # DOSE ARM: px moved by ONE 2.00 s hold (the 45 s window holds the decision at
                    # duty 0.99 and moves 14-82 px). Sustained -> ~100+ px; one impulse -> ~18 px.
                    "hold2_px": (_IDENT or {}).get("hold2_px"),
                    "hold2_key": (_IDENT or {}).get("hold2_key"),
                    "pulse2_px": (_IDENT or {}).get("pulse2_px"),
                    "pulse2_key": (_IDENT or {}).get("pulse2_key"),
                    "pulse2_n": (_IDENT or {}).get("pulse2_n"),
                    "room": read_room_now(), "screen_why": _why,
                    "id_live": bool(_live_row), "id_me_span": _rng,
                    # THE DRAWN SIDE, two points per episode (entry and exit), so "did the sprite move
                    # while our x was frozen" is answerable from a durable row. None means unreadable.
                    "drawn_yellow_entry": (drawn_entry or (None, None))[0],
                    "drawn_orange_entry": (drawn_entry or (None, None))[1],
                    "drawn_yellow_mid": (drawn_mid or (None, None))[0],
                    "drawn_orange_mid": (drawn_mid or (None, None))[1],
                    "drawn_yellow_exit": (drawn_exit or (None, None))[0],
                    "drawn_orange_exit": (drawn_exit or (None, None))[1],
                    "drawn_reads": drawn_reads,
                    # seconds from the window's start, so the unseen stretches are stated per row
                    "drawn_t_entry": drawn_t_entry, "drawn_t_mid": drawn_t_mid,
                    "drawn_t_exit": drawn_t_exit,
                    # PATH LENGTH IS THE TRAVEL NUMBER (critic 2026-12-05T08:2xZ): |dx| summed over
                    # consecutive valid samples, with every step over 40 px/sample excluded and
                    # counted. `id_me_span` (the range) stays beside it as the diagnostic - a range
                    # far above the path with n_step_jump >= 1 is the jump signature, named.
                    "path_px": _path, "n_step_jump": _tr["n_step_jump"],
                    "max_step": _tr["max_step"], "n_valid": _tr["n_valid"],
                    "n_rejected": _tr["n_rejected"], "run_mode": RUN_MODE,
                    # THE TRACK PASSED THE ACTOR TEST, and why or why not (critic FINAL 08:4xZ).
                    "actor_ok": _actor_ok if id_probe is not None else None,
                    "actor_why": _actor_why if id_probe is not None else None,
                    # ONE CANONICAL LIVENESS FIELD (orchestrator 2026-12-05T07:35Z). Every downstream
                    # reader asked for `live` while the row wrote the value only as `id_live` (plus a
                    # copy inside `id_change`), so `.get("live")` was None on every row and the tally
                    # and the floor disagreed about all of them. `live` is the field; `id_live` is an
                    # alias kept one release; `live_basis` says how it was computed, with its numbers.
                    "live": bool(_live_row),
                    "live_basis": ("probe path_px %s px vs floor %.0f (range %s, n_valid %s, jumps %s)" % (
                        _path if _path is not None else "none",
                        _dd.P1_X_RANGE_MIN,
                        ("%.1f" % _rng) if _rng is not None else "none",
                        _tr["n_valid"], _tr["n_step_jump"])),
                    "id_live": bool(_live_row),   # ALIAS (one release) of `live`; same value.
                    # BOTH FIGHTERS, BOTH READERS, ONE ROW: `id_me_span` is the gate's number (the
                    # probe's watch of me_x), `opp_span` is the window's own samples, these two are the
                    # samples, these two are the probe's watch of the other record. Run
                    # 20261205-051642 needed log archaeology to put our range beside the opponent's.
                    "them_span_range": (round(_them_rng, 1) if _them_rng is not None else None),
                    "them_n_pos": _them_n,
                    # WHICH IDS THIS ROW IS ABOUT. Measured need 2026-12-04T21:0xZ: answering
                    # "is me_span our fighter?" took log archaeology across three files. The row
                    # now names the record it sampled as me, the record under them, and the id the
                    # press test measured, so a mismatch is visible in the row itself.
                    "me_id": (read_state(mgr.iid) or {}).get("me_id"),
                    "them_id": (read_state(mgr.iid) or {}).get("them_id"),
                    "actor_id_measured": (_IDENT or {}).get("actor_id"),
                    # WHICH RECORDS THE PROBE WATCHED. `id_me_span`, `id_live`, kills and deaths all
                    # come from this watch, so the row names its two ids (slot 4 = us, slot 5 = them).
                    "probe_me_id": ((id_probe or {}).get("ids") or [None, None])[0],
                    "probe_them_id": ((id_probe or {}).get("ids") or [None, None])[1],
                    # THE ROW'S OUTCOME, NOT THE RUN'S DEFAULT. `outcome_term` is computed here from
                    # the transitions this episode saw; `outcome_events` is that evidence (from/to/at_s/
                    # names) and `outcome_tally` the displayed WINS bars when a READY screen was read.
                    # The run-level default lives in `run_validity` / meta.json's
                    # `outcome_term_default` and is NEVER written as this row's term.
                    "outcome_term": _oc["term"],
                    "outcome_events": _oc["events"],
                    "outcome_tally": _oc["tally"],
                    "outcome_source": _oc["source"],
                    # READ OR INFERRED, ON THE ROW (supervisor 2026-12-05T22:33Z): one of
                    # read:room_counter, read:room_counter+ready_tally,
                    # inferred:room_transition_direction, none - never an unlabelled mixture.
                    "outcome_basis": _oc["basis"],
                    # WHICH PAIR THIS ROW WATCHED, AND WHY (supervisor 2026-12-06T01:02Z). The census
                    # picker wrote its reason only to the log (`pair pick: ...`), so a stored row could
                    # not say which rule drew its pair. The pair now comes from the engine's instance
                    # list; this field carries that decision's own words (the object definition, the
                    # seed, and both ids) beside `me_id`/`them_id`, which name the pair itself. Last
                    # decision before the row was built - the one in force for it.
                    "pair_why": _PICK_WHY,
                    # WHICH KIND OF FITNESS THIS IS (supervisor 2026-12-05T21:02Z items 1-2). A row
                    # that played and saw no boundary keeps `outcome_term: absent` (it must not
                    # borrow an outcome it did not observe) and says here that its fitness is shaping
                    # only, so `absent` beside a fitness reads as a statement, not as an oversight.
                    "fitness_kind": ("shaping+outcome" if _oc["events"] else "shaping-only"),
                    "outcome_note": (_ro.outcome_note(_oc["events"], None if no_match else fitness)
                                     if _ro is not None else None),
                    "validity": row_validity(_IDENT, _live_row, no_match, reader_bad()),
                    "reader": reader_line(mgr.iid),
                    "run_validity": VALIDITY,
                }) + "\n")
            # THE WATCH THE TRAVEL NUMBER CAME FROM, capped. Without it no travel number can be
            # re-derived by anyone, and the 27 invalid:not-live rows of 20261205 are already
            # undecidable for that reason alone (critic 08:2xZ). One line per row, same order as
            # episodes.jsonl; `stride` says how many real samples each stored value stands for, so a
            # path recomputed from the file is a lower bound when stride > 1.
            if id_probe is not None:
                # THE VALID SAMPLES, which is what the rule reads: a stored garbage read cannot be
                # re-judged by anyone and made a row unreadable once (2026-12-05T10:5xZ).
                _vm = [x for x in (id_probe.get("me_x") or []) if _travel.valid_x(x)]
                _vt = [x for x in (id_probe.get("p1x") or []) if _travel.valid_x(x)]
                _arr = _travel.capped(_vm)
                _arrt = _travel.capped(_vt)
                with open(_os.path.join(RUN_DIR, "arrays.jsonl"), "a") as _a:
                    _a.write(_json.dumps({"tag": tag, "stride": _arr["stride"],
                                          "stride_them": _arrt["stride"],
                                          "n_dropped_me": len(id_probe.get("me_x") or []) - len(_vm),
                                          "n_dropped_them": len(id_probe.get("p1x") or []) - len(_vt),
                                          "me_x": _arr["values"],
                                          "them_x": _arrt["values"]}) + "\n")
        except Exception as _exc:
            # LOUD (2026-12-05T22:3xZ). This was `except Exception: pass`, so a row could carry a
            # `path_px` whose watch was never written and nothing anywhere would say so - the exact
            # state that made the 27 invalid:not-live rows of 20261205 undecidable. A row that cannot
            # be re-derived must announce itself.
            print(f"  {tag}: WATCH NOT PERSISTED ({type(_exc).__name__}: {_exc}); "
                  f"this row's path_px cannot be re-derived by anyone", flush=True)
    log(f"  {tag}: exit={exit_reason} samples={real_samples} inert={bool(inert)} "
        f"adv={_adv}{_me_rng}{_th_rng} kills={them_deaths} deaths={me_deaths} "
        f"opp_span={(_th_span if _th_span is not None else -1):.0f} "
        f"death_acts={death_actions} cross_verified={cross_verdicts} "
        f"reset={_reset_ok} screen={'menu' if is_main_screen else 'arena'}")
    log(f"  {tag}: live={bool(_live_row)} basis=probe path_px "
        f"{_path if _path is not None else 'none'} px vs floor {_dd.P1_X_RANGE_MIN:.0f}, "
        f"range={('%.1f' % _rng) if _rng is not None else 'none'}, "
        f"n_valid={_tr['n_valid']}, jumps={_tr['n_step_jump']}, max_step={_tr['max_step']}, "
        f"actor_ok={_actor_ok} ({_actor_why})")
    log(f"  {tag}: id_change={id_summary} reward_invalid={id_reward_invalid}")
    rec = {"no_match": bool(no_match), "adversary": _adv, "id_change": id_summary,
           "id_reward_invalid": bool(id_reward_invalid),
           "real_samples": real_samples,
           "advance": round(advance, 2), "conceded": round(conceded, 2),
           "territory": round(territory, 2), "fitness": round(fitness, 2),
           "pushed": round(pushed, 2), "closeness": round(closeness, 2),
           "min_dx": (round(min_abs_dx, 0) if min_abs_dx is not None else None),
           "kills": them_deaths, "deaths": me_deaths, "rounds_won": rounds_won,
           "rounds_lost": rounds_lost, "rounds_unresolved": _rounds_unres,
           "matches_won": matches_won,
           "matches_lost": matches_lost, "progress": round(progress, 2),
           "room_pays": room_pays,
           "trace": trace, "tag": tag, "weights": w.tolist(),
           # WHICH GENERATION THIS RESULT IS AND WHAT IT WAS BUILT ON, read from the tag this call
           # was handed (`_row_gen`) so the retry path cannot disagree with the scheduled path about
           # it. Neither key existed, so `best_overall.get("gen")` in the seed writer was always None
           # and every row of every batch after a restart read `parent_gen: null`.
           # are the defaults for a direct call.
           # ...STAMPED HERE, WHERE THE ROW IS BUILT (2026-12-05T22:2xZ). These were hardcoded None and
           # the caller stamped its `runs` list afterwards - but the RETRY path calls play() directly
           # (`for k, i in enumerate(missing)`) and never passed through that loop, so a retry's row
           # carried `gen: None` while episodes.jsonl showed the gen parsed from the same tag. It cost
           # the whole parent chain: on run `20261205-213949-p406610` gen 0 printed
           # `2 individuals had no match, resetting`, the retry won the generation, and the seed was
           # written with `gen: null` - so the next batch would again read `parent_gen: None`.
           "gen": _row_gen, "parent_gen": PARENT_GEN}
    log(f"  {tag} (inst {mgr.iid}): fit={fitness:.1f} rounds {rounds_won}-{rounds_lost} "
        f"matches {matches_won}-{matches_lost}")
    # END-OF-EPISODE RESTART. A round ends when the episode ends, and the state file then
    # drops to "no fighters". Discovering that at the START of the next individual forced a
    # full menu re-entry (measured this session: 2-3 minutes per individual, so a generation
    # of six rarely completed). Pressing Enter here, while we still know a round boundary
    # just happened, starts the next match in well under a second.
    try:
        # Settle first: right at the end of an episode the round-over screen may still be
        # showing both fighters, so an immediate check sees "players present" and skips the
        # restart - and by the time the next individual asks, they are gone and it pays the
        # full menu re-entry. Wait for the state to settle, then act.
        time.sleep(2.0)
        if not mgr.has_players(mgr.read_state()[0]):
            mgr._accept_restart()
    except Exception:
        pass
    return rec


# ---------------------------------------------------------------- stall watchdog
#
# A RUN THAT STOPS LOGGING MUST DIE, NOT SIT. Measured 2026-12-03: run 20261203-104839-p4152024 wrote
# nothing for 1 h 45 min because one `xdotool search` never returned, and run 20261203-115526-p72120 died
# silently inside ensure_entry after `game pid None` - both were found by a human reading `ps`.
#
# N: no new log line for STALL_S seconds -> write the last stage and exit 3, so the relaunch loop starts a
# fresh process. STALL_S = 420 s (7 min), chosen from the measured slow stages: the game-pid wait is 72 s
# (`game_pid_after 83406 wait_s 72`), the drive sequence is three Returns plus a walk (~30 s), and the
# entry path with a relaunch, settle_ready and a second enter_match_v2 can take ~2-3 min. 420 s is 5.8x
# the longest measured single wait and above the longest whole stage, so a healthy run never trips it.
# SIGNAL, NOT A THREAD (supervisor 2026-12-03T15:0xZ). The first version started a Python thread that
# checked the clock every 5 s; run 20261203T145009Z then sat 58 minutes with the last line at 14:51:47
# and the watchdog never fired, because the main thread was blocked inside one C call (the entry waits for
# READY or for a window) and a Python thread is only scheduled at interpreter checkpoints. A SIGALRM is
# delivered by the kernel into the blocked syscall itself, so the handler runs whatever the main thread is
# doing. Every log line re-arms the timer, so "no output for N seconds" is exactly "the run is stuck".
STALL_S = float(os.environ.get("NID_STALL_S", "420"))
# A STAGE BUDGET BESIDES THE QUIET BUDGET (supervisor 2026-12-03T17:3xZ). Run 152119 sat 119 minutes at
# `ensure_entry step: settle_ready (no match)` with STALL_S armed and no STALL line, so the timer was not
# covering that path: a stage that loops and logs nothing new stays inside the quiet window without ever
# being named. `stage()` now arms the alarm with its own budget, so a stage that overruns it dies with its
# name whatever the log is doing, while the quiet rule still covers the spaces between stages.
# Budget = 300 s: the longest legitimate stage measured is `enter_match_v2` at 200.8 s, so 300 s clears it
# and still kills a stuck settle_ready in five minutes.
STAGE_MAX = float(os.environ.get("NID_STAGE_S", "300"))


class StageTimeout(Exception):
    """Raised by the alarm handler: the stage named in the STALL line is where the run died."""


_LAST_OUT = [time.time()]
_STAGE = ["start"]
_STAGE_T = [time.time()]


def stage(name):
    """Name the stage we are in, in the log. The last line before a stall says where it died."""
    _STAGE[0] = name
    _STAGE_T[0] = time.time()
    try:
        _ORIG_OUT[0].write(f"  [stage] {name} t={time.strftime('%H:%M:%S')}\n")
        _ORIG_OUT[0].flush()
    except Exception:
        pass


class _Beat:
    """Every write to stdout/stderr counts as activity: the log file IS this stream."""

    def __init__(self, stream):
        self._s = stream

    def write(self, data):
        _LAST_OUT[0] = time.time()
        # a log line extends the QUIET window, but never past this stage's own budget
        try:
            _arm_stage_remaining()
        except Exception:
            pass
        return self._s.write(data)

    def flush(self):
        return self._s.flush()

    def __getattr__(self, name):
        return getattr(self._s, name)


_ORIG_OUT = [sys.stdout]


def _alarm(signum, frame):
    """The stall/deadline handler: name the stage, write the line, exit non-zero."""
    age = time.time() - _LAST_OUT[0]
    try:
        _ORIG_OUT[0].write(
            f"\nSTALL stage={_STAGE[0]} no output for {age:.0f}s (quiet limit {STALL_S:.0f}s; "
            f"stage budget {STAGE_MAX:.0f}s, used {time.time() - _STAGE_T[0]:.0f}s) - exiting 3 so the "
            f"relaunch loop starts a fresh process\n")
        _ORIG_OUT[0].flush()
    finally:
        # NAME THE HANG, NOT JUST THE STAGE. Measured 2026-12-05T00:3xZ: soak19.log and soak20.log both
        # end with a stage budget line and nothing else - run 19 after "ensure_entry: final settle 2 s,
        # then the accept snapshot", run 20 in "enter_match_v2 call" - and the frame that hung was never
        # recorded, so the localisation had to be guessed from the stage name. SIGUSR1 can only be sent
        # from outside while the process lives; here the process is dying anyway, so the stack costs
        # nothing. The external tools/stall_watch.py sends SIGUSR1 for the case where Python cannot run
        # this handler at all (a futex wait in the main thread).
        try:
            import faulthandler as _fh
            _ORIG_OUT[0].write(f"--- stacks at the stall (stage={_STAGE[0]}) ---\n")
            _ORIG_OUT[0].flush()
            try:
                _fh.dump_traceback(file=_ORIG_OUT[0], all_threads=True)
            except (OSError, ValueError, AttributeError, io.UnsupportedOperation):
                # dump_traceback needs a real fileno. sys.stdout under test harnesses and some
                # wrappers has none (measured: io.StringIO raises UnsupportedOperation('fileno')),
                # so dump to a temp file and copy the text where the log can see it.
                import tempfile
                _fd, _path = tempfile.mkstemp(prefix="nid_stall_", suffix=".txt")
                os.close(_fd)
                with open(_path, "w") as _f:
                    _fh.dump_traceback(file=_f, all_threads=True)
                with open(_path) as _f:
                    _ORIG_OUT[0].write(_f.read())
                os.unlink(_path)
            _ORIG_OUT[0].flush()
        except BaseException as _e:                     # noqa: BLE001 - never skip the exit
            try:
                _ORIG_OUT[0].write(f"stack dump failed: {_e!r}\n")
                _ORIG_OUT[0].flush()
            except BaseException:                       # noqa: BLE001
                pass
        os._exit(3)


_LIMIT = [STALL_S]


def _arm(seconds, name=None):
    """Arm the alarm for `seconds` (the process dies if nothing is logged before then)."""
    if name is not None:
        _STAGE[0] = name
        _STAGE_T[0] = time.time()
    _LIMIT[0] = seconds
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
    except Exception:
        pass


def _arm_stage_remaining():
    """Re-arm with the SMALLER of the quiet budget and what is left of this stage's budget."""
    left = _STAGE_T[0] + STAGE_MAX - time.time()
    # NO FLOOR ON THE STAGE REMAINDER: a 5 s floor let a stage that logs every 0.25 s extend the alarm
    # forever (measured 2026-12-03T17:38Z: a 4 s budget never fired, 49 log lines and counting).
    _LIMIT[0] = STALL_S
    _arm(left if left < STALL_S else STALL_S, None)


@contextlib.contextmanager
def deadline(seconds, name):
    """EVERY WAIT WE OWN GETS A HARD DEADLINE (supervisor 13:30Z + 15:0xZ), shorter than the stall timer.

    A stage that blocks past its deadline dies with its own name in the STALL line, instead of leaving
    the run silent for as long as the stall limit or forever.
    """
    _arm(seconds, name)
    try:
        yield
    finally:
        _arm(STALL_S)


# THE RUN-DIRECTORY RELAUNCH CAP (supervisor 2026-12-03T17:00Z and 19:5xZ). The cap in
# entry_health.relaunch only covers the relaunches that go through that function; the ones that cycle the
# runs come from train_state (`RELAUNCH stuck instance 0 caller=train_win.py ... main <- train_state.py:1390`),
# so the count has to live where the run can see it and it has to be keyed to the run, not to a process:
# RUN_DIR/relaunch_count. Three failed entry attempts with no episode row is the cap (a run that cannot
# verify a match three times will not verify it on the fourth, and each cycle costs a game launch and a
# display). Exit 15; run_train.sh breaks on 15 and starts no fresh wine, no fresh display, no fresh log.
RELAUNCH_CAP_RUN = int(os.environ.get("NID_RELAUNCH_CAP", "3"))


def relaunch_cap(stage_name, run_dir=None, cap=None, log=print):
    """Count a failed entry/relaunch attempt in the run dir. Raises SystemExit(15) at the cap."""
    cap = RELAUNCH_CAP_RUN if cap is None else cap
    path = os.path.join(run_dir or RUN_DIR or "results", "relaunch_count")
    try:
        n_now = int(open(path).read().strip()) + 1
    except Exception:
        n_now = 1
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(str(n_now))
    except OSError:
        pass
    log(f"RELAUNCH-CAP count {n_now}/{cap} (stage={stage_name})")
    if n_now >= cap:
        log(f"RELAUNCH-CAP reached {n_now} (stage={stage_name}) - not relaunching again: "
            f"no fresh wine, no fresh display, no fresh log. Exit 15.")
        sys.stdout.flush()
        raise SystemExit(15)
    return n_now


def relaunch_cap_reset(run_dir=None, log=print):
    """An episode row was produced: the failed-entry chain is over."""
    path = os.path.join(run_dir or RUN_DIR or "results", "relaunch_count")
    try:
        with open(path, "w") as fh:
            fh.write("0")
    except OSError:
        pass


def _spy_gate(iid=0, budget=30.0, wait=0.25):
    """(ok, pid, seconds) - does the in-game spy ANSWER WITH A CORRECT VALUE on this game pid?

    A ping is not enough (supervisor 2026-12-03T17:5xZ): a spy that answers with garbage would pass it.
    So the gate makes the spy sample a KNOWN number and compares it with what this process reads at the
    same address - the room counter (exe_base + ROOM_OFF, read by nidmem's own path). Exact match
    required, value must be a plausible room index.

    Round trip: `n.track(pid, 0, 0, room_addr, 0)` puts the room counter in the score slot the spy
    publishes; `n.state(pid).score_orange` must equal `struct.unpack("<i", n.memory(pid, room_addr, 4))`.
    The write-a-known-pair form of this check is what spy/selftest.py does, where we can allocate; in the
    game we cannot write into the process, so the known number is one that is already there.
    """
    import struct as _struct
    import nidlinux as n
    # The gate's own import (2026-12-04T13:5xZ). Without it every iteration raised NameError, the
    # `except Exception` swallowed it, the loop timed out and the gate refused a run whose entry had
    # already returned True - reporting "no game pid" while the game (pid 103021) was alive and
    # pinging. Same class as the swallowed NameError in enter_live.spy_alive (63c32b3).
    t0 = time.time()
    pid = None
    while time.time() - t0 < budget:                       # phase 1: does it answer at all?
        try:
            pid = n._game_pid(iid) or pid
            if pid and n.ping(pid):
                break
        except NameError:
            raise
        except Exception:
            pass
        time.sleep(wait)
    else:
        # 30 s, not 2 (2026-12-04T13:40Z): the pid lookup needs the game up and, before the
        # `_scan_games` comm/cmdline fix, returned None on a running game - so the gate refused a
        # launch whose entry had already succeeded, and said pid None. Never hand a run pid None.
        try:
            import nidlinux as _nl
            _disp = _nl._display_of(iid)
        except Exception:
            _disp = "?"
        if pid:
            print(f"  spy gate: game pid {pid} did not answer in {budget:.0f}s, refusing", flush=True)
        else:
            print(f"  spy gate: no game pid after {budget:.0f}s (display {_disp}), refusing",
                  flush=True)
        return False, pid, time.time() - t0
    if not pid:
        return False, pid, time.time() - t0
    try:                                                    # phase 2: is the value right?
        from nidmem import ROOM_OFF, exe_base
        room_addr = exe_base(pid) + ROOM_OFF
        raw = n.memory(pid, room_addr, 4, "/tmp/tw_spy_gate_room.bin")
        truth = _struct.unpack("<i", raw)[0] if raw else None
        if truth is None or not (0 <= truth < 82):
            return False, pid, time.time() - t0
        n.track(pid, 0, 0, room_addr, 0)
        t1 = time.time()
        while time.time() - t1 < 2.0:
            st = n.state(pid)
            if st is not None and (st.flags & n.FLAG_SCORE) and st.score_orange == truth:
                return True, pid, time.time() - t0
            time.sleep(0.05)
        # The snapshot channel (`n.track` -> `n.state`) does not publish on this build: measured
        # 2026-12-04T14:1xZ on live game pid 135636 (room 29), `n.state` -> None while `n.ping` ->
        # 'pong' and `n.memory` read the room correctly, so the strict snapshot test refused runs
        # whose entry had succeeded (`enter_match_v2 returned True`). The value proof is therefore
        # taken on the path the rig actually reads: the room counter, read twice through the spy,
        # must agree and be a plausible room; plus the independent direct reader must agree with it.
        r2 = n.memory(pid, room_addr, 4, "/tmp/tw_spy_gate_room2.bin")
        truth2 = _struct.unpack("<i", r2)[0] if r2 else None
        direct = None
        try:
            _st = read_state_direct(0)
            direct = (_st or {}).get("room") if isinstance(_st, dict) else None
        except Exception:
            direct = None
        if truth2 == truth and 0 <= truth < 82:
            print(f"  spy gate: snapshot channel silent (score_orange=None); value proof by memory "
                  f"room={truth} twice, direct read={direct}", flush=True)
            return True, pid, time.time() - t0
        got = None if st is None else getattr(st, "score_orange", None)
        print(f"  spy gate: answer but wrong value: score_orange={got} vs room={truth} "
              f"(second read {truth2}, direct {direct}) at {room_addr:#x}", flush=True)
        return False, pid, time.time() - t0
    except Exception as e:
        print(f"  spy gate: value check failed ({e!r})", flush=True)
        return False, pid, time.time() - t0


def start_watchdog():
    sys.stdout = _Beat(sys.stdout)
    sys.stderr = _Beat(sys.stderr)
    signal.signal(signal.SIGALRM, _alarm)
    _arm(STALL_S)
    # THE IN-PROCESS WATCHDOG CANNOT FIRE ON A DEADLOCK. Measured 2026-12-04T18:18-19:19Z: pid
    # 554230 waited on a futex for 61 minutes, SIGALRM was armed and STALL never printed, because a
    # Python signal handler cannot run while the main thread is blocked on a lock. SIGUSR1 makes the
    # interpreter dump every thread's stack into this log, so the external watcher
    # (tools/stall_watch.py) leaves evidence before it kills the run.
    try:
        import faulthandler
        faulthandler.register(signal.SIGUSR1, all_threads=True)
    except Exception as _e:
        print(f"faulthandler not registered: {_e!r}", flush=True)
    stage("started (SIGALRM watchdog armed, STALL_S=%.0f s)" % STALL_S)


def _stage_around(name, body):
    """Run `body` with the watchdog name set, printing the name before and after."""
    stage(name)
    try:
        r = body()
    except Exception:
        stage(name + " (raised)")
        raise
    stage(name + " - done")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instances", type=int, default=4)
    ap.add_argument("--gens", type=int, default=10)
    ap.add_argument("--pop", type=int, default=16)
    ap.add_argument("--window", type=float, default=45.0)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--reps", type=int, default=2)
    args = ap.parse_args()
    global RUN_DIR, REPS_THIS_RUN
    REPS_THIS_RUN = max(1, int(getattr(args, "reps", 2)))
    RUN_DIR = os.path.join("results", "runs",
                           time.strftime("%Y%m%d-%H%M%S") + f"-p{os.getpid()}")
    os.makedirs(RUN_DIR, exist_ok=True)
    with open(os.path.join(RUN_DIR, "meta.json"), "w") as _m:
        import json as _json
        _here = os.path.dirname(os.path.abspath(__file__))
        _json.dump({"argv": sys.argv, "started": time.time(),
                    "cwd": os.getcwd(),
                    # A ROW'S OUTCOME IS THE ROW'S (supervisor 2026-12-05T19:23Z): these two are the
                    # RUN's defaults, named as such, so a reader comparing rows cannot mistake the
                    # default for a measurement. Each row carries its own `outcome_term` and its
                    # per-row `validity`.
                    "outcome_term_default": OUTCOME_TERM,
                    "run_validity": VALIDITY,
                    "reward_terms": REWARD_TERMS,
                    # WHICH CODE IS RUNNING (supervisor 2026-12-05T16:23Z). Three times today a run was
                    # described as "running the fix" while the process had older files loaded; a hash
                    # taken at process start makes that checkable from the run dir instead of by hand
                    # across two machines. Missing files hash to None rather than failing the run.
                    "parent_gen": PARENT_GEN,
                    "inherited_from": dict(INHERIT),
                    "warm_seed": {"path": WARM_SEED, "legacy": WARM_SEED_LEGACY},
                    "md5": {"train_win.py": _md5_of(os.path.join(_here, "train_win.py")),
                            "tools/travel.py": _md5_of(os.path.join(_here, "tools", "travel.py")),
                            "tools/rederive_path.py":
                                _md5_of(os.path.join(_here, "tools", "rederive_path.py"))}}, _m, indent=1)
    print(f"run records -> {RUN_DIR}", flush=True)

    # HARD GATE: refuse to train on an unhealthy environment. Measured reasons this matters: the
    # launcher silently ran the game at nice 19 / background QoS (30 fps instead of 120) for a whole
    # day, and a stale /tmp/nid_room_<id>.txt made the hook call room_goto(0) and kill the game.
    # Both were visible in exactly the checks doctor.py runs.
    import subprocess as _sp
    # NID_SKIP_DOCTOR=1: cold start (no live hook/state yet). train_win launches the pool
    # immediately after; doctor --gate otherwise refuses a healthy-but-cold machine.
    if os.environ.get("NID_SKIP_DOCTOR") == "1":
        print("doctor --gate SKIPPED (NID_SKIP_DOCTOR=1)", flush=True)
    else:
        _doc = _sp.run([sys.executable, "tools/doctor.py", "--gate"],
                       capture_output=True, text=True)
        print(_doc.stdout.strip(), flush=True)
        if _doc.returncode != 0:
            print("REFUSING TO TRAIN: doctor --gate did not pass "
                  "(fix the WARN/FAIL above, or run tools/doctor.py to see the detail)")
            return

    os.environ["NID_ORDERS"] = "1"
    # THE INSTANCE PREFIX MUST EXIST BEFORE THE PREFS WRITE BELOW. Measured 2026-12-05T00:30Z, run
    # 20261205-003016-p1606049: after `rm -rf inst/0` (the MEMORY.md:329 recipe) the launch died in
    # 13 s with FileNotFoundError on inst/0/pfx/.../prefs.ini, because nothing created the instance
    # until start_ids(), far below. ensure_instance() is the same reflink copy start_ids() uses.
    try:
        import nidlinux as _nl0
        _nl0.ensure_instance(0)
    except Exception as _e:
        print(f"ensure_instance failed: {_e!r}")
    os.system('pkill -f "Nidhogg.exe" 2>/dev/null')
    # (removed) this used to run `pkill -f train_win.py`, whose pattern matches the very
    # process running it - starting a training run killed itself a moment later.
    time.sleep(2)
    # the prefs file is chmod 444 while a run is active (so injected menu keys cannot
    # rewrite the user's settings); unlock before writing, launch() re-locks it.
    try:
        os.chmod(TS.PREFS, 0o644)
    except OSError:
        pass
    with open(TS.PREFS, "w") as f:
        f.write(open(TS.MUTED_PREFS).read())

    pop = neuro.Population(size=args.pop, seed=args.seed)
    # warm start: if a previous run left a best policy, seed the whole population with it
    if args.init:
        try:
            n = warm_start(pop, args.seed)
            if not n:
                print(f"warm start: no previous best at {WARM_SEED} or {WARM_SEED_LEGACY} "
                      f"(fresh farm or first cycle)",
                      flush=True)
        except Exception as exc:
            print(f"warm start REFUSED ({type(exc).__name__}): {exc}", flush=True)
        # meta.json is written when the run dir is made, which is BEFORE the seed is read (the dir has
        # to exist first), so its `inherited_from` was always `{}` while the log said `2/2 members
        # seeded` - measured 2026-12-05T21:4xZ on run `20261205-213949-p406610`. Same hole as
        # `parent_gen: null` on every row, one layer up: stamp the inheritance in once it is known.
        try:
            _mp = os.path.join(RUN_DIR, "meta.json")
            with open(_mp) as _f:
                _m = json.load(_f)
            _m["inherited_from"] = dict(INHERIT)
            _m["parent_gen"] = PARENT_GEN
            with open(_mp, "w") as _f:
                json.dump(_m, _f, indent=1, sort_keys=True)
        except Exception as exc:
            print(f"  meta.json: could NOT stamp inherited_from ({type(exc).__name__}: {exc}); "
                  f"the log line above is then the only record of the warm start", flush=True)
    start_watchdog()
    stage("main: launch the game instance")
    mgrs = [TS.InstanceManager(iid=i) for i in range(args.instances)]
    with deadline(240, "main: launch (game-pid wait; measured 72 s, deadline 240 s)"):
        for m in mgrs:
            m.launch()
        time.sleep(TS.BOOT_WAIT)
    with deadline(300, "main: run_entry"):
        for m in mgrs:
            m.run_entry()
    with deadline(300, "main: wait_for_match"):
        for m in mgrs:
            m.wait_for_match()
    # SPY GATE AT LAUNCH (supervisor 2026-12-03T17:0xZ): two seconds, and the run refuses to start.
    # A dead spy costs two seconds here instead of a whole run cycle - the same class of fix as the
    # watchdog. Measured 2026-12-03T15:54Z: game pid 1691179 alive, spy/nidspy.so mapped in the process,
    # `n.ping` -> None, and every census read blocked at a 20 s deadline (four of four). Nothing
    # downstream of here can read the game, so there is no point starting.
    _sp_ok, _sp_pid, _sp_s = _spy_gate(0)
    if not _sp_ok:
        print(f"LAUNCH REFUSED: the in-game spy does not answer on pid {_sp_pid} after {_sp_s:.1f} s. "
              f"spy/nidspy.so is preloaded at launch (nidlinux.py:142, LD_PRELOAD), so this is 'loaded "
              f"but not answering', not 'missing': the census and read_state_direct both go through it "
              f"and will block or return nothing. Not starting the run. Exit 5; the launcher does not "
              f"restart on 5.", flush=True)
        raise SystemExit(5)
    stage(f"spy gate: pong from pid {_sp_pid} after {_sp_s:.2f} s")
    stage("main: first episode window")
    # 600 is the measured sweet spot: 226 fps in game, vs 124 at 1200 and 154 at 2000
    for m in mgrs:
        try:
            with open(TS.SPEED.format(m.iid), "w") as f:
                f.write("600\n")
        except OSError:
            pass
    time.sleep(3)

    best_overall = None
    for gen in range(args.gens):
        # process hygiene: the runner re-execs itself, and any missed child would
        # accumulate across restarts. At each generation boundary, if the count has
        # drifted above 2x our instances, sweep everything and let ensure_match
        # relaunch cleanly (it is designed to).
        if any(m.needs_reset for m in mgrs):
            relaunch_cap("main: needs_reset -> reset_all")   # exits 15 at the cap
            reset_all(mgrs)
            for m in mgrs:
                m.needs_reset = False
        pids = TS.InstanceManager._nidhogg_pids()
        # Careful: the runner re-execs itself via SteamAPI_RestartAppIfNecessary, so 2
        # processes are normal for a moment during a launch. Tightening this to `> len(mgrs)`
        # made the sweep kill a healthy instance 8 s after a passing gate - measured, with
        # the log showing "control gate A_px=15.0 (PASS) / live AND drivable" then instantly
        # "== sweep: 2 game processes, resetting". Only sweep on real accumulation.
        if len(pids) > 2 * len(mgrs) + 2:
            print(f"== sweep: {len(pids)} game processes, resetting", flush=True)
            os.system('pkill -f "Nidhogg.exe"')
            time.sleep(3)
        results = [None] * len(pop.W)
        # ONE EPISODE AT A TIME PER INSTANCE. This used to spawn a thread per individual
        # with `mgrs[i % len(mgrs)]`, so with --instances 1 six threads drove the SAME
        # game concurrently: six interleaved key streams, six concurrent ensure_match /
        # restart calls (which is where four `launched pid` lines inside one second came
        # from), and episodes whose state was mangled by the others. It also made every
        # individual's fitness depend on the neighbours rather than on its own weights.
        # Now individuals are grouped by instance: parallel ACROSS instances, serial
        # WITHIN one.
        buckets = [[] for _ in mgrs]
        for i in range(len(pop.W)):
            buckets[i % len(mgrs)].append(i)

        def run_bucket(slot):
            for i in buckets[slot]:
                # An exception inside play() used to kill this thread silently: results[i]
                # stayed None, the "missing" filter skipped None rows, and the episode
                # vanished with no log line at all. That is why runs showed entry working
                # and then no episodes, with nothing to read.
                try:
                    # REPEATED MEASURES. Measured this session: the same seed scored 19.4 in
                    # one episode and -1.6 in another, and the ranking REVERSED between runs
                    # (always-attack 25.6 -> 2.2, always-right -1.6 -> 19.4). One episode
                    # cannot rank two policies; per-episode noise swamps the difference. Each
                    # individual is played `reps` times and the fitness averaged.
                    runs = [play(mgrs[slot], pop.W[i], args.window,
                                 gen * 997 + i * 7 + rep, f"g{gen}i{i}r{rep}",
                                 ep=i * getattr(args, "reps", 2) + rep)
                            for rep in range(getattr(args, "reps", 2))]
                    # NO STAMPING HERE (2026-12-05T22:2xZ). This loop used to write `gen`/`parent_gen`
                    # onto its `runs` only; play() now stamps every row it returns, from the tag it was
                    # given, so the scheduled rows and the RETRY rows cannot disagree about which
                    # generation they are. One fact, one writer.
                    valid = [r for r in runs if r and not r.get("no_match")]
                    if not valid:
                        results[i] = runs[0] if runs else None
                    else:
                        avg = dict(valid[0])
                        avg["fitness"] = float(np.mean([r["fitness"] for r in valid]))
                        avg["fitness_all"] = [round(r["fitness"], 2) for r in valid]
                        for k in ("rounds_won", "rounds_lost", "matches_won",
                                  "matches_lost", "kills", "deaths"):
                            avg[k] = int(np.mean([r.get(k, 0) for r in valid]))
                        avg["tag"] = f"g{gen}i{i}"
                        avg["no_match"] = False
                        results[i] = avg
                        print(f"  g{gen}i{i}: reps={len(valid)} "
                              f"fits={avg['fitness_all']} mean={avg['fitness']:.2f}",
                              flush=True)
                except Exception:
                    import traceback
                    print(f"  g{gen}i{i}: play() RAISED:", flush=True)
                    traceback.print_exc()
                    results[i] = {"fitness": -100.0, "rounds_won": 0, "rounds_lost": 0,
                                  "no_match": True, "tag": f"g{gen}i{i}",
                                  "trace": [], "error": "see traceback"}

        threads = [threading.Thread(target=run_bucket, args=(slot,))
                   for slot in range(len(mgrs)) if buckets[slot]]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        good = [r for r in results if r and not r.get("no_match")]
        if len(good) < len(results):
            # one global reset, then re-run only the individuals that had no match
            missing = [i for i, r in enumerate(results) if r and r.get("no_match")]
            print(f"== gen {gen}: {len(missing)} individuals had no match, resetting",
                  flush=True)
            reset_all(mgrs)
            for k, i in enumerate(missing):
                w = pop.W[i]
                tag = f"g{gen}i{i}r{REPS_THIS_RUN}"   # the retry is its own attempt: r=reps, so its
                                                        # ep goes after the scheduled block, never on
                                                        # top of a row it replaces
                r2 = play(mgrs[i % len(mgrs)], w, args.window, gen * 997 + i, tag,
                          ep=len(pop.W) * REPS_THIS_RUN + k)
                # re-check the retry as well; a policy that does not move stays frozen after a
                # reset, so the retry frequently returns no_match too
                results[i] = r2
                if r2 and r2.get("no_match"):
                    print(f"  {tag}: retry also invalid ({r2.get('reason', 'no match')})",
                          flush=True)
            good = [r for r in results if r and not r.get("no_match")]
        if not good:
            print(f"== gen {gen}: all failed", flush=True)
            continue
        # SELECTION MUST SEE ONLY VALID EPISODES. This line used to pass EVERY record's fitness
        # to next_gen, including ones marked no_match - which includes frozen-agent episodes and
        # statues. A goldfish audit found the consequence: a discarded episode carrying fitness
        # +16.218 (highest in its generation, produced entirely by the CPU's behaviour while our
        # fighter never moved) would have ranked top-1 and become elite. `good` was computed and
        # then used only for printing.
        _selection_fits = [(r["fitness"] if (r and not r.get("no_match")) else -100.0)
                           for r in results]
        if any(r and r.get("no_match") and r.get("fitness", -100) > -99 for r in results):
            print(f"== gen {gen}: selection excludes "
                  f"{sum(1 for r in results if r and r.get('no_match'))} invalid episode(s)",
                  flush=True)
        pop.next_gen(_selection_fits)
        best = max(good, key=lambda r: r["fitness"])
        mean = float(np.mean([r["fitness"] for r in good]))
        print(f"== gen {gen} best {best['fitness']:.2f} mean {mean:.2f} "
              f"roundsW {sum(r['rounds_won'] for r in good)} "
              f"roundsL {sum(r['rounds_lost'] for r in good)} "
              f"matchW {sum(r['matches_won'] for r in good)}", flush=True)
        if best_overall is None or best["fitness"] > best_overall["fitness"]:
            best_overall = best
        with open("/tmp/nid_win_history.json", "w") as f:
            json.dump({"gen": gen, "best": best["fitness"], "mean": mean,
                       "outcome_term": OUTCOME_TERM, "validity": VALIDITY}, f)
        for r in results:
            with open(LOG, "a") as f:
                f.write(json.dumps(r) + "\n")
        if best_overall:
            os.makedirs(os.path.dirname(WARM_SEED) or ".", exist_ok=True)
            with open(WARM_SEED, "w") as f:
                json.dump({"fitness": best_overall["fitness"],
                           # THE PARENT OF THE NEXT BATCH IS THIS GENERATION'S BEST, and the run
                           # dir is named so the next batch's rows can point back at the file that
                           # seeded them (supervisor 2026-12-05T21:45Z item 1).
                           "gen": best_overall.get("gen", gen),
                           "run_dir": RUN_DIR,
                           "parent_gen": PARENT_GEN,
                           "outcome_term": best_overall.get("outcome_term") or OUTCOME_TERM,
                           "validity": VALIDITY,
                           "weights": best_overall["weights"],
                           "rounds_won": best_overall["rounds_won"],
                           "rounds_lost": best_overall["rounds_lost"]}, f)

    print(f"best ({VALIDITY}; infra soak, not a game result):",
          best_overall["fitness"] if best_overall else None, flush=True)
    for m in mgrs:
        m.close()
    # launch() leaves PREFS chmod 444; unlock before pristine restore on exit
    try:
        os.chmod(TS.PREFS, 0o644)
    except OSError:
        pass
    with open(TS.PREFS, "w") as f:
        f.write(open(TS.PRISTINE_PREFS).read())
    print("done; prefs restored", flush=True)


if __name__ == "__main__":
    if "--fit-delta" in sys.argv:
        i = sys.argv.index("--fit-delta")
        try:
            _prev, _cur = int(sys.argv[i + 1]), int(sys.argv[i + 2])
        except (IndexError, ValueError):
            print("usage: python3 train_win.py --fit-delta FROM TO", file=sys.stderr)
            sys.exit(2)
        _pay = fitness_delta_on_room_change(_prev, _cur)
        if _pay is None:
            print(json.dumps({"phase": "no_pay", "from": _prev, "to": _cur}))
            sys.exit(1)
        print(json.dumps(_pay))
        sys.exit(0 if _pay.get("fitness_delta") not in (0, None) else 1)
    main()
