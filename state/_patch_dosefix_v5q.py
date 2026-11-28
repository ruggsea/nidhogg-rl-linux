#!/usr/bin/env python3
"""Apply Critic 13:37 v5q dose-fix to code_pau tools/i1_fighter_identity.py (no probe)."""
from pathlib import Path
import py_compile
import hashlib
import subprocess

SRC = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
PRE = Path("/home/ruggsea/nf-p/pau86/results/runs/i1_fighter_identity_v5p_pre_v5q.py")
DIFF = Path("/home/ruggsea/nf-p/pau86/results/runs/i1_dosefix_v5q.diff")

t = SRC.read_text()
t2 = t.replace(
    '"""I1 v5p: dose-fix — short D-verify (no tele); hard repark ≤500; rebind-before-verify or abort (T122037Z)."""',
    '"""I1 v5q: dose-fix — prove bind A-response; face-D longer then repark; tap-D confirm (T125707Z dme=0)."""',
    1,
)
t2 = t2.replace('"probe": "i1_fighter_identity_v5p"', '"probe": "i1_fighter_identity_v5q"', 1)
old_prep_doc = '"""Critic 12:50 v5p: short D-verify (no tele); hard repark ≤500; rebind-before-verify or abort clean."""'
new_prep_doc = '"""Critic 13:37 v5q: D dme=0 at park≤500 = facing/bind dead. Prove A-response; face-D longer+repark; tap-D confirm."""'
if old_prep_doc not in t2:
    raise SystemExit("prep doc missing")
t2 = t2.replace(old_prep_doc, new_prep_doc, 1)

old_face = '''    def _face_d_verify():
        """Short face-D + short D hold: prove +dme without soft/hard tele (T122037Z +718/+1012)."""
        hold(mgr, 68, 0.22)  # face RIGHT only — do not walk far
        bb = read_me(mgr)
        if not bb or not valid_x(bb.get("me_x")):
            print("prep_after_rebind dead_me_after_park", None if not bb else bb.get("me_x"), flush=True)
            return False, None, None if not bb else bb.get("me_x")
        if bb["me_x"] > max_x:
            print("prep_after_rebind still_too_right", bb["me_x"], flush=True)
            return False, None, bb["me_x"]
        # short hold + tight max_abs: need +dme≥4 without overshoot tele
        ok, dme = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.18, max_abs=160.0)
        return ok, dme, bb.get("me_x")'''

new_face = '''    def _face_d_verify():
        """Critic 13:37: short D left dme=0 at park≤500 (facing/bind dead, not tele).
        Prove bound responds (A -dme); face-D longer then repark; tap-D confirm +dme."""
        # 1) ensure bound inst responds before dose (A should pull left after park)
        ok_a, d_a = drive_ok(mgr, code=65, min_px=3.0, hold_s=0.20, max_abs=140.0)
        if not ok_a:
            print("prep_after_rebind bind_no_A_response", d_a, flush=True)
            bb0 = read_me(mgr)
            return False, d_a, None if not bb0 else bb0.get("me_x")
        ok_rp, _ = _hard_repark("post_A_prove")
        if not ok_rp:
            bb0 = read_me(mgr)
            return False, None, None if not bb0 else bb0.get("me_x")
        # 2) face RIGHT longer (0.55s) without committing verify walk; repark if shove >max_x
        hold(mgr, 68, 0.55)
        bb = read_me(mgr)
        if not bb or not valid_x(bb.get("me_x")):
            print("prep_after_rebind dead_me_after_park", None if not bb else bb.get("me_x"), flush=True)
            return False, None, None if not bb else bb.get("me_x")
        if bb["me_x"] > max_x:
            ok_rp, park_x = _hard_repark("post_face")
            if not ok_rp:
                return False, None, park_x
            hold(mgr, 68, 0.18)  # re-face after repark (short)
            bb = read_me(mgr)
            if not bb or not valid_x(bb.get("me_x")):
                print("prep_after_rebind dead_me_after_park", None if not bb else bb.get("me_x"), flush=True)
                return False, None, None if not bb else bb.get("me_x")
            if bb["me_x"] > max_x:
                print("prep_after_rebind still_too_right", bb["me_x"], flush=True)
                return False, None, bb["me_x"]
        # 3) tap-D confirm +dme (short; tight max_abs — not the old 0.55–0.70 tele hold)
        ok, dme = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.22, max_abs=180.0)
        return ok, dme, bb.get("me_x")'''

if old_face not in t2:
    raise SystemExit("old _face_d_verify missing")
t2 = t2.replace(old_face, new_face, 1)

old_retry = '''        hold(mgr, 68, 0.22)
        ok_d, d_d = drive_ok(mgr, code=68, min_px=4.0, hold_s=0.20, max_abs=160.0)
        park_at = (read_me(mgr) or {}).get("me_x", park_at)'''
new_retry = '''        # retry uses same face-longer + tap-D (not bare short hold)
        ok_d, d_d, park_at = _face_d_verify()'''
if old_retry not in t2:
    raise SystemExit("old retry missing")
t2 = t2.replace(old_retry, new_retry, 1)

if not PRE.exists():
    PRE.write_text(t)
SRC.write_text(t2)
py_compile.compile(str(SRC), doraise=True)
assert "i1_fighter_identity_v5q" in SRC.read_text()
assert "bind_no_A_response" in SRC.read_text()
with DIFF.open("w") as fh:
    rc = subprocess.call(["diff", "-u", str(PRE), str(SRC)], stdout=fh)
if rc not in (0, 1):
    raise SystemExit(f"diff failed rc={rc}")
print("COMPILE_OK", SRC.stat().st_size)
print("DIFF", DIFF, DIFF.stat().st_size, hashlib.md5(DIFF.read_bytes()).hexdigest())
