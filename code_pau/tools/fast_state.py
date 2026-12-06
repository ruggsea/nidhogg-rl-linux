"""The spy's pushed state file: program it once, then read it at ~60 samples/s.

Pau's Phase 5 (nidlinux.py:495-560, docs/TMP_CURRENT_STATE.md section 2.2) has the in-game spy sample
the tracked records itself and publish one 128-byte sample per game tick to /tmp/nid_state_<pid>;
`n.state(pid)` reads it in one open+read. This project sampled through the census instead: a walk over
the heap, measured 2026-12-03T10:5xZ at **2 reads in 3.0 s (0.7/s)**, i.e. ~1.4 s per sample, which is
why a 45 s window carried 5-8 samples and `no_match` (it needs real_samples >= 20) was never satisfiable.

    arm(iid, me_id, them_id)  walk the census ONCE, find the two records, n.track(them)
    read(iid)                 the latest sample as read_state()'s dict, or None when not fresh
    room(iid)                 the room index from the same sample (the spy publishes it in the score
                              slot, exactly as nidmem.Mem.track does)
    stale(iid, age)           True when the spy has stopped publishing (respawn, round end)

Roles: the spy samples slot 1 and slot 2 as we name them, so we hand it OUR record as p1 (the record the
press test named) and the opponent as p2. `read()` says so with `roles_set`, the same flag
`read_state_direct` sets, so `_roles` does not swap them again.
"""
import os
import struct
import time

_TICK_CACHE = os.path.join(os.path.expanduser("~"), ".nidfarm")
_TICK_TMPL = os.path.join(_TICK_CACHE, "tick_{pid}.txt")
_ARM = {}          # iid -> pid, ids, addrs, seq, last_new


def _n():
    import nidlinux
    return nidlinux


def _tick_addr(pid):
    """The game tick counter, cached per game pid (find_tick can return one that later stalls)."""
    try:
        return int(open(_TICK_TMPL.format(pid=pid)).read().strip(), 16)
    except (OSError, ValueError):
        pass
    import nidstate as s
    a = s.find_tick(pid)
    if a:
        os.makedirs(_TICK_CACHE, exist_ok=True)
        try:
            open(_TICK_TMPL.format(pid=pid), "w").write(hex(a))
        except OSError:
            pass
    return a


def _room_addr(pid):
    from nidmem import ROOM_OFF, exe_base
    return exe_base(pid) + ROOM_OFF


LIVE_Y = 192.0            # the fighting height measured in room 29 (and every rewarded row)
LIVE_Y_BAND = 24.0        # +/- the band that admits a record; outside it the census holds rosters

def pick_pair(recs, me_id=None):
    """(me, them, why): the cross-type pair to arm on, or (None, None, why) to refuse the arm.

    PURE, so the choice is testable without a game. THE FIRST CANDIDATE WAS A STATUE. The old rule was
    `cand = [r for r in recs if 100 <= y <= 260]; me = cand[0]`, and that band (and the census order)
    admits the parked roster records at y 96-160 before the live pair at y 192: measured
    2026-12-04T22:2xZ, run 20261204-222200-p1344668 armed the spy on me=102924/them=102921 (both
    y=160, one of them 426 px from the fight) while our measured actor 104002 stood at y=192. A
    measured id always wins (the press test is evidence); without one the arm takes the record at the
    live height and REFUSES rather than programming the spy on a statue, so the caller's stage budget
    reports it instead of the row carrying a stranger's positions.
    """
    by_id = {r["id"]: r for r in recs}
    if me_id is not None:
        me = by_id.get(me_id)
        if me is None:
            return None, None, f"the measured id {me_id} is not in the census"
        why = "the press test named it"
    else:
        # HEIGHT IS AN ORDERING, NOT A VETO (critic 2026-12-04T23:41Z; orchestrator 2026-12-05T00:02Z).
        # The rule above refused when no record sat within LIVE_Y_BAND of 192. Measured 2026-12-05: the
        # census held fresh ids at y=128 and y=160 and nothing at 192 (the pair was on the READY screen
        # with both fighters at y=128), so the veto refused a legitimate state and the arm never
        # happened. What decides is behavioural - whether the record answers a press by >=10 px after the
        # settle, whether its anim word changes, whether its id was already in the census before the
        # match - and that evidence lives in the caller. So: order by height, take the nearest record
        # that HAS a cross-type partner, and say plainly when it is not at the live height.
        if not recs:
            return None, None, "the census is empty"
        # a STABLE sort by height distance: among records at the same distance the census order decides,
        # which is what the pre-veto rule did (run 20261204-222200 measured our actor 104002 that way)
        by_h = sorted(recs, key=lambda r: abs(r.get("y", 0.0) - LIVE_Y))
        me = next((r for r in by_h
                   if any(o["id"] != r["id"] and o.get("type") != r.get("type") for o in recs)), None)
        if me is None:
            types = sorted({r.get("type") for r in recs})
            return None, None, f"no record has a cross-type partner (types seen: {types})"
        _dy = abs(me.get("y", 0.0) - LIVE_Y)
        why = (f"at the live height (|y-{LIVE_Y:.0f}| smallest)"
               if _dy <= LIVE_Y_BAND else
               f"ordering by height: NO record within {LIVE_Y_BAND:.0f} px of {LIVE_Y:.0f}, taking the "
               f"nearest (|y-{LIVE_Y:.0f}|={_dy:.0f}) and leaving it to the press test")
    others = [r for r in recs if r["id"] != me["id"] and r.get("type") != me.get("type")]
    if not others:
        return None, None, f"no cross-type partner for id {me['id']} (obj{me.get('type')})"
    # a partner at the live height first: the two fighters share it (measured y=192 for both in
    # room 29), and a cross-type record at y=96 is a roster sprite
    near = [r for r in others if abs(r.get("y", 0.0) - LIVE_Y) <= LIVE_Y_BAND]
    pool = near or others
    them = min(pool, key=lambda r: abs(r["x"] - me["x"]))
    return me, them, why


def arm(iid=0, me_id=None, them_id=None, me_rec=None, log=print):
    """Walk the census ONCE and program the spy. True when the file starts publishing."""
    n = _n()
    pid = n._game_pid(iid)
    if not pid:
        return False
    from tools.enter_live import census
    recs = census(pid)
    # THE PAIR IS CROSS-TYPE AND AT THE LIVE HEIGHT (see pick_pair): the old "first record in a 100-260
    # band" picked the parked roster pair, and callers handed arm() two records with the SAME type word
    # (`me=obj155 id 103345, them=obj155 id 102833`) through the jump rule and the round_now upgrade.
    # Either way our keys drove a third record while every sample described a statue.
    me, them, _why = pick_pair(recs, me_id)
    if me is None and me_rec and me_id is not None:
        # THE MEASURED ADDRESS IS EVIDENCE THE CENSUS CAN MISS. Measured 2026-12-06T18:2xZ, run
        # 20261206-175345-p2999602: the press test named 244 id 103816 at 0x1915e00 (it had just moved
        # that record -15 px), the census did not hold 103816, `pick_pair` refused, and the arm stayed
        # on id 102700 for the whole episode: 0 of 620 samples accepted, 1240 refusals, every one of
        # them "id present, and it is the old record". The census is a filtered heap walk (type word
        # plus the live height band) and it misses records; an address that reads back the measured id
        # is a stronger statement than a list that lacks it, so the id is confirmed at the address and
        # that address is armed.
        try:
            from tools.p1_impact_probe import fields as _fields
            f = _fields(pid, me_rec)
            if f and int(f.get("id")) == int(me_id):
                me = {"addr": me_rec, "id": int(me_id), "x": f.get("x"), "y": f.get("y"),
                      "type": f.get("typ") or f.get("type")}
                _others = [r for r in recs if r["id"] != me["id"] and r.get("type") != me.get("type")]
                them = min(_others, key=lambda r: abs(r.get("x", 0.0) - (me.get("x") or 0.0))) \
                    if _others else None
                log(f"  fast_state: arming on the measured address {me_rec:#x} id {me_id} "
                    f"(the census did not hold it: {_why})")
        except Exception as _e:
            log(f"  fast_state: measured address {me_rec:#x} could not be read ({type(_e).__name__})")
    if me is None:
        log(f"  fast_state: refusing to arm: {_why}")
        return False
    if them_id is not None:
        _t = next((r for r in recs if r["id"] == them_id), None)
        if _t is not None and _t.get("type") != me.get("type"):
            them = _t
    ta = _tick_addr(pid)
    n.track(pid, me["addr"], (them or {}).get("addr", 0), _room_addr(pid), ta or 0)
    # `verified`: this address came from a census walk taken just now, so the id read at it is
    # evidence. An arm built by hand (a test, a probe) carries no such claim and is judged by age
    # alone - measured cost: the first version read whatever lived at the test process's fake address
    # and called a fresh file stale.
    _ARM[iid] = {"pid": pid, "ids": (me["id"], (them or {}).get("id")),
                 "addrs": (me["addr"], (them or {}).get("addr", 0)),
                 "tick_addr": ta, "seq": None, "last_new": time.time(), "verified": True}
    t0 = time.time()
    while time.time() - t0 < 2.0:
        if read(iid) is not None:
            log(f"  fast_state: armed me={me['id']}@{me['addr']:#x} "
                f"them={(them or {}).get('id')}@{((them or {}).get('addr', 0)):#x} "
                f"tick={hex(ta) if ta else None}")
            return True
        time.sleep(0.05)
    log(f"  fast_state: armed but no sample after 2 s (pid {pid})")
    return False


def _packed(iid):
    a = _ARM.get(iid)
    if not a:
        return None
    try:
        return os.path.join("/tmp", f"nid_state_{a['pid']}")
    except Exception:
        return None


def read(iid=0):
    """The latest sample as read_state()'s dict, or None when nothing is published."""
    a = _ARM.get(iid)
    if not a:
        return None
    n = _n()
    st = n.state(a["pid"])
    if st is None:
        return None
    if a["seq"] != st.seq:
        a["seq"] = st.seq
        a["last_new"] = time.time()
    if not (st.flags & n.FLAG_P1) and not (st.flags & n.FLAG_P2):
        return None
    if stale(iid, 2.0):
        return None            # the file is publishing a slot that is no longer our record
    # `id_source: armed` says what this route's me_id IS: the id the arm was given, not an id read from
    # the game. `n.state` publishes six floats and flags, no ids, so this file cannot prove which record
    # it describes - only the arm can, and the arm is checked separately. Callers must not treat this
    # id as a second opinion about the record (train_win.read_state_direct does not).
    return {"me_id": a["ids"][0], "me_id_armed": a["ids"][0], "id_source": "armed",
            "them_id": a["ids"][1], "src": "push",
            "me_x": st.p1_x, "me_y": st.p1_y,
            "them_x": st.p2_x if st.flags & n.FLAG_P2 else 0.0,
            "them_y": st.p2_y if st.flags & n.FLAG_P2 else 0.0,
            "have154": 1 if st.flags & n.FLAG_P2 else 0,
            "have242": 1 if st.flags & n.FLAG_P1 else 0,
            "roles_set": True, "room": room(iid), "tick": st.tick, "t": st.t,
            "seq": st.seq}


def read_direct(iid=0):
    """The same dict, read straight from the two armed records: two memory reads, no channel.

    THE SNAPSHOT CHANNEL IS SILENT ON THIS BUILD. Measured 2026-12-04: on live game pids 103021,
    135636 and 623395 `n.ping` answers `pong` and `n.memory` reads the room counter correctly (29),
    while `n.state` returns None every time. `read()` needs `n.state`, so every sample fell back to
    the 1.4 s census walk: 112 samples in a 45 s window (2.5/s), and 6 of 6 episodes in run
    20261204-181916 were discarded for "our fighter moved only 0.0 px" even though the identity
    press had moved that same record. Two reads per sample is ~1 ms, which is what the policy needs
    to steer.
    """
    # THE KEY MAY NOT MATCH. Measured 2026-12-04T19:4xZ: the trainer arms with iid 0 and then asks
    # read_state_direct(mgr.iid), and every episode read the bridge file instead (me_span
    # [1112..1112] constant while the identified actor 103345 sat at 997). One armed entry is
    # unambiguous, so it is used whatever key was asked for.
    a = _entry(iid)
    if not a:
        return None
    me_addr, them_addr = a["addrs"]
    if not me_addr:
        return None
    # p1i.fields reads x at +0xEC / y at +0xF0 from a record base; reuse it rather than re-deriving.
    try:
        from tools.p1_impact_probe import fields
        f_me = fields(a["pid"], me_addr)
        f_them = fields(a["pid"], them_addr) if them_addr else None
    except Exception:
        return None
    if not f_me:
        return None
    # IS THE ARMED ADDRESS STILL THE RECORD? fields() already read the id, so this costs nothing and
    # it is the one test that separates "our fighter was frozen" from "we were reading a dead slot".
    # Measured 2026-12-04T21:3xZ, run 20261204-213056: the row's sampled me_x was 1112.0 in all 115
    # samples while the push file published p1_x 998..1028 at 60 Hz for the same window. A mismatch
    # returns None so the caller re-derives the pair from the census (which prints its reason).
    try:
        _rid = int(f_me.get("id"))
        if _rid != int(a["ids"][0]):
            a["mismatch"] = (_rid, time.time())
            return None
    except (TypeError, ValueError):
        pass
    room_v = room_now(a["pid"])
    # `_rid` was read at the armed address one line above and matched the armed id, so here the id is
    # evidence about the record, not bookkeeping: `id_source: read` and `me_id` is the id that was read.
    return {"me_id": int(f_me.get("id", a["ids"][0])), "me_id_armed": a["ids"][0],
            "id_source": "read", "them_id": a["ids"][1], "src": "direct", "seq": None,
            "me_x": f_me["x"], "me_y": f_me["y"],
            "them_x": (f_them or {}).get("x", 0.0), "them_y": (f_them or {}).get("y", 0.0),
            "have154": 1 if f_them else 0, "have242": 1,
            "roles_set": True, "room": room_v, "tick": None, "t": time.time(), "seq": None}


def room_now(pid):
    """The room counter for `pid`, read directly (the snapshot channel is silent on this build)."""
    try:
        n = _n()
        from nidmem import ROOM_OFF, exe_base
        raw = n.memory(pid, exe_base(pid) + ROOM_OFF, 4, "/tmp/nid_fs_room.bin")
        return struct.unpack("<i", raw)[0] if raw else None
    except Exception:
        return None


def room(iid=0):
    """The room index published in the score slot, or None."""
    a = _ARM.get(iid)
    if not a:
        return None
    n = _n()
    st = n.state(a["pid"])
    if st is None or not (st.flags & n.FLAG_SCORE):
        return None
    return st.score_orange


def _entry(iid=0):
    """The armed entry for `iid`, tolerating the trainer's key: one armed entry is unambiguous.

    Measured 2026-12-04T19:4xZ: the trainer arms with iid 0 and then asks read_state_direct(mgr.iid),
    and every episode read the stale bridge file instead. The read paths and the staleness test take
    this; `armed()` does not, because it is a question about a named arm and must answer about it.
    """
    a = _ARM.get(iid)
    if a is None and len(_ARM) == 1:
        a = next(iter(_ARM.values()))
    return a


_STALE_T = [0.0, False]        # [when checked, verdict]; at most one probe per 0.25 s


def stale(iid=0, max_age=1.5):
    """True when the armed pair has gone: either the file stopped, or the address changed record.

    THE PUBLISHING FILE IS NOT PROOF THE ADDRESS IS STILL OURS. Measured 2026-12-04T22:0xZ, run
    20261204-220351-p1289557 rows g0i0r0/g0i0r1: the spy published at 60 Hz (seq advancing) and every
    one of the 115 samples read `me_x = 1112.0` while the id-change probe's own watch of the SAME
    record (id 103345) moved 112.0 px in that window. A respawn moves the record to a new slot, the
    spy keeps publishing the old one, and nothing in the values says so - only the id at the address
    does. So the address is checked on every call (at most one read per 0.25 s) and the age test is
    kept for the case where the file stopped altogether.
    """
    a = _entry(iid)
    if not a:
        return True
    if time.time() - _STALE_T[0] >= 0.25:
        _STALE_T[0] = time.time()
        # None = could not tell (no process, no memory read). A failed read is NOT evidence that the
        # record is gone, so only a read that succeeded and returned another id answers "stale".
        _STALE_T[1] = None
        try:
            n = _n()
            addr = a["addrs"][0] if a.get("verified") else None
            if addr:
                raw = n.memory(a["pid"], addr + 0xB4, 4, "/tmp/nid_fs_stale.bin")
                if raw:
                    _STALE_T[1] = (struct.unpack("<i", raw)[0] != a["ids"][0])
        except Exception:
            _STALE_T[1] = None
    if _STALE_T[1] is True:
        return True
    return (time.time() - a["last_new"]) > max_age


def armed(iid=0, me_id=None):
    """True when the pair is the armed one, by id alone (a respawn needs a re-arm, not one per read).

    PURE, NO MEMORY READ: `stale()` answers "is it still there" and costs a read; this answers "is it
    the pair I asked for" and must stay cheap and testable without a game (the first version called
    stale() and broke tools/fast_state_test.py, which runs with no game at all).
    """
    a = _ARM.get(iid)                      # strict: a named arm answers for itself
    return bool(a) and (me_id is None or a["ids"][0] == me_id)


def ident_by_jump(iid=0, pid=None, log=print):
    """Ours = the record whose Y moves on a jump. Unmistakable, so no threshold is argued over.

    Supervisor 2026-12-03T14:4xZ, after the third identical entry failure: the x-drive is marginal (our
    fighter steps ~15 px while the parked sprite drifts ~5 px/s), so the decision rests on a small
    number. A jump is single-shot and large - tens of px in Y in about half a second - and the parked
    sprite does not move in Y at all.

    Both candidate records are sampled through the push file (~60 Hz) while the key is held, so the move
    is seen over many frames rather than inferred from a gap between two census looks. Keys in order:
    P1 jump `g`, P2 jump `n`, P1 attack `f`, P2 attack `m`.

    Returns (ours, other, evidence). ours is None when the census has fewer than two records - which is
    the state a fresh launch sits in, and then there is nothing to identify and this says so.
    """
    n = _n()
    pid = pid or n._game_pid(iid)
    if not pid:
        return None, None, {"why": "no game pid"}
    from tools.enter_live import census
    recs = census(pid)
    ev = {"census": [(r["id"], r["type"], round(r["x"], 1), round(r["y"], 1)) for r in recs],
          "rule": "ours = the record whose y moves >= 10 px within 0.8 s of a jump/attack key",
          "keys": []}
    if len(recs) < 2:
        ev["why"] = f"census has {len(recs)} records: nothing to identify"
        return None, None, ev
    a, b = recs[0], recs[1]
    if not arm(iid, a["id"], b["id"], log=log):
        ev["why"] = "the push file did not start publishing"
        return None, None, ev
    for key in ("g", "n", "f", "m"):
        n.spy_key(pid, key, ms=250)
        tr, t0 = [], time.time()
        while time.time() - t0 < 0.8:
            d = read(iid)
            if d is not None:
                tr.append((d["me_x"], d["me_y"], d["them_x"], d["them_y"]))
            time.sleep(0.004)
        if len(tr) < 5:
            ev["keys"].append({"key": key, "why": f"only {len(tr)} samples"})
            continue
        y1 = [t[1] for t in tr]
        y2 = [t[3] for t in tr]
        d1, d2 = max(y1) - min(y1), max(y2) - min(y2)
        ev["keys"].append({"key": key, "samples": len(tr),
                           "slot1": {"id": a["id"], "y_span": round(d1, 1)},
                           "slot2": {"id": b["id"], "y_span": round(d2, 1)}})
        if max(d1, d2) < 10.0:
            continue
        ours, other = (a, b) if d1 >= d2 else (b, a)
        ev["chosen"] = {"key": key, "id": ours["id"], "type": ours["type"],
                        "y_span": round(max(d1, d2), 1)}
        return ours, other, ev
    return None, None, ev


def ensure(iid=0, me_id=None, them_id=None, me_rec=None, log=print):
    """Re-arm unless the armed pair still IS the pair asked for. Cheap check, census only on a miss.

    THE ARMED ADDRESSES DO NOT SURVIVE A ROUND. Measured 2026-12-04T20:2xZ, run
    20261204-201103-p1032723: episode g0i0r0 armed me=103105 and was valid; every later episode
    re-used that arm (the module keeps it) while the game had recreated the records, so all 114
    samples of g1i0r0, g1i0r1, g1i0r2 read `me=1112.0` - the dead record's last position - and the
    rows were written invalid:not-live. The id at the armed address is the test: it is one read, and
    a mismatch means the round changed under us.
    """
    a = _ARM.get(iid)
    if a is not None and me_id is not None and a["ids"][0] == me_id:
        return True
    if a is not None:
        # same read the samples use: does the armed address still carry the id we armed on?
        try:
            n = _n()
            addr = a["addrs"][0]
            if addr and me_id is not None:
                raw = n.memory(a["pid"], addr + 0xB4, 4, "/tmp/nid_fs_id.bin")
                if raw and struct.unpack("<i", raw)[0] == me_id:
                    return True
        except Exception:
            pass
        log(f"  fast_state: re-arming: armed id {a['ids'][0]} is not {me_id}")
    return arm(iid, me_id, them_id, me_rec=me_rec, log=log)


def forget(iid=0):
    _ARM.pop(iid, None)
