#!/usr/bin/env python3
"""Read-only: what the agent does in episodes that never got a live path.

Splits the newest N durable rows into (a) rows whose episode sat in one room with no round
boundary observed, (b) rows that fought (`valid:live`), (c) the rest, and prints the action
distribution and room/round/engagement fields for each, then one row in full.

    python3 tools/no_path_rows.py [--n 32] [--room 29]

Reads only `results/runs/*/episodes.jsonl`. Writes nothing.
"""
import argparse
import collections
import glob
import json
import os

RUNS = os.path.expanduser("~/nf-p/pau86/results/runs")


def load(runs=RUNS):
    rows = []
    for d in sorted(glob.glob(os.path.join(runs, "*"))):
        p = os.path.join(d, "episodes.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p):
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    rows.sort(key=lambda r: r.get("ts") or 0)
    return rows


def classify(r, room):
    if r.get("validity") == "valid:live":
        return "fought"
    if r.get("room") == room:
        return "room%d" % room
    return "other"


def actions(rows):
    agg = collections.Counter()
    for r in rows:
        for a, p in (r.get("act_pct") or {}).items():
            agg[a] += p
    tot = sum(agg.values()) or 1
    return {a: round(100.0 * p / tot, 1) for a, p in agg.most_common()}


def summarise(name, rows):
    if not rows:
        return
    med = lambda k: sorted(r.get(k) or 0 for r in rows)[len(rows) // 2]
    print("== %s: %d rows" % (name, len(rows)))
    print("   rooms:", dict(collections.Counter(r.get("room") for r in rows)))
    print("   outcome_source:", dict(collections.Counter(r.get("outcome_source") for r in rows)))
    print("   outcome_term:", dict(collections.Counter(r.get("outcome_term") for r in rows)),
          " no_match:", dict(collections.Counter(r.get("no_match") for r in rows)))
    print("   exit:", dict(collections.Counter(r.get("exit") for r in rows)))
    print("   samples median/min/max:", med("samples"), min(r.get("samples") or 0 for r in rows),
          max(r.get("samples") or 0 for r in rows))
    print("   hold_duty mean %.3f  hold_switches mean %.1f" % (
        sum(r.get("hold_duty") or 0 for r in rows) / len(rows),
        sum(r.get("hold_switches") or 0 for r in rows) / len(rows)))
    print("   max_y median:", med("max_y"), " opp_span median:", med("opp_span"))
    print("   actions %:", actions(rows))
    print("   key_d_delta:", dict(collections.Counter(round(r.get("key_d_delta") or 0)
                                                    for r in rows).most_common(6)))
    print("   kill_obj:", dict(collections.Counter(r.get("kill_obj") for r in rows)),
          " deaths:", dict(collections.Counter(r.get("deaths") for r in rows)))
    print("   tags:", [r.get("tag") for r in rows])
    # which term of `no_match` fired (train_win.py:2923) - the row stores the inputs, not the term
    print("   no_match inputs: samples<20 %d  frozen_agent %d  platform %d  id_reward_invalid %d"
          % (sum(1 for r in rows if (r.get("samples") or 0) < 20),
             sum(1 for r in rows if r.get("frozen_agent")),
             sum(1 for r in rows if r.get("platform_episode")),
             sum(1 for r in rows if r.get("id_reward_invalid"))))
    print("   id_live:", dict(collections.Counter(r.get("id_live") for r in rows)),
          " id_me_span:", dict(collections.Counter(r.get("id_me_span") for r in rows)),
          " probe_me_id set:", sum(1 for r in rows if r.get("probe_me_id")))
    print("   me_id missing %d  them_id missing %d  path_px set %d  actor answered press %d/%d"
          % (sum(1 for r in rows if r.get("me_id") is None),
             sum(1 for r in rows if r.get("them_id") is None),
             sum(1 for r in rows if r.get("path_px") is not None),
             sum(1 for r in rows if r.get("consistent")), len(rows)))
    print("")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=32)
    ap.add_argument("--room", type=int, default=29)
    a = ap.parse_args()
    rows = load()[-a.n:]
    print("newest %d rows, ts %d..%d" % (len(rows), rows[0]["ts"], rows[-1]["ts"]))
    groups = collections.defaultdict(list)
    for r in rows:
        groups[classify(r, a.room)].append(r)
    print("classes:", {k: len(v) for k, v in groups.items()}, "\n")
    for k in ("room%d" % a.room, "fought", "other"):
        summarise(k, groups.get(k) or [])
    example = (groups.get("room%d" % a.room) or [None])[0]
    if example:
        print("== ONE ROW IN FULL ==")
        print(json.dumps(example, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
