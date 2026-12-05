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


def main():
    print("warm start: the population's own size, not a literal range(1, 4)")
    for size in (1, 2, 3, 4, 8):
        check_size(size)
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
