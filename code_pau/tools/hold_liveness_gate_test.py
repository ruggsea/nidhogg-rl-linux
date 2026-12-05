#!/usr/bin/env python3
"""The hold-liveness verdict, on tonight's two real measurements (orchestrator 2026-12-05T08:35Z).

Run:
    python3 tools/hold_liveness_gate_test.py
    python3 tools/hold_liveness_gate_test.py --gate /tmp/planted_gate.py

A planted fault must make it fail (shown once, 2026-12-05T08:5xZ): a copy of hold_liveness_gate.py with
HOLD_MIN_PX = 0.0 calls the tap-only case live, because the threshold is the whole decision.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", default=str(HERE / "hold_liveness_gate.py"))
    args = ap.parse_args()
    g = load(args.gate, "gate_under_test")

    # The two runs of tonight, verbatim from their logs.
    a = g.verdict(230.0, 18.0)        # 20261205-051642: 5 live rows, a round won
    b = g.verdict(0.0, -18.0)         # 20261205-065611: 0 live rows
    check("A (hold 230.0, tap 18.0) is live", a["verdict"] == "live", str(a))
    check("B (hold 0.0, tap -18.0) is refused as tap-only", b["verdict"] == "tap-only", str(b))
    check("the sign of the tap does not matter", g.verdict(0.0, 18.0)["verdict"] == "tap-only",
          str(g.verdict(0.0, 18.0)))

    check("nothing answering is dead, not live",
          g.verdict(0.0, 0.0)["verdict"] == "dead", str(g.verdict(0.0, 0.0)))
    check("no measurement is unknown, not live",
          g.verdict(None, 18.0)["verdict"] == "unknown", str(g.verdict(None, 18.0)))
    check("a small real walk passes", g.verdict(25.0, 0.0)["verdict"] == "live",
          str(g.verdict(25.0, 0.0)))
    check("just under the threshold with no tap is dead",
          g.verdict(19.9, 0.0)["verdict"] == "dead", str(g.verdict(19.9, 0.0)))
    check("just over the threshold is live", g.verdict(20.0, 0.0)["verdict"] == "live",
          str(g.verdict(20.0, 0.0)))
    check("a hold that moves but under the bar with a tap is tap-only, not live",
          g.verdict(5.0, 18.0)["verdict"] == "tap-only", str(g.verdict(5.0, 18.0)))

    print("\n%d check(s) failed" % len(FAILS) if FAILS else "\nall checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
