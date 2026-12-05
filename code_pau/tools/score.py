#!/usr/bin/env python3
"""Score / round-counter probes: one entry, five behaviours.

Old script -> subcommand (same measurement, same defaults, same printed lines):

  tools/score_var_probe.py      -> python -m tools.score var --reuse
  tools/score_hunt.py           -> python -m tools.score hunt --seconds 150
  tools/score_forfeit_probe.py  -> python -m tools.score forfeit [PID]
  tools/score_forfeit2.py       -> python -m tools.score forfeit2 [PID]
  tools/score_kill_diag.py      -> python -m tools.score kill-diag [PID]

    var        Do the game's own named variables move on a kill? Resolves the value entries of
               `kills`/`deaths`/`winner`/`matchOver`/`alive`/`suicides`, then samples windows around
               them through CONTROL (25 s walking) and KILL (attack until a respawn, 90 s cap). A
               word that moves in KILL and not in CONTROL is the counter.
    hunt       Hunt the round/score variable with the spy's `watch` command: cycle 16-address
               passes around the room address and the fighter records, and report every address
               that held one value for a long time and then stepped. Writes
               results/runs/score_hunt_<stamp>.json. P1 holds right for the whole run.
    forfeit    Does a named variable move at the game's own forfeit (room 29 -> 20)? 20 s control,
               then Escape/Down/Down/Return, then 22 s more.
    forfeit2   The same from an already-open pause menu at USERNAME: one Down, then Return.
    kill-diag  One attack at contact, no loop: does it kill us, and does any named-variable word
               move in the same second?

`watch_file`/`set_watch` live here rather than in a probe: tools/death_detector.py imports them.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

CODE = os.environ.get("CODE_PAU", "/home/ruggsea/nf-p/code_pau")
sys.path.insert(0, CODE)
os.environ.setdefault("NIDFARM", os.path.expanduser("~/nf-p/pau86"))
os.environ.setdefault("NID_DISPLAY_BASE", "88")

import nidlinux as n                          # noqa: E402
import nidmem_room as mr                      # noqa: E402
import nidstate as st                         # noqa: E402
from nidmem import ROOM_OFF, exe_base         # noqa: E402

# death_detector, room_sequence_proof and entry_health are imported inside the subcommands that use
# them: death_detector imports this module for watch_file/set_watch, so a top-level import of it
# would close a cycle, and entry_health must not run anything just because someone wants --help.

DEFAULT_PID = 2216428        # the pid the forfeit/forfeit2 probes were hardcoded to

# --- named-variable windows (var, forfeit, forfeit2, kill-diag) ---
NAMES = [b"kills", b"deaths", b"winner", b"matchOver", b"alive", b"suicides"]
W_LO, W_HI = 32, 40          # window around the name pointer
CONTROL_S, KILL_S = 25.0, 90.0
CLOSE_PX = 55.0
FORFEIT_CONTROL_S, FORFEIT_AFTER_S = 20.0, 22.0
FORFEIT2_AFTER_S = 25.0

# --- hunt ---
IID = int(os.environ.get("NID_IID", "0"))
RUN = Path(os.environ.get("NIDRUN", os.path.expanduser("~/nf-p/pau86/results/runs")))
WATCH_FMT = "<IIQII16I8s"                     # mirrors Snapshot/Watch in nidspy.zig
WATCH_SIZE = 96
# record offsets that are known to move every tick (positions); skip, they are not counters
MOTION_OFFS = {0xEC, 0xF0, 0xFC, 0x100}
STEP4 = range(0, 0x101, 4)


# ---------------------------------------------------------------- named-variable windows

def regions(pid):
    return [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]


def read_all(pid, regs):
    reqs = [(a, b - a, f"/tmp/svp_{i}.bin") for i, (a, b) in enumerate(regs)]
    return list(zip(regs, n.memory_many(pid, reqs)))


def resolve_entries(pid):
    """{name: [(entry_addr, base_addr), ...]} for every pointer to a name slot."""
    slots = {nm: [] for nm in NAMES}
    for (a, b), raw in read_all(pid, regions(pid)):
        if not raw:
            continue
        for nm in NAMES:
            pos = 0
            while len(slots[nm]) < 4:
                j = raw.find(nm + b"\0", pos)
                if j < 0:
                    break
                # a name slot: the name then NUL padding inside 12 bytes
                if j % 12 == 0 or True:
                    slots[nm].append(a + j)
                pos = j + 1
    pats = {nm: [struct.pack("<Q", s) for s in v] for nm, v in slots.items()}
    entries = {nm: [] for nm in NAMES}
    for (a, b), raw in read_all(pid, regions(pid)):
        if not raw:
            continue
        for nm, ps in pats.items():
            for p in ps:
                pos = 0
                while len(entries[nm]) < 6:
                    j = raw.find(p, pos)
                    if j < 0:
                        break
                    entries[nm].append((a + j, a + j - W_LO))
                    pos = j + 1
    return entries, slots


def sample(pid, entries):
    """One sample: {name: [window bytes]}."""
    out = {}
    for nm, es in entries.items():
        for k, (ref, base) in enumerate(es):
            raw = n.memory(pid, base, W_LO + W_HI, f"/tmp/svp_s_{nm.decode()}_{k}.bin")
            out[(nm, k)] = raw
    return out


def words(raw):
    return struct.unpack("<%dI" % (len(raw) // 4), raw[: len(raw) // 4 * 4])


def watch_changes(prev, cur, changed, t, phase=None):
    """Record and print every 4-byte word that moved between two samples.

    Shared by var/forfeit (phase given, 5-field record) and forfeit2 (no phase, 4-field record).
    """
    for key, raw in cur.items():
        old = prev.get(key)
        if not raw or not old or len(raw) != len(old):
            continue
        for i, (x, y) in enumerate(zip(words(old), words(raw))):
            if x == y:
                continue
            off = -W_LO + i * 4
            ck = (key[0], key[1], off)
            if ck not in changed:
                name = key[0].decode()
                if phase is None:
                    changed[ck] = [round(t, 1), x, y, 1]
                    print(f"  [{t:6.1f}s] {name}[{key[1]}] off{off:+d} {x} -> {y}")
                else:
                    changed[ck] = [phase, round(t, 1), x, y, 1]
                    print(f"  [{t:6.1f}s {phase}] {name}[{key[1]}] off{off:+d} {x} -> {y}")
            elif phase is None:
                changed[ck][2] = y
                changed[ck][3] += 1
            else:
                changed[ck][4] += 1
                changed[ck][3] = y


def cmd_var(a):
    """score_var_probe: do the game's own named variables move on a kill?"""
    from tools import death_detector as dd
    from tools import room_sequence_proof as rsp

    pid, how, trace = rsp.enter_bound(iid=0, relaunch=not a.reuse, verbose=True)
    if not pid:
        print(f"FAIL no bound pair (how={how})")
        return 1
    print(f"pid={pid} how={how}")
    entries, slots = resolve_entries(pid)
    for nm in NAMES:
        print(f"  {nm.decode():11s} slots={len(slots[nm])} entries={len(entries[nm])}"
              + "".join(f" @{e[0]:#x}" for e in entries[nm][:3]))
    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 155/244 pair; counters can still be watched but no attack is scripted")
    a1 = objs[244][0] if objs else None
    a2 = objs[155][0] if objs else None

    prev = sample(pid, entries)
    changed = {}   # (name,k,off) -> (phase, first_prev, first_new, count)
    phase = "CONTROL"
    t0 = time.time()
    deaths = 0
    last_ours = None
    while True:
        t = time.time() - t0
        if phase == "CONTROL" and t > CONTROL_S:
            phase = "KILL"
            print(f"\n== {t:6.1f}s phase KILL (attack until a respawn, {KILL_S:.0f}s cap)")
        if phase == "KILL" and (t > CONTROL_S + KILL_S or deaths >= 1):
            break
        # drive
        if a1 and a2:
            r1 = n.memory(pid, a1 + 0xEC, 4, "/tmp/svp_x1.bin")
            r2 = n.memory(pid, a2 + 0xEC, 4, "/tmp/svp_x2.bin")
            if r1 and r2:
                x1 = struct.unpack("<f", r1)[0]
                x2 = struct.unpack("<f", r2)[0]
                if int(t) % 5 == 0 and not globals().get("_logged") == int(t):
                    globals()["_logged"] = int(t)
                    print(f"  [{t:6.1f}s] x1={x1:.0f} x2={x2:.0f} phase={phase}", flush=True)
                if phase == "KILL":
                    n.key(0, "d" if x2 > x1 else "a", hold=0.09)
                    n.key(0, "f", hold=0.09)
                    time.sleep(0.18)
                # our own respawn marker (id + x jump on 244) -- a script trigger only
                idb = n.memory(pid, a1 + 0xB4, 4, "/tmp/svp_id.bin")
                if idb:
                    cur = (struct.unpack("<I", idb)[0], round(x1 / 50) * 50)
                    if last_ours and cur[0] != last_ours[0] and abs(cur[1] - last_ours[1]) >= 100:
                        deaths += 1
                        print(f"  [{t:6.1f}s] OUR RECORD RESPAWNED id {last_ours[0]}->{cur[0]} "
                              f"x~{last_ours[1]}->{cur[1]}")
                    last_ours = cur
        cur = sample(pid, entries)
        watch_changes(prev, cur, changed, t, phase)
        prev = cur
        time.sleep(0.05)
    print(f"\n== summary: {len(changed)} word(s) moved; deaths_seen={deaths}")
    for (nm, k, off), (ph, tt, v0, v1, cnt) in sorted(changed.items(),
                                                     key=lambda kv: (kv[0][0], kv[0][2])):
        print(f"  {nm.decode():11s}[{k}] off{off:+d}  moved {cnt}x  first {v0}->{v1} "
              f"at {tt}s in {ph}  now={v1}")
    print("\ncontrol-silent words (moved only in KILL) are the counter candidates")
    return 0


def cmd_forfeit(pid):
    """score_forfeit_probe: 20 s control, the game's own forfeit, 22 s after."""
    print(f"pid={pid} room_before={mr.read_room(0)}")
    entries, _ = resolve_entries(pid)
    prev = sample(pid, entries)
    changed, phase, t0 = {}, "CONTROL", time.time()
    forfeited_at = None
    while True:
        t = time.time() - t0
        if phase == "CONTROL" and t > FORFEIT_CONTROL_S:
            phase = "AFTER"
            forfeited_at = round(t, 1)
            print(f"  [{t:6.1f}s] FORFEIT Escape/Down/Down/Return")
            n.key(0, "Escape", hold=0.15)
            time.sleep(0.8)
            n.key(0, "Down", hold=0.12)
            time.sleep(0.35)
            n.key(0, "Down", hold=0.12)
            time.sleep(0.35)
            n.key(0, "Return", hold=0.12)
        if t > FORFEIT_CONTROL_S + FORFEIT_AFTER_S:
            break
        cur = sample(pid, entries)
        watch_changes(prev, cur, changed, t, phase)
        prev = cur
        time.sleep(0.05)
    print(f"\nroom_after={mr.read_room(0)} forfeit_at={forfeited_at}s")
    print(f"== {len(changed)} word(s) moved")
    for (nm, k, off), (ph, tt, v0, v1, cnt) in sorted(changed.items(),
                                                     key=lambda kv: (kv[0][0], kv[0][2])):
        print(f"  {nm.decode():11s}[{k}] off{off:+d} moved {cnt}x  {v0}->{v1}  first at {tt}s {ph}  now={v1}")
    return 0


def cmd_forfeit2(pid):
    """score_forfeit2: forfeit from an already-open pause menu at USERNAME."""
    print(f"room_before={mr.read_room(0)}")
    entries, _ = resolve_entries(pid)
    prev = sample(pid, entries)
    n.key(0, "Down", hold=0.12)
    time.sleep(0.4)
    n.key(0, "Return", hold=0.12)
    print("pressed Down, Return (FORFEIT)")
    changed, t0 = {}, time.time()
    while time.time() - t0 < FORFEIT2_AFTER_S:
        t = time.time() - t0
        cur = sample(pid, entries)
        watch_changes(prev, cur, changed, t)
        prev = cur
        time.sleep(0.05)
    print(f"room_after={mr.read_room(0)}  words_moved={len(changed)}")
    return 0


def _rd(pid, addr, off, nbytes=4):
    return n.memory(pid, addr + off, nbytes, "/tmp/skd.bin")


def _fx(raw):
    return struct.unpack("<f", raw)[0] if raw and len(raw) == 4 else None


def _obj_report(pid, a1, a2):
    out = {}
    for nm, addr in (("244", a1), ("155", a2)):
        i = _rd(pid, addr, 0xB4)
        x, y = _rd(pid, addr, 0xEC), _rd(pid, addr, 0xF0)
        out[nm] = (struct.unpack("<I", i)[0] if i else None, _fx(x), _fx(y), addr)
    return out


def cmd_kill_diag(pid):
    """score_kill_diag: one attack at contact, no chase, no loop."""
    from tools import death_detector as dd

    objs = dd.find_player_objects(pid)
    if not objs:
        print("FAIL no 155/244 pair")
        return 1
    a1, a2 = objs[244][0], objs[155][0]
    entries, _ = resolve_entries(pid)
    print("before:", _obj_report(pid, a1, a2))
    snap = sample(pid, entries)
    n.key(0, "f", hold=0.12)
    time.sleep(1.2)
    after = _obj_report(pid, a1, a2)
    print("after :", after)
    print(f"dx={None if after['155'][1] is None else after['155'][1] - after['244'][1]:+.1f} "
          f"dy={None if after['155'][2] is None else after['155'][2] - after['244'][2]:+.1f}")
    cur = sample(pid, entries)
    moved = 0
    for key, raw in cur.items():
        old = snap.get(key)
        if not raw or not old or len(raw) != len(old):
            print(f"  {key[0].decode()}[{key[1]}] window unreadable/unstable")
            continue
        for i, (x, y) in enumerate(zip(words(old), words(raw))):
            if x != y:
                moved += 1
                print(f"  MOVED {key[0].decode()}[{key[1]}] off{-W_LO + i * 4:+d} {x} -> {y}")
    print(f"{moved} word(s) moved across the attack")
    objs2 = dd.find_player_objects(pid)
    if objs2:
        print("re-resolved:", {k: hex(v[0]) for k, v in objs2.items()})
    return 0


# ---------------------------------------------------------------- hunt (spy `watch`)

def watch_file(pid):
    try:
        raw = Path(f"/tmp/nid_watch_{pid}").read_bytes()
    except OSError:
        return None
    if len(raw) != WATCH_SIZE:
        return None
    f = struct.unpack(WATCH_FMT, raw)
    if f[0] != 0x5744494E:                    # "NIDW"
        return None
    # layout: magic, version, seq, tick, count, v[16], pad -> values are f[5:5+count]
    return f[2], list(f[5:5 + f[4]])          # (seq, values)


def set_watch(pid, addrs):
    assert n._wait_idle(pid, 2.0), "spy busy"
    n._send(pid, "watch " + " ".join(f"{a:x}" for a in addrs))
    for _ in range(50):
        if n._wait_idle(pid, 2.0):
            w = watch_file(pid)
            if w and w[1]:
                return True
        time.sleep(0.02)
    return False


def bind(pid):
    for _ in range(4):
        fp = st.find_players_by_input(IID, hold=0.45)
        if fp and fp.get("P1") and fp.get("P2"):
            tick = st.find_tick(pid) or 0
            try:
                n.untrack(pid)
            except Exception:
                pass
            n.track(pid, p1=fp["P1"], p2=fp["P2"],
                    score=exe_base(pid) + ROOM_OFF, tick=tick)
            time.sleep(0.3)
            return fp
        time.sleep(1.5)
    return None


def cmd_hunt(a):
    """score_hunt: cycle 16-address watch passes and report long-held values that step."""
    from tools import entry_health as eh

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    RUN.mkdir(parents=True, exist_ok=True)
    out = {"stamp": stamp, "entered": False, "bound": False, "pid": None,
           "room_addr": None, "candidates": [], "steps": [], "room_changes": [],
           "flags_seen": [], "seconds": a.seconds}
    path = RUN / f"score_hunt_{stamp}.json"
    print(f"score_hunt start {stamp} -> {path}", flush=True)

    entered = bool(eh.ensure_entry(IID))
    pid = n._game_pid(IID)
    out.update(entered=entered, pid=pid)
    if not entered or not pid:
        path.write_text(json.dumps(out, indent=1)); print("NO_ENTRY", out); return 2
    fp = bind(pid)
    out["bound"] = bool(fp)
    if not fp:
        path.write_text(json.dumps(out, indent=1)); print("NO_BIND", out); return 3

    room_addr = exe_base(pid) + ROOM_OFF
    out["room_addr"] = hex(room_addr)
    addrs = []
    for off in range(-a.room_span, a.room_span + 4, 4):
        addrs.append(("room%+#x" % off, room_addr + off))
    for who in ("P1", "P2"):
        base = fp[who]
        for off in STEP4:
            if off not in MOTION_OFFS:
                addrs.append((f"{who}%+#x" % off, base + off))
    out["candidates"] = [name for name, _ in addrs]

    first = {}
    changes = {name: [] for name, _ in addrs}
    room_changes = []
    flags_seen = []
    prev_room = None
    t0 = time.time()
    n.keydown(IID, "d")
    i = 0
    try:
        while time.time() - t0 < a.seconds:
            chunk = addrs[i:i + 16] if i + 16 <= len(addrs) else addrs[i:] + addrs[: (i + 16) - len(addrs)]
            i = (i + 16) % len(addrs)
            if not set_watch(pid, [ad for _, ad in chunk]):
                time.sleep(0.1)
                continue
            end = time.time() + a.hold
            while time.time() < end:
                state = n.state(pid)
                if state is not None:
                    r = state.score_orange if state.flags & n.FLAG_SCORE else None
                    fl = (int(bool(state.flags & n.FLAG_P1)), int(bool(state.flags & n.FLAG_P2)))
                    if fl not in flags_seen:
                        flags_seen.append(fl)
                    if r is not None and prev_room is not None and r != prev_room:
                        room_changes.append({"t": round(time.time() - t0, 2),
                                             "from": prev_room, "to": r})
                        print("ROOM", room_changes[-1], flush=True)
                    if r is not None:
                        prev_room = r
                time.sleep(0.02)
            w = watch_file(pid)
            if not w:
                continue
            now = round(time.time() - t0, 2)
            for (name, _addr), val in zip(chunk, w[1]):
                prev = changes[name][-1][1] if changes[name] else first.get(name)
                if name not in first:
                    first[name] = val
                elif val != prev:
                    changes[name].append((now, val))
                    print(f"CHANGE {name} {val} @{now}s", flush=True)
    finally:
        n.keyup(IID, "d")

    steps = []
    for name, _addr in addrs:
        hist = changes[name]
        if hist:
            steps.append({"name": name, "first": first[name],
                          "n_changes": len(hist), "changes": hist[:20]})
    out["steps"] = sorted(steps, key=lambda d: d["n_changes"])
    out["room_changes"] = room_changes
    out["flags_seen"] = flags_seen
    path.write_text(json.dumps(out, indent=1))
    print("SUMMARY " + json.dumps({"entered": entered, "bound": out["bound"],
                                   "room_changes": room_changes, "flags_seen": flags_seen,
                                   "n_step_addrs": len(steps),
                                   "low_change": [s["name"] + ":" + str(s["n_changes"])
                                                  for s in out["steps"][:12]]}))
    print("wrote", path)
    return 0


# ---------------------------------------------------------------- entry

HELP = {
    "var": "do the game's own named variables move on a kill? (was score_var_probe.py)",
    "hunt": "hunt the round/score variable with the spy's watch command (was score_hunt.py)",
    "forfeit": "does a named variable move at the game's own forfeit? (was score_forfeit_probe.py)",
    "forfeit2": "forfeit from an already-open pause menu (was score_forfeit2.py)",
    "kill-diag": "one attack at contact, what moves (was score_kill_diag.py)",
}


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="tools/score.py",
        description="Score / round-counter probes (five old scripts, one entry).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Old script -> subcommand", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("var", help=HELP["var"])
    p.add_argument("--reuse", action="store_true",
                   help="bind the running pair instead of relaunching it")

    p = sub.add_parser("hunt", help=HELP["hunt"])
    p.add_argument("--seconds", type=float, default=150.0)
    p.add_argument("--hold", type=float, default=0.35, help="seconds per 16-address pass")
    p.add_argument("--room-span", type=int, default=0x100)

    for name in ("forfeit", "forfeit2", "kill-diag"):
        p = sub.add_parser(name, help=HELP[name])
        p.add_argument("pid", nargs="?", type=int, default=DEFAULT_PID,
                       help=f"game pid (default {DEFAULT_PID})")

    a = ap.parse_args(argv)
    if a.cmd == "var":
        return cmd_var(a)
    if a.cmd == "hunt":
        return cmd_hunt(a)
    if a.cmd == "forfeit":
        return cmd_forfeit(a.pid)
    if a.cmd == "forfeit2":
        return cmd_forfeit2(a.pid)
    return cmd_kill_diag(a.pid)


if __name__ == "__main__":
    sys.exit(main())
