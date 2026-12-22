"""CPU-only launch of isolated Wine games or a pair of rollout workers on artemis."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, ExitStack
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import subprocess
import time

from tools import baseline_runs, v11_watch

_worker_locks = ExitStack()
import nidlinux as n

# Instance 0 is the existing windowed game. Never use start_ids: it cleans the entire farm.
GAMES = [{40,41,43,45,46,50,51,52,55,56}, {16,17,19,22,24,25,26,28},
         {30,33,34,35,38,42,47,48}, {49,53,57,59,61,62,63,68},
         {71,72,73,74,75,77,83,84}, {91,92,93,94,95,97,102,103},
         {109,110,111,112,114,115,118,119}, {123,124,125,126,127,129,131,132}]
DISPLAYS = [{65,66,67,69,70,76,78,79,80,86,89,90}, {133}, {134}, {135}, {136}, {137}, {138}, {139}]
ACTORS = [{141,142}, {143,144}, {145,146}, {148,149}, {150,152}, {153,154}, {155,156}, {157,158}]
LEARNERS = [{162,163,164}, {165,166,167}, {169,170,171}, {172,173,177}]

# Freja (384 CPUs, user-level proot install) has no pre-existing windowed game 0, so all eight games
# are booted here. Its CPU sets are chosen once from the idlest CPUs and frozen in a layout file,
# so boot, enter and train agree. Wine keeps a game inside CPUs 0-63 (one Windows processor group):
# on 2026-12-22 games pinned above 63 came up on 0-63 or on the single CPU below 64 and failed
# `verified`. So games get 6 CPUs each from 0-63 (T1 held 15 Hz with 5); display, actor and learner
# CPUs may come from anywhere.
FREJA = os.uname().nodename.split('.')[0] == 'freja'
FREJA_LAYOUT = Path.home()/'nf-p/pau86/freja-layout.json'
FREJA_GAME_CPUS = 6


def freja_layout(idle_cpus):
    cpus = list(idle_cpus)
    if len(set(cpus)) != len(cpus):
        raise RuntimeError('duplicate CPUs in the Freja layout')
    low = [c for c in cpus if c < 64]
    if len(low) < 8*FREJA_GAME_CPUS:
        raise RuntimeError('not enough idle CPUs below 64 for eight games')
    games = [sorted(low[i*FREJA_GAME_CPUS:(i+1)*FREJA_GAME_CPUS]) for i in range(8)]
    used = {c for g in games for c in g}
    rest = iter([c for c in cpus if c not in used])
    try:
        grab = lambda k: sorted(next(rest) for _ in range(k))
        displays = [grab(1) for _ in range(8)]
        actors = [grab(2) for _ in range(8)]
        learners = [grab(3) for _ in range(4)]
    except (StopIteration, RuntimeError):
        raise RuntimeError('not enough idle CPUs for the Freja layout') from None
    return dict(games=games, displays=displays, actors=actors, learners=learners)


FREJA_EXTRA_GAME_CPUS = 3  # measured 1.8 CPUs per game on Freja with 8 games (2026-12-22 21:38 UTC)


def freja_extend(layout, idle_cpus, iids, learners, share=False):
    """Add games `iids` and learners to a frozen layout without touching existing entries.

    Extra games may sit above CPU 63: `boot` re-pins them after Wine has started.
    `share` puts a game's display and actor on one CPU (together they use under 0.2 CPU)."""
    out = {k: [list(c) for c in layout[k]] for k in ('games', 'displays', 'actors', 'learners')}
    for k, size in (('games', 64), ('displays', 64), ('actors', 64), ('learners', 32)):
        out[k] += [[] for _ in range(size - len(out[k]))]
    used = {c for k in out for g in out[k] for c in g}
    rest = iter([c for c in dict.fromkeys(idle_cpus) if c not in used])
    try:
        grab = lambda k: sorted(next(rest) for _ in range(k))
        for i in iids:
            if out['games'][i]:
                raise RuntimeError(f'game {i} already has CPUs')
            out['games'][i] = grab(FREJA_EXTRA_GAME_CPUS)
            out['displays'][i] = grab(1)
            out['actors'][i] = list(out['displays'][i]) if share else grab(1)
        for j in learners:
            if out['learners'][j]:
                raise RuntimeError(f'learner {j} already has CPUs')
            out['learners'][j] = grab(2)
    except StopIteration:
        raise RuntimeError('not enough idle CPUs to extend the Freja layout') from None
    return out


if FREJA and FREJA_LAYOUT.exists():
    import json
    _layout = json.loads(FREJA_LAYOUT.read_text())
    GAMES, DISPLAYS, ACTORS, LEARNERS = ([set(c) for c in _layout[k]]
                                         for k in ('games', 'displays', 'actors', 'learners'))


def cpu_only():
    expected = dict(CUDA_VISIBLE_DEVICES='', NVIDIA_VISIBLE_DEVICES='none', LIBGL_ALWAYS_SOFTWARE='1',
                    OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1', NID_DISPLAY_BASE='88')
    if any(os.getenv(k) != v for k, v in expected.items()) or n.FARM != Path.home()/'nf-p/pau86':
        raise RuntimeError('wrong CPU or farm environment')
    if FREJA and not FREJA_LAYOUT.exists():
        raise RuntimeError('Freja needs its frozen CPU layout first: run tools/freja_start.sh')


def pin(cpus):
    os.sched_setaffinity(0, cpus)
    if os.sched_getaffinity(0) != cpus:
        raise RuntimeError('CPU assignment mismatch')


def verified(iid):
    display = f':{88+iid}'
    games = [pid for pid, d in n._scan_games() if d == display]
    if len(games) != 1 or n._display_of(iid) != display:
        raise RuntimeError(f'{display}: missing or duplicate game')
    pid = games[0]
    birth = n._proc_starttime(pid)
    env = dict(s.split('=', 1) for s in n._env_of(pid).split('\0') if '=' in s)
    if (not birth or env.get('DISPLAY') != display or env.get('CUDA_VISIBLE_DEVICES') != ''
            or env.get('LIBGL_ALWAYS_SOFTWARE') != '1' or os.sched_getaffinity(pid) != GAMES[iid]
            or Path(env.get('WINEPREFIX', '')) != n.FARM/'inst'/str(iid)/'pfx'):
        raise RuntimeError(f'{display}: wrong game ownership, prefix or CPU set')
    return pid, birth


def fresh(iid):
    display = f':{88+iid}'
    prefix = n.FARM/'inst'/str(iid)
    if (iid not in (range(64) if FREJA else range(1, 8)) or n._display_of(iid) != display or os.path.lexists(prefix)
            or any(d == display for _, d in n._scan_games()) or Path(f'/tmp/.X{88+iid}-lock').exists()
            or Path(f'/tmp/.X11-unix/X{88+iid}').exists()):
        raise RuntimeError(f'not a fresh game: {iid}')
    return prefix


def boot(iid):
    prefix = fresh(iid)
    display = f':{88+iid}'
    spy = n._spy_path()
    prefs = Path('pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/prefs.ini')
    subprocess.run(['cp', '-a', '--reflink=auto', '-T', n.FARM/'template', prefix], check=True)
    # Only touch the new copy. The template and game 0 remain unchanged.
    (prefix/'pfx/dosdevices/z:').unlink(missing_ok=True)
    (prefix/prefs).unlink()
    shutil.copy2(n.FARM/'windowed-prefs.ini' if FREJA else n.FARM/'inst/0'/prefs, prefix/prefs)
    pin(DISPLAYS[iid])
    n._ensure_display(display)
    if display not in n._OWN_DISPLAYS or not Path(f'/tmp/.X11-unix/X{88+iid}').exists():
        raise RuntimeError('display not started by this launcher')
    pin(GAMES[iid])
    env = dict(os.environ, DISPLAY=display, STEAM_COMPAT_CLIENT_INSTALL_PATH=os.environ['NID_STEAM_ROOT'],
               STEAM_COMPAT_DATA_PATH=str(prefix), SteamAppId='94400', SteamGameId='94400', LD_PRELOAD=str(spy))
    if FREJA:
        env['LP_NUM_THREADS'] = str(len(GAMES[iid]))  # Mesa starts 32 drawing threads by default.
    env.pop('WAYLAND_DISPLAY', None)
    with (n.FARM/'logs'/f'py_{iid}.log').open('ab') as log:
        wrapper = subprocess.Popen([n.PROTON, 'waitforexitandrun', n.GAME], env=env, stdout=log,
                                   stderr=log, start_new_session=True)
    print('BOOT', iid, display, 'wrapper', wrapper.pid, flush=True)
    for _ in range(120):
        if wrapper.poll() is not None:
            raise RuntimeError(f'game wrapper exited: {wrapper.returncode}')
        if any(d == display for _, d in n._scan_games()) and n._geometry(iid):
            if FREJA:
                repin(iid)
            return
        time.sleep(2)
    raise RuntimeError('game did not open a window')


def repin(iid):
    """Wine confines a game to CPUs 0-63; move every thread of the game onto its own CPU set."""
    display = f':{88+iid}'
    games = [pid for pid, d in n._scan_games() if d == display]
    if len(games) != 1:
        raise RuntimeError(f'{display}: missing or duplicate game')
    for task in Path(f'/proc/{games[0]}/task').iterdir():
        try:
            os.sched_setaffinity(int(task.name), GAMES[iid])
        except ProcessLookupError:
            pass  # a thread that ended meanwhile
    if os.sched_getaffinity(games[0]) != GAMES[iid]:
        raise RuntimeError(f'{display}: could not move the game to its CPU set')


def bind(iid, identity):
    # nidstate loads a separate copy of the input module by path. Pin both.
    import nidstate
    n.bind_game(iid, *identity)
    if nidstate.n.bind_game is not n.bind_game:
        nidstate.n.bind_game(iid, *identity)


def enter(iid):
    import nidstate
    pin(GAMES[iid])
    identity = verified(iid)
    bind(iid, identity)
    if not nidstate.enter_match_v2(iid) or identity != verified(iid):
        raise RuntimeError(f'game {iid} did not enter a verified match')
    print('READY', iid, identity, n._geometry(iid), flush=True)


@contextmanager
def reserve(root, option, start, width=2):
    name = baseline_runs.folder(option, start, width)
    out = root/name
    with ExitStack() as stack:
        stack.enter_context(v11_watch.exclusive(root/f'.{name}.lock'))
        for iid in baseline_runs.settings(option, start, width)['instances']:
            stack.enter_context(v11_watch.exclusive(root/f'.game-{iid}.lock'))
            with v11_watch.exclusive(root/f'.actor-{iid}.lock'):
                pass  # An orphaned worker can still own this lock if its parent died.
        if (out/'s3_failure.json').exists():
            raise RuntimeError('previous failure needs review before restart')
        yield out


def init_actor(iid, identity, cancel):
    v11_watch.cancel = cancel
    # nidstate reads this on import. Each game keeps its own screenshots when an actor re-enters a match.
    os.environ['NIDART'] = str(n.FARM/'art'/str(iid))
    Path(os.environ['NIDART']).mkdir(parents=True, exist_ok=True)
    bind(iid, identity)
    cpu_only()
    _worker_locks.enter_context(v11_watch.exclusive(n.FARM/'results'/f'.actor-{iid}.lock'))
    pin(ACTORS[iid])
    if verified(iid) != identity:
        raise RuntimeError('game changed during worker startup')
    print('ACTOR', iid, os.getpid(), identity, flush=True)


def checked_config(cfg):
    from league import metrics
    # Pin the 20 source hashes replayed against the five labelled recordings.
    # 207a9e... = the five-clip check (0c6526c). b815d3... = the same sources with only the run identities
    # widened to 16 random starts and games 0-63 (baseline_runs.py, game_actor.py range check).
    # da6afb... = any even number of games per run, and re-entry from the title screen after two failed resets.
    # Observations, rewards, positions, combat and the learner are byte-identical in all three.
    if metrics.canonical_hash(cfg['code_sha256']) not in ('207a9efdb9e29de75e7e7eaa948897a1295ec569618dbfc7473930fd9f3506cb',
                                                          'b815d3d1cc2f9ebfe44abcc6e182875ea806e7e06e4f84f0b77f2d8b19d51f4d',
                                                          'da6afb4beb5be743217dc4f14a4b7690661e368c7620b047f40b6994cbd5f1a1'):
        raise RuntimeError('training sources differ from the five-clip check')
    marked = dict(cfg, valid=True, check_commit='9320d30fb75abbf1a3223e8bd0a163ce2894f2db')
    marked.pop('config_hash')
    marked['config_hash'] = metrics.canonical_hash(marked)
    return marked


def train(option, start, commit, width=2):
    from tools.paired_train import Paired

    class CheckedRun(Paired):
        def _config(self, *args):
            return checked_config(super()._config(*args))

    ids = baseline_runs.settings(option, start, width)['instances']
    pin(LEARNERS[ids[0]//2])
    with reserve(n.FARM/'results', option, start, width) as out, ExitStack() as stack:
        workers = {}
        ctx = mp.get_context('spawn')
        cancel = ctx.Event()
        for iid in ids:
            pool = ProcessPoolExecutor(max_workers=1, mp_context=ctx,
                                       initializer=init_actor, initargs=(iid, verified(iid), cancel))
            workers[iid] = stack.enter_context(pool)
        stack.callback(cancel.set)  # Wake retrying actors before waiting for shutdown.
        runner = CheckedRun(str(out), option, start, workers, width=width, git_commit=commit)
        print('TRAIN', os.getpid(), out, runner.valid_n, runner.cfg['config_hash'], flush=True)
        result = runner.run()
        print('DONE', out, result['valid_training_matches'], flush=True)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('boot', 'enter'):
        commands.add_parser(command).add_argument('iid', type=int, choices=range(64) if FREJA else range(1, 8))
    run = commands.add_parser('train')
    run.add_argument('option', choices=baseline_runs.OPTIONS)
    run.add_argument('start', type=int, choices=range(baseline_runs.STARTS) if FREJA else (0, 1))
    run.add_argument('commit')
    run.add_argument('--games', type=int, default=2, help='games that play at the same time for this learner')
    args = parser.parse_args()
    cpu_only()
    if args.command == 'train':
        train(args.option, args.start, args.commit, args.games)
        return
    if Path(os.environ['NIDART']) != n.FARM/'art'/str(args.iid):
        raise RuntimeError('game needs its own screenshot directory')
    with v11_watch.exclusive(n.FARM/'results'/f'.game-{args.iid}.lock'), \
            v11_watch.exclusive(n.FARM/'results'/f'.actor-{args.iid}.lock'):
        if args.command == 'boot':
            boot(args.iid)
        else:
            enter(args.iid)


if __name__ == '__main__':
    main()
