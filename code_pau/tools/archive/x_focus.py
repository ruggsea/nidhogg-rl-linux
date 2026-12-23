"""Input focus on an instance's X display, read and set explicitly (no window manager on :88).

Why: the rig gate fails with presses that move nothing while a separate run shows the same keys
moving a fighter, and the pause menu is reachable with `Escape` -- the shape of wine's
pause-on-focus-loss. `xdotool windowactivate` needs a WM (there is none on :88) and
`xdotool windowfocus` sends XSetInputFocus but gives no read-back, so this prints the focus id
before and after setting it, and whether the focused window IS the game window.

  python x_focus.py check [iid]     # one line: focused id/name, game id, same?, WM present?
  python x_focus.py set   [iid]     # set focus to the game window, print before and after

From code: `fid, game, same, wm = state(iid)`; `set_focus(iid)`.
"""
import subprocess
import sys

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n            # noqa: E402
from Xlib import X, display as xdisplay  # noqa: E402


def _disp(iid):
    return n._pids()[str(iid)].get("display", f":{88 + int(iid)}")


def game_window(iid):
    """The visible Nidhogg window id, as a decimal string (same search nidlinux uses)."""
    out = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "[Nn]idhogg"],
                         env=n._env(int(iid)), capture_output=True, text=True).stdout.split()
    return out[0] if out else None


def state(iid=0):
    d = xdisplay.Display(_disp(iid))
    try:
        f = d.get_input_focus().focus
        fid = f.id if hasattr(f, "id") else int(f)
        root = d.screen().root
        wm = root.get_full_property(d.intern_atom("_NET_SUPPORTING_WM_CHECK"),
                                    X.AnyPropertyType) is not None
        game = game_window(iid)
        try:
            name = d.create_resource_object("window", fid).get_wm_name() or ""
        except Exception:
            name = ""
        return {"focus": fid, "focus_name": name, "game": int(game) if game else None,
                "same": bool(game) and int(game) == fid, "wm": wm}
    finally:
        d.close()


def set_focus(iid=0):
    """XSetInputFocus(game, RevertToParent, CurrentTime) -- the WM-free way to give it focus."""
    game = game_window(iid)
    if not game:
        return None
    d = xdisplay.Display(_disp(iid))
    try:
        w = d.create_resource_object("window", int(game))
        w.set_input_focus(X.RevertToParent, X.CurrentTime)
        d.sync()
    finally:
        d.close()
    return int(game)


def main():
    iid = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    before = state(iid)
    print("FOCUS before focus=%s (%r) game=%s same=%s wm=%s"
          % (before["focus"], before["focus_name"], before["game"], before["same"], before["wm"]),
          flush=True)
    if len(sys.argv) > 1 and sys.argv[1] == "set":
        set_focus(iid)
        after = state(iid)
        print("FOCUS after  focus=%s game=%s same=%s wm=%s"
              % (after["focus"], after["game"], after["same"], after["wm"]), flush=True)
        return 0 if after["same"] else 1
    return 0 if before["same"] else 1


if __name__ == "__main__":
    sys.exit(main())
