#!/usr/bin/env python3
"""Does <pid> really own <disp>? Read-only: launches nothing, starts no X server.

  python3 code_pau/scripts/display_precheck.py <pid> <disp>
  owner=<ours|foreign> fd=<present|absent> geometry=<WxH|none>

Exit 0 only when the pid holds the display's X11 socket AND the display answers a geometry
query. `owner` is the cross-process stand-in for nidlinux's in-memory registry (a script cannot
read another process's dict): `ours` means the X server on <disp> was started with the same
NIDFARM, so it belongs to this farm. A server from an earlier run of the same farm also reads
`ours`, which is why `fd=` (the game's own socket) is what the exit code rests on.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nidlinux as n  # noqa: E402


def geometry(disp):
    """`WxH` for the display, or None when xdotool is missing, fails or hangs."""
    try:
        r = subprocess.run(["xdotool", "getdisplaygeometry"],
                           env=dict(os.environ, DISPLAY=disp),
                           capture_output=True, text=True, timeout=n.XDO_TIMEOUT)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode != 0:
        return None
    parts = (r.stdout or "").split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return None
    return f"{parts[0]}x{parts[1]}"


def main():
    if len(sys.argv) != 3:
        print("usage: display_precheck.py <pid> <disp>", file=sys.stderr)
        return 2
    try:
        pid = int(sys.argv[1])
    except ValueError:
        print("usage: display_precheck.py <pid> <disp>", file=sys.stderr)
        return 2
    disp = sys.argv[2] if sys.argv[2].startswith(":") else f":{sys.argv[2]}"
    owner_pid = n._display_owner(disp)
    ours = owner_pid is not None and f"NIDFARM={n.FARM}" in n._env_of(owner_pid).split("\0")
    fd = n._holds_x11_socket(pid, disp)
    geo = geometry(disp)
    print(f"owner={'ours' if ours else 'foreign'} fd={'present' if fd else 'absent'} "
          f"geometry={geo or 'none'}")
    return 0 if (fd and geo) else 1


if __name__ == "__main__":
    sys.exit(main())
