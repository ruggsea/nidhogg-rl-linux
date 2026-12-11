#!/usr/bin/env python3
"""The warm start reads the population's own size; a `--pop 2` run must seed 2 of 2.

PLANTED FAULT (the code as it stood until 2026-12-05T14:2xZ): the seed loop was `for i in range(1, 4)`,
so with `--pop 2` it raised `IndexError: index 2 is out of bounds for axis 0 with size 2` and the
caller swallowed it as `warm start skipped`. Run these checks against that code and the size-1, size-2
and size-3 cases fail; against the fix they pass. This is the check that makes "a valid row becomes a
training step" possible at all: without a carried-over best, every generation starts from nothing.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402
import neuro  # noqa: E402
import train_win as TW  # noqa: E402


def _write_seed(path, n_weights, fitness=1.5):
    w = np.arange(n_weights, dtype=float) / 1000.0
    json.dump({"weights": list(w), "fitness": fitness, "outcome_term": "absent"}, open(path, "w"))
    return w


def check_size(size):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "best.json")
        w0 = _write_seed(p, neuro.N_WEIGHTS)
        pop = neuro.Population(size=size, seed=7)
        n = TW.warm_start(pop, seed=7, path=p)
        assert n == size, f"seeded {n} members of {size}"
        assert np.allclose(pop.W[0], w0), "member 0 is not the previous best"
        for i in range(1, size):
            assert not np.allclose(pop.W[i], w0), f"member {i} is not a perturbed copy"
            assert np.abs(pop.W[i] - w0).max() < 0.5, f"member {i} is not a small perturbation"
        # the shape of the fault: the old loop indexed size (one past the end)
        try:
            pop.W[size]
            raise AssertionError(f"population of {size} has an index {size}")
        except IndexError:
            pass
    print(f"  size {size}: {n}/{size} members seeded, perturbation bounded, no out-of-range write  OK")


def check_provenance():
    """parent_gen travels from the seed file into the record, and a stale or missing one is not guessed."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "best.json")
        w = np.arange(neuro.N_WEIGHTS, dtype=float) / 1000.0
        json.dump({"weights": list(w), "fitness": 2.0, "gen": 7, "outcome_term": "absent"},
                  open(p, "w"))
        TW.PARENT_GEN = None
        TW.warm_start(neuro.Population(size=2, seed=3), 3, path=p)
        assert TW.PARENT_GEN == 7, f"parent_gen reads {TW.PARENT_GEN!r}, the seed said 7"
        # a seed written before today carries no `gen`: that must read as None, not as a stale generation
        json.dump({"weights": list(w), "fitness": 2.0}, open(p, "w"))
        TW.PARENT_GEN = 7
        TW.warm_start(neuro.Population(size=2, seed=3), 3, path=p)
        assert TW.PARENT_GEN is None, "a gen-less seed must reset parent_gen to None"
    with tempfile.TemporaryDirectory() as d:
        import hashlib
        f = os.path.join(d, "x.py")
        open(f, "wb").write(b"a\n")
        assert TW._md5_of(f) == hashlib.md5(b"a\n").hexdigest(), "md5 of a file is not its bytes"
        assert TW._md5_of(os.path.join(d, "nope.py")) is None, "a missing file must read None"
    # `INHERIT` is what the row and meta.json name, so it has to be set by the same call that reads
    # the seed - otherwise a restart inherits 2/2 members and leaves no trace of from where.
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "best.json")
        w = np.arange(neuro.N_WEIGHTS, dtype=float) / 1000.0
        json.dump({"weights": list(w), "fitness": 73.44, "gen": 4, "run_dir": "results/runs/x-y"},
                  open(p, "w"))
        TW.INHERIT = {}
        TW.warm_start(neuro.Population(size=2, seed=3), 3, path=p, verbose=False)
        assert TW.INHERIT.get("gen") == 4 and TW.INHERIT.get("fitness") == 73.44, TW.INHERIT
        assert TW.INHERIT.get("run_dir") == "results/runs/x-y",             "the row cannot name the run it inherited from"
        assert TW.INHERIT.get("path") == p, "the row cannot name the file it inherited from"
        json.dump({"weights": list(w), "fitness": 1.0}, open(p, "w"))   # gen-less seed
        TW.warm_start(neuro.Population(size=2, seed=3), 3, path=p, verbose=False)
        assert TW.PARENT_GEN is None, "a gen-less seed must reset parent_gen to None"
    # the seed's home is durable, and the old /tmp location is only read, never written
    assert TW.WARM_SEED != "/tmp/nid_best_win.json", "the seed is back in /tmp (wiped on reboot)"
    assert TW.WARM_SEED_LEGACY == "/tmp/nid_best_win.json"
    # the writers have to carry the fields: a row or a meta.json without them is a silent hole
    src = open(TW.__file__).read()
    for needle in ('"parent_gen": PARENT_GEN', '"md5": {"train_win.py"',
                   '"gen": best_overall.get("gen", gen)',
                   '"inherited_from": dict(INHERIT)',
                   '_m["inherited_from"] = dict(INHERIT)',
                   '"warm_seed": {"path": WARM_SEED',
                   '"gen": _row_gen, "parent_gen": PARENT_GEN'):
        assert needle in src, f"train_win.py no longer writes {needle}"
    # ONE WRITER FOR ONE FACT: a row's gen/parent_gen are stamped where the row is built. The caller
    # used to stamp its scheduled `runs` afterwards and the retry path never passed through it, so a
    # retry row carried the hardcoded None and the seed was written with `gen: null` forever.
    assert '"gen": None, "parent_gen": None' not in src, \
        "play() hardcodes a null gen again; provenance must come from the tag"
    assert '_r["gen"] = gen' not in src, \
        "a second writer for the row's generation is back (the retry path bypasses it)"
    print("  parent_gen carried from the seed (gen-less seed -> None); INHERIT names gen/fitness/"
          "run_dir/path; the seed is not in /tmp; md5 of a missing file -> None; row and meta.json "
          "writers carry all of it  OK")


def main():
    print("warm start: the population's own size, not a literal range(1, 4)")
    for size in (1, 2, 3, 4, 8):
        check_size(size)
    check_provenance()
    with tempfile.TemporaryDirectory() as d:
        assert TW.warm_start(neuro.Population(size=2, seed=1), 1,
                             path=os.path.join(d, "missing.json")) == 0, "a missing seed returns 0"
        bad = os.path.join(d, "bad.json")
        _write_seed(bad, neuro.N_WEIGHTS + 5)
        try:
            TW.warm_start(neuro.Population(size=2, seed=1), 1, path=bad)
            raise AssertionError("a seed with the wrong shape must raise, not be half-applied")
        except ValueError:
            pass
    print("  missing seed -> 0; wrong-shape seed -> ValueError  OK")
    print("all warm start checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
