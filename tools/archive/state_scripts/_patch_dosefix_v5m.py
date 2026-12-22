#!/usr/bin/env python3
"""Critic plan 10:33 dose-fix v5m — no probe. Apply on pippi."""
from pathlib import Path

p = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
src = p.read_text()
bak = Path("/home/ruggsea/nf-p/pau86/results/runs/i1_fighter_identity.py.pre_v5m")
bak.write_text(src)
print("backed", bak, len(src))

old_doc = '"""I1 v5l: dose-fix — hard park me<=500 (A-first when right); short D drive_ok then re-park; refuse prep_fail; D→+dme."""'
new_doc = '"""I1 v5m: dose-fix — A-pull even if A-probe fails; park target≪500; D drive_ok max_abs allows real +dme; tele≠wrong-sign."""'
if old_doc not in src:
    raise SystemExit("doc mismatch: " + repr(src.splitlines()[1][:120]))
src = src.replace(old_doc, new_doc, 1)

old_drive = '''def drive_ok(mgr, code=68, min_px=6.0, hold_s=0.85, max_abs=420.0):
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

new_drive = '''def drive_ok(mgr, code=68, min_px=6.0, hold_s=0.85, max_abs=420.0):
    """Bound must move the expected sign. tele = |dme|>max_abs (death/respawn); wrong_sign separate.
    Critic 10:33: N20 +dme≈386 was no_drive because max_abs=280 on 0.28s D — allow real walk."""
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
    # hard tele: jump bigger than TELEPORT_PX or off-arena; soft cap rejects only beyond max_abs
    hard_tele = abs(dme) > TELEPORT_PX or abs(b1["me_x"]) > 3000
    soft_tele = (not hard_tele) and (abs(dme) > float(max_abs))
    wrong = (dme * sign) < 0 and abs(dme) >= min_px
    ok = (not hard_tele) and (not soft_tele) and ((dme * sign) >= min_px)
    print("drive_ok", {"code": code, "x0": x0, "x1": b1["me_x"], "dme": dme,
                       "hard_tele": hard_tele, "soft_tele": soft_tele, "wrong_sign": wrong, "ok": ok}, flush=True)
    return ok, dme'''

if old_drive not in src:
    raise SystemExit("drive_ok mismatch")
src = src.replace(old_drive, new_drive, 1)

old_prep = '''def prep_after_rebind(mgr, max_x=500.0):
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

new_prep = '''def prep_after_rebind(mgr, max_x=500.0):
    """Critic 10:33: stronger left corridor; do not abort on A-probe fail; park target ≪500; face-right after."""
    target = min(PARK_X, max_x - 180.0)  # ≪500 (was max_x-80 → ~420)
    _p2_stop.set()  # pause p2 so orange cannot shove us right during park
    time.sleep(0.1)
    b_chk = read_me(mgr)
    if b_chk and valid_x(b_chk.get("me_x")) and b_chk["me_x"] > max_x:
        # face LEFT (A) then probe — but NEVER refuse here; pull loop is the hard park
        hold(mgr, 65, 0.22)
        ok_a, d_a = drive_ok(mgr, code=65, min_px=6.0, hold_s=0.45, max_abs=500.0)
        if not ok_a:
            print("prep_after_rebind A_probe_fail_continue", d_a, flush=True)
            hold(mgr, 68, 0.10)
            hold(mgr, 65, 0.25)
            # face-flip retry advisory only
            drive_ok(mgr, code=65, min_px=6.0, hold_s=0.55, max_abs=500.0)
    ensure_corridor(mgr, tries=6)
    for pull in range(40):
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")):
            _ensure_p2()
            return False, None
        if b["me_x"] <= max_x:
            break
        try:
            p = read_pair_valid(mgr, tries=3)
            if p and valid_x(p.get("them_x")) and abs(p["them_x"] - b["me_x"]) < 260:
                # them blocking: keep A + short wait for p2 (paused — nudge them with arrows ourselves)
                hold(mgr, 37, 0.20)  # Left arrow on p2 slot via keymap? 37=Left in _KEYMAP for hold
                hold(mgr, 65, 0.45)
        except Exception:
            pass
        hold(mgr, 65, min(1.20, 0.22 + (b["me_x"] - max_x) / 180.0))
        if pull % 3 == 2:
            park(mgr, target=target, tol=35.0, tries=30)
    ok_park, park_x = park(mgr, target=target, tol=28.0, tries=120)
    b = read_me(mgr)
    if not b or not valid_x(b.get("me_x")):
        _ensure_p2()
        return False, park_x
    if b["me_x"] > max_x:
        ensure_corridor(mgr, tries=4)
        hold(mgr, 65, 1.8)
        park(mgr, target=target, tol=28.0, tries=60)
        b = read_me(mgr)
        if not b or not valid_x(b.get("me_x")) or b["me_x"] > max_x:
            print("prep_after_rebind still_too_right", None if not b else b.get("me_x"), flush=True)
            _ensure_p2()
            return False, None if not b else b.get("me_x")
    # face RIGHT only once parked left of max_x
    hold(mgr, 68, 0.14)
    b = read_me(mgr)
    _ensure_p2()
    if not b or not valid_x(b.get("me_x")):
        return False, park_x
    if b["me_x"] > max_x:
        print("prep_after_rebind still_too_right", b["me_x"], flush=True)
        return False, b["me_x"]
    return True, b["me_x"]'''

if old_prep not in src:
    raise SystemExit("prep mismatch")
src = src.replace(old_prep, new_prep, 1)

old_dose = '''        ok_drv, d_drv = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.28, max_abs=280.0)
        if not ok_drv:
            print("dose", N, "attempt", attempt, "no_drive_pre", d_drv, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "no_drive", "dme_probe": d_drv, "park_x": park_x}
            continue'''

new_dose = '''        # Critic 10:33: max_abs=280 rejected real D +386 as tele/no_drive — allow up to ~700 on short probe
        ok_drv, d_drv = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.28, max_abs=700.0)
        if not ok_drv:
            print("dose", N, "attempt", attempt, "no_drive_pre", d_drv, flush=True)
            mgr.bound_inst = None
            _ensure_p2()
            last = {"N": N, "attempt": attempt, "fail": "no_drive", "dme_probe": d_drv, "park_x": park_x}
            continue'''

if old_dose not in src:
    raise SystemExit("dose drive mismatch")
src = src.replace(old_dose, new_dose, 1)

old_probe = '"probe": "i1_fighter_identity_v5l"'
new_probe = '"probe": "i1_fighter_identity_v5m"'
if old_probe not in src:
    raise SystemExit("probe tag mismatch")
src = src.replace(old_probe, new_probe, 1)

p.write_text(src)
print("wrote", p, len(src))
