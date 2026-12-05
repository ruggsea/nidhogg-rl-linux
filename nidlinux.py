#!/usr/bin/env python3
"""Headless Nidhogg on Linux: the hands and eyes.

This file never touches game memory. It owns the processes (so each instance is
isolated), sends keys, takes screenshots, and talks to `spy/nidspy.so` — which is
preloaded INTO the game and reads/writes its own address space, because
/proc/<pid>/mem is refused here (ptrace_scope=1 + Proton's container + the process
reparenting to systemd).

  ./farm.sh init                 # once: reflinked game copy + wine prefix template
  python3 nidlinux.py start 4
  python3 nidlinux.py status
  python3 nidlinux.py menu 0     # press Return until a menu is on screen
  python3 nidlinux.py key 0 Down
  python3 nidlinux.py peek 0     # one window screenshot
  python3 nidlinux.py stop
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

import struct

import numpy as np

HOME = Path.home()
# One farm per worker: own prefixes, own procs.json, own logs -> agents cannot collide.
FARM = Path(os.environ.get("NIDFARM") or (HOME / ".nidfarm"))
STEAM = HOME / ".local/share/Steam"
# Both are overridable so a user-level (no sudo, no Steam client) install can be plugged in
# without editing this file: NID_PROTON=<path to the proton script> NID_GAME_DIR=<game dir>.
PROTON = Path(os.environ.get("NID_PROTON")
              or STEAM / "steamapps/common/Proton - Experimental/proton")
GAME_DIR = Path(os.environ.get("NID_GAME_DIR") or (FARM / "game"))
GAME = GAME_DIR / "Nidhogg.exe"
PROCS = FARM / "procs.json"
SPY = Path(__file__).parent / "spy/nidspy.so"
DISPLAY_BASE = int(os.environ.get("NID_DISPLAY_BASE", "10"))
TAG = os.environ.get("NIDTAG", "")
ART = Path(os.environ.get("NIDART", "/tmp/nidart" + (f"-{TAG}" if TAG else "")))

# ---------------------------------------------------------------- launch


def _pids():
    return json.loads(PROCS.read_text()) if PROCS.exists() else {}


def _ensure_display(disp, size="640x480x24"):
    """Every instance gets its own Xvfb — unless a server (e.g. Xtigervnc) already owns it."""
    if subprocess.run(["pgrep", "-f", f"Xvfb {disp} "], capture_output=True).returncode == 0:
        return
    # an Xtigervnc (or any) server may already be serving this display: never fight it
    if subprocess.run(["xdotool", "getdisplaygeometry"],
                      env=dict(os.environ, DISPLAY=disp),
                      capture_output=True).returncode == 0:
        return
    subprocess.Popen(["Xvfb", disp, "-screen", "0", size, "-nolisten", "tcp"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    time.sleep(1.5)


def start(n):
    start_ids(list(range(n)))


def _env_of(pid):
    try:
        return Path(f"/proc/{pid}/environ").read_bytes().decode("latin1")
    except OSError:
        return ""


def clean_farm(fresh=False):
    """Kill only THIS farm's wine processes and clear stale locks.

    Six accumulated `wineserver` processes made every new launch sit at a black window for
    300 s with no error in the log. Matching on the farm path in /proc/<pid>/environ means
    other farms (other workers, other experiments) are never touched.
    """
    farm = str(FARM)
    killed = 0
    # Nidhogg.exe/steam.exe/explorer.exe too: stop() only knows the CURRENT procs.json, so a
    # start/stop cycle leaks the previous instance's game process (measured: 20 leaked after
    # five cycles). Same env-match rule as the wineservers: only this farm, never another.
    for name in ("Nidhogg.exe", "Nidhoggr.exe", "wineserver", "wineserver64",
                 "services.exe", "plugplay.exe", "explorer.exe", "steam.exe"):
        for pid in subprocess.run(["pgrep", "-x", name], capture_output=True,
                                  text=True).stdout.split():
            if farm in _env_of(pid):
                try:
                    os.kill(int(pid), signal.SIGKILL)
                    killed += 1
                except (ProcessLookupError, PermissionError, ValueError):
                    pass
    for i in list(_pids()):
        stop_id(i)
    for lock in FARM.glob("inst/*/pfx.lock"):
        lock.unlink(missing_ok=True)
    if fresh:
        for d in FARM.glob("inst/*"):
            subprocess.run(["rm", "-rf", str(d)])
    if killed:
        print(f"[clean] killed {killed} stale wine process(es) for {FARM.name}")
    return killed


def start_ids(ids, fresh=False):
    clean_farm(fresh=fresh)
    (FARM / "inst").mkdir(parents=True, exist_ok=True)   # cp needs the parent to exist
    (FARM / "logs").mkdir(parents=True, exist_ok=True)
    procs = _pids()
    for i in ids:
        disp = f":{DISPLAY_BASE + i}"
        _ensure_display(disp)
        prefix = FARM / f"inst/{i}"
        if prefix.exists():
            for lock in ("pfx.lock", "pfx/dosdevices/z:"):
                (prefix / lock).unlink(missing_ok=True)
        else:
            # reflink copy of the initialised template: instant, ~0 bytes on btrfs
            subprocess.run(["cp", "-a", "--reflink=always", str(FARM / "template"), str(prefix)],
                           check=True)
        env = dict(os.environ)
        env.pop("WAYLAND_DISPLAY", None)
        env.update(DISPLAY=disp,
                   STEAM_COMPAT_CLIENT_INSTALL_PATH=str(
                       Path(os.environ.get("NID_STEAM_ROOT") or STEAM)),
                   STEAM_COMPAT_DATA_PATH=str(prefix), SteamAppId="94400",
                   SteamGameId="94400", LD_PRELOAD=str(SPY))
        log = open(FARM / f"logs/py_{i}.log", "ab")
        p = subprocess.Popen([str(PROTON), "waitforexitandrun", str(GAME)],
                             env=env, stdout=log, stderr=log, start_new_session=True)
        procs[str(i)] = {"wrapper": p.pid, "display": disp}
        print(f"instance {i}: display {disp}, wrapper {p.pid}")
    PROCS.write_text(json.dumps(procs, indent=1))
    time.sleep(20)
    for i in ids:
        print(f"instance {i}: game pid {_game_pid(i)}")


def stop():
    """Kill everything in THIS farm only (never touches another worker's farm)."""
    for i in list(_pids()):
        stop_id(i)
    PROCS.unlink(missing_ok=True)
    print("stopped")


def stop_id(i):
    """Restart-your-own-instance: kills instance i and nothing else."""
    procs = _pids()
    info = procs.pop(str(i), None)
    targets = [info["wrapper"]] if info else []
    game = _game_pid(i)
    if game:
        targets.append(game)
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    PROCS.write_text(json.dumps(procs, indent=1))
    time.sleep(2)


def _game_pid(i):
    """The wine process for instance i: the Nidhogg.exe whose DISPLAY matches, or None.

    None (not KeyError) when the farm has never been started: three separate scripts had to
    wrap this in try/except KeyError because a cold farm is the normal case on first run.
    """
    info = _pids().get(str(i))
    if not info:
        return None
    disp = info["display"]
    matches = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            if (d / "comm").read_text().strip() != "Nidhogg.exe":
                continue
            env = (d / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        if f"DISPLAY={disp}".encode() in env:
            matches.append(int(d.name))
    if len(matches) <= 1:
        return matches[0] if matches else None
    # Two games on one display happens for real: a leftover from an earlier launch plus the
    # new one. Returning the first match then drives a process with no spy (reads come back
    # None, the screen never changes) — so prefer the newest, and among equals the one whose
    # spy answers.
    for pid in sorted(matches, reverse=True):
        if ping(pid):
            return pid
    return max(matches)


# ---------------------------------------------------------------- input


def _env(i):
    return dict(os.environ, DISPLAY=_pids()[str(i)]["display"])


def window(i):
    w = subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "[Nn]idhogg"],
                       env=_env(i), capture_output=True, text=True).stdout.split()
    return w[0] if w else None


def _focus(i):
    w = window(i)
    if w:
        subprocess.run(["xdotool", "windowfocus", w], env=_env(i), capture_output=True)
    return w


def key(i, keysym, hold=0.0):
    """One key press, or keydown+keyup held for `hold` seconds."""
    _focus(i)
    if hold:
        subprocess.run(["xdotool", "keydown", keysym], env=_env(i), capture_output=True)
        time.sleep(hold)
        subprocess.run(["xdotool", "keyup", keysym], env=_env(i), capture_output=True)
    else:
        subprocess.run(["xdotool", "key", "--clearmodifiers", keysym],
                       env=_env(i), capture_output=True)


def spy_key(pid, keysym, ms=120):
    """Send a key from INSIDE the game process (XTEST over the spy's own X connection).

    Costs ~50 us instead of 16 ms for an xdotool fork+exec, and the hold/release happens
    in the spy, so the caller does not have to sleep. Falls back to nothing if X11 or
    libXtst is missing — check with `spy/selftest.py` or just measure.
    """
    _send(pid, f"key {keysym} {ms}")


def spy_keydown(pid, keysym):
    """Explicit key down/up from the spy, for holds longer than one call."""
    _send(pid, f"kd {keysym}")


def spy_keyup(pid, keysym):
    _send(pid, f"ku {keysym}")


def keydown(i, keysym):
    _focus(i)
    subprocess.run(["xdotool", "keydown", keysym], env=_env(i), capture_output=True)


def keyup(i, keysym):
    subprocess.run(["xdotool", "keyup", keysym], env=_env(i), capture_output=True)


# ---------------------------------------------------------------- eyes


def _which(*names):
    for name in names:
        if subprocess.run(["sh", "-c", f"command -v {name}"],
                          capture_output=True).returncode == 0:
            return name
    return None


IMPORT = None          # resolved lazily; ImageMagick is optional
CAN_IMAGEMAGICK = None


def _geometry(i):
    """Window x, y, w, h as ints (needed by the ffmpeg capture path)."""
    w = window(i)
    if not w:
        return None
    out = subprocess.run(["xdotool", "getwindowgeometry", "--shell", w],
                         env=_env(i), capture_output=True, text=True).stdout
    vals = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    try:
        return (int(vals["X"]), int(vals["Y"]), int(vals["WIDTH"]), int(vals["HEIGHT"]))
    except (KeyError, ValueError):
        return None


def grab(i, path="/tmp/nid_grab.png"):
    """Window-only screenshot. ImageMagick `import` when available, else ffmpeg x11grab
    of the window rectangle -- a server install without sudo has no ImageMagick."""
    global IMPORT
    if IMPORT is None:
        IMPORT = _which("import") or ""
    w = _focus(i)
    if not w:
        return None
    if IMPORT:
        subprocess.run([IMPORT, "-display", _pids()[str(i)]["display"],
                        "-window", w, path], check=True, capture_output=True)
        return path
    geo = _geometry(i)
    if not geo:
        return None
    x, y, ww, hh = geo
    disp = _pids()[str(i)]["display"]
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "x11grab",
                    "-video_size", f"{ww}x{hh}", "-i", f"{disp}+{x},{y}",
                    "-frames:v", "1", "-y", path], check=True, capture_output=True)
    return path


def frame(i, path="/tmp/nid_f.png"):
    """Screenshot as an RGB numpy array (ImageMagick -> raw, no PIL needed)."""
    p = grab(i, path)
    if not p:
        return None
    magick = _which("magick", "convert")
    if magick:
        w, h = subprocess.run([magick, "identify", "-format", "%w %h", p],
                              capture_output=True, text=True).stdout.split()
        raw = subprocess.run([magick, p, "-depth", "8", "rgb:-"],
                             capture_output=True).stdout
    else:
        w, h = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                               "-show_entries", "stream=width,height", "-of", "csv=p=0", p],
                              capture_output=True, text=True).stdout.strip().split(",")
        raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", p,
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(int(h), int(w), 3)


def fps(i, secs=6.0, rate=120):
    """Frames per second that actually change on screen.

    Do NOT measure this by calling frame() in a loop: one screenshot round trip costs
    ~0.9 s, so a per-shot loop reports 1.0 fps no matter how fast the game runs (measured:
    12 shots in 11.2 s while the same window was changing 60x/s). Capture one stream
    instead and diff consecutive frames.
    """
    geo = _geometry(i) or (0, 0, 320, 200)
    x, y, w, h = geo
    disp = _pids()[str(i)]["display"]
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "x11grab",
                          "-video_size", f"{w}x{h}", "-framerate", str(rate),
                          "-i", f"{disp}+{x},{y}", "-t", str(secs),
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w)
    changed = int((np.abs(np.diff(f.astype(np.int16), axis=0)).max((1, 2)) > 4).sum())
    return changed / secs


def stable_change(base, after):
    """Pixels that changed AND were static in the baseline (immune to animated art).

    The title and menus have animated birds and grass: a plain frame diff reports ~10k
    changed pixels every second with no input at all. Two consecutive baseline frames
    mark exactly those noisy pixels, so they can be excluded.
    """
    if base is None or after is None:
        return 0
    b1, b2 = base
    still = np.abs(b1.astype(int) - b2.astype(int)).max(2) < 6
    moved = np.abs(after.astype(int) - b1.astype(int)).max(2) > 24
    return int((still & moved).sum())


def press(i, keysym, tries=6, wait=0.9, thresh=60):
    """Press until the screen really changes — keys are dropped mid-transition."""
    b1 = frame(i, "/tmp/nid_b1.png")
    time.sleep(0.35)
    b2 = frame(i, "/tmp/nid_b2.png")
    for _ in range(tries):
        key(i, keysym)
        time.sleep(wait)
        if stable_change((b1, b2), frame(i, "/tmp/nid_b3.png")) > thresh:
            return True
    return False


def in_menu(i):
    """A menu is on screen: the dialogue box is a big block of near-black pixels."""
    a = frame(i, "/tmp/nid_menu.png")
    if a is None:
        return False
    lum = a.mean(2)[100:175, 100:295]
    return (lum < 25).mean() > 0.35


def ensure_menu(i, tries=8):
    """Get a menu on screen (from attract: Return -> title -> Return -> main menu)."""
    for _ in range(tries):
        if in_menu(i):
            return True
        key(i, "Return")
        time.sleep(1.6)
    return in_menu(i)


# ---------------------------------------------------------------- spy protocol

_tmp_seq = 0


def _send(pid, text):
    """Post command(s) to the spy ATOMICALLY.

    Writing straight into /tmp/nid_cmd_<pid> creates the file empty and fills it after, so a
    spy poll can claim and dispatch a half-written command — measured as 4.5% lost pings at a
    2 ms poll (the 50 ms poll only made it 25x rarer). Write a private file, then rename it
    into place: rename is atomic, so the spy sees either nothing or the whole thing.
    """
    global _tmp_seq
    _tmp_seq += 1
    tmp = Path(f"/tmp/nid_cmd_{pid}.{os.getpid()}.{_tmp_seq}")
    tmp.write_text(text if text.endswith("\n") else text + "\n")
    os.replace(tmp, f"/tmp/nid_cmd_{pid}")


def _wait_idle(pid, timeout):
    """Wait until the spy has BOTH claimed the command and finished executing it.

    The cmd file disappears at claim time (rename), so waiting on it alone reports "done"
    while a 30 MB dump is still being written — that reads back a truncated file. The spy
    deletes <cmd>.done only after the whole batch has run, so wait for both.
    """
    cmd = Path(f"/tmp/nid_cmd_{pid}")
    done = Path(f"/tmp/nid_cmd_{pid}.done")
    t0 = time.time()
    while (cmd.exists() or done.exists()) and time.time() - t0 < timeout:
        time.sleep(0.0002)
    return not (cmd.exists() or done.exists())


def memory(pid, addr, size, path="/tmp/nid_dump.bin"):
    """Ask the in-process spy for a byte range (it reads its own memory)."""
    out = Path(path)
    out.unlink(missing_ok=True)
    _send(pid, f"dump {addr:x} {size:x} {path}")
    if not _wait_idle(pid, 10):        # a 112 MB dump takes ~0.2 s idle, more under load
        return None
    return out.read_bytes() if out.exists() else None


def memory_many(pid, requests, timeout=15.0):
    """Read several ranges in ONE spy round trip.

    The spy drains every queued line in a single pass, so queueing N requests costs one poll
    interval and then pure copy time — batching is free (measured: 3 requests == 1 request).
    """
    lines = []
    for addr, size, path in requests:
        cmd_out = Path(path)
        cmd_out.unlink(missing_ok=True)
        lines.append(f"dump {addr:x} {size:x} {path}")
    # The spy reads the whole command file in one pass; more text than its buffer and the tail
    # is dropped silently. Chunk by bytes, not by request count.
    batch, size = [], 0
    for line in lines:
        if size + len(line) > 512 * 1024:
            _send(pid, "\n".join(batch))
            if not _wait_idle(pid, timeout):
                return [None] * len(requests)
            batch, size = [], 0
        batch.append(line)
        size += len(line) + 1
    if batch:
        _send(pid, "\n".join(batch))
        if not _wait_idle(pid, timeout):
            return [None] * len(requests)
    out = []
    for addr, size, path in requests:
        p = Path(path)
        out.append(p.read_bytes() if p.exists() else None)
    return out


# ---------------------------------------------------------------- pushed state file
#
# The spy samples the tracked records itself and publishes one 128-byte sample per game
# tick to /tmp/nid_state_<pid>. Reading it costs one open+read (~20 us) and no round trip,
# so the loop is limited by the agent, not by the spy.
#
#   n.track(pid, p1=<rec>, p2=<rec>, tick=<tick addr>)   start publishing
#   n.state(pid)                                         latest sample or None
#   n.wait_state(pid, after_seq)                         next sample after a seq
#
# Layout must match Snapshot in spy/nidspy.zig — change both together.
STATE_FMT = "<IIQQIIfffIfffIII56s"      # magic version seq t_ns tick flags | p1 | p2 | scores
STATE_SIZE = 128
STATE_MAGIC = 0x4E494431
FLAG_P1, FLAG_P2, FLAG_SCORE, FLAG_TICK = 1, 2, 4, 8


class NidState(NamedTuple):
    seq: int
    t_ns: int
    tick: int
    flags: int
    p1_x: float
    p1_y: float
    p1_facing: float
    p1_anim: int
    p2_x: float
    p2_y: float
    p2_facing: float
    p2_anim: int
    score_orange: int
    score_yellow: int

    @property
    def t(self):
        return self.t_ns / 1e9


def track(pid, p1=0, p2=0, score=0, tick=0):
    """Start (or change) what the spy publishes. All zeros = stop publishing."""
    _send(pid, f"track {p1:x} {p2:x} {score:x} {tick:x}")


def untrack(pid):
    track(pid)


def state(pid):
    """Latest pushed sample, or None if nothing is tracked / the spy is not there."""
    try:
        raw = Path(f"/tmp/nid_state_{pid}").read_bytes()
    except OSError:
        return None
    if len(raw) != STATE_SIZE:
        return None
    f = struct.unpack(STATE_FMT, raw)
    if f[0] != STATE_MAGIC:
        return None
    return NidState(seq=f[2], t_ns=f[3], tick=f[4], flags=f[5],
                    p1_x=f[6], p1_y=f[7], p1_facing=f[8], p1_anim=f[9],
                    p2_x=f[10], p2_y=f[11], p2_facing=f[12], p2_anim=f[13],
                    score_orange=f[14], score_yellow=f[15])


def wait_state(pid, after_seq=0, timeout=0.2):
    """Block until a sample newer than after_seq arrives.

    With after_seq=0 the floor is whatever is on disk right now, so this always means
    "the NEXT sample" — the obvious meaning, and the one that does not hand you a stale
    sample from before your own write.
    """
    if not after_seq:
        cur = state(pid)
        after_seq = cur.seq if cur else 0
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = state(pid)
        if s is not None and s.seq > after_seq:
            return s
        time.sleep(0.0005)
    return None


# ---------------------------------------------------------------- arbitrary-field watch
#
# `watch` samples up to 16 u32 slots on the same per-tick seam as the state file. It is the
# instrument every memory hunt needs: a candidate set becomes a 60 Hz time series, so
# "does this field step exactly when the round ends" is measured instead of guessed.
#
# Layout must match Watch in spy/nidspy.zig.
WATCH_FMT = "<IIQII" + "I" * 16 + "8x"
WATCH_SIZE = 96
WATCH_MAGIC = 0x5744494E


class NidWatch(NamedTuple):
    seq: int
    tick: int
    count: int
    values: tuple          # ints, in the order the addresses were given


def watch(pid, addrs):
    """Sample these addresses (u32 each, max 16) at tick rate. Empty list = stop."""
    _send(pid, "watch " + " ".join(f"{a:x}" for a in addrs[:16]))


def unwatch(pid):
    _send(pid, "watch")


def watched(pid):
    """Latest watch sample, or None."""
    try:
        raw = Path(f"/tmp/nid_watch_{pid}").read_bytes()
    except OSError:
        return None
    if len(raw) != WATCH_SIZE:
        return None
    f = struct.unpack(WATCH_FMT, raw)
    if f[0] != WATCH_MAGIC:
        return None
    return NidWatch(seq=f[2], tick=f[3], count=f[4], values=tuple(f[5:5 + f[4]]))


def wait_watch(pid, after_seq=0, timeout=0.2):
    """Block until a watch sample newer than after_seq arrives."""
    if not after_seq:
        cur = watched(pid)
        after_seq = cur.seq if cur else 0
    t0 = time.time()
    while time.time() - t0 < timeout:
        w = watched(pid)
        if w is not None and w.seq > after_seq:
            return w
        time.sleep(0.0005)
    return None


def poke(pid, addr, raw):
    _send(pid, f"poke {addr:x} {raw.hex()}")
    time.sleep(0.2)


def hold(pid, addr, raw, ms=400):
    """Pin `raw` at `addr` for `ms` so the game cannot overwrite it before we look."""
    _send(pid, f"hold {addr:x} {raw.hex()} {ms}")
    time.sleep(ms / 1000 + 0.05)


def accumulate(pid, addr, delta, width=4, ms=400):
    """Nudge a value repeatedly: physics overwrites constants, it cannot undo a drift."""
    fmt = "<f" if width == 4 else "<d"
    _send(pid, f"add {addr:x} {struct.pack(fmt, delta).hex()} {ms}")
    time.sleep(ms / 1000 + 0.05)


def ping(pid):
    res = Path(f"/tmp/nid_res_{pid}")
    res.unlink(missing_ok=True)
    _send(pid, "ping")
    t0 = time.time()
    while time.time() - t0 < 2.0:
        time.sleep(0.002)
        if res.exists():
            return res.read_text().strip()
    return None


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "start":
        start(int(sys.argv[2]))
    elif cmd == "stop":
        stop()
    elif cmd == "start-id":
        start_ids([int(sys.argv[2])])
    elif cmd == "stop-id":
        stop_id(int(sys.argv[2]))
    elif cmd == "status":
        for i in _pids():
            print(f"{i}: display {_pids()[i]['display']} pid {_game_pid(i)}")
    elif cmd == "key":
        key(int(sys.argv[2]), sys.argv[3])
    elif cmd == "peek":
        print(grab(int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "/tmp/nid_grab.png"))
    elif cmd == "menu":
        print("menu reached" if ensure_menu(int(sys.argv[2])) else "no menu")
    elif cmd == "await":
        # loading 105 MB of data.win takes 2.5-3 minutes on this box: never assume 20 s
        limit = float(os.environ.get("NID_WINDOW_WAIT", "300"))
        t0 = time.time()
        while time.time() - t0 < limit:
            if window(int(sys.argv[2])):
                print(f"window after {time.time()-t0:.0f}s")
                break
            time.sleep(5)
        else:
            print(f"no window after {limit:.0f}s")
    elif cmd == "fps":
        print(f"{fps(int(sys.argv[2])):.1f}")
    elif cmd == "ping":
        print(ping(_game_pid(int(sys.argv[2]))))
    else:
        print(__doc__)


# ------------------------------------------------------------------------ extras (ours, not Pau's)
#
# Everything above this line is origin/main:nidlinux.py (b5fc1c4) verbatim. This block is the names
# our entry machinery calls that upstream does not define, found the same way as the block in
# nidstate.py. Two of them are gating, not comfort:
#   XDO_TIMEOUT  -- every xdotool/X call is bounded by it (the project rule "timeout 10 on X")
#   GamePidTimeout / _wait_game_pid -- waiting for a launched game must be able to give up
# If upstream ever defines a name below, delete ours.


class GamePidTimeout(RuntimeError):
    """The wrapper is up but no game pid appeared inside the wait. The instance is dead; the run is not.

    MEASURED 2026-12-05T01:5xZ, run results/runs/20261205-013225-p1746539: the relaunch at the first
    `reset_all` started a fresh instance (wrapper 1789986) and then waited for a game pid that never
    appeared; the alarm killed the run with this stack
        train_win.py:3063 <module> -> 2981 main -> 99 reset_all -> train_state.py:1397 run_entry ->
        entry_health.py:475 ensure_entry -> 314 relaunch -> nidlinux.py:349 start_ids ->
        162 _wait_game_pid
    and left the instance orphaned (game 1792275 still up and holding :88). Now the wait is 60 s, the
    failed instance is killed before the exception leaves, and the caller can relaunch instead of dying.
    """


XDO_TIMEOUT = float(os.environ.get("NID_XDO_TIMEOUT", "10.0"))


def _display_of(i):
    """The X display for instance i, with a fallback when the registry is missing.

    `_pids()[str(i)]["display"]` raised KeyError '0' whenever a probe ran without sourcing the
    farm env (FARM then defaults to ~/.nidfarm, which has no procs.json), so every probe died at
    startup with the game running fine — measured twice (pid 1005245, 2026-12-01). The registry
    entry wins; otherwise DISPLAY_BASE + i, which is what the launcher uses anyway.
    """
    info = _pids().get(str(i))
    if info and info.get("display"):
        return info["display"]
    d = DISPLAY_BASE + i
    return d if str(d).startswith(":") else f":{d}"


def _display_owner(disp):
    """Pid of the X server already serving `disp`, or None when nothing answers.

    Liveness is the X11 socket, never a process name: on 2026-12-04 `pgrep -f 'Xvfb :88 '` passed
    while the server was a Nov 25 leftover. A name match may refuse a display, never accept one.

    """
    ino = _display_socket(disp)
    return _socket_holder_pid(ino) if ino is not None else None


def _holds_x11_socket(pid, disp):
    """True when `pid` has the X11 socket of `disp` open (its /proc/<pid>/fd names that inode)."""
    ino = _display_socket(disp)
    if ino is None or pid is None:
        return False
    want = f"socket:[{ino}]"
    try:
        fds = os.listdir(f"/proc/{pid}/fd")
    except OSError:
        return False
    for fd in fds:
        try:
            if os.readlink(f"/proc/{pid}/fd/{fd}") == want:
                return True
        except (OSError, ValueError):
            continue
    return False


def _wait_game_pid(i, timeout=None, step=5.0):
    """Wait for the wine process of instance `i` (the game takes one to two minutes to boot).

    The launch used to assert on a single look after 20 s; on 2026-12-04 that gave `pid None` and
    killed a run whose display did answer, so the wait is explicit and bounded. The bound is 60 s
    (NID_GAME_WAIT overrides it): the run gets 2-5 rows per reset, so waiting three minutes for an
    instance that will never appear is a worse trade than failing the instance and moving on.
    """
    end = time.time() + float(os.environ.get("NID_GAME_WAIT", "60") if timeout is None else timeout)
    while True:
        pid = _game_pid(i)
        if pid:
            return pid
        if time.time() >= end:
            return None
        time.sleep(step)


def _xdo(args, i, timeout=None, text=False):
    """One xdotool call, or None when it fails or runs past the deadline."""
    try:
        return subprocess.run(["xdotool"] + list(args), env=_env(i), capture_output=True,
                              text=text, timeout=XDO_TIMEOUT if timeout is None else timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None


def ensure_instance(i, quiet=False):
    """Create FARM/inst/<i> from the template when it is missing, and return the prefix path.

    WHY THIS IS ITS OWN FUNCTION (orchestrator 2026-12-05T00:44Z): `train_win.main` writes
    `TS.PREFS` into the instance prefix BEFORE `start_ids()` ever runs, so a farm whose `inst/<i>`
    had been deleted - the documented stale-wineserver recipe, `code_pau/docs/MEMORY.md:329` - died
    13 s into the launch with

        FileNotFoundError: .../inst/0/pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/prefs.ini

    (run results/runs/20261205-003016-p1606049), and the template copy that would have fixed it was
    two hundred lines further down. The copy is a btrfs reflink of the initialised template: instant,
    ~0 bytes.
    """
    (FARM / "inst").mkdir(parents=True, exist_ok=True)   # cp needs the parent to exist
    prefix = FARM / f"inst/{i}"
    if not prefix.exists():
        subprocess.run(["cp", "-a", "--reflink=always", str(FARM / "template"), str(prefix)],
                       check=True)
        if not quiet:
            print(f"  ensure_instance: copied {FARM / 'template'} -> {prefix}", flush=True)
    return prefix
