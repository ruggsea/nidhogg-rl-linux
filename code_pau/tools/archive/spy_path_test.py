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
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

# LOAD THE ROOT MODULE BY PATH, not `import nidlinux`. `code_pau/nidlinux.py` is a LOADER for the root
# file, so a plain import can hand you the shim: patching the shim's `__file__` does nothing to
# `_spy_path`, which reads the `__file__` of the module that DEFINES it. The first version of this test
# did exactly that and its two positive cases failed for a reason that had nothing to do with the code.
ROOT = Path(__file__).resolve().parent.parent.parent / "nidlinux.py"


def load_root():
    spec = importlib.util.spec_from_file_location("nidlinux_root_under_test", ROOT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "_spy_path" in mod.__dict__, f"{ROOT} does not define _spy_path: this test would be vacuous"
    return mod


def with_tree(mod, root):
    mod.__file__ = os.path.join(root, "nidlinux.py")


def main():
    print(f"spy path: both build locations, and a loud refusal when neither exists ({ROOT})")
    n = load_root()
    fails = []

    with tempfile.TemporaryDirectory() as d:
        with_tree(n, d)
        try:
            got = n._spy_path()
            fails.append(f"no .so anywhere but _spy_path returned {got}")
        except FileNotFoundError as exc:
            if "nidspy.so not found" not in str(exc) or "build.sh" not in str(exc):
                fails.append(f"the refusal does not say what is missing or how to build it: {exc}")

    with tempfile.TemporaryDirectory() as d:
        with_tree(n, d)
        (Path(d) / "spy").mkdir()
        (Path(d) / "spy/nidspy.so").write_bytes(b"x")
        if str(n._spy_path()) != os.path.join(d, "spy/nidspy.so"):
            fails.append(f"the repo-root spy/ copy is not preferred: {n._spy_path()}")

    with tempfile.TemporaryDirectory() as d:
        with_tree(n, d)
        (Path(d) / "code_pau/spy").mkdir(parents=True)
        (Path(d) / "code_pau/spy/nidspy.so").write_bytes(b"x")
        got = n._spy_path()
        if str(got) != os.path.join(d, "code_pau/spy/nidspy.so"):
            fails.append(f"the code_pau/spy copy (the farm's layout) is not found: {got}")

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
