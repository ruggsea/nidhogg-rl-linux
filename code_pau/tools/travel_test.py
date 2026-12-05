#!/usr/bin/env python3
"""Three planted cases for the FROZEN travel rule (orchestrator 2026-12-05T09:33Z).

The rule under test is `tools/travel.py` as committed in 656aca7/41cc5d7, frozen by
DECISIONS 08:4xZ (f6ead71): travel is `path_px` (sum of |dx| between consecutive VALID samples,
any single step above 40 px/sample excluded and counted), a row is live only when
`path_px >= 150` AND the actor test passes. This file does not change the rule; it tests it.

    python3 tools/travel_test.py

Each case prints PASS/FAIL with the numbers, so the verdict can be checked by hand.
"""
import sys

sys.path.insert(0, __file__.rsplit("/", 2)[0])

from tools.travel import actor_ok, capped, path, valid_x  # noqa: E402

BAR_PX = 150.0          # P1_X_RANGE_MIN, applied to path_px since 08:2xZ
SPEED_PX_S = 109.5      # measured: 219 px / 2.00 s held `d` (050240 dose arm)
HZ = 46.4               # 2088 samples / 45 s
WINDOW_S = 45.0

_ok = 0
_bad = 0


def check(name, cond, detail):
    global _ok, _bad
    if cond:
        _ok += 1
        print("  PASS %-46s %s" % (name, detail))
    else:
        _bad += 1
        print("  FAIL %-46s %s" % (name, detail))


def live(path_px, ok_actor):
    """The frozen gate: live means travelled the bar AND the track is our fighter."""
    return bool(path_px >= BAR_PX and ok_actor)


def allowed_px(movement_share, seconds=WINDOW_S):
    """The most walking the action mix can produce: share * seconds * the fastest measured walk."""
    return movement_share * seconds * SPEED_PX_S


def case_pinned():
    print("\nCASE 1 - pinned fighter (real actor, holds, stands still)")
    xs = [1200.0] * 2088
    t = path(xs)
    ok, why = actor_ok(probe_id=102639, measured_id=102639, consistent=True)
    is_live = live(t["path_px"], ok)
    print("     %s" % t)
    check("path_px is zero", t["path_px"] == 0.0, "path_px=%s" % t["path_px"])
    check("n_valid is the whole window", t["n_valid"] == 2088, "n_valid=%d" % t["n_valid"])
    check("actor_ok is true", ok is True, why)
    check("row is NOT live", is_live is False, "live=%s (bar %s)" % (is_live, BAR_PX))


def case_dead_read():
    print("\nCASE 2 - dead read (nothing / sentinels for the whole window)")
    empty = path([])
    print("     empty: %s" % empty)
    check("empty: n_valid 0", empty["n_valid"] == 0, "n_valid=%d" % empty["n_valid"])
    check("empty: path_px 0", empty["path_px"] == 0.0, "path_px=%s" % empty["path_px"])

    sentinels = [None, -1.0, 0.0, 1e38, 5000.0, -3000.0] * 348       # 2088 samples
    s = path(sentinels)
    print("     sentinels: %s" % s)
    check("sentinels: every sample rejected", s["n_rejected"] == 2088
          and s["n_valid"] == 0, "n_valid=%d n_rejected=%d" % (s["n_valid"], s["n_rejected"]))
    check("sentinels: path_px 0", s["path_px"] == 0.0, "path_px=%s" % s["path_px"])
    ok, why = actor_ok(probe_id=None, measured_id=104158, consistent=False)
    check("no probe id: actor_ok false", ok is False, why)
    check("no probe id: not live", live(s["path_px"], ok) is False, "live=False")
    ok2, why2 = actor_ok(probe_id=102833, measured_id=103346, consistent=True)
    check("wrong id: actor_ok false", ok2 is False, why2)
    check("sentinel band rejected by valid_x", not valid_x(0.0) and not valid_x(-1.0)
          and not valid_x(1944.0), "0.0/-1.0/1944.0 all invalid")


def case_real_episode():
    print("\nCASE 3 - real episode: 051642 g4i1r0 (739 px, D_right 96.7 %, round 1-0)")
    # a walk of 739 px at the measured speed: 739 / (109.5 / 46.4) = 313 samples of 2.36 px
    step = SPEED_PX_S / HZ
    n = int(round(739.0 / step))
    xs = [1182.0 + i * step for i in range(n)]
    xs += [xs[-1]] * (2088 - n)
    t = path(xs)
    print("     %s" % t)
    ok, why = actor_ok(probe_id=102639, measured_id=102639, consistent=True)
    print("     actor: %s" % why)
    check("path_px lands on 739 (+/- 5)", abs(t["path_px"] - 739.0) <= 5.0,
          "path_px=%s" % t["path_px"])
    check("no step counted as a jump", t["n_step_jump"] == 0, "n_step_jump=%d" % t["n_step_jump"])
    check("actor_ok true", ok is True, why)
    check("row IS live", live(t["path_px"], ok) is True, "live=True")

    print("\nCASE 3b - the same window shape as 065611 g0i0r0: 1,889 px range, 2.8 % movement")
    jumpy = [54.0] * 600 + [1943.0] * 663          # the arena width, once
    j = path(jumpy)
    rng = max(jumpy) - min(jumpy)
    print("     %s  range_px=%s" % (j, rng))
    bound = allowed_px(0.028)
    check("the jump is excluded from path_px", j["path_px"] == 0.0, "path_px=%s" % j["path_px"])
    check("the jump is counted", j["n_step_jump"] == 1, "n_step_jump=%d" % j["n_step_jump"])
    check("1,889 px fails the action-mix bound", rng > bound,
          "range=%s > allowed=%.0f px (2.8 %% of 45 s at %.1f px/s)" % (rng, bound, SPEED_PX_S))
    check("so the row is NOT live", live(j["path_px"], True) is False,
          "path_px=%s < bar %s" % (j["path_px"], BAR_PX))
    bound_real = allowed_px(0.967)
    check("739 px passes the action-mix bound", 739.0 <= bound_real,
          "739 <= allowed=%.0f px" % bound_real)

    print("\nCASE 3c - what the persisted watch can and cannot reproduce")
    w = capped(xs, cap=1200)
    re = path(w["values"])
    print("     stride=%d stored=%d of %d, recomputed path_px=%s (true %s)"
          % (w["stride"], len(w["values"]), len(xs), re["path_px"], t["path_px"]))
    check("a stride above 1 makes the stored path a lower bound",
          re["path_px"] <= t["path_px"] + 1.0,
          "recomputed=%s <= true=%s" % (re["path_px"], t["path_px"]))


def main():
    case_pinned()
    case_dead_read()
    case_real_episode()
    print("\n%d passed, %d failed" % (_ok, _bad))
    print("RULE VERDICT: %s" % ("the frozen rule answers all three cases" if _bad == 0 else
                                "the frozen rule FAILS at least one case - do not enforce it"))
    return 0 if _bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
