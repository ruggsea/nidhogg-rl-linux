#!/usr/bin/env python3
"""Per stall, the numbers a reader needs: when it started and ended, how long it lasted, how far each
fighter moved across it, and the contact verdict.

    python3 tools/trace_stalls.py <hold_trace.jsonl | run_dir> [--md]

A stall is 20+ consecutive samples with keys down and `me_x` unchanged (the definition
`tools/hold_trace.py` uses; this file imports it rather than restating it).

THREE DIFFERENT ABSENCES, and the output keeps them apart because a reader must not have to guess:

    field absent      the trace predates `drawn_orange_xc`: contact was never recorded. Printed as
                      "contact: n/a (field absent in this trace)", never as "unknown".
    measured absence  the field is there and no pair was measured (opponent off camera, or the grab
                      missed): "contact: unknown". A fact about the opponent, not about the file.
    measured gap      "contact: yes/no" with the closest gap in px.

Our movement is the travel of `me_x` across the stall (sum of |dme_x|, and net first-to-last). The
opponent's movement is the travel of the drawn ORANGE centroid across the stall, which is only as fine as
the grab cadence (every fifth sample); when the field is absent or empty it says so instead of printing 0.0.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import hold_trace as ht  # noqa: E402


def load(path):
    if os.path.isdir(path):
        path = os.path.join(path, "hold_trace.jsonl")
    events = [e for _n, e in ht.read(path)]
    return path, events


def windows(events):
    """Events grouped by tag, samples and releases sorted by ts (the trace writes per run, per episode)."""
    per = {}
    for e in events:
        if "_bad" in e:
            continue
        per.setdefault(e.get("tag") or ("iid:%s" % e.get("iid")), []).append(e)
    out = {}
    for tag, evs in per.items():
        samples = sorted([e for e in evs if e.get("ev") == "sample"], key=lambda e: e.get("ts") or 0)
        releases = sorted([e for e in evs if e.get("ev") == "release"], key=lambda e: e.get("ts") or 0)
        out[tag] = (samples, releases)
    return out


def has_contact_field(events):
    """Was `drawn_orange_xc` ever written, even as null? Key presence is the question, not value."""
    return any("drawn_orange_xc" in e for e in events if "_bad" not in e)


def travel(values):
    """(sum of |step|, net first-to-last, first, last) over the values that exist."""
    vals = [v for v in values if v is not None]
    if not vals:
        return None, None, None, None
    if len(vals) < 2:
        return 0.0, 0.0, vals[0], vals[0]
    steps = sum(abs(vals[i + 1] - vals[i]) for i in range(len(vals) - 1))
    return round(steps, 1), round(vals[-1] - vals[0], 1), vals[0], vals[-1]


def analyse(path):
    path, events = load(path)
    field = has_contact_field(events)
    samples_all = [e for e in events if e.get("ev") == "sample" and "ts" in e]
    lines = ["trace: %s" % path,
             "  %d sample lines, %d release lines, %d unparseable"
             % (len(samples_all), sum(1 for e in events if e.get("ev") == "release"),
                sum(1 for e in events if "_bad" in e)),
             "  (our x cannot change inside a stall by definition - it is printed so the definition is"
             " visible, not because it is in doubt)",
             "  opponent sprite field (drawn_orange_xc): %s"
             % ("PRESENT - contact is measurable" if field else
                "ABSENT - this trace predates the field, so contact cannot be judged from it")]
    n_stalls = 0
    for tag in sorted(windows(events), key=str):
        samples, releases = windows(events)[tag]
        stalls = ht._stalls(samples)
        if not samples:
            continue
        t0 = samples[0].get("ts") or 0
        lines.append("")
        lines.append("window %s: %d samples, %.1f s, %d releases"
                     % (tag, len(samples), (samples[-1].get("ts") or t0) - t0, len(releases)))
        if not stalls:
            lines.append("  no stall (fewer than %d consecutive frozen samples with keys down)"
                         % ht.STALL_SAMPLES)
            continue
        for i, st in enumerate(stalls, 1):
            n_stalls += 1
            idx0 = samples.index(st[0]) + 1
            idx1 = samples.index(st[-1]) + 1
            dur = (st[-1].get("ts") or 0) - (st[0].get("ts") or 0)
            our_sum, our_net, our_a, our_b = travel([s.get("me_x") for s in st])
            if field:
                opp_sum, opp_net, opp_a, opp_b = travel([s.get("drawn_orange_xc") for s in st])
                cstate, cgap = ht.contact_of(st)
                contact = {"yes": "yes (gap %.1f px)" % (cgap or 0.0),
                           "no": "no (closest %.1f px)" % (cgap or 0.0),
                           "unknown": "unknown - opponent not measured in this stall"}[cstate]
            else:
                opp_sum, opp_net, opp_a, opp_b = None, None, None, None
                contact = "n/a (field absent in this trace)"
            lines.append("  stall %d: samples %d..%d (%d), duration %.2f s, keys=%s"
                         % (i, idx0, idx1, len(st), dur, ",".join(st[0].get("keys") or [])))
            lines.append("     our x: travel %s px, net %s px (%s -> %s)"
                         % (_f(our_sum), _f(our_net), _f(our_a), _f(our_b)))
            if opp_sum is None:
                lines.append("     opponent: n/a - %s"
                             % ("no opponent sprite field in this trace" if not field else
                                "no opponent sprite measured during the stall"))
            else:
                lines.append("     opponent sprite: travel %s px, net %s px (%s -> %s), "
                             "measured on %d of %d samples"
                             % (_f(opp_sum), _f(opp_net), _f(opp_a), _f(opp_b),
                                sum(1 for s in st if s.get("drawn_orange_xc") is not None), len(st)))
            lines.append("     contact: %s" % contact)
            lines.append("     label: %s" % ht.classify(st, releases))
    lines.append("")
    lines.append("%d stall(s) in %d window(s)" % (n_stalls, len([1 for t, (s, _r) in
                                                                 windows(events).items() if s])))
    return "\n".join(lines)


def _f(v):
    return "?" if v is None else ("%.1f" % v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--md", action="store_true", help="emit a markdown table instead of the prose report")
    a = ap.parse_args()
    p = a.target
    if os.path.isdir(p):
        p = os.path.join(p, "hold_trace.jsonl")
    if not os.path.exists(p):
        print("no trace file at %s" % p)
        return 1
    if a.md:
        _, events = load(p)
        field = has_contact_field(events)
        print("| window | stall | samples | duration s | our travel px | opponent travel px | contact |")
        print("|---|---|---|---|---|---|---|")
        for tag in sorted(windows(events), key=str):
            samples, releases = windows(events)[tag]
            for i, st in enumerate(ht._stalls(samples), 1):
                our = travel([s.get("me_x") for s in st])[0]
                if field:
                    opp = travel([s.get("drawn_orange_xc") for s in st])[0]
                    c = ht.contact_of(st)
                    contact = {"yes": "yes", "no": "no", "unknown": "unknown"}[c[0]]
                else:
                    opp, contact = None, "n/a"
                print("| %s | %d | %d | %.2f | %s | %s | %s |"
                      % (tag, i, len(st), (st[-1].get("ts") or 0) - (st[0].get("ts") or 0),
                         _f(our), _f(opp), contact))
        return 0
    print(analyse(p))
    return 0


if __name__ == "__main__":
    sys.exit(main())
