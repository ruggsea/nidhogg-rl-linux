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


def arm(iid=0, me_id=None, them_id=None, log=print):
    """Walk the census ONCE and program the spy. True when the file starts publishing."""
    n = _n()
    pid = n._game_pid(iid)
    if not pid:
        return False
    from tools.enter_live import census
    recs = census(pid)
    by_id = {r["id"]: r for r in recs}
    me = by_id.get(me_id) if me_id is not None else None
    if me is None:
        # fall back to the pair rule: the first record that is on a live height
        cand = [r for r in recs if 100.0 <= r.get("y", 0.0) <= 260.0]
        me = cand[0] if cand else None
    if me is None:
        return False
    them = by_id.get(them_id) if them_id is not None else None
    if them is None:
        others = [r for r in recs if r["id"] != me["id"] and r.get("type") != me.get("type")]
        if others:
            them = min(others, key=lambda r: abs(r["x"] - me["x"]))
    ta = _tick_addr(pid)
    n.track(pid, me["addr"], (them or {}).get("addr", 0), _room_addr(pid), ta or 0)
    _ARM[iid] = {"pid": pid, "ids": (me["id"], (them or {}).get("id")),
                 "addrs": (me["addr"], (them or {}).get("addr", 0)),
                 "tick_addr": ta, "seq": None, "last_new": time.time()}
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
    return {"me_x": st.p1_x, "me_y": st.p1_y,
            "them_x": st.p2_x if st.flags & n.FLAG_P2 else 0.0,
            "them_y": st.p2_y if st.flags & n.FLAG_P2 else 0.0,
            "have154": 1 if st.flags & n.FLAG_P2 else 0,
            "have242": 1 if st.flags & n.FLAG_P1 else 0,
            "roles_set": True, "room": room(iid), "tick": st.tick, "t": st.t,
            "seq": st.seq}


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


def stale(iid=0, max_age=1.5):
    """True when the spy has published nothing new for `max_age` seconds (respawn / round end)."""
    a = _ARM.get(iid)
    if not a:
        return True
    return (time.time() - a["last_new"]) > max_age


def armed(iid=0, me_id=None):
    """True when the file is armed for `me_id` (a respawn needs a re-arm, not a re-arm every read)."""
    a = _ARM.get(iid)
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


def forget(iid=0):
    _ARM.pop(iid, None)
