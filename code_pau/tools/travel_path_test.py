#!/usr/bin/env python3
"""Travel is a path over valid samples, not a range (critic 2026-12-05T08:2xZ).

The two cases that forced the change:
  * `g4i1r1` of run 20261205-051642: the probe's range read 1,566 px while all 1,046 bridge samples
    sat on x=1262 - a death/respawn jump, scored as travel by the range.
  * `g4i1r0` of the same run: a real fight, 739 px of range that the samples corroborate.
Path length with jumps excluded and counted must separate them: >= 739 with 0 jumps, and far below
1,566 with the jump named.

Run:
    python3 tools/travel_path_test.py
    python3 tools/travel_path_test.py --travel /tmp/planted_travel.py --train-win /tmp/planted_tw.py

A planted fault must make it fail (shown once, 2026-12-05T08:4xZ):
  * a copy of travel.py with JUMP_PX = 1e9 (no jump exclusion) -> the jump checks fail;
  * a copy of train_win.py whose gate reads the range again -> the source checks fail.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (("  " + detail) if detail else ""))
    if not ok:
        FAILS.append(name)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def travel_checks(tv):
    walk = [1000.0 + 2.0 * i for i in range(101)]          # 200 px of walking
    r = tv.path(walk)
    check("a 200 px walk is a 200 px path", r["path_px"] == 200.0, str(r))
    check("a walk has no jumps", r["n_step_jump"] == 0 and r["max_step"] == 2.0, str(r))
    check("every sample is valid and counted", r["n_valid"] == 101 and r["n_rejected"] == 0, str(r))

    jump = [1262.0] * 20 + [1889.0] + [1889.0] * 20        # the g4i1r1 shape
    r = tv.path(jump)
    check("a 627 px single step is not travel", r["path_px"] == 0.0, str(r))
    check("the jump is counted, not hidden", r["n_step_jump"] == 1, str(r))
    check("the largest raw step is reported", r["max_step"] == 627.0, str(r))
    check("a jump does not reject its samples", r["n_valid"] == 41 and r["n_rejected"] == 0, str(r))

    realshape = [1262.0] * 500 + [1889.0] + [1889.0] * 545  # g4i1r1: range 627, path 0
    rr = tv.path(realshape)
    span = max(realshape) - min(realshape)
    check("range and path disagree on the jump shape",
          span == 627.0 and rr["path_px"] < 10.0 and rr["n_step_jump"] == 1,
          "range=%s path=%s jumps=%s" % (span, rr["path_px"], rr["n_step_jump"]))

    r = tv.path([None, 0.0, -1.0, 5000.0, 3000.0, 1262.0])
    check("sentinels and out-of-band samples are rejected, not summed",
          r["n_rejected"] == 5 and r["n_valid"] == 1 and r["path_px"] == 0.0, str(r))

    r = tv.path([1000.0, 1002.0, 1000.0, 998.0])
    check("a reversal counts as travel (unlike a range)",
          r["path_px"] == 6.0 and (max(r["max_step"], 0) == 2.0), str(r))

    # THE ACTOR TEST, on the real ids of run 20261205-065611 (critic FINAL 08:4xZ): its live-labelled
    # rows watched a record the press test did not measure, on a path of 1,889 px (the arena width).
    for tag, probe, meas, ok in (("065611 g0i0r0", 102833, 103346, False),
                                 ("065611 g0i0r3", 104158, 104158, True),
                                 ("065611 g0i1r3", 102698, 104158, False),
                                 ("065611 g1i0r3", 102833, 104161, False),
                                 ("051642 g4i1r0", 102639, 102639, True)):
        got, why = tv.actor_ok(probe, meas, True)
        check("actor test on %s" % tag, got is ok, why)
    check("no probe id is not our fighter", tv.actor_ok(None, 102639, True)[0] is False)
    check("no press measurement is not our fighter", tv.actor_ok(102639, None, True)[0] is False)
    check("agreement without consistency is not our fighter",
          tv.actor_ok(102639, 102639, False)[0] is False)

    c = tv.capped([1000.0 + i for i in range(3000)], cap=1200)
    check("persistence is capped and says its stride",
          len(c["values"]) == 1000 and c["stride"] == 3, "n=%d stride=%d" % (len(c["values"]), c["stride"]))
    c1 = tv.capped([1.0, 2.0], cap=1200)
    check("a short array is stored whole, stride 1", c1 == {"values": [1.0, 2.0], "stride": 1}, str(c1))

    # A RANGE IS A DIAGNOSTIC AND MUST NOT BE BUILT FROM A READ THAT IS NOT A POSITION. Measured
    # 2026-12-05T10:5xZ, run 20261205-093329 row g2i1r3: the watch ended `1258.0, 0.0,
    # 7.212844466726573e+22` and the row published id_me_span 7.21e22 while `path` had already rejected
    # both samples. The path is unchanged by this; the range is no longer garbage.
    _garbage = [1042.0, 1045.0, 1258.0, 0.0, 7.212844466726573e+22]
    check("the range ignores dead and garbage reads", tv.span(_garbage) == 216.0, str(tv.span(_garbage)))
    check("the path already rejected them and still does",
          tv.path(_garbage)["n_rejected"] == 2 and tv.path(_garbage)["path_px"] == 3.0
          and tv.path(_garbage)["n_step_jump"] == 1 and tv.path(_garbage)["max_step"] == 213.0,
          str(tv.path(_garbage)))
    check("a watch of nothing but garbage has no range", tv.span([0.0, 7.2e22, None]) is None)

    # A ROW'S TRAVEL MUST BE RE-DERIVABLE FROM ITS OWN FILE (orchestrator 2026-12-05T09:35Z). Measured
    # 2026-12-05T10:4xZ on run 20261205-093329: at the old default cap of 1200 an episode of 1705-2170
    # valid samples was stored at stride 2, and the rule recomputed from the file came out BELOW the
    # row's own `path_px` on every row whose actor reversed direction (218.1 vs 258.0, 357.2 vs 418.2,
    # 279.1 vs 296.9, 84.0 vs 137.0). On the default the longest observed episode fits whole.
    _long = tv.capped([float(i % 97) for i in range(2170)])
    check("the default cap stores a whole observed episode at stride 1",
          _long["stride"] == 1 and len(_long["values"]) == 2170,
          "n=%d stride=%d" % (len(_long["values"]), _long["stride"]))
    _longer = tv.capped([float(i) for i in range(9000)])
    check("a longer watch still says its stride, never silently drops",
          _longer["stride"] == 3 and len(_longer["values"]) == 3000,
          "n=%d stride=%d" % (len(_longer["values"]), _longer["stride"]))


def source_checks(tw_path):
    src = Path(tw_path).read_text()
    check("the gate's live test applies the floor to path_px",
          '_live = bool(_actor_ok and _tr["n_valid"] >= 20 and _path >= _dd.P1_X_RANGE_MIN)' in src)
    check("the row writes the actor test and why",
          '"actor_ok": _actor_ok' in src and '"actor_why": _actor_why' in src)
    check("a live row that is not scorable is invalid:no-match, not invalid:not-live",
          'return "invalid:no-match"' in src)
    check("the row writes the five path fields",
          all(('"%s"' % k) in src for k in
              ("path_px", "n_step_jump", "max_step", "n_valid", "n_rejected")))
    check("the range stays in the row as the diagnostic", '"id_me_span": _rng' in src)
    check("the watch is persisted with each row", 'arrays.jsonl' in src)
    # THE ARRAYS ARE THE ONLY WAY A PAST ROW'S TRAVEL CAN BE RE-DERIVED (orchestrator 2026-12-05T09:35Z),
    # so the writer has to be checked for what it carries, not only that the name is there: both watches,
    # each with the stride that says how many samples one stored value stands for, written after the row
    # and only when there was a probe.
    check("the arrays line carries both watches and their strides",
          all(k in src for k in ('"stride": _arr["stride"]', '"stride_them": _arrt["stride"]',
                                 '"me_x": _arr["values"]', '"them_x": _arrt["values"]')))
    _i_row = src.find('"validity": row_validity')
    _i_arr = src.find('arrays.jsonl')
    _i_guard = src.find("if id_probe is not None:", _i_row)
    check("the arrays line follows its row and is skipped when there was no probe",
          -1 < _i_row < _i_guard < _i_arr,
          "row=%d guard=%d arrays=%d" % (_i_row, _i_guard, _i_arr))
    check("the one valid label is valid:live", 'return "valid:live"' in src
          and '"valid:infra-soak"' not in src)
    check("the run mode is its own field", 'RUN_MODE' in src and '"run_mode": RUN_MODE' in src)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--travel", default=str(HERE / "travel.py"))
    ap.add_argument("--train-win", default=str(HERE.parent / "train_win.py"))
    args = ap.parse_args()
    print("travel.py    :", args.travel)
    print("train_win.py :", args.train_win)
    travel_checks(load(args.travel, "tv_under_test"))
    source_checks(args.train_win)
    print("\n%d check(s) failed" % len(FAILS) if FAILS else "\nall checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
