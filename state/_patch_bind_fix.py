#!/usr/bin/env python3
"""Critic 00:48: park both + sync room so bind sees arena. Run on pippi."""
from pathlib import Path

# --- nidstate: scale walk tol; require both parks; wait room after entry ---
ns = Path("/home/ruggsea/nf-p/code_pau/nidstate.py")
src = ns.read_text()

old_walk = '''def _walk_to_x(i, which, target, tol=8, max_steps=30):
    left, right = P1_KEYS if which == "yellow" else P2_KEYS
    for _ in range(max_steps):
        a = frame(i, f"wx_{which}")
        if a is None:
            return False
        m = _mask(a, which)
        m[int(m.shape[0] * 0.62):, :] = False         # ignore pads/floor
        ys, xs = np.nonzero(m)
        if len(xs) < 20:
            return False
        off = target - float(xs.mean())
        if abs(off) <= tol:
            return True
        n.key(i, right if off > 0 else left, hold=min(0.30, max(0.05, abs(off) / 600.0)))
        time.sleep(0.10)
    return False'''

new_walk = '''def _walk_to_x(i, which, target, tol=None, max_steps=None):
    """Walk colour blob to target x. tol/steps scale with frame width (READY often 320 or 640)."""
    left, right = P1_KEYS if which == "yellow" else P2_KEYS
    a0 = frame(i, f"wx0_{which}")
    fw = float(a0.shape[1]) if a0 is not None else 320.0
    scale = max(1.0, fw / 320.0)
    if tol is None:
        tol = 8.0 * scale
    if max_steps is None:
        max_steps = int(30 * scale) + 10
    for _ in range(int(max_steps)):
        a = frame(i, f"wx_{which}")
        if a is None:
            return False
        m = _mask(a, which)
        m[int(m.shape[0] * 0.62):, :] = False         # ignore pads/floor
        ys, xs = np.nonzero(m)
        if len(xs) < 20:
            return False
        off = target - float(xs.mean())
        if abs(off) <= tol:
            return True
        n.key(i, right if off > 0 else left, hold=min(0.35, max(0.05, abs(off) / (600.0 * scale))))
        time.sleep(0.10)
    return False'''

if old_walk not in src:
    raise SystemExit("_walk_to_x block not found")
src = src.replace(old_walk, new_walk, 1)

old_v2 = '''        off = PAD_OFFSET_FRAC * frame(i, "v2g").shape[1]
        ok1 = _walk_to_x(i, "yellow", wx - off)
        ok2 = _walk_to_x(i, "orange", wx + off)
        if verbose:
            print(f"  parked at wall ∓{PAD_OFFSET_FRAC:.3f}W (yellow={ok1} orange={ok2}); holding")
        t0 = time.time()
        fired = False
        while time.time() - t0 < stand + 1.8:
            if on_stage_select(i, f"v2s{attempt}"):
                fired = True
                if verbose:
                    print(f"  stage select after {time.time()-t0:.1f}s")
                break
            time.sleep(0.3)
        if not fired:
            if verbose:
                print(f"  attempt {attempt}: no stage select")
            continue
        n.key(i, "Return", hold=0.12)
        time.sleep(3.0)                       # spawn + fall
        if in_match(i):
            return True'''

new_v2 = '''        fr = frame(i, "v2g")
        if fr is None:
            if verbose:
                print("  no frame for park")
            return False
        off = PAD_OFFSET_FRAC * fr.shape[1]
        ok1 = _walk_to_x(i, "yellow", wx - off)
        ok2 = _walk_to_x(i, "orange", wx + off)
        # Critic 00:48: both colours must park (orange=False left bind in non-arena / bad spawn)
        if not ok2:
            if verbose:
                print(f"  orange park miss; retry walk (yellow={ok1} orange={ok2})")
            ok2 = _walk_to_x(i, "orange", wx + off)
        if not (ok1 and ok2):
            if verbose:
                print(f"  park incomplete yellow={ok1} orange={ok2}; re-READY")
            continue
        if verbose:
            print(f"  parked at wall ∓{PAD_OFFSET_FRAC:.3f}W (yellow={ok1} orange={ok2}); holding")
        t0 = time.time()
        fired = False
        while time.time() - t0 < stand + 1.8:
            if on_stage_select(i, f"v2s{attempt}"):
                fired = True
                if verbose:
                    print(f"  stage select after {time.time()-t0:.1f}s")
                break
            time.sleep(0.3)
        if not fired:
            if verbose:
                print(f"  attempt {attempt}: no stage select")
            continue
        n.key(i, "Return", hold=0.12)
        time.sleep(3.0)                       # spawn + fall
        if in_match(i):
            return True'''

if old_v2 not in src:
    raise SystemExit("enter_match_v2 park block not found")
src = src.replace(old_v2, new_v2, 1)
ns.write_text(src)
print("patched", ns)

# --- i1 probe: sync room file from nidmem before bind ---
p = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
ps = p.read_text()

# add helper near top after imports if missing
if "def sync_room_file" not in ps:
    anchor = "def rebind(mgr, hold_s=1.0, attempts=4):"
    helper = '''def sync_room_file(iid=IID, path="/tmp/nid_room_now_%s.txt"):
    """Critic 00:48: in_arena() reads this file; bridge can lag/die → stale menu room → bind_failed."""
    room = None
    try:
        import nidmem_room as mr
        room = mr.read_room(iid)
    except Exception as e:
        print("sync_room nidmem_err", repr(e), flush=True)
    if room is None:
        try:
            room = ns.read_room(iid) if hasattr(ns, "read_room") else None
        except Exception:
            room = None
    if room is None:
        return None
    try:
        open(path % iid, "w").write(str(int(room)) + "\\n")
        open("/tmp/nid_room_%s.txt" % iid, "w").write(str(int(room)) + "\\n")
    except Exception as e:
        print("sync_room write_err", repr(e), flush=True)
    print("sync_room", room, flush=True)
    return int(room)

def wait_arena(mgr, timeout=12.0):
    """Refresh room file until InstanceManager.in_arena() or timeout."""
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        last = sync_room_file()
        if mgr.in_arena():
            print("wait_arena ok", last, "t", round(time.time() - t0, 2), flush=True)
            return True, last
        time.sleep(0.4)
    print("wait_arena FAIL", last, "in_arena", mgr.in_arena(), flush=True)
    return False, last

def rebind(mgr, hold_s=1.0, attempts=4):
'''
    if anchor not in ps:
        raise SystemExit("rebind anchor missing")
    ps = ps.replace(anchor, helper, 1)

old_bind = '''    t = threading.Thread(target=p2_nudge_loop, daemon=True, name="p2_nudge")
    t.start()
    mgr = ts.InstanceManager(IID)
    mgr.started_at = time.monotonic()
    bound = recover_bind(mgr) or rebind(mgr)
    out["bound_inst"] = bound
    if not bound:
        out["fail"] = "bind_failed"'''

new_bind = '''    t = threading.Thread(target=p2_nudge_loop, daemon=True, name="p2_nudge")
    t.start()
    mgr = ts.InstanceManager(IID)
    mgr.started_at = time.monotonic()
    # Critic 00:48: room file was stale(=2) while nidmem room=29 → refuse bind
    ok_ar, room_now = wait_arena(mgr, timeout=15.0)
    out["room_after_entry"] = room_now
    out["in_arena"] = bool(ok_ar)
    if not ok_ar:
        out["fail"] = "not_arena_after_entry"
        _p2_stop.set()
        write_out(out)
        print(json.dumps(out, indent=2), flush=True)
        return 1
    bound = recover_bind(mgr) or rebind(mgr)
    out["bound_inst"] = bound
    if not bound:
        out["fail"] = "bind_failed"'''

if old_bind not in ps:
    raise SystemExit("bind block not found")
ps = ps.replace(old_bind, new_bind, 1)

ps = ps.replace(
    '"""I1 v5j+: central wall gate -> enter_match_v2 -> dose; fail label no_fighters≠wall_null; continuous keydown; drive_ok; pause p2; prep A."""',
    '"""I1 v5k: wall gate -> enter_match_v2 (both parks) -> sync room/wait arena -> bind/dose; fail label no_fighters≠wall_null."""',
    1,
)
# bump probe tag in main out
ps = ps.replace(
    'out = {"ok": False, "probe": "i1_fighter_identity_v5j"',
    'out = {"ok": False, "probe": "i1_fighter_identity_v5k"',
    1,
)

p.write_text(ps)
print("patched", p)
