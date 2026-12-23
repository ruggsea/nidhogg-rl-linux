#!/usr/bin/env python3
"""Critic plan 11:22 dose-fix v5n — re-face D after park; refuse me_x≈0; verify drive before dose. No probe."""
from pathlib import Path

p = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
src = p.read_text()
bak = Path("/home/ruggsea/nf-p/pau86/results/runs/i1_fighter_identity.py.pre_v5n")
bak.write_text(src)
print("backed", len(src))

old_doc = '"""I1 v5m: dose-fix — A-pull even if A-probe fails; park target≪500; D drive_ok max_abs allows real +dme; tele≠wrong-sign."""'
new_doc = '"""I1 v5n: dose-fix — refuse me_x≈0; re-face D after park; verify D→+dme before dose return; prep null→fail."""'
if old_doc not in src:
    raise SystemExit("doc mismatch: " + repr(src.splitlines()[1][:140]))
src = src.replace(old_doc, new_doc, 1)

old_valid = '''def valid_x(x):
    """Reject None, ±1e38 garbage, and sentinel me≈-1."""
    try:
        if x is None:
            return False
        v = float(x)
        if abs(v) >= 3000.0:
            return False
        if abs(v + 1.0) < 0.51:  # me≈-1 invalid
            return False
        return True
    except (TypeError, ValueError):
        return False'''

new_valid = '''def valid_x(x):
    """Reject None, ±1e38 garbage, sentinel me≈-1, and dead me_x≈0 (Critic 11:22)."""
    try:
        if x is None:
            return False
        v = float(x)
        if abs(v) >= 3000.0:
            return False
        if abs(v + 1.0) < 0.51:  # me≈-1 invalid
            return False
        if abs(v) < 5.0:  # me≈0 dead/unbound read — T104147Z drive_ok x0=0
            return False
        return True
    except (TypeError, ValueError):
        return False'''

if old_valid not in src:
    raise SystemExit("valid_x mismatch")
src = src.replace(old_valid, new_valid, 1)

# Replace end of prep_after_rebind: after park success, re-face D and verify drive before return True
old_tail = '''    # face RIGHT only once parked left of max_x
    hold(mgr, 68, 0.14)
    b = read_me(mgr)
    _ensure_p2()
    if not b or not valid_x(b.get("me_x")):
        return False, park_x
    if b["me_x"] > max_x:
        print("prep_after_rebind still_too_right", b["me_x"], flush=True)
        return False, b["me_x"]
    return True, b["me_x"]'''

new_tail = '''    # Critic 11:22: re-face D after park and VERIFY D→+dme (T104147Z parked≤500 but dme=0)
    hold(mgr, 68, 0.20)
    b = read_me(mgr)
    if not b or not valid_x(b.get("me_x")):
        print("prep_after_rebind dead_me_after_park", None if not b else b.get("me_x"), flush=True)
        _ensure_p2()
        return False, None if not b else b.get("me_x")
    if b["me_x"] > max_x:
        print("prep_after_rebind still_too_right", b["me_x"], flush=True)
        _ensure_p2()
        return False, b["me_x"]
    ok_d, d_d = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.30, max_abs=700.0)
    if not ok_d:
        # one re-face retry
        hold(mgr, 65, 0.08)
        hold(mgr, 68, 0.22)
        ok_d, d_d = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.35, max_abs=700.0)
    if not ok_d:
        print("prep_after_rebind D_no_drive_after_park", d_d, flush=True)
        _ensure_p2()
        return False, b.get("me_x")
    # re-park left after the verify shove so dose baseline stays ≤max_x
    park(mgr, target=min(PARK_X, max_x - 180.0), tol=30.0, tries=40)
    hold(mgr, 68, 0.12)
    b = read_me(mgr)
    _ensure_p2()
    if not b or not valid_x(b.get("me_x")):
        print("prep_after_rebind dead_me_final", None if not b else b.get("me_x"), flush=True)
        return False, None if not b else b.get("me_x")
    if b["me_x"] > max_x:
        print("prep_after_rebind still_too_right", b["me_x"], flush=True)
        return False, b["me_x"]
    return True, b["me_x"]'''

if old_tail not in src:
    raise SystemExit("prep tail mismatch")
src = src.replace(old_tail, new_tail, 1)

old_probe = '"probe": "i1_fighter_identity_v5m"'
new_probe = '"probe": "i1_fighter_identity_v5n"'
if old_probe not in src:
    raise SystemExit("probe tag mismatch")
src = src.replace(old_probe, new_probe, 1)

p.write_text(src)
print("wrote", len(src))
