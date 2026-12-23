"""Close game windows of finished runs on Freja. Usage (on freja, after `. ~/nf-p/freja-env.sh`):
  python3 -m tools.freja_close GAME [GAME ...]        shows what would be closed
  python3 -m tools.freja_close --yes GAME [GAME ...]  closes it
Refuses a game that a training run still uses. Records, clips and the game's files stay."""
import os
import signal
import sys
import time
from pathlib import Path

import nidlinux as n
from tools import v11_watch


def processes(iid):
    """Our processes that belong to display :88+iid, with their start times."""
    display, found = f':{88+iid}', {}
    for d in Path('/proc').iterdir():
        try:
            if not d.name.isdigit() or d.stat().st_uid != os.getuid():
                continue
            env = dict(x.split('=', 1) for x in (d/'environ').read_bytes().decode(errors='replace').split('\0') if '=' in x)
            args = (d/'cmdline').read_bytes().decode(errors='replace').split('\0')
        except OSError:
            continue
        wine = env.get('DISPLAY') == display and Path(env.get('WINEPREFIX') or env.get('STEAM_COMPAT_DATA_PATH', '')) in (
            n.FARM/'inst'/str(iid), n.FARM/'inst'/str(iid)/'pfx')
        screen = display in args and any(Path(a).name == 'Xvfb' for a in args)
        if wine or screen:
            if (born := n._proc_starttime(int(d.name))):
                found[int(d.name)] = (born, args[0][-60:])
    return found


def main():
    yes = '--yes' in sys.argv
    for iid in map(int, [a for a in sys.argv[1:] if a != '--yes']):
        if not (n.FARM/'inst'/str(iid)).is_dir():  # not one of our games, so its display may be somebody else's
            raise SystemExit(f'{iid}: no such game')
        results = n.FARM/'results'
        with v11_watch.exclusive(results/f'.game-{iid}.lock'), v11_watch.exclusive(results/f'.actor-{iid}.lock'):
            for sig in (signal.SIGTERM, signal.SIGKILL):
                left = processes(iid)
                if not yes:
                    print(iid, left); break
                for pid, (born, _) in left.items():
                    if n._proc_starttime(pid) == born:
                        try:
                            os.kill(pid, sig)
                        except ProcessLookupError:
                            pass
                time.sleep(2)
            else:
                if left := processes(iid):
                    print(iid, f'STILL OPEN {left}', flush=True); continue
                Path(f'/tmp/.X{88+iid}-lock').unlink(missing_ok=True)
                Path(f'/tmp/.X11-unix/X{88+iid}').unlink(missing_ok=True)
                print(iid, 'closed', flush=True)


if __name__ == '__main__':
    main()
