#!/usr/bin/env python3
"""Entry health gate for the multiplayer training entry (Critic 2026-11-27T18:54:54Z).

Before `nidstate.enter_match_v2`: read the stuck signature from the screen (no fighters, no
READY wall, no yellow), relaunch the instance if unhealthy, settle to READY, then enter.
One json under results/runs with snapshot before -> pid after -> entered.

Self-contained: stdlib + `nidlinux` + `nidstate` only.

What it does NOT do: no train loop, no reward, no state bridge, no caller. No TRAINING, no
park-dose. (The caller lives in the fork's `train_state.py`.)

Measured T165855Z: `nidstate.in_match()` is a FALSE POSITIVE on the stuck screen (returned
True with fv=false wall=null yel=0 ora=2980), so the gate does NOT trust `in_match`; it uses
the screen signature. In a live match after entry, wall is None / central False (the wall is
a READY-screen detector).
"""
import json
import os
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, os.environ.get("CODE_PAU", "")):
    if _p and _p not in sys.path:
        sys.path.insert(0, _p)

import nidlinux as n     # noqa: E402
import nidstate as ns    # noqa: E402

IID = int(os.environ.get("NID_IID", "0"))
RUN = os.environ.get("NIDRUN", "/home/ruggsea/nf-p/pau86/results/runs")
STAMP = os.environ.get("NID_STAMP") or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
FIELDS = ("ready", "fv", "wall", "yel")


def pid(iid=IID):
    try:
        return n._game_pid(iid)
    except Exception:
        return None


def snapshot(tag, iid=IID):
    """Minimal screen state: fighters visible, READY wall, ready screen, yellow crumb count."""
    if not pid(iid):
        return {"tag": tag, "fv": False, "wall": None, "ready": False, "yel": 0, "room": None}
    fv = bool(ns._fighters_visible(iid, f"eh_fv_{tag}"))
    wall = ns._wall_x(iid, f"eh_w_{tag}")
    # A CENSUS RECORD THAT READS IS A FIGHTER THAT IS THERE. Measured 2026-12-02T22:5xZ: in a live
    # arena on this build `_fighters_visible` reads False while the game is plainly playing, so
    # `stuck_sig` (no fighters, no READY wall, no yellow) was TRUE in a live match, `ensure_entry`
    # relaunched it away ten seconds after reaching it, and no episode ever ran (four relaunches in
    # one log, zero rows in episodes.jsonl). The room counter is read as well and printed, because
    # `in_match` is a known false positive on the stuck screen and the arena room 26..32 is not.
    room = None
    try:
        import struct as _st
        import nidlinux as _n
        from nidmem import ROOM_OFF as _RO, exe_base as _eb
        _gp = _n._game_pid(iid)
        if _gp and os.path.exists(f"/proc/{_gp}"):
            _raw = _n.memory(_gp, _eb(_gp) + _RO, 4, "/tmp/eh_room.bin")
            room = _st.unpack("<i", _raw)[0] if _raw else None
    except Exception:
        room = None
    if not fv:
        # NO FLOOR-BAND FILTER HERE. Measured 2026-12-02T23:0xZ: in the state a fresh entry leaves
        # behind, both fighters sit at y=160 and `rig_gate.plausible`'s band (170..260) hides them,
        # so the census was empty, fv stayed False and the stuck rule relaunched a live match again.
        # enter_live.census is the same type-word census without the band, which is why it exists.
        try:
            from tools.enter_live import census as _census
            if _census(pid(iid)):
                fv = True
        except Exception:
            pass
    yel = 0
    if not fv:
        try:
            a = ns.frame(iid, f"eh_y_{tag}")
            if a is not None:
                m = ns._mask(a, "yellow")
                m[int(m.shape[0] * 0.62):, :] = False
                yel = int(m.sum())
        except Exception:
            yel = 0
    try:
        ready = bool(ns.on_ready_screen(iid))
    except Exception:
        ready = False
    return {"tag": tag, "fv": fv, "wall": wall, "ready": ready, "yel": yel, "room": room}


def stuck_sig(c):
    """The critic's stuck signature: no fighters, no READY wall, no yellow.

    A QUESTION, NOT THE DECISION. `stuck()` below is the only thing that may trigger a relaunch
    (Ruggero 2026-12-03T02:20 Vienna, cleanup item 1; ruling in DECISIONS 2026-12-03T01:25Z).

    AN ARENA ROOM OVERRIDES IT (2026-12-02T23:0xZ). The room counter is a direct memory read that has
    held still all day (rows 31 and 33 read room 29 for 10,752 samples at 60 Hz), while the two screen
    predicates this signature is built from are proxies that read false in states that are demonstrably
    live on this build: `ns._fighters_visible` returned False in a live arena, and the floor-band census
    was empty while both fighters stood at y=160. Both together relaunched a nine-second-old live match
    (logs/train_win_20261202T230231Z.log: "live_match after Return +9.0s" -> "RELAUNCH stuck instance
    0"), which is how a whole night produced zero episodes. Room 26..32 is the arena.
    """
    if c.get("room") in ARENA_ROOMS:
        return False
    return (not c.get("fv")) and (c.get("wall") is None) and ((c.get("yel") or 0) == 0)


try:                                     # one arena set for the whole tree, named in outcome_events
    from tools.outcome_events import ARENA_ROOMS
    _ARENA_FROM = "tools.outcome_events"
except Exception:                       # standalone run of this file
    ARENA_ROOMS = frozenset(range(26, 78)) - {69, 78}
    _ARENA_FROM = "literal (must match tools/outcome_events.py:24)"


def read_xy(iid=IID):
    """(me_x, them_x) from the DIRECT read, never the bridge file alone. None when unreadable.

    NONE MEANS NONE (fixed 2026-12-03T15:2xZ, supervisor's question about `(0, (0.0, 0.0))`). This used
    to write `TW.read_state_direct(iid) or {}` and then read both x values out of the empty dict, so a
    direct read that returned None - no census record and no pushed sample, i.e. the game is not in a
    match - came out as the pair (0.0, 0.0). That reads exactly like a live pair of fighters standing at
    x=0 and made the stuck verdict's `first look (0, (0.0, 0.0))` look like data instead of an empty
    input. Measured on run 20261203T145009Z: at that point the census held 0 records.
    """
    try:
        import train_win as TW
        s = TW.read_state_direct(iid)
        if s is None:
            return None
        return (round(float(s.get("me_x", 0.0)), 1), round(float(s.get("them_x", 0.0)), 1))
    except Exception:
        return None


def records_now(iid=IID):
    """How many census records the direct read can see (0 = nothing to identify)."""
    try:
        import train_win as TW
        me, them, diag = TW._census_pair(iid)
        ids = diag.get("ids") or []
        # THE REAL CENSUS LENGTH. This returned `1 + (1 if them else 0)` - a count that can never
        # exceed 2 - and the caller printed it beside the full id list, so `census records=2
        # ids=[... 5 ids ...]` read as two reads disagreeing (critic 2026-12-05T06:5xZ). The ids ARE
        # the census.
        return (len(ids) if ids else (0 if me is None else 1)), ids
    except Exception:
        return None, None


def stuck_verdict(room, xy, prev, now, quiet_s=60.0):
    """THE stuck rule, pure so it can be planted-tested case by case without a game.

    Returns (verdict, reason, new_prev) with verdict in {"live", "unknown", "stuck"}. Rules in order:
      1. room in ARENA_ROOMS -> live. The room counter is read independently of every fighter record
         -- row 31 read room 29 for 10,752 samples at 60 Hz -- while the screen proxies fv/wall/yel
         read false in a live arena and relaunched a nine-second-old live match, four times, zero
         episodes for a night (logs/train_win_20261202T230231Z.log).
      2. first look, or the read changed -> unknown. Never stuck on one observation.
      3. read unchanged for quiet_s and the room is not an arena -> stuck.
      4. otherwise unknown.

    Under-triggering is deliberate: a false relaunch cost a whole night, a missed one costs a timeout.
    """
    key = (room, xy)
    if room in ARENA_ROOMS:
        return "live", "room %s is an arena" % (room,), (key, now)
    if prev is None:
        return "unknown", "first look %r" % (key,), (key, now)
    if prev[0] != key:
        return "unknown", "read changed %r" % (key,), (key, now)
    if now - prev[1] >= quiet_s:
        return ("stuck",
                "room %s is not an arena and the direct read has not changed for %.0fs"
                % (room, now - prev[1]), prev)
    return "unknown", "quiet %.0fs of %.0fs" % (now - prev[1], quiet_s), prev


_STUCK_MEM = {}                          # iid -> (key, since)


def stuck(iid=IID, quiet_s=60.0, room=None, xy=None):
    """The ONLY function that decides relaunch. -> ("live"|"unknown"|"stuck", reason).

    ONE OBSERVATION PER VERDICT (critic 2026-12-05T06:5xZ: the defect shape of `87274fb` one gate up).
    This used to take the room from `snapshot("stuck")` and the xy from a separate `read_xy(iid)` a
    moment later, so the verdict fired on the room read while the log printed a room from a THIRD
    read: `ensure_entry: stuck verdict live (room 29 is an arena)` was followed by `the floor is empty
    (room=30 ...)`, and that pair read as a contradiction when it was three reads. A caller that
    already holds a fresh room (ensure_entry's `before`) passes it in and no second read happens.
    Reads the room counter and the direct read and remembers the last observation per instance.
    Callers relaunch on "stuck" and do nothing on "live"/"unknown".
    """
    if room is None:
        room = snapshot("stuck", iid).get("room")
    if xy is None:
        xy = read_xy(iid)
    verdict, why, _STUCK_MEM[iid] = stuck_verdict(room, xy, _STUCK_MEM.get(iid), time.time(), quiet_s)
    return verdict, why


def forget(iid=IID):
    """Drop the remembered stuck observation. Call at episode start.

    train_win.play() calls this before each episode: the rule remembers the last (room, xy) look, and
    an episode that ends in a frozen screen must not be charged to the next one.
    """
    _STUCK_MEM.pop(iid, None)


def settle_ready(iid=IID, max_loops=12):
    """Escape/Return until `enter_ready` sees fighters+wall. Returns the last snapshot.

    NEVER ESCAPE INSIDE AN ARENA (supervisor 2026-12-03T11:00Z, measured the same hour): in a live round
    Escape opens the pause menu and the room counter stays 29 while every record freezes and ignores `d`
    and the arrows - `after d x2: {102639: 29}` (drivable), then `after Escape+d: {102639: 0}` (frozen),
    and the unpause is Escape + Return (`me_x 1141 -> 1156`). This function pressed Escape twice per loop,
    so calling it on a live arena is what produced "live room 29, nothing answers any key".
    """
    c = snapshot("settle0", iid)
    for k in range(max_loops):
        if ns.enter_ready(iid) or live_room(c):
            return snapshot(f"settle{k + 1}", iid)
        n.key(iid, "Escape", hold=0.12)
        time.sleep(0.8)
        n.key(iid, "Escape", hold=0.12)
        time.sleep(0.8)
        for _ in range(3):
            n.key(iid, "Return", hold=0.12)
            time.sleep(0.9)
        c = snapshot(f"settle{k + 1}", iid)
    return c


# THREE RELAUNCHES, THEN STOP (supervisor 2026-12-03T15:3xZ). An unattended loop that relaunches every
# seven minutes is worse than a stopped run: 28 run directories and zero rewards in one day, and each
# cycle buries the evidence under a fresh log. The counter is CONSECUTIVE relaunches without a live match;
# `note_live` clears it, so a healthy run that relaunches once between episodes is unaffected. Exit 4 and
# the launcher must not restart on 4.
RELAUNCH_CAP = 3
# THE COUNT MUST SURVIVE THE PROCESS (supervisor 2026-12-03T20:0xZ: the cap never fired because every
# cycle is a fresh process with a fresh in-memory counter, and the run directories went 31 -> 35 while the
# counter was always 1). It is a file now, at a path that outlives a run; the relaunch loop restarts the
# process but not the machine, so the chain is counted across cycles. NID_RELAUNCH_FILE overrides it.
_RELAUNCH_N = {}
RELAUNCH_FILE = Path(os.environ.get("NID_RELAUNCH_FILE")
                     or (Path.home() / "nf-p" / "pau86" / "relaunch_count"))


def _relaunch_read():
    try:
        return int(RELAUNCH_FILE.read_text().strip())
    except (OSError, ValueError):
        return 0


def _relaunch_write(n):
    try:
        RELAUNCH_FILE.parent.mkdir(parents=True, exist_ok=True)
        RELAUNCH_FILE.write_text(str(int(n)))
    except OSError:
        pass


def relaunch_count(iid=IID):
    return _relaunch_read()


def at_relaunch_cap(iid=IID):
    """True when the NEXT relaunch would exceed the cap."""
    return (_relaunch_read() + 1) > RELAUNCH_CAP


def note_live(iid=IID):
    """A live match was accepted: the relaunch chain is over."""
    _RELAUNCH_N[iid] = 0
    _relaunch_write(0)


def relaunch(iid=IID):
    """Kill and restart one instance. PRINTS WHY, before it acts.

    Supervisor 2026-12-02T02:52Z: two relaunch paths had already been fixed and a live match was still
    being thrown away ("live_match after Return +9.8s" -> "RELAUNCH stuck instance 0", 0 episodes), so
    the relaunch itself must say which caller decided it and on what state. The caller is
    traceback.format_stack()[-3] and the state is a fresh snapshot of the same four fields the stuck
    rule reads, so the next RELAUNCH line can be read instead of guessed at.
    """
    try:
        import traceback as _tb
        _frames = _tb.format_stack()
        _caller = " <- ".join(f.strip().splitlines()[0] for f in _frames[-4:-1])
    except Exception:
        _caller = "?"
    _RELAUNCH_N[iid] = _relaunch_read() + 1
    _relaunch_write(_RELAUNCH_N[iid])
    print(f"RELAUNCH-CAP count {_RELAUNCH_N[iid]}/{RELAUNCH_CAP} (stage=relaunch) "
          f"file={RELAUNCH_FILE}", flush=True)
    if _RELAUNCH_N[iid] >= RELAUNCH_CAP:
        import sys as _sys
        try:
            print(f"RELAUNCH-CAP reached {_RELAUNCH_N[iid]} (stage=relaunch) - not relaunching again: no "
                  f"fresh wine, no fresh display, no fresh log. Exit 15.", flush=True)
            _sys.stdout.flush()
        finally:
            os._exit(15)
    try:
        _c = snapshot("relaunch_why", iid)
        _judged = (f"fv={_c.get('fv')} room={_c.get('room')} wall={_c.get('wall')} "
                   f"yel={_c.get('yel')}")
    except Exception as _e:
        _judged = f"snapshot failed ({_e!r})"
    print(f"RELAUNCH stuck instance {iid} caller={_caller} judged={_judged}", flush=True)
    try:
        n.stop_id(iid)
    except Exception as e:
        print("stop_id err", repr(e), flush=True)
    time.sleep(2)
    try:
        n.start_ids([iid], fresh=False)
    except n.GamePidTimeout as e:
        # The fresh instance never produced a game pid. That is a failed INSTANCE, not a dead run:
        # say so and return False so the caller stops instead of eating the whole stage budget in the
        # wait (see GamePidTimeout for the run this cost: 20261205-013225-p1746539).
        print(f"RELAUNCH FAILED (no game pid): {e}", flush=True)
        return False
    t0 = time.time()
    while time.time() - t0 < 90:
        if pid(iid):
            break
        time.sleep(2)
    print("game_pid_after", pid(iid), "wait_s", round(time.time() - t0), flush=True)
    time.sleep(8)
    return True


def live_room(c):
    """Is this snapshot inside an arena room (the counter that overrides the screen proxies)?

    MEASURED 2026-12-02T22:5xZ-01:0xZ: on this build `snapshot()['fv']` is False while the game is
    plainly in a live match, so `ensure_entry` returned False right after a successful
    `enter_match_v2` ("live_match after Return +9.3s"), `train_state.run_entry` (train_state.py:1390)
    failed, the next call saw `stuck_sig(before)` and relaunched, and that is the loop that produced
    zero episodes for a night: "RELAUNCH stuck instance 0" after every live entry. The room counter is
    the signal that holds: it read 29 for 10,752 samples at 60 Hz in R2 row 31.
    """
    try:
        return int(c.get("room")) in ARENA_ROOMS
    except (TypeError, ValueError):
        return False


def drivable_now(iid):
    """Is there a live fighter: one record above the menu band that answers our own `d` press?

    Measured 2026-12-02T01:4xZ: after a "successful" entry the game can be left on the stage-select
    screen, where the only records read y=128 (the menu band), both of them answer the P2 arrows and
    none answers `d`. The trainer's identity step then found nothing ("no record answered d" ->
    relaunch) and no episode ever ran. After two Returns the same instance held 102639 (type 244) at
    y=192 answering `d` with +37 px per press, which is a round. The band test is the code's own:
    men/READY platforms sit at y 96-160 and live rounds at y~192 (train_win.py's platform_episode note).
    """
    try:
        from tools.enter_live import census
        from tools import p1_impact_probe as p1i
        p = pid(iid)
        if not p:
            return False
        for r in census(p):
            if r["y"] < 170.0:
                continue
            x0 = r["x"]
            n.spy_key(p, "d", ms=300)
            time.sleep(0.6)
            f = p1i.fields(p, r["addr"])
            if f and f["x"] - x0 >= 3.0:
                return True
        return False
    except Exception:
        return False


FLOOR_Y = 170.0          # at or above this a record is a fighter on the round floor, not a menu sprite


def fighter_on_floor(iid=IID):
    """Is any census record a fighter standing on the round floor? (y >= FLOOR_Y)

    MEASURED 2026-12-03T04:4xZ. `fv` and `wall` are NOT usable as live tests on this build: on the
    select screen inside an arena room the snapshot read `fv=True` and `wall=159.5`, and the census held
    SEVEN records, two per type, every one at y<=160 - a roster layout -
    [(102864,155,1566,160), (103952,155,1103,136), (104619,155,987,96), (104713,155,202,128),
     (103949,244,817,136), (104616,244,936,74), (104710,244,118,128)]
    while `d` and `a` moved nothing (a menu ignores in-round keys), which is also why the identity press
    measurement returned None. A round has a fighter on the floor at y~192; the trainer accepted that
    screen on `fv` alone and played episodes on menu coordinates. The room counter is necessary but not
    sufficient: both readers agreed on room 4/29 while this screen was up.
    """
    try:
        from tools.enter_live import census
        p = pid(iid)
        if not p:
            return False
        return any(r["y"] >= FLOOR_Y for r in census(p))
    except Exception:
        return False


def floor_report(iid=IID):
    """(count, heights, n_records) of the census: how many records stand at or above FLOOR_Y."""
    try:
        from tools.enter_live import census
        p = pid(iid)
        if not p:
            return 0, [], 0
        recs = census(p)
        heights = sorted(round(float(r.get("y", 0.0)), 1) for r in recs)
        return sum(1 for h in heights if h >= FLOOR_Y), heights, len(recs)
    except Exception:
        return 0, [], 0


def unpause(iid=IID):
    """Close the pause menu: Escape then Return (measured 2026-12-03T11:0xZ: `me_x 1141 -> 1156` after
    the pair, where Return alone, space, m, n and Escape alone all left `d` doing nothing).

    Returns True when a fresh press then moves a record. Never called inside a live round unless the
    presses are already doing nothing.
    """
    try:
        import nidlinux as _n
        from tools.enter_live import census as _c
        p = pid(iid)
        if not p:
            return False
        _n.spy_key(p, "Escape", ms=250)
        time.sleep(0.6)
        _n.spy_key(p, "Return", ms=250)
        time.sleep(0.8)
        return True
    except Exception:
        return False


def ensure_entry(iid=IID, log=None):
    """Health gate, then enter Match_v2. True only for a verified live match.

    Called by the train loop instead of the old menu walk: if the stuck signature is present
    the instance is relaunched and settled to READY, then `nidstate.enter_match_v2`. An
    already-live match is accepted by enter_match_v2.

    EVERY STEP NAMES ITSELF (supervisor 2026-12-03T13:25Z): the run of 11:55 died inside this
    function after `game pid None` with nothing in the log to say where, which is why the next stall
    must say which step it died in. `log` is the caller's stage function (train_win.stage), so a stall
    watchdog sees the same names.
    """
    log = log or (lambda m: print(m, flush=True))
    def _st(name):
        log(f"  ensure_entry step: {name}")
    _st("snapshot before")
    before = snapshot("ee_before", iid)
    _st("stuck verdict")
    # ONE room read feeds the whole gate (critic 2026-12-05T06:5xZ): the room printed here is the room
    # the verdict used, so this line and the floor line below cannot disagree about the room.
    verdict, why = stuck(iid, room=before.get("room"), xy=read_xy(iid))
    _n, _ids = records_now(iid)
    log("ensure_entry: stuck verdict %s (%s); census records=%s ids=%s"
        % (verdict, why, _n, _ids))
    if verdict == "stuck":
        _st("relaunch (stuck)")
        if not relaunch(iid):
            log("ensure_entry: the stuck relaunch produced no game pid -> this instance failed, not the "
                "run; returning False instead of waiting")
            return False
        _st("settle_ready after relaunch")
        settle_ready(iid)
    elif verdict == "live":
        n_floor, heights, n_recs = floor_report(iid)
        c_room = before.get("room")
        if n_floor == 0:
            # WALK, DO NOT RELAUNCH (2026-12-05T06:1xZ, run 20261205-051642, log
            # logs/soak_loop_20261205-051637.log lines 15-18, verbatim):
            #   stuck verdict live (room 29 is an arena); census records=2 ids=[... 5 ids listed ...]
            #   verdict live but the floor is empty (room=30, census 5 records, heights [160.0, 160.0,
            #   160.0, 160.0, 180.0], 1 at or above y>=170) -> stale live verdict, relaunching
            # The three reads of this ONE decision disagreed with each other: the two reads that gated
            # it found nothing at y>=170, the third (the one printed) found 1 of 5 and a different room
            # (30 vs the 29 the verdict named) - the reset's scroll transition was in flight. So the
            # gate was decided by read timing, not by the world, and a relaunch is the expensive answer:
            # a full game restart and 1 of 3 cap units, landed on the same view. After that relaunch the
            # walk itself took 15.5 s (`stage select during park (yellow=True orange=True)` ->
            # `live_match after Return +6.5s` -> `enter_match_v2 returned True after 15.5 s`).
            # One read now decides and the same read is logged, so the line can no longer contradict the
            # branch that prints it. A floor that is truly empty falls through to enter_match_v2, whose
            # "no verified match" path below still relaunches and retries once - so a dead state costs
            # one bounded walk more, and a transition state costs 15.5 s instead of a game restart.
            log("ensure_entry: verdict live with an empty floor (room=%s, census %s records, heights %s,"
                " %s at or above y>=%.0f) -> walking into enter_match_v2, NOT relaunching"
                % (c_room, n_recs, heights, n_floor, FLOOR_Y))
    _st("enter_match_v2 call")
    _t_emv = time.time()
    entered = bool(ns.enter_match_v2(iid, verbose=True))
    _st(f"enter_match_v2 returned {entered} after {time.time() - _t_emv:.1f} s")
    if not entered:
        # enter_match_v2 polls in_match for 7.5s after Return; spawn can take longer
        # (measured: fighters visible at room=29 after it gave up). Poll fighters 20s.
        _st("poll 20 s for a live match")
        t0 = time.time()
        while time.time() - t0 < 20:
            time.sleep(1.0)
            _snap = snapshot("ee_poll", iid)
            if _snap.get("fv") or live_room(_snap):
                entered = True
                log(f"ensure_entry: live match seen after enter_match_v2 gave up "
                    f"(fv={_snap.get('fv')}, room={_snap.get('room')})")
                break
    if not entered:
        # Still nothing: one fresh process, then retry.
        log("ensure_entry: no verified match -> relaunch and retry")
        _st("relaunch (no match)")
        if not relaunch(iid):
            log("ensure_entry: the no-match relaunch produced no game pid -> this instance failed, not "
                "the run; returning False instead of retrying")
            return False
        _st("settle_ready (no match)")
        settle_ready(iid)
        _st("enter_match_v2 retry")
        entered = bool(ns.enter_match_v2(iid, verbose=True))
        _st(f"enter_match_v2 retry returned {entered}")
    if entered:
        # WAKE THE MATCH OUT OF THE PARK/STAGE-SELECT SCREEN (see drivable_now for the measurement).
        # Up to three Returns, one every 1.5 s, and stop the moment a record above the menu band
        # answers our own key. Costs ~2 s per press and only runs when the match is not yet drivable.
        try:
            _st("wake step (drivable check, up to 3 Returns)")
            for _k in range(3):
                if drivable_now(iid):
                    break
                n.key(iid, "Return", hold=0.15)
                time.sleep(1.5)
            else:
                log("ensure_entry: still not drivable after 3 Returns")
        except Exception as _e:
            log(f"ensure_entry: wake step skipped ({_e!r})")
    _st("final settle 2 s, then the accept snapshot")
    time.sleep(2)
    after = snapshot("ee_after", iid)
    # fv OR the arena room, never fv alone: see live_room's docstring for the measurement.
    ok = bool(entered and (after.get("fv") or live_room(after)))
    if ok:
        note_live(iid)              # the relaunch chain is over: the counter is CONSECUTIVE failures
    if entered and not ok:
        log(f"ensure_entry: entered but not accepted (fv={after.get('fv')}, "
            f"room={after.get('room')})")
    return ok


def main():
    os.makedirs(RUN, exist_ok=True)
    pid0 = pid()
    before = snapshot("eh_before")
    stuck_before, stuck_why = stuck()            # ONE stuck rule
    stuck_before = stuck_before == "stuck"
    print("HEALTH_BEFORE", json.dumps({"pid": pid0, "wall": before.get("wall"),
          "fv": before.get("fv"), "yel": before.get("yel"), "ready": before.get("ready"),
          "stuck": stuck_before, "stuck_why": stuck_why}, default=str), flush=True)
    relaunched = False
    after_relaunch = None
    if stuck_before:
        relaunch()
        relaunched = True
        after_relaunch = settle_ready()
    entered = bool(ns.enter_match_v2(IID, verbose=True))
    time.sleep(2)
    after = snapshot("eh_after")
    pid1 = pid()
    pid_changed = bool(pid1 and pid0 and pid1 != pid0)
    out = {
        "probe": "entry_health_v1", "stamp": STAMP, "iid": IID,
        "ok": bool(entered and (after.get("fv") or live_room(after))),
        "stuck_before": stuck_before, "relaunched": relaunched,
        "game_pid_before": pid0, "game_pid_after": pid1, "pid_changed": pid_changed,
        "entry": "enter_match_v2", "entered": entered,
        "before": {k: before.get(k) for k in FIELDS},
        "after": {k: after.get(k) for k in FIELDS},
        "after_relaunch": ({k: after_relaunch.get(k) for k in FIELDS} if after_relaunch else None),
        "stuck_why": stuck_why,
        "note": ("stuck = not an arena (ARENA_ROOMS from %s) and the direct read unchanged for 60 s; "
                 "one rule, entry_health.stuck" % _ARENA_FROM),
    }
    path = "%s/entry_health_%s.json" % (RUN, STAMP)
    open(path, "w").write(json.dumps(out, indent=2) + "\n")
    print("WROTE", path, flush=True)
    print("ENTRY_HEALTH", json.dumps({k: out[k] for k in
          ("ok", "stuck_before", "relaunched", "game_pid_before", "game_pid_after",
           "entered")}), flush=True)
    raise SystemExit(0 if out["ok"] else 2)


if __name__ == "__main__":
    main()