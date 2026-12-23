"""Tests for ident_relative - the camera-free sign test - including the faults it must refuse.

Run on the farm venv:  ~/nf-p/venv/bin/python -m tools.ident_relative_test
No game, no display, no memory: the function is pure.
"""
import sys

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
from train_win import ident_relative   # noqa: E402

CASES = []


def case(name, want_ok, want_why, **kw):
    CASES.append((name, want_ok, want_why, kw))


# THE ROW THAT MOTIVATED THIS. 20261206-185128-p3140389 row g0i1r2: our record +10.0 while the yellow
# sprite went -7.0 (camera moved further than the fighter); the registered check calls it inconsistent.
# The other fighter stood still (0.0) and the orange sprite therefore moved -17.0 on screen, so the
# SEPARATION grew by 10.0 in the records and by 10.0 on screen - the same sign, the camera cancelled.
case("row g0i1r2: separation keeps the sign the single sprite lost",
     True, "judged", kd=10.0, them_d=0.0, y=-7.0, yo=-17.0)

# Both sprites part company the way the records do: yellow +8 while orange -8 means the GAP WIDENED by
# 16 px, and the records widened it by 10 (ours +10, theirs 0). Same sign, so this is consistent. (First
# version of this case asserted False: the expectation was wrong, not the code - separation
# yellow-orange is a signed quantity and "closing" needs the two sprites to move the same way.)
case("both sprites part company as the records do",
     True, "judged", kd=10.0, them_d=0.0, y=8.0, yo=-8.0)

# Invariance: which colour is ours cannot change the answer. Same window as the first case with the two
# fighters exchanged - our record is the one that stood still (kd 0), theirs moved +10, and the sprite
# that moved -17 is now the yellow one. Both sides negate, the verdict stays True.
case("swapping the two fighters leaves the verdict alone",
     True, "judged", kd=0.0, them_d=10.0, y=-17.0, yo=-7.0)

# Below the noise bound on either side: no judgement, never True.
case("our own separation below tol", None, "separation-below-tol",
     kd=10.0, them_d=8.0, y=2.0, yo=0.0)
case("screen separation below tol", None, "screen-separation-below-tol",
     kd=10.0, them_d=0.0, y=1.0, yo=0.0)

# Missing inputs: a partner that was not found, or an orange centroid that was not drawn.
case("no partner record", None, "missing-input", kd=10.0, them_d=None, y=8.0, yo=0.0)
case("no orange centroid", None, "missing-input", kd=10.0, them_d=0.0, y=8.0, yo=None)
case("no own press", None, "missing-input", kd=None, them_d=0.0, y=8.0, yo=0.0)


def main():
    bad = 0
    for name, want_ok, want_why, kw in CASES:
        got = ident_relative(**kw)
        ok = (got["consistent"] == want_ok and got["why"] == want_why)
        bad += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {name}: consistent={got['consistent']} "
              f"why={got['why']} ratio={got['ratio']}")
    print(f"\n{len(CASES) - bad} of {len(CASES)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
