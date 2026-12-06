"""The pre-registered permutation test for the camera-free separation field. Computes ONCE, at N = 60.

Design: state/PREREG-rel-separation.md. Statistic T = judged rows where sign(rel_record_delta) ==
sign(rel_screen_delta). Null: permute the screen separations among the judged rows, holding the record
separations fixed. alpha = 0.01 one-sided. Confirmatory set: ep.ts > SINCE, first 60 judged rows.

IT REFUSES TO COMPUTE BELOW N = 60 and exits 2, so the statistic cannot be read early by accident: a
permutation test that is re-read until it crosses stops being a test. Exact enumeration when N <= 8,
otherwise 20,000 Monte Carlo draws with seed 7.

  ~/nf-p/venv/bin/python tools/rel_permutation.py            # newest run dirs, the declared SINCE
  ~/nf-p/venv/bin/python tools/rel_permutation.py --since 1796600983 --n 60
"""
import glob
import json
import os
import random
import sys
from math import factorial

RUNS = "/home/ruggsea/nf-p/pau86/results/runs"
SINCE = 1796600983.0      # 2026-12-06T23:49:43Z pippi, state/PREREG-rel-separation.md
N_BAR = 60
ALPHA = 0.01
SEED = 7
DRAWS = 20000


def rows(since):
    out = []
    for d in sorted(glob.glob(os.path.join(RUNS, "*"))):
        p = os.path.join(d, "episodes.jsonl")
        if not os.path.exists(p):
            continue
        for l in open(p):
            l = l.strip()
            if not l:
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            if (r.get("ts") or 0) > since:
                out.append(r)
    out.sort(key=lambda r: r.get("ts") or 0)
    return out


def judged_of(all_rows):
    j = [r for r in all_rows
         if r.get("rel_why") == "judged"
         and r.get("rel_record_delta") is not None
         and r.get("rel_screen_delta") is not None]
    return j


def t_of(rec, scr):
    return sum(1 for a, b in zip(rec, scr) if (a > 0) == (b > 0))


def main():
    args = sys.argv[1:]
    since, n_bar = SINCE, N_BAR
    if "--since" in args:
        since = float(args[args.index("--since") + 1])
    if "--n" in args:
        n_bar = int(args[args.index("--n") + 1])

    all_rows = rows(since)
    judged = judged_of(all_rows)
    print(f"confirmatory rows after ts>{since:.0f}: {len(all_rows)} written, {len(judged)} judged")
    print(f"excluded (no judgement possible): {len(all_rows) - len(judged)}")
    if len(judged) < n_bar:
        print(f"\nNOT ENOUGH ROWS: {len(judged)} of {n_bar} judged. No statistic computed - the test is "
              f"pre-registered (state/PREREG-rel-separation.md) and is computed once, at {n_bar}.")
        return 2

    rows_used = judged[:n_bar]
    rec = [r["rel_record_delta"] for r in rows_used]
    scr = [r["rel_screen_delta"] for r in rows_used]
    n_pos = sum(1 for x in rec if x > 0)
    n_neg = len(rec) - n_pos
    p_min = factorial(n_pos) * factorial(n_neg) / factorial(len(rec))
    t_obs = t_of(rec, scr)

    if len(rec) <= 8:
        import itertools
        perms = list(itertools.permutations(range(len(scr))))
        hits = sum(1 for p in perms if t_of(rec, [scr[i] for i in p]) >= t_obs)
        n_perms, method = len(perms), "exact"
    else:
        rng = random.Random(SEED)
        hits = 0
        for _ in range(DRAWS):
            s = scr[:]
            rng.shuffle(s)
            if t_of(rec, s) >= t_obs:
                hits += 1
        n_perms, method = DRAWS, f"monte-carlo seed={SEED}"
    p = (1 + hits) / (1 + n_perms)

    print(f"\nN = {len(rec)} judged (of {n_bar} pre-registered), method = {method}, permutations = {n_perms}")
    print(f"sign composition: {n_pos} positive / {n_neg} negative record separations")
    print(f"attainable minimum p for this composition: {p_min:.6f}")
    print(f"T = {t_obs} of {len(rec)} rows agree; alpha = {ALPHA} one-sided")
    print(f"permutation p = {p:.6f}")
    if p_min > ALPHA:
        print("\nVERDICT: UNTESTABLE - the realised sign composition cannot reach alpha even with perfect "
              "agreement. Recorded as the finding, not as a p-value.")
        return 0
    print(f"\nVERDICT: {'field carries information (p <= alpha)' if p <= ALPHA else 'no evidence at alpha'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
