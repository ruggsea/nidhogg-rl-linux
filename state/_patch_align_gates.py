#!/usr/bin/env python3
"""Patch i1_fighter_identity.py fail label (Critic 00:16). Run on pippi."""
from pathlib import Path

p = Path("/home/ruggsea/nf-p/code_pau/tools/i1_fighter_identity.py")
src = p.read_text()

old_ret = "    return False, None, trace"
new_ret = (
    '    last_wall = trace[-1].get("wall") if trace else None\n'
    "    return False, last_wall, trace"
)
if old_ret not in src:
    raise SystemExit("return False, None, trace not found")
src = src.replace(old_ret, new_ret, 1)

old_fail = '''    if not ok_gate:
        out["fail"] = "wall_null"
        write_out(out)
        print(json.dumps(out, indent=2), flush=True)
        print("BLOCKER wall_null — refused enter_match_v2", flush=True)
        return 3'''

new_fail = '''    if not ok_gate:
        # Critic 00:16: do not mislabel fighters=False + central wall as wall_null
        last = (trace[-1] if trace else {}) or {}
        if last.get("wall") is not None and last.get("central") and not last.get("fighters"):
            fail = "no_fighters"
        elif last.get("wall") is not None and not last.get("central"):
            fail = "wall_not_central"
        elif last.get("wall") is None:
            fail = "wall_null"
        else:
            fail = "wall_gate_fail"
        out["fail"] = fail
        write_out(out)
        print(json.dumps(out, indent=2), flush=True)
        print(f"BLOCKER {fail} — refused enter_match_v2", flush=True)
        return 3'''

if old_fail not in src:
    raise SystemExit("fail block not found")
src = src.replace(old_fail, new_fail, 1)

src = src.replace(
    '"""I1 v5j: central wall gate -> enter_match_v2 -> dose; continuous keydown hold; pre-dose drive_ok(D→+dme); pause p2 during dose; prep continuous A."""',
    '"""I1 v5j+: central wall gate -> enter_match_v2 -> dose; fail label no_fighters≠wall_null; continuous keydown; drive_ok; pause p2; prep A."""',
    1,
)

p.write_text(src)
print("patched", p)
