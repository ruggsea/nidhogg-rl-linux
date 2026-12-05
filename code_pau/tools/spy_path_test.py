#!/usr/bin/env python3
"""The launcher refuses to start a game whose spy it cannot find, and finds it wherever it was built.

PLANTED FAULT (the state until 2026-12-05T16:5xZ): `SPY` was `Path(__file__).parent / "spy/nidspy.so"`.
While the launcher was `code_pau/nidlinux.py` that resolved to `code_pau/spy/nidspy.so`, which exists; when
the same file became the repo-root `nidlinux.py` (the identity fold) it resolved to `<root>/spy/nidspy.so`,
which does not, and the loader ignores a missing LD_PRELOAD file **silently**. The game started, had no
spy, `n.ping` never answered, and `enter_live.census` returned [] without scanning - ten run directories
with only `meta.json`. Run this against the old single-path version and the "finds the code_pau copy" case
fails; against `_spy_path` it passes.

The module's `__file__` is repointed at a fake tree, so this needs no farm, no game and no .so.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nidlinux as n  # noqa: E402

REAL = n.__file__


def with_tree(root):
    n.__file__ = os.path.join(root, "nidlinux.py")


def main():
    print("spy path: both build locations, and a loud refusal when neither exists")
    fails = []

    with tempfile.TemporaryDirectory() as d:
        with_tree(d)
        try:
            got = n._spy_path()
            fails.append(f"no .so anywhere but _spy_path returned {got}")
        except FileNotFoundError as exc:
            if "nidspy.so not found" not in str(exc) or "build.sh" not in str(exc):
                fails.append(f"the refusal does not say what is missing or how to build it: {exc}")
        else:
            pass

    with tempfile.TemporaryDirectory() as d:
        with_tree(d)
        (Path(d) / "spy").mkdir()
        (Path(d) / "spy/nidspy.so").write_bytes(b"x")
        if str(n._spy_path()) != os.path.join(d, "spy/nidspy.so"):
            fails.append("the repo-root spy/ copy is not preferred")

    with tempfile.TemporaryDirectory() as d:
        with_tree(d)
        (Path(d) / "code_pau/spy").mkdir(parents=True)
        (Path(d) / "code_pau/spy/nidspy.so").write_bytes(b"x")
        got = n._spy_path()
        if str(got) != os.path.join(d, "code_pau/spy/nidspy.so"):
            fails.append(f"the code_pau/spy copy (the farm's layout) is not found: {got}")

    n.__file__ = REAL
    if fails:
        for f in fails:
            print(f"  FAIL {f}")
        print("spy path check FAILED")
        return 1
    print("  no .so -> FileNotFoundError naming both paths and build.sh; spy/ and code_pau/spy/ both "
          "resolved  OK")
    print("all spy path checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
