"""Two counts side by side on the same rows: the registered attribution check and the camera-free one.

The registered verdict is `consistent` (ident_consistent: screen sign against WORLD_TO_SCREEN * kd) and the
validity label it drives (`invalid:actor-attribution`). The additional field is `rel_consistent`
(ident_relative: separation of the two fighters, records against screen, camera cancels). This prints the
cross-tab, so the registered number stays the verdict and the new field is the evidence beside it.

  ~/nf-p/venv/bin/python tools/rel_vs_registered.py [run_dir] [--wait N] [--timeout SECS]

With no run_dir it takes the newest under pau86/results/runs/. --wait waits until N rows carry an actor
measurement (default 5) or the timeout expires (default 1500 s), so it can be left running.
"""
import glob
import json
import os
import sys
import time

RUNS = "/home/ruggsea/nf-p/pau86/results/runs"


def newest():
    d = sorted(glob.glob(os.path.join(RUNS, "*")))
    return d[-1] if d else None


def rows_of(run):
    path = os.path.join(run, "episodes.jsonl")
    out = []
    if not os.path.exists(path):
        return out
    for l in open(path):
        l = l.strip()
        if not l:
            continue
        try:
            out.append(json.loads(l))
        except Exception:
            continue
    return out


def report(run, rows):
    print(f"run {os.path.basename(run)}  rows={len(rows)}  file={run}/episodes.jsonl")
    ident = [r for r in rows if r.get("actor") is not None]
    print(f"rows with an actor measurement: {len(ident)}")
    tab = {}
    for r in ident:
        reg = r.get("consistent")
        rel = r.get("rel_consistent")
        key = ("reg_yes" if reg else "reg_no") + " / " + (
            "rel_yes" if rel is True else "rel_no" if rel is False else
            f"rel_unjudged:{r.get('rel_why')}")
        tab[key] = tab.get(key, 0) + 1
    print("\nREGISTERED (consistent) / RELATIVE (rel_consistent), same rows")
    for k in sorted(tab):
        print(f"  {k:44s} {tab[k]}")
    reg_n = sum(1 for r in ident if r.get("consistent"))
    rel_n = sum(1 for r in ident if r.get("rel_consistent") is True)
    unj = sum(1 for r in ident if r.get("rel_consistent") is None)
    print(f"\n  registered consistent: {reg_n} of {len(ident)}")
    print(f"  relative   consistent: {rel_n} of {len(ident)}  (unjudged {unj})")
    rec = [r for r in ident if r.get("consistent") is False and r.get("rel_consistent") is True]
    print(f"  registered no but relative yes (the camera class): {len(rec)}")
    for r in rec:
        print(f"    {r.get('tag')}: kd={r.get('key_d_delta')} them={r.get('them_key_delta')} "
              f"yellow={r.get('drawn_yellow_delta')} orange={r.get('drawn_orange_delta')} "
              f"rel_rec={r.get('rel_record_delta')} rel_scr={r.get('rel_screen_delta')} "
              f"ratio={r.get('rel_ratio')} validity={r.get('validity')}")
    # the target-2 count on this run, so the two readings sit next to the number that is the goal
    live = [i for i, r in enumerate(rows) if r.get("validity") == "valid:live"]
    tail = rows[-10:]
    print(f"\n  valid:live {len(live)} of {len(rows)}; newest ten: "
          f"{sum(1 for r in tail if r.get('validity') == 'valid:live')} of {len(tail)}")


def main():
    args = [a for a in sys.argv[1:]]
    wait_n, timeout = 5, 1500.0
    if "--wait" in args:
        i = args.index("--wait")
        wait_n = int(args[i + 1])
        del args[i:i + 2]
    if "--timeout" in args:
        i = args.index("--timeout")
        timeout = float(args[i + 1])
        del args[i:i + 2]
    run = args[0] if args else newest()
    if not run:
        print("no run dir")
        return 1
    t0 = time.time()
    while True:
        rows = rows_of(run)
        ident = [r for r in rows if r.get("actor") is not None]
        if len(ident) >= wait_n or time.time() - t0 > timeout:
            break
        time.sleep(30)
    report(run, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
