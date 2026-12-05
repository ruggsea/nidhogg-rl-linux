#!/usr/bin/env python3
"""Does THIS game answer a held key? One measurement, decided the same way every time.

Why it exists (2026-12-05T08:35Z): two runs with the same argv were compared because one produced five
live rows and the other none, and the one mechanical difference was the dose arm -

    051642: hold=2.00s -> 230.0 px (244@0x190e000); pulse 12 -> 0.0 px; 0.30s press -> 18.0 px
    065611: hold=2.00s ->   0.0 px (None);         pulse 12 -> 0.0 px; 0.30s press -> -18.0 px

In 065611 a held key moved nothing while a tap still nudged the record, and its census sat on the
READY bands (y=95/96/127/128, 6-7 records, a same-type pair). Held keys are what the policy uses
(96-98 % of those windows), so it walked nowhere, every row was invalid:not-live - three generations
spent on a screen whose actuator is dead, a fact its own dose arm measured one minute after launch.

The verdict is deliberately blunt and separate from the measurement, so it can be tested without a game:

    live       a held key walks  -> the window's actuator exists
    tap-only   a tap moves, a hold does not -> a menu/select screen, not an arena
    dead       nothing moves -> not in a match at all
    unknown    no measurement was taken (not an arena, or the dose arm failed)

Thresholds: a 2.00 s hold at the measured ~115 px/s gives ~230 px; the smallest credible walk is taken
as 20 px (0.17 s of walking). A tap is anything at or above 3 px, the same floor the dose arm uses to
call a record moved at all.
"""

HOLD_MIN_PX = 20.0
TAP_MIN_PX = 3.0


def verdict(hold_px, tap_px, hold_min=HOLD_MIN_PX, tap_min=TAP_MIN_PX):
    """{'verdict', 'why'} from one 2.00 s hold and one 0.30 s tap on the same record."""
    if hold_px is None:
        return {"verdict": "unknown", "why": "no measurement"}
    h = abs(float(hold_px))
    t = abs(float(tap_px)) if tap_px is not None else 0.0
    if h >= hold_min:
        return {"verdict": "live",
                "why": "a 2.00 s hold moved %.1f px (>= %.1f)" % (h, hold_min)}
    if t >= tap_min:
        return {"verdict": "tap-only",
                "why": "a 2.00 s hold moved %.1f px but a tap moved %.1f: a menu answers a tap and "
                       "ignores a hold" % (h, t)}
    return {"verdict": "dead",
            "why": "a 2.00 s hold moved %.1f px and a tap %.1f: nothing answers" % (h, t)}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="decide whether a game answers a held key")
    ap.add_argument("hold_px", type=float)
    ap.add_argument("tap_px", type=float, nargs="?", default=None)
    args = ap.parse_args(argv)
    v = verdict(args.hold_px, args.tap_px)
    print("%s: %s" % (v["verdict"], v["why"]))
    return 0 if v["verdict"] == "live" else 1


if __name__ == "__main__":
    raise SystemExit(main())
