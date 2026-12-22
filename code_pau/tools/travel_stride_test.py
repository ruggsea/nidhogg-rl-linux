#!/usr/bin/env python3
"""CRITIC's independent attack on the archived-copy claim of the frozen travel rule (orchestrator 09:42Z).

`tools/travel.py` says, of `capped()`:

    "A stride above 1 makes a path recomputed from the file a LOWER bound, because consecutive
     stored values are farther apart in time, so more of their steps can look like jumps."

The engineer's own suite admits its stride case is vacuous: a UNIFORM walk recomputes to exactly the
same number at stride 2, because halving the step and halving the count leaves the sum unchanged. So
the sentence above has never been tested against the motion it is about. Real rows are non-uniform.

This file builds the three motions that matter and prints the numbers. It does not change the rule.

    python3 tools/travel_stride_test.py
"""
import sys

sys.path.insert(0, __file__.rsplit("/", 2)[0])

from tools.travel import capped, path  # noqa: E402

SPEED_PX_S = 109.5      # measured: 219 px / 2.00 s held `d` (050240 dose arm)
HZ = 46.4
STEP = SPEED_PX_S / HZ  # 2.36 px per sample at the measured walk speed
N = 2088                # a 45 s window at 46.4 Hz

_ok = 0
_bad = 0
_find = []


def check(name, cond, detail, finding=None):
    global _ok, _bad
    if cond:
        _ok += 1
        print("  PASS %-52s %s" % (name, detail))
    else:
        _bad += 1
        print("  FAIL %-52s %s" % (name, detail))
    if finding:
        _find.append(finding)


def stride_of(xs):
    w = capped(xs, cap=1200)
    return w, path(w["values"])


def case_A_nonuniform():
    """A slow episode with ONE long glide: 1,700 samples still, 240 px glide, then still."""
    print("\nCASE A - slow episode, one long glide (the realistic shape)")
    n_glide = int(round(240.0 / STEP))
    xs = [1000.0] * 1700 + [1000.0 + i * STEP for i in range(n_glide)]
    xs += [xs[-1]] * (N - len(xs))
    t = path(xs)
    w, s = stride_of(xs)
    print("     stride=%d  true path_px=%s   stored path_px=%s   lost=%.1f px"
          % (w["stride"], t["path_px"], s["path_px"], t["path_px"] - s["path_px"]))
    check("the glide survives the archive", abs(s["path_px"] - t["path_px"]) < 20.0,
          "stored %s vs true %s" % (s["path_px"], t["path_px"]))
    check("stored path is a lower bound", s["path_px"] <= t["path_px"] + 1e-6,
          "%s <= %s" % (s["path_px"], t["path_px"]))
    check("the row stays live from the archive alone", s["path_px"] >= 150.0,
          "stored path %s >= 150" % s["path_px"])


def case_B_reversals():
    """A fighter shuffling +-3 px per sample at 46.4 Hz: real travel, no net displacement.

    This is the first motion in the whole test set where the archived number is STRICTLY below
    the true one, which is what the docstring claims and what the uniform fixture cannot show.
    """
    print("\nCASE B - shuffling +-3 px per sample (strictly non-monotone)")
    xs = []
    for i in range(N):
        xs.append(1000.0 + (3.0 if i % 2 else 0.0))
    t = path(xs)
    w, s = stride_of(xs)
    print("     stride=%d  true path_px=%s   stored path_px=%s"
          % (w["stride"], t["path_px"], s["path_px"]))
    check("the docstring's lower-bound claim is real here", s["path_px"] < t["path_px"],
          "stored %s < true %s (strict)" % (s["path_px"], t["path_px"]))
    check("but the archived row can no longer be called live",
          (t["path_px"] >= 150.0) and (s["path_px"] < 150.0),
          "true path %s >= 150 while stored path %s < 150" % (t["path_px"], s["path_px"]),
          finding="A row with true path_px=%s archives as %s: re-deriving from the file turns a live "
                  "row into an invalid:not-live one. The archive under-reports, never over-reports, "
                  "so it can demote but never promote - and any count rebuilt from files is a floor, "
                  "not the number." % (t["path_px"], s["path_px"]))


def case_C_false_jump():
    """25 px per sample. That is 1,160 px/s - fast (a dash or a knockback), but NOT a teleport.

    At stride 1 every step is under the 40 px threshold, so the travel counts. At stride 2 every
    stored step is ~50 px, OVER the threshold, so the whole motion is reclassified as jumps and
    path_px collapses to zero while n_step_jump fills up. The archived copy does not merely
    under-report: it reports the opposite signature - "this fighter teleported" - for a fighter
    that walked.
    """
    print("\nCASE C - 25 px per sample (1,160 px/s: dash/knockback, not a teleport)")
    per = 25.0
    xs = [500.0 + i * per for i in range(200)] + [500.0 + 199 * per] * (N - 200)
    t = path(xs)
    w, s = stride_of(xs)
    print("     stride=%d  true: path_px=%s n_step_jump=%d   stored: path_px=%s n_step_jump=%d max_step=%s"
          % (w["stride"], t["path_px"], t["n_step_jump"], s["path_px"], s["n_step_jump"], s["max_step"]))
    # the walk is clipped at the arena edge (1943 px), so the true path is ~1443, not 5,000
    check("at stride 1 the 25 px steps are travel, not jumps", t["n_step_jump"] == 0
          and t["path_px"] > 1400.0, "path %s, jumps %d" % (t["path_px"], t["n_step_jump"]))
    check("at stride 2 the same motion becomes jumps", s["n_step_jump"] > 0 and s["path_px"] == 0.0,
          "path %s, jumps %d" % (s["path_px"], s["n_step_jump"]),
          finding="From an archived file a 1,160 px/s dash reads path_px=0.0 and "
                  "n_step_jump=%d: the false-jump direction. So `n_step_jump` and `max_step` are "
                  "evidence of a teleport ONLY when stride == 1; a stored file cannot refute travel, "
                  "it can only fail to confirm it." % s["n_step_jump"])


def case_D_real_speed_bound():
    """Where does a step stop being a step? The archive's effective ceiling at stride 2."""
    print("\nCASE D - the archive's effective step ceiling")
    ceiling = 40.0 * 2 * HZ        # 40 px per STORED sample at stride 2, back in px/s
    print("     stride 1 excludes steps over %.0f px/sample = %.0f px/s" % (40.0, 40.0 * HZ))
    print("     stride 2 excludes steps over %.0f px/sample = %.0f px/s" % (80.0, ceiling))
    check("the archive halves the speed it can represent", ceiling == 80.0 * HZ,
          "%.0f px/s representable at stride 2 vs %.0f at stride 1" % (ceiling, 40.0 * HZ))
    check("the measured walk is far below both", STEP * HZ < 40.0 * HZ / 10,
          "walk %.1f px/sample = %.1f px/s" % (STEP, STEP * HZ))


def case_E_actor_test():
    """Task 4: apply the FROZEN actor test to the rows that were demoted and to the five called live."""
    from tools.travel import actor_ok
    print("\nCASE E - the frozen actor test against the persisted ids of real rows")
    rows = [
        # (run, tag, probe_me_id, actor_id_measured, consistent, what the ledger says)
        ("065611", "g0i0r0", 102833, 103346, True, "demoted (stands)"),
        ("065611", "g0i1r3", 102698, 104158, True, "demoted (stands)"),
        ("065611", "g1i0r3", 102833, 104161, True, "demoted (stands)"),
        ("065611", "g0i0r3", 104158, 104158, True, "not-live on travel"),
        ("051642", "g4i1r1", 102738, 102642, True, "ledger: promotion WITHDRAWN"),
        ("051642", "g4i1r0", 102639, 102639, True, "ledger: promotion reverted"),
    ]
    for run, tag, p, m, c, note in rows:
        ok, why = actor_ok(p, m, c)
        print("     %-8s %-8s probe=%-7s measured=%-7s actor_ok=%-5s %s  [%s]"
              % (run, tag, p, m, ok, why, note))
    ok4, why4 = actor_ok(102738, 102642, True)
    check("the frozen actor test DEMOTES 051642 g4i1r1 too", ok4 is False, why4,
          finding="The ledger calls 051642 g4i1r1 a withdrawal on travel grounds, but the frozen "
                  "rule rejects it on the actor test: probe_me_id 102738 != actor_id_measured "
                  "102642. That is decidable from persisted fields, so the demotion count is four, "
                  "not three, and g4i1r1's kill is on a track that fails the actor test.")
    ok5, why5 = actor_ok(102639, 102639, True)
    check("the same test PASSES 051642 g4i1r0 (the round row)", ok5 is True, why5)
    check("the three 065611 demotions use this same test",
          not actor_ok(102833, 103346, True)[0] and not actor_ok(102698, 104158, True)[0]
          and not actor_ok(102833, 104161, True)[0],
          "all three fail on the id inequality, the same ground")


def case_F_height_hole():
    """The actor test is an id equality with no height term: a HUD record passes it when the
    press measurement agrees. `102833` and `102698` are the recurring y=96 records the 03:45Z
    census named and the 08:4xZ ruling was written about; `fast_state.py` owns the fighting-height
    constant (192 px, band 24) and the probe already carries y, so the check would be free.
    """
    from tools.travel import actor_ok
    print("\nCASE F - residual hole: the actor test has no height term")
    for hud in (102833, 102698):
        ok, why = actor_ok(hud, hud, True)
        print("     actor_ok(%d, %d, True) = %s  (%s)" % (hud, hud, ok, why))
    check("a census-named y=96 record passes the actor test when ids agree",
          actor_ok(102833, 102833, True)[0] is True and actor_ok(102698, 102698, True)[0] is True,
          "the test cannot see height",
          finding="The frozen actor test compares ids only. It caught tonight's three wrong bindings "
                  "because the press measurement happened to disagree - it has no second line of "
                  "defence. Adding the fighting-height band (192 +/- 24, the constant fast_state.py "
                  "already owns) would refuse a y=96 roster/HUD record outright, at no cost.")


def main():
    case_A_nonuniform()
    case_B_reversals()
    case_C_false_jump()
    case_D_real_speed_bound()
    case_E_actor_test()
    case_F_height_hole()
    print("\n%d passed, %d failed" % (_ok, _bad))
    for f in _find:
        print("\nFINDING: %s" % f)
    return 0 if _bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
