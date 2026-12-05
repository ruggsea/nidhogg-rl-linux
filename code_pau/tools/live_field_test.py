#!/usr/bin/env python3
"""One field per concept in an episode row, and the tally reads them (orchestrator 2026-12-05T07:35Z,
critic 07:4xZ).

Liveness: before this fix the row wrote the computed value only as `id_live` (plus a copy inside
`id_change`), so every downstream `.get("live")` returned None and the tally and the floor
disagreed about every row. The row now writes `live` (with `live_basis` naming the numbers), keeps
`id_live` as an alias for one release, and prints the value into the row log line.
Travel: one number, `id_me_span` (the probe's range of me_x). The window-samples' `me_span_range`
was a one-sided advance misnamed as a span and must stay deleted.

Run:
    python3 tools/live_field_test.py
    python3 tools/live_field_test.py --train-win /tmp/planted.py --rows-summary /tmp/planted_rs.py

A planted fault must make it fail (shown once, 2026-12-05T07:5xZ):
  * a copy of train_win.py with the `"live": bool(_live_row),` line removed -> the source checks fail;
  * a copy with the `"me_span_range"` field put back -> the travel check fails;
  * a copy of rows_summary.py whose live_of() returns None -> the functional checks fail.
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


def source_checks(tw_path):
    src = Path(tw_path).read_text()
    # ONE canonical field, one variable behind it: both spellings must read `_live_row`, so the
    # canonical value and its alias cannot disagree by construction.
    check("row carries the canonical `live` field",
          '"live": bool(_live_row),' in src)
    check("row keeps `id_live` as an alias of the same variable",
          '"id_live": bool(_live_row),' in src)
    check("`live_basis` names the numbers behind the value",
          '"live_basis"' in src and "_dd.P1_X_RANGE_MIN" in src.split('"live_basis"', 1)[1][:300])
    check("the row log line prints the value",
          "live={bool(_live_row)} basis=probe path_px" in src)
    check("the gate and the basis use the same constant",
          src.count("_dd.P1_X_RANGE_MIN") >= 2,
          "count=%d" % src.count("_dd.P1_X_RANGE_MIN"))
    # The value must still be the gate's own terms, not a new one. Since the critic's 08:2xZ ruling the
    # floor applies to path_px (`|dx|` over consecutive valid samples, jumps excluded and counted), not
    # to the raw range; the terms are the same two (a valid-sample count and the 150 px floor).
    check("liveness is the path gate's two terms",
          '_live = bool(_actor_ok and _tr["n_valid"] >= 20 and _path >= _dd.P1_X_RANGE_MIN)' in src)
    # ONE TRAVEL NUMBER (critic 2026-12-05T07:4xZ): the probe's range of me_x is the travel; the
    # window-samples' `me_span_range` was `[start_me, best_me]`, a one-sided advance whose name
    # promised a span, and it understated the probe by up to 5x. It must not come back.
    check("the row's travel is id_me_span", '"id_me_span": _rng' in src)
    check("the misnamed me_span_range is not written to a row",
          '"me_span_range":' not in src,
          "found at %s" % [i + 1 for i, l in enumerate(src.splitlines()) if '"me_span_range":' in l])


def functional_checks(rs):
    rows = [
        {"tag": "new-live", "gen": 0, "ind": 0, "fitness": 5.0, "validity": "valid:infra-soak",
         "live": True, "live_basis": "x", "id_live": True, "id_change": {"live": True, "n_pos": 100}},
        {"tag": "new-not", "gen": 0, "ind": 0, "fitness": 4.0, "validity": "invalid:not-live",
         "live": False, "live_basis": "x", "id_live": False, "id_change": {"live": False, "n_pos": 100}},
        {"tag": "old-schema", "gen": 1, "ind": 0, "fitness": 3.0, "validity": "invalid:not-live",
         "id_live": False, "id_change": {"live": False, "n_pos": 100}},
        {"tag": "no-field", "gen": 1, "ind": 0, "fitness": 2.0, "validity": "valid:infra-soak",
         "id_change": {"n_pos": 100}},
        {"tag": "short", "gen": 2, "ind": 0, "fitness": 1.0, "validity": "valid:infra-soak",
         "live": True, "id_live": True, "id_change": {"live": True, "n_pos": 3}},
    ]
    rs._LIVE_CONFLICTS = 0
    rs._LIVE_MISSING = 0

    check("canonical field is read", rs.live_of(rows[0]) is True)
    check("canonical False is read as False, not None", rs.live_of(rows[1]) is False)
    check("old-schema row still readable through the alias", rs.live_of(rows[2]) is False)
    check("a row with no field is missing, not False", rs.live_of(rows[3]) is None)
    check("missing is counted", rs._LIVE_MISSING == 1, "missing=%d" % rs._LIVE_MISSING)

    # The tally, not just the printer: a numbered not-live row is excluded from the 'after' means.
    check("floor_verdict reads the new field", rs.floor_verdict(rows[1]) == (True, False, 100))
    before = rs.instance_means(rows[:2] + [rows[1]], apply_floor=False)
    after = rs.instance_means(rows[:2] + [rows[1]], apply_floor=True)
    check("numbers before the floor average both rows", before[(0, 0)][1] == 3,
          "n=%d" % before[(0, 0)][1])
    check("the floor drops the not-live row", after[(0, 0)][1] == 1
          and abs(after[(0, 0)][0] - 5.0) < 1e-9, "mean=%s n=%d" % (after[(0, 0)][0], after[(0, 0)][1]))
    check("a row short of the sample floor is a window abort",
          rs.tally_label(rows[4]) == "invalid:window-aborted")

    # A disagreement among the three spellings is counted, never silently resolved.
    rs._LIVE_CONFLICTS = 0
    check("disagreeing spellings are counted",
          (rs.live_of({"live": True, "id_live": False, "id_change": {"live": True}}) is True
           and rs._LIVE_CONFLICTS == 1), "conflicts=%d" % rs._LIVE_CONFLICTS)
    rs._LIVE_CONFLICTS = 0
    rs._LIVE_MISSING = 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-win", default=str(HERE.parent / "train_win.py"))
    ap.add_argument("--rows-summary", default=str(HERE / "rows_summary.py"))
    args = ap.parse_args()
    print("train_win.py    :", args.train_win)
    print("rows_summary.py :", args.rows_summary)
    source_checks(args.train_win)
    functional_checks(load(args.rows_summary, "rs_under_test"))
    print("\n%d check(s) failed" % len(FAILS) if FAILS else "\nall checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
