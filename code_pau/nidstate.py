"""The module the deployment imports — and it is not a copy of Pau's.

`nidstate.py` lives at the top of the tree, taken from `origin/main:nidstate.py` (b5fc1c4) verbatim,
plus a block of names our deployment needs that upstream does not define. This file loads that one
source of truth; there is deliberately no second copy of the identity layer, because two copies of it
is how three different md5s of the same file existed on three machines on 2026-12-05.

Path rule, same on the laptop and on the farm: the real file sits one level up from this directory.
  laptop: repo/code_pau/nidstate.py  ->  repo/nidstate.py
  farm:   ~/nf-p/code_pau/nidstate.py ->  ~/nf-p/nidstate.py
so a deploy is `git archive <tag> nidstate.py nidlinux.py code_pau | tar -x -C ~/nf-p/`.
"""
import importlib.util
import os

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nidstate.py")
if not os.path.exists(_PATH):
    raise ImportError(
        f"Pau's nidstate.py is not deployed beside this directory (looked at {_PATH}); "
        "deploy is `git archive <tag> nidstate.py nidlinux.py code_pau | tar -x -C ~/nf-p/`"
    )

_spec = importlib.util.spec_from_file_location("nidstate_upstream", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})
