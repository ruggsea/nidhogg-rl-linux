"""The module the deployment imports — and it is not a copy of Pau's.

`nidlinux.py` lives at the top of the tree, taken from `origin/main:nidlinux.py` (b5fc1c4) verbatim,
plus the entry-machinery names upstream does not define. This file loads that one source of truth:
the same rule as code_pau/nidstate.py, for the same reason.

Path rule, same on the laptop and on the farm: the real file sits one level up from this directory.
  laptop: repo/code_pau/nidlinux.py  ->  repo/nidlinux.py
  farm:   ~/nf-p/code_pau/nidlinux.py ->  ~/nf-p/nidlinux.py
so a deploy is `git archive <tag> nidlinux.py nidlinux.py code_pau | tar -x -C ~/nf-p/`.
"""
import importlib.util
import os

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nidlinux.py")
if not os.path.exists(_PATH):
    raise ImportError(
        f"Pau's nidlinux.py is not deployed beside this directory (looked at {_PATH}); "
        "deploy is `git archive <tag> nidlinux.py nidlinux.py code_pau | tar -x -C ~/nf-p/`"
    )

_spec = importlib.util.spec_from_file_location("nidlinux_upstream", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})
