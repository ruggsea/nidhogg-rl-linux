#!/usr/bin/env python3
"""Patch code_pau/nidstate.py for Critic plan 01:03 orange-park fix (pippi SoT)."""
from pathlib import Path

p = Path("/home/ruggsea/nf-p/code_pau/nidstate.py")
src = p.read_text()

old_walk = '''def _walk_to_x(i, which, target, tol=None, max_steps=None):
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

new_walk = '''def _walk_to_x(i, which, target, tol=None, max_steps=None):
    """Walk colour blob to target x. tol/steps scale with frame width (READY often 320 or 640).

    Critic 01:03: at fw=640, pad hitbox can fire stage-select before centroid hits target±tol;
    treat stage-select (fighters cleared) as walk success, not mask failure.
    Hold uses screen px / 600 (no /scale) — /scale halved holds and stalled orange.
    """
    left, right = P1_KEYS if which == "yellow" else P2_KEYS
    a0 = frame(i, f"wx0_{which}")
    fw = float(a0.shape[1]) if a0 is not None else 320.0
    scale = max(1.0, fw / 320.0)
    if tol is None:
        tol = 8.0 * scale
    if max_steps is None:
        max_steps = int(30 * scale) + 20
    for _ in range(int(max_steps)):
        a = frame(i, f"wx_{which}")
        if a is None:
            return False
        m = _mask(a, which)
        m[int(m.shape[0] * 0.62):, :] = False         # ignore pads/floor
        ys, xs = np.nonzero(m)
        if len(xs) < 20:
            # pad zones often fire mid-walk → stage select clears fighters
            if on_stage_select(i, f"wxss_{which}"):
                return True
            return False
        off = target - float(xs.mean())
        if abs(off) <= tol:
            return True
        # stronger holds at 640: do not divide by scale (01:03 diagnose)
        n.key(i, right if off > 0 else left, hold=min(0.50, max(0.06, abs(off) / 600.0)))
        time.sleep(0.10)
    # exhausted steps — stage select still counts as parked
    if on_stage_select(i, f"wxss_end_{which}"):
        return True
    return False'''

old_v2 = '''        ok1 = _walk_to_x(i, "yellow", wx - off)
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
            continue'''

new_v2 = '''        # Critic 01:03: orange-first then yellow re-nudge; stage-select mid-walk = success
        ok2 = _walk_to_x(i, "orange", wx + off)
        ok1 = _walk_to_x(i, "yellow", wx - off)
        fired = False
        if on_stage_select(i, f"v2early{attempt}"):
            if verbose:
                print(f"  stage select during park (yellow={ok1} orange={ok2}); keep screen")
            fired = True
        else:
            if not ok2:
                if verbose:
                    print(f"  orange park miss; retry walk in-place (yellow={ok1} orange={ok2})")
                ok2 = _walk_to_x(i, "orange", wx + off)
            if not ok1:
                ok1 = _walk_to_x(i, "yellow", wx - off)
            if on_stage_select(i, f"v2early2_{attempt}"):
                if verbose:
                    print(f"  stage select after retry (yellow={ok1} orange={ok2}); keep screen")
                fired = True
            elif not (ok1 and ok2):
                # Critic 01:03: do NOT abandon READY — retry park only if still READY
                still_ready = (
                    _fighters_visible(i, f"v2sr{attempt}")
                    and _wall_x(i, f"v2sw{attempt}") is not None
                )
                if still_ready:
                    if verbose:
                        print(f"  park incomplete yellow={ok1} orange={ok2}; retry park (stay READY)")
                    ok2 = _walk_to_x(i, "orange", wx + off)
                    ok1 = _walk_to_x(i, "yellow", wx - off)
                    if on_stage_select(i, f"v2early3_{attempt}"):
                        fired = True
                    elif not (ok1 and ok2):
                        if verbose:
                            print(f"  park still incomplete yellow={ok1} orange={ok2}; next attempt")
                        continue
                else:
                    if verbose:
                        print(f"  park incomplete yellow={ok1} orange={ok2}; left READY → re-enter")
                    continue
        if not fired:
            if verbose:
                print(f"  parked at wall ∓{PAD_OFFSET_FRAC:.3f}W (yellow={ok1} orange={ok2}); holding")
            t0 = time.time()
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
            continue'''

if old_walk not in src:
    raise SystemExit("walk block not found")
if old_v2 not in src:
    raise SystemExit("v2 block not found")
src2 = src.replace(old_walk, new_walk, 1).replace(old_v2, new_v2, 1)
p.write_text(src2)
print("patched", p, "bytes", len(src2))
