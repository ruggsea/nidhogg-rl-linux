#!/usr/bin/env python3
"""Apply Critic plan 02:00 dose-fix (v5l) to pippi i1_fighter_identity.py. One-shot."""
from pathlib import Path

p = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
src = p.read_text()
bak = Path("/home/ruggsea/nf-p/pau86/results/runs/i1_fighter_identity.py.pre_v5l")
bak.write_text(src)
print("backed", bak, "bytes", len(src))

old_doc = '"""I1 v5k: wall gate -> enter_match_v2 (both parks) -> sync room/wait arena -> bind/dose; fail label no_fighters≠wall_null."""'
new_doc = '"""I1 v5l: dose-fix — hard park me<=500 (A-first when right); short D drive_ok then re-park; refuse prep_fail; D→+dme."""'
if old_doc not in src:
    raise SystemExit("docstring mismatch")
src = src.replace(old_doc, new_doc, 1)

old_drive = '''def drive_ok(mgr, code=68, min_px=6.0, hold_s=0.85):
    """Critic 23:42: bound inst must respond to D with +dme (or A with -dme) before dose."""
    b0 = read_me(mgr)
    if not b0 or not valid_x(b0.get("me_x")):
        print("drive_ok no_me", b0, flush=True)
        return False, None
    x0 = b0["me_x"]
    sign = +1.0 if int(code) == 68 else -1.0
    hold(mgr, code, hold_s)
    b1 = read_me(mgr)
    if not b1 or not valid_x(b1.get("me_x")):
        print("drive_ok bad_me_post", b1, flush=True)
        return False, None
    dme = b1["me_x"] - x0
    ok = (dme * sign) >= min_px
    print("drive_ok", {"code": code, "x0": x0, "x1": b1["me_x"], "dme": dme, "ok": ok}, flush=True)
    return ok, dme'''

new_drive = '''def drive_ok(mgr, code=68, min_px=6.0, hold_s=0.85, max_abs=420.0):
    """Bound inst must respond to D with +dme (or A with -dme). Reject teleport-sized jumps."""
    b0 = read_me(mgr)
    if not b0 or not valid_x(b0.get("me_x")):
        print("drive_ok no_me", b0, flush=True)
        return False, None
    x0 = b0["me_x"]
    sign = +1.0 if int(code) == 68 else -1.0
    hold(mgr, code, hold_s)
    b1 = read_me(mgr)
    if not b1 or not valid_x(b1.get("me_x")):
        print("drive_ok bad_me_post", b1, flush=True)
        return False, None
    dme = b1["me_x"] - x0
    tele = abs(dme) > float(max_abs)
    ok = (not tele) and ((dme * sign) >= min_px)
    print("drive_ok", {"code": code, "x0": x0, "x1": b1["me_x"], "dme": dme, "tele": tele, "ok": ok}, flush=True)
    return ok, dme'''

if old_drive not in src:
    raise SystemExit("drive_ok mismatch")
src = src.replace(old_drive, new_drive, 1)

old_prep = '''def prep_after_rebind(mgr, max_x=500.0):
    """Critic dose-fix v5j: face RIGHT then continuous-A park me_x≲500; rebind if A does not drive."""
    hold(mgr, 68, 0.20)  # face right (D)
    b_chk = read_me(mgr)
    if b_chk and valid_x(b_chk.get("me_x")) and b_chk["me_x"] > max_x:
        ok_a, d_a = drive_ok(mgr, code=65, min_px=6.0, hold_s=0.9)
        if not ok_a:
            print("prep_after_rebind A_no_drive", d_a, flush=True)
            return False, b_chk.get("me_x")
    # longer left pull: was 8x short holds — stuck ~680; now 24x + longer hold + re-park loops
    for pull in range(24):
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")):
            return False, None
        if b["me_x"] <= max_x:
            break
        # clear corridor ahead if them is blocking left of us
        try:
            p = read_pair_valid(mgr, tries=3)
            if p and valid_x(p.get("them_x")) and p["them_x"] < b["me_x"] and (b["me_x"] - p["them_x"]) < 220:
                hold(mgr, 65, 0.35)  # keep pulling; them may move via p2 nudge
        except Exception:
            pass
        hold(mgr, 65, min(0.85, 0.12 + (b["me_x"] - max_x) / 280.0))
        if pull % 4 == 3:
            park(mgr, target=min(PARK_X, max_x - 60.0), tol=50.0, tries=20)
    ok_park, park_x = park(mgr, target=min(PARK_X, max_x - 60.0), tol=35.0, tries=80)
    hold(mgr, 68, 0.12)  # re-assert face right after park
    b = read_me(mgr)
    if not b or not valid_x(b.get("me_x")):
        return False, park_x
    if b["me_x"] > max_x:
        # one last long left shove before giving up
        hold(mgr, 65, 1.4)
        park(mgr, target=min(PARK_X, max_x - 60.0), tol=35.0, tries=40)
        hold(mgr, 68, 0.12)
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")) or b["me_x"] > max_x:
            print("prep_after_rebind still_too_right", None if not b else b.get("me_x"), flush=True)
            return False, None if not b else b.get("me_x")
    return True, b["me_x"]'''

new_prep = '''def prep_after_rebind(mgr, max_x=500.0):
    """Critic 02:00 dose-fix: A-first hard park me_x≲500; face-right only after park; refuse if still right."""
    b_chk = read_me(mgr)
    if b_chk and valid_x(b_chk.get("me_x")) and b_chk["me_x"] > max_x:
        # face LEFT before pull — prior face-D first made A_no_drive / wrong-way
        hold(mgr, 65, 0.18)
        ok_a, d_a = drive_ok(mgr, code=65, min_px=6.0, hold_s=0.55, max_abs=420.0)
        if not ok_a:
            # one face-flip retry then refuse (prep_fail)
            hold(mgr, 68, 0.12)
            hold(mgr, 65, 0.20)
            ok_a, d_a = drive_ok(mgr, code=65, min_px=6.0, hold_s=0.70, max_abs=420.0)
            if not ok_a:
                print("prep_after_rebind A_no_drive", d_a, flush=True)
                return False, b_chk.get("me_x")
    for pull in range(32):
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")):
            return False, None
        if b["me_x"] <= max_x:
            break
        try:
            p = read_pair_valid(mgr, tries=3)
            if p and valid_x(p.get("them_x")) and p["them_x"] < b["me_x"] and (b["me_x"] - p["them_x"]) < 220:
                hold(mgr, 65, 0.40)
        except Exception:
            pass
        hold(mgr, 65, min(1.05, 0.18 + (b["me_x"] - max_x) / 220.0))
        if pull % 3 == 2:
            park(mgr, target=min(PARK_X, max_x - 80.0), tol=40.0, tries=25)
    ok_park, park_x = park(mgr, target=min(PARK_X, max_x - 80.0), tol=30.0, tries=100)
    b = read_me(mgr)
    if not b or not valid_x(b.get("me_x")):
        return False, park_x
    if b["me_x"] > max_x:
        hold(mgr, 65, 1.6)
        park(mgr, target=min(PARK_X, max_x - 80.0), tol=30.0, tries=50)
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")) or b["me_x"] > max_x:
            print("prep_after_rebind still_too_right", None if not b else b.get("me_x"), flush=True)
            return False, None if not b else b.get("me_x")
    # face RIGHT only once parked left of max_x
    hold(mgr, 68, 0.14)
    b = read_me(mgr)
    if not b or not valid_x(b.get("me_x")):
        return False, park_x
    if b["me_x"] > max_x:
        print("prep_after_rebind still_too_right", b["me_x"], flush=True)
        return False, b["me_x"]
    return True, b["me_x"]'''

if old_prep not in src:
    raise SystemExit("prep mismatch")
src = src.replace(old_prep, new_prep, 1)

old_dose_mid = '''        # Critic 23:42: verify bound responds to D before burning dose hold
        _p2_stop.set()  # pause arrow nudge so it cannot cancel D
        time.sleep(0.15)
        ok_drv, d_drv = drive_ok(mgr, code=68, min_px=6.0, hold_s=0.9)
        if not ok_drv:
            print("dose", N, "attempt", attempt, "no_drive_pre", d_drv, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "no_drive", "dme_probe": d_drv, "park_x": park_x}
            continue
        # re-read baseline after drive probe (me has moved right)
        b0 = read_me(mgr)
        p0 = read_pair_valid(mgr)
        if not b0 or not p0 or not valid_x(b0.get("me_x")):
            print("dose", N, "attempt", attempt, "bad_me_after_drive", b0, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "bad_me_pre"}
            continue
        if b0["me_x"] > 700:
            print("dose", N, "attempt", attempt, "too_right_after_drive", b0["me_x"], flush=True)
            hold(mgr, 65, 1.0)
            mgr.bound_inst = None
            _ensure_p2()
            continue
        hold(mgr, 68, max(N * STEP, 0.55))  # continuous RIGHT (v5j floor 0.55s)'''

new_dose_mid = '''        # Critic 02:00: short D→+dme check, then re-park me≲500 before dose (0.9s overshot 127→655 → dme_le_0)
        _p2_stop.set()  # pause arrow nudge so it cannot cancel D
        time.sleep(0.15)
        ok_drv, d_drv = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.28, max_abs=280.0)
        if not ok_drv:
            print("dose", N, "attempt", attempt, "no_drive_pre", d_drv, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "no_drive", "dme_probe": d_drv, "park_x": park_x}
            continue
        # re-park left after drive probe so dose baseline is me≲500 facing right
        ok_re, park_x = prep_after_rebind(mgr, max_x=500.0)
        if not ok_re:
            print("dose", N, "attempt", attempt, "repark_fail", park_x, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "prep_fail", "park_x": park_x}
            continue
        b0 = read_me(mgr)
        p0 = read_pair_valid(mgr)
        if not b0 or not p0 or not valid_x(b0.get("me_x")):
            print("dose", N, "attempt", attempt, "bad_me_after_drive", b0, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "bad_me_pre"}
            continue
        if b0["me_x"] > 500:
            print("dose", N, "attempt", attempt, "too_right_after_drive", b0["me_x"], flush=True)
            hold(mgr, 65, 1.0)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "prep_fail", "park_x": b0["me_x"]}
            continue
        hold(mgr, 68, max(N * STEP, 0.55))  # continuous RIGHT (v5j floor 0.55s)'''

if old_dose_mid not in src:
    raise SystemExit("dose_mid mismatch")
src = src.replace(old_dose_mid, new_dose_mid, 1)

old_probe = '"probe": "i1_fighter_identity_v5k"'
new_probe = '"probe": "i1_fighter_identity_v5l"'
if old_probe not in src:
    raise SystemExit("probe tag mismatch")
src = src.replace(old_probe, new_probe, 1)

p.write_text(src)
print("wrote", p, "bytes", len(src))
