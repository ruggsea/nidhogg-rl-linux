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
SPY = Path(__file__).parent / "spy/nidspy.so"      # as it is when the build ran here; see _spy_path


def _spy_path():
    """The spy .so to preload, or a LOUD refusal. WHY THIS IS NOT JUST `SPY` (measured 2026-12-05T16:44Z,
    `code_pau/tools/entry_census_probe.py`, one clean instance launched through this file):

    the game process's own environment said `LD_PRELOAD=/home/ruggsea/nf-p/spy/nidspy.so` while the file
    lives at `/home/ruggsea/nf-p/code_pau/spy/nidspy.so`. `SPY` resolved as `Path(__file__).parent /
    "spy/nidspy.so"`, which was correct while the launcher WAS `code_pau/nidlinux.py` and became wrong when
    it became the repo-root `nidlinux.py` (the identity fold, d54c501): the .so is a build artifact that no
    `git archive` ships, so it stayed under code_pau/spy. A non-existent path in LD_PRELOAD is SILENTLY
    IGNORED by the loader - no error, nothing in the game log - so the game starts normally, the spy is not
    mapped, `n.ping` never answers, `spy_alive` is False, `census` returns [] WITHOUT SCANNING, the entry
    never sees READY, `enter_match_v2` returns False and the relaunch cap ends the cycle with `meta.json`
    only. Ten run dirs in a row came from this one missing file. Hence: look in both places the tree can
    build it, and refuse to launch without it rather than launch blind.
    """
    for c in (Path(__file__).parent / "spy/nidspy.so",
              Path(__file__).parent / "code_pau/spy/nidspy.so"):
        if c.exists():
            return c
    raise FileNotFoundError(
        "spy/nidspy.so not found (looked at " +
        ", ".join(str(Path(__file__).parent / p) for p in ("spy/nidspy.so", "code_pau/spy/nidspy.so")) +
        "): LD_PRELOAD would be silently ignored, the game would run with no spy, and every census read "
        "would report 'no fighters'. Build it with code_pau/spy/build.sh.")
DISPLAY_BASE = int(os.environ.get("NID_DISPLAY_BASE", "10"))
# The farm's own displays are DISPLAY_BASE + instance id; farm.sh has swept 64 of them since the
# beginning (`seq $DISPLAY_BASE $((DISPLAY_BASE + 63))`). clean_farm may not touch an Xvfb outside
# that window: another worker's farm runs its own Xvfb in its own range.
FARM_DISPLAY_SPAN = int(os.environ.get("NID_DISPLAY_SPAN", "64"))
TAG = os.environ.get("NIDTAG", "")
ART = Path(os.environ.get("NIDART", "/tmp/nidart" + (f"-{TAG}" if TAG else "")))

# ---------------------------------------------------------------- launch


def _pids():
    return json.loads(PROCS.read_text()) if PROCS.exists() else {}


# Displays THIS process started, disp -> pid of the Xvfb it spawned. A display served by anyone
# else (another process, or an earlier run of this farm) is never "ours": accepting one is what
# launched the game headless on 2026-12-04 (:88 answered from an Xvfb started Nov 25 and the game
# held 0 X11 sockets, so winex11 never initialised).
_OWN_DISPLAYS = {}


def _display_socket(disp):
    """Inode of /tmp/.X11-unix/X<n> for `disp`, or None when nothing is listening on it."""
    try:
        return os.stat(f"/tmp/.X11-unix/X{disp.lstrip(':').split('.')[0]}").st_ino
    except OSError:
        return None


def _socket_holder_pid(ino):
    """Pid holding socket inode `ino`, read from /proc/<pid>/fd (the root-cause measurement).

    No psutil: pippi has no extra deps and /proc is exact about which process owns the display.
    """
    want = f"socket:[{ino}]"
    try:
        procs = list(Path("/proc").iterdir())
    except OSError:
        return None                            # no /proc (not Linux): nothing owns anything
    for d in procs:
        if not d.name.isdigit():
            continue
        try:
            fds = os.listdir(d / "fd")
        except OSError:
            continue
        for fd in fds:
            try:
                if os.readlink(f"/proc/{d.name}/fd/{fd}") == want:
                    return int(d.name)
            except (OSError, ValueError):
                continue
    return None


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


def _ensure_display(disp, size="640x480x24"):
    """Every instance gets its own Xvfb — unless a server (e.g. Xtigervnc) already owns it.

    A foreign server is REFUSED: an Xtigervnc the operator runs on purpose is the deliberate
    exception, allowed only with NID_ALLOW_FOREIGN_DISPLAY=1 (that path is otherwise unchanged).
    """
    if disp in _OWN_DISPLAYS:
        return
    owner = _display_owner(disp)
    if owner is not None:
        if os.environ.get("NID_ALLOW_FOREIGN_DISPLAY") != "1":
            raise RuntimeError(f"foreign display {disp} owned by pid {owner}, refusing")
        return
    p = subprocess.Popen(["Xvfb", disp, "-screen", "0", size, "-nolisten", "tcp"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    _OWN_DISPLAYS[disp] = p.pid
    time.sleep(1.5)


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


def assert_display(pid, disp):
    """Refuse to continue unless the game process is up and `disp` really answers.

    The hard proof is the display answering a connect probe: on 2026-12-03/04 a nine-day-old Xvfb
    held /tmp/.X11-unix/X88 and answered nothing, so wine came up with no window and every later
    step failed with an unrelated symptom. The socket-inode comparison is advisory, because a
    proot or namespace difference in /tmp can hide a connection that is real (measured
    2026-12-04: pid 4107691 owned a mapped Nidhogg window on :88 while the inode test said False).
    """
    if pid is None:
        raise RuntimeError(f"no game pid for display {disp}: the game never started")
    if not _holds_x11_socket(pid, disp):
        print(f"assert_display: socket test negative for pid {pid} on {disp} (advisory)")
        if os.environ.get("NID_STRICT_SOCKET") == "1":
            raise RuntimeError(f"game pid {pid} holds no X11 socket on {disp}")
    try:
        r = subprocess.run(["xdotool", "getdisplaygeometry"],
                           env=dict(os.environ, DISPLAY=disp),
                           capture_output=True, timeout=XDO_TIMEOUT)
        if r.returncode != 0 or not r.stdout.strip():
            raise RuntimeError(f"display {disp} does not answer (rc={r.returncode})")
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"display {disp} does not answer within {XDO_TIMEOUT}s")
    except OSError:
        return
    if r.returncode != 0:
        raise RuntimeError(f"game pid {pid} holds no X11 socket on {disp}")


def start(n):
    start_ids(list(range(n)))


def _env_of(pid):
    try:
        return Path(f"/proc/{pid}/environ").read_bytes().decode("latin1")
    except OSError:
        return ""


def _proc_starttime(pid):
    """Kernel start time of a pid: /proc/<pid>/stat field 22 (clock ticks since boot), no psutil.

    Field 2 (comm) may contain spaces and parentheses, so parse from the LAST ')' — everything
    after it is whitespace-separated and stable.
    """
    try:
        rest = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except (IndexError, OSError):
        return None
    return int(rest[19]) if len(rest) > 19 else None


def _farm_xvfbs():
    """[(pid, display number, start time)] for every `Xvfb :N ...` process.

    Cmdline only, so an Xvfb that does not name a `:N` display is left alone; the caller decides
    whether N is the farm's. `Xvfb :88 -screen ...` has the display as argv[1].
    """
    out = []
    try:
        procs = list(Path("/proc").iterdir())
    except OSError:
        return out                             # no /proc (not Linux): no farm Xvfb to sweep
    for d in procs:
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if len(argv) < 2 or os.path.basename(argv[0].decode("latin1")) != "Xvfb":
            continue
        disp = argv[1].decode("latin1")
        if not disp.startswith(":") or not disp[1:].split(".")[0].isdigit():
            continue
        out.append((int(d.name), int(disp[1:].split(".")[0]), _proc_starttime(d.name)))
    return out


def clean_farm(fresh=False):
    """Kill only THIS farm's wine processes and clear stale locks.

    Six accumulated `wineserver` processes made every new launch sit at a black window for
    300 s with no error in the log. Matching on the farm path in /proc/<pid>/environ means
    other farms (other workers, other experiments) are never touched.
    """
    farm = str(FARM)
    killed = 0
    # Stale Xvfb in THIS farm's display range: the 2026-12-04 headless launches were a :88 Xvfb
    # started Nov 25 that this farm never started. Kill only an Xvfb in the farm's own range that
    # this process did not spawn and that started before this process — another farm's displays
    # sit outside the range and are never touched.
    mine = _proc_starttime(os.getpid())
    for pid, num, started in _farm_xvfbs():
        if not DISPLAY_BASE <= num < DISPLAY_BASE + FARM_DISPLAY_SPAN:
            continue
        if pid in _OWN_DISPLAYS.values() or f":{num}" in _OWN_DISPLAYS:
            continue
        if mine is None or started is None or started >= mine:
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            continue
        print(f"killed stale Xvfb :{num} pid {pid}")
    # Nidhogg.exe/steam.exe/explorer.exe too: stop() only knows the CURRENT procs.json, so a
    # start/stop cycle leaks the previous instance's game process (measured: 20 leaked after
    # five cycles). Same env-match rule as the wineservers: only this farm, never another.
    for name in ("Nidhogg.exe", "Nidhoggr.exe", "wineserver", "wineserver64",
                 "services.exe", "plugplay.exe", "explorer.exe", "steam.exe"):
        for pid in subprocess.run(["pgrep", "-x", name], capture_output=True,
                                  text=True).stdout.split():
            # exact NIDFARM= entry: a substring match killed the debug farm's game whenever another
            # env var of it (NID_TRACE_DIR) contained this farm's path
            if f"NIDFARM={farm}" in _env_of(pid).split("\0"):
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


def start_ids(ids, fresh=False):
    clean_farm(fresh=fresh)
    (FARM / "inst").mkdir(parents=True, exist_ok=True)   # cp needs the parent to exist
    (FARM / "logs").mkdir(parents=True, exist_ok=True)
    procs = _pids()
    for i in ids:
        disp = f":{DISPLAY_BASE + i}"
        _ensure_display(disp)
        prefix = ensure_instance(i)                      # create-if-missing, one recipe
        if prefix.exists():
            for lock in ("pfx.lock", "pfx/dosdevices/z:"):
                (prefix / lock).unlink(missing_ok=True)
        env = dict(os.environ)
        env.pop("WAYLAND_DISPLAY", None)
        spy = _spy_path()                                   # refuses loudly if it is not there
        if i == ids[0]:
            print(f"  spy to preload: {spy}", flush=True)
        env.update(DISPLAY=disp,
                   STEAM_COMPAT_CLIENT_INSTALL_PATH=str(
                       Path(os.environ.get("NID_STEAM_ROOT") or STEAM)),
                   STEAM_COMPAT_DATA_PATH=str(prefix), SteamAppId="94400",
                   SteamGameId="94400", LD_PRELOAD=str(spy))
        log = open(FARM / f"logs/py_{i}.log", "ab")
        p = subprocess.Popen([str(PROTON), os.environ.get("NID_PROTON_VERB", "waitforexitandrun"), str(GAME)],
                             env=env, stdout=log, stderr=log, start_new_session=True)
        procs[str(i)] = {"wrapper": p.pid, "display": disp}
        print(f"instance {i}: display {disp}, wrapper {p.pid}")
    PROCS.write_text(json.dumps(procs, indent=1))
    time.sleep(20)
    for i in ids:
        pid = _wait_game_pid(i)
        print(f"instance {i}: game pid {pid}", flush=True)
        if pid is None:
            # NO ORPHANS: kill the instance we just started (wrapper, wine, display) before raising,
            # so a failed instance cannot sit on :88 until someone notices.
            wrapper = procs.get(str(i), {}).get("wrapper")
            try:
                stop_id(i)
            except Exception as e:
                print(f"instance {i}: stop_id after a missing game pid failed: {e!r}", flush=True)
            raise GamePidTimeout(
                f"instance {i} on {_display_of(i)}: wrapper {wrapper} ran for "
                f"{os.environ.get('NID_GAME_WAIT', '60')}s and no game pid appeared (killed it)")
        assert_display(pid, _display_of(i))     # refuse to continue on a headless launch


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
    if targets:                                   # caller log: who stops which game (no behaviour change)
        import traceback
        with open(FARM / "stop_id_callers.log", "a") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} stop_id instance {i} "
                    f"pids {targets} caller pid {os.getpid()}\n{''.join(traceback.format_stack())}\n")
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    PROCS.write_text(json.dumps(procs, indent=1))
    time.sleep(2)


_bound_game = None

def bind_game(iid, pid, birth):
    """Pin one entry or rollout process to one game for its entire lifetime."""
    global _bound_game
    if _bound_game is not None or not birth or _proc_starttime(pid) != birth:
        raise RuntimeError('invalid game binding')
    _bound_game = (iid, pid, birth)

def _check_game(iid=None, target=None):
    game, pid, birth = _bound_game
    if ((iid is not None and iid != game) or (target is not None and target != pid)
            or _proc_starttime(pid) != birth):
        raise RuntimeError('wrong game, missing game or replaced game')
    return pid

def _game_pid(i):
    """The wine process for instance i: the Nidhogg.exe whose DISPLAY matches.

    Falls back to the only Nidhogg.exe running when nothing matches the expected display: this
    farm is one game per instance and a probe that cannot find it dies at startup (see
    `_display_of`). Ambiguity is still refused — two games and no registry entry returns None.
    """
    if _bound_game is not None:
        return _check_game(iid=i)
    disp = _display_of(i)
    games = _scan_games()
    for pid, d in games:
        if d == disp:
            return pid
    if not games:
        return None
    if len(games) == 1:
        return games[0][0]
    # Never None while a game exists: during a launch several wine processes are alive and the one
    # that matters is the newest. Returning None here made the spy gate refuse a run whose entry had
    # already succeeded ("no game pid after 30s", 2026-12-04T14:0xZ), and the wake step could not
    # drive a game it could not name.
    print(f"  _game_pid: {len(games)} games, none on {disp}; taking the newest")
    return max(pid for pid, _ in games)


# ---------------------------------------------------------------- input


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


def _scan_games():
    r"""[(pid, DISPLAY value)] for the actual Nidhogg.exe processes, best candidate first.

    A plain substring test names three processes: the proton python wrapper
    (`python3 .../proton waitforexitandrun .../Nidhogg.exe`), wine's steam.exe
    (`c:\windows\system32\steam.exe /home/.../Nidhogg.exe`) and the game itself
    (`Z:\home\...\Nidhogg.exe`). On 2026-12-04T14:1xZ `_game_pid` returned 77644 - the proton
    wrapper - so the spy gate pinged a process without the spy and refused a run whose game
    (79554) was alive and about to map its window. Only comm == Nidhogg.exe or an argv0 that IS
    the exe counts; a comm match outranks a cmdline match; the newest wins otherwise.
    """
    out = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            comm = (d / "comm").read_text().strip()
            cmdline = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
            argv0 = cmdline.split(" ")[0] if cmdline else ""
            if comm == "Nidhogg.exe":
                rank = 0
            elif argv0.endswith("Nidhogg.exe"):
                rank = 1
            else:
                continue
            env = (d / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        disp = next((e.split(b"=", 1)[1].decode() for e in env
                     if e.startswith(b"DISPLAY=")), "")
        out.append((rank, int(d.name), disp))
    out.sort(key=lambda t: (t[0], -t[1]))       # comm match first, then the newest
    return [(pid, disp) for _rank, pid, disp in out]


def _env(i):
    return dict(os.environ, DISPLAY=_display_of(i))


# EVERY xdotool CALL GETS A DEADLINE. Measured 2026-12-03T11:38Z: run 20261203-104839-p4152024 sat
# for 1 h 45 min with no rows because one child, `xdotool search --onlyvisible --name [Nn]idhogg`
# (pid 4159327), never returned - the Python parent was in do_poll on its pipe and the game process
# was alive the whole time. A wedged X server must cost seconds, not the run.
XDO_TIMEOUT = float(os.environ.get("NID_XDO_TIMEOUT", "10.0"))
# 10 s, not 5 (supervisor 2026-12-04T13:40Z): a display that holds the socket and answers nothing
# made every window call block to the deadline, and 5 s was tight enough that a busy server looked
# like a missing window.


def _xdo(args, i, timeout=None, text=False):
    """One xdotool call, or None when it fails or runs past the deadline."""
    if _bound_game is not None:
        _check_game(iid=i)
    try:
        return subprocess.run(["xdotool"] + list(args), env=_env(i), capture_output=True,
                              text=text, timeout=XDO_TIMEOUT if timeout is None else timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None


_WINDOW_CACHE = {}      # i -> (window id, when it was looked up)
_WINDOW_TTL = 30.0
_FOCUS_AT = {}          # i -> when this window was last focused


def window(i):
    """The game's own window id, or None.

    Never `--onlyvisible`: with no window manager on :88 that filter returned NOTHING while
    `search --name "."` listed the mapped `Nidhogg (2026-10-30 18:20)` window (2026-12-04). That
    single flag is why `_focus` had no window to focus, so every key and every wake Return went
    nowhere and the game never became drivable after an entry that had succeeded.
    """
    # ONE LOOKUP, NOT ONE PER KEYSTROKE. Measured 2026-12-04T19:1xZ: `n.key` focuses first, so every
    # press cost `search` + `getwindowname` + `windowfocus` + `key` (~0.3 s), and the episode loop ran
    # at 2.5 samples/s with a 0.12 s hold - about 30% of the presses landed, the policy's fighter
    # moved 0.0 px, and the row was discarded for "no policy signal". The window does not change
    # within a run, so it is cached (30 s, and the cache is dropped when the search finds nothing).
    hit = _WINDOW_CACHE.get(i)
    if hit and time.time() - hit[1] < _WINDOW_TTL:
        return hit[0]
    r = _xdo(["search", "--name", "[Nn]idhogg"], i, text=True)
    if r is None:
        return None
    ids = (r.stdout or "").split()
    if not ids:
        return None
    fallback = ids[0]
    for w in ids:
        nm = _xdo(["getwindowname", w], i, text=True)
        name = (nm.stdout or "").strip() if nm is not None else ""
        if name.startswith("Nidhogg"):
            _WINDOW_CACHE[i] = (w, time.time())
            return w
        if name and "Steam" not in name and name != "Default IME":
            fallback = w
    _WINDOW_CACHE[i] = (fallback, time.time())
    return fallback


_NO_WINDOW_SAID = set()


def _warn_no_window(i):
    """One line, once per instance, when a window step finds nothing.

    Says whether the game still holds its X11 socket: with a socket it is loading; without one it
    never had a display and will never make a window (see assert_display).
    """
    if i in _NO_WINDOW_SAID:
        return
    _NO_WINDOW_SAID.add(i)
    pid, disp = _game_pid(i), _display_of(i)
    held = "holds" if _holds_x11_socket(pid, disp) else "holds no"
    print(f"no window for instance {i}: game pid {pid} {held} X11 socket on {disp}")


def _focus(i, max_age=2.0):
    """Focus the game window, at most once per `max_age` seconds (see the cache note in window())."""
    w = window(i)
    if not w:
        return None
    last = _FOCUS_AT.get(i)
    if last is None or time.time() - last > max_age:
        _xdo(["windowfocus", w], i)
        _FOCUS_AT[i] = time.time()
    return w


def key(i, keysym, hold=0.0):
    """One key press, or keydown+keyup held for `hold` seconds."""
    _focus(i)
    if hold:
        _xdo(["keydown", keysym], i)
        time.sleep(hold)
        _xdo(["keyup", keysym], i)
    else:
        _xdo(["key", "--clearmodifiers", keysym], i)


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
    _xdo(["keydown", keysym], i)


def keyup(i, keysym):
    _xdo(["keyup", keysym], i)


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
        _warn_no_window(i)
        return None
    r = _xdo(["getwindowgeometry", "--shell", w], i, text=True) or _EMPTY
    out = r.stdout or ""
    vals = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    try:
        return (int(vals["X"]), int(vals["Y"]), int(vals["WIDTH"]), int(vals["HEIGHT"]))
    except (KeyError, ValueError):
        return None


def _grab_direct(i, path):
    """Read the game window straight off the display, with no xdotool at all.

    (win_id, (x, y, w, h)) or None. WHY THIS EXISTS: the whole sight path hangs off `window()` ->
    `xdotool search --name "[Nn]idhogg"`. When that search comes back empty the eye gives up even
    though the window is mapped and readable - the critic measured exactly that on this game: python-xlib
    to :88 reads a 640x480 root with the game window 0x1c00001 at (160,149), 320x200, and the tree's own
    detectors see the READY screen (wall 159.5). This route needs no helper binary and no name match, and
    a success here also REPAIRS the window id for every later focus/key call.
    """
    try:
        from Xlib import display as _xdisplay, X
        from PIL import Image
    except Exception:
        return None
    d = None
    try:
        d = _xdisplay.Display(_display_of(i))
        best = None
        for w in d.screen().root.query_tree().children:
            try:
                if w.get_attributes().map_state != X.IsViewable:
                    continue
                g = w.get_geometry()
                try:
                    name = w.get_wm_name() or ""
                except Exception:                           # noqa: BLE001
                    name = ""
                score = (100 if "idhogg" in name.lower() else 0) + \
                        (10 if (g.width, g.height) == (320, 200) else 0)
                if score < 10:
                    continue
                if best is None or score > best[0]:
                    best = (score, w, g, name)
            except Exception:                               # noqa: BLE001
                continue
        if best is None:
            return None
        _, win, g, _name = best
        img = win.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
        Image.frombytes("RGB", (g.width, g.height), img.data, "raw", "BGRX").save(path)
        return (win.id, (g.x, g.y, g.width, g.height))
    except Exception as _e:                                  # noqa: BLE001
        print(f"  grab: direct xlib read failed ({_e!r})")
        return None
    finally:
        if d is not None:
            try:
                d.close()
            except Exception:                               # noqa: BLE001
                pass


def grab(i, path="/tmp/nid_grab.png"):
    """Window screenshot: python-xlib get_image + PIL, with the old routes as fallback.

    The rig had no way to see the screen: ImageMagick is not installed, and ffmpeg x11grab hung
    on :88 and had to be killed twice (2026-12-04). python-xlib reads the window directly, needs
    no window manager, and PIL is already in the venv (13.0.0).
    """
    w = _focus(i)
    if not w:
        # NO WINDOW ID, BUT THE PIXELS MAY BE RIGHT THERE: read them directly, and repair the id so
        # `_focus` and every press work from here on (orchestrator 2026-12-05T00:02Z).
        got = _grab_direct(i, path)
        if got:
            _WINDOW_CACHE[i] = (str(got[0]), time.time())
            _FOCUS_AT.pop(i, None)
            print(f"  grab: _focus found no window; read it directly: win {got[0]} at "
                  f"({got[1][0]},{got[1][1]}) {got[1][2]}x{got[1][3]} (id cached)")
            return path
        _warn_no_window(i)
        return None
    try:
        from Xlib import display as _xdisplay, X
        from PIL import Image
        d = _xdisplay.Display(_display_of(i))
        win = d.create_resource_object("window", int(w))
        g = win.get_geometry()
        img = win.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xFFFFFFFF)
        Image.frombytes("RGB", (g.width, g.height), img.data, "raw", "BGRX").save(path)
        return path
    except Exception as _e:
        print(f"  grab: xlib screenshot failed ({_e!r}), falling back")
        got = _grab_direct(i, path)
        if got:
            print(f"  grab: direct read worked instead: win {got[0]} at ({got[1][0]},{got[1][1]}) "
                  f"{got[1][2]}x{got[1][3]}")
            return path
    global IMPORT
    if IMPORT is None:
        IMPORT = _which("import") or ""
    if IMPORT:
        subprocess.run([IMPORT, "-display", _display_of(i),
                        "-window", w, path], check=True, capture_output=True)
        return path
    geo = _geometry(i)
    if not geo:
        return None
    x, y, ww, hh = geo
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "x11grab",
                    "-video_size", f"{ww}x{hh}", "-i", f"{_display_of(i)}+{x},{y}",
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
    b1 = frame(i, f"/tmp/nid_b1_{i}.png")
    time.sleep(0.35)
    b2 = frame(i, f"/tmp/nid_b2_{i}.png")
    for _ in range(tries):
        key(i, keysym)
        time.sleep(wait)
        if stable_change((b1, b2), frame(i, f"/tmp/nid_b3_{i}.png")) > thresh:
            return True
    return False


def in_menu(i):
    """A menu is on screen: the dialogue box is a big block of near-black pixels."""
    a = frame(i, f"/tmp/nid_menu_{i}.png")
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


def _box(pid, name):
    """Path of an exchange file with game `pid`: the game's own folder in memory, made by its spy.

    With one shared /tmp every key press and memory read of every game queued on one folder lock (60 games:
    7-12 steps per second instead of 15, Freja 2026-12-22), and fixed names such as /tmp/id_rec.bin were
    shared between games. Games started with an older spy have no folder and keep using /tmp."""
    own = f"/dev/shm/nid-{os.getuid()}/{pid}"
    return Path(own if os.path.isdir(own) else "/tmp", name)


def _boxed(pid, path):
    """(path to use, whether it is ours to delete). Only plain /tmp/<name> paths move."""
    p = Path(path)
    q = _box(pid, p.name) if str(p.parent) == "/tmp" else p
    return q, q != p


def _send(pid, text):
    """Post command(s) to the spy ATOMICALLY.

    Writing straight into /tmp/nid_cmd_<pid> creates the file empty and fills it after, so a
    spy poll can claim and dispatch a half-written command — measured as 4.5% lost pings at a
    2 ms poll (the 50 ms poll only made it 25x rarer). Write a private file, then rename it
    into place: rename is atomic, so the spy sees either nothing or the whole thing.
    """
    global _tmp_seq
    if _bound_game is not None:
        _check_game(target=pid)
    _tmp_seq += 1
    tmp = _box(pid, f"nid_cmd_{pid}.{os.getpid()}.{_tmp_seq}")
    tmp.write_text(text if text.endswith("\n") else text + "\n")
    os.replace(tmp, tmp.with_name(f"nid_cmd_{pid}"))


def _wait_idle(pid, timeout):
    """Wait until the spy has BOTH claimed the command and finished executing it.

    The cmd file disappears at claim time (rename), so waiting on it alone reports "done"
    while a 30 MB dump is still being written — that reads back a truncated file. The spy
    deletes <cmd>.done only after the whole batch has run, so wait for both.
    """
    cmd = _box(pid, f"nid_cmd_{pid}")
    done = cmd.with_name(f"nid_cmd_{pid}.done")
    t0 = time.time()
    while (cmd.exists() or done.exists()) and time.time() - t0 < timeout:
        time.sleep(0.0002)
    return not (cmd.exists() or done.exists())


def memory(pid, addr, size, path="/tmp/nid_dump.bin"):
    """Ask the in-process spy for a byte range (it reads its own memory)."""
    out, ours = _boxed(pid, path)
    out.unlink(missing_ok=True)
    _send(pid, f"dump {addr:x} {size:x} {out}")
    if not _wait_idle(pid, 10):        # a 112 MB dump takes ~0.2 s idle, more under load
        return None
    return _take(out, ours)


def _take(path, delete):
    if not path.exists():
        return None
    raw = path.read_bytes()
    if delete:
        path.unlink(missing_ok=True)   # the folder is in memory: do not let dumps pile up
    return raw


def memory_many(pid, requests, timeout=15.0):
    """Read several ranges in ONE spy round trip.

    The spy drains every queued line in a single pass, so queueing N requests costs one poll
    interval and then pure copy time — batching is free (measured: 3 requests == 1 request).
    """
    lines = []
    boxes = [_boxed(pid, path) for _, _, path in requests]
    for (addr, size, _), (cmd_out, _) in zip(requests, boxes):
        cmd_out.unlink(missing_ok=True)
        lines.append(f"dump {addr:x} {size:x} {cmd_out}")
    _send(pid, "\n".join(lines))
    if not _wait_idle(pid, timeout):
        return [None] * len(requests)
    return [_take(p, ours) for p, ours in boxes]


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


class _Empty:
    returncode = 1
    stdout = ""
    stderr = ""


_EMPTY = _Empty()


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
        raw = _box(pid, f"nid_state_{pid}").read_bytes()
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
    res = _box(pid, f"nid_res_{pid}")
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
            _warn_no_window(int(sys.argv[2]))
    elif cmd == "fps":
        print(f"{fps(int(sys.argv[2])):.1f}")
    elif cmd == "ping":
        print(ping(_game_pid(int(sys.argv[2]))))
    else:
        print(__doc__)
