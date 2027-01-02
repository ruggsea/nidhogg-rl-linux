"""CPU-only launch of isolated Wine games or a pair of rollout workers on artemis."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, ExitStack
import multiprocessing as mp
import os
from pathlib import Path
import re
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
    for k, size in (('games', baseline_runs.GAME_IDS), ('displays', baseline_runs.GAME_IDS),
                    ('actors', baseline_runs.GAME_IDS), ('learners', baseline_runs.GAME_IDS//2)):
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


def freja_release(layout, open_games):
    """Free the CPUs of games that are closed. A learner goes with the first game of its run."""
    out = {k: [list(c) if i in open_games else [] for i, c in enumerate(layout[k])] for k in ('games', 'displays', 'actors')}
    out['learners'] = [list(c) if {2*j, 2*j+1} & set(open_games) else [] for j, c in enumerate(layout['learners'])]
    return out


def cpu_topology():
    """{cpu: (number of its core, number of its block of cores with a shared L3 cache)}"""
    out = {}
    for c in os.sched_getaffinity(0):
        d = Path(f'/sys/devices/system/cpu/cpu{c}')
        first = lambda f: int((d/f).read_text().replace('-', ',').split(',')[0])
        out[c] = first('topology/thread_siblings_list'), first('cache/index3/shared_cpu_list')
    return out


def core_pairs(topology, used, idle, spare=4):
    """Free CPUs for `freja_groups`: 4 at a time, two whole cores of one L3 block, the idlest first; then a list of the
    CPUs left over, for learners. The `spare` busiest pairs stay free for other people. On 2026-12-23 games with two cores
    in different blocks drew about 54 pictures per second, in the same block 59-60."""
    cores, blocks = {}, {}
    for c, (core, _) in topology.items():
        cores.setdefault(core, []).append(c)
    for core, cpus in sorted(cores.items()):
        if not used & set(cpus):
            blocks.setdefault(topology[cpus[0]][1], []).append(sorted(cpus))
    pairs, rest = [], []
    for free in blocks.values():
        pairs += [free[i] + free[i+1] for i in range(0, len(free) - 1, 2)]
        rest += free[-1] if len(free) % 2 else []
    pairs.sort(key=lambda p: min(idle[c] for c in p), reverse=True)
    if spare:
        pairs, busy = pairs[:-spare], pairs[-spare:]
        rest += [c for p in busy for c in p]
    return pairs, sorted(rest, key=lambda c: idle[c], reverse=True)


def freja_groups(layout, idle_cpus, games, learners, size=1, per=4):
    """Add many games: `size` neighbouring games share one set of CPUs, `per` for each game. Give the idle CPUs as pairs
    of one core: a game then has 2 whole cores for itself. On 2026-12-23 games in groups of 8 drew 13-47 pictures per second
    with 2 CPUs per game and about 55 with 3; with 2 or more cores of their own they draw 60. Each learner gets one CPU of its own. Existing entries are not changed or used."""
    out = freja_extend(layout, idle_cpus, [], [])
    if any(out['games'][i] for i in games) or any(out['learners'][j] for j in learners):
        raise RuntimeError('a game or learner already has CPUs')
    used = {c for k in out for g in out[k] for c in g}
    free = [c for c in dict.fromkeys(idle_cpus) if c not in used]
    for j in learners:
        out['learners'][j] = [free.pop()] if free else []
    groups = [games[i:i+size] for i in range(0, len(games), size)]
    if len(free) < per*len(games):
        raise RuntimeError(f'{len(free)} CPUs are not enough for {len(games)} games')
    for k, group in enumerate(groups):
        cpus = sorted(free[per*size*k:per*size*k + per*len(group)])
        for i in group:
            out['games'][i], out['displays'][i], out['actors'][i] = list(cpus), list(cpus), list(cpus)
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
        raise RuntimeError(f'{display}: {"duplicate" if len(games) > 1 else "missing"} game')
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
    if (iid not in (range(baseline_runs.GAME_IDS) if FREJA else range(1, 8)) or n._display_of(iid) != display or os.path.lexists(prefix)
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
        # Mesa starts 32 drawing threads by default. On whole free cores 1 / 2 / 3 / 6 threads gave 54 / 60 / 60 / 60 pictures
        # per second for 1.1 / 1.9 / 2.4 / 2.6 CPUs (2026-12-23 21:47 UTC). But with 2 threads the games got slower with age
        # (59 when new, 51-56 after 40 minutes of play); games with 3 or more still drew 60 after 22 hours.
        env['LP_NUM_THREADS'] = '3'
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


TAG_RE = re.compile(r'^-[a-z0-9][a-z0-9-]*$')


@contextmanager
def reserve(root, option, start, width=2, geometry_obs=False, tag=''):
    # tag is a literal directory-name suffix (e.g. '-utd025') keeping a re-run's results
    # dir distinct from the archived one; it must be a simple slug, never a path.
    if tag and not TAG_RE.match(tag):
        raise ValueError(f'invalid results-dir tag: {tag!r}')
    name = baseline_runs.folder(option, start, width) + ('-geom' if geometry_obs else '') + tag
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
    # The 29-D geometry path is not replay-verified against the five labelled recordings yet.
    # It must be able to train, but never marked valid for the dashboard.
    if cfg.get('geometry_obs'):
        marked = dict(cfg, valid=False)
        marked.pop('config_hash', None)
        marked.pop('check_commit', None)
        marked['config_hash'] = metrics.canonical_hash(marked)
        return marked
    # Pin the 20 source hashes replayed against the five labelled recordings.
    # 207a9e... = the five-clip check (0c6526c). b815d3... = the same sources with only the run identities
    # widened to 16 random starts and games 0-63 (baseline_runs.py, game_actor.py range check).
    # da6afb... = any even number of games per run, and re-entry from the title screen after two failed resets.
    # 7b32c9... = games 0-191 and all keys released before a match (baseline_runs.py, game_actor.py). d63674... = that plus stream_train.py,
    # which changes when matches are learned from and against whom, also learns from a copy's side of a match,
    # and can add a forward reward and hold a move for several steps (both after or around the match code, not in it).
    # Observations, rewards of the game code, positions, combat and the learner are byte-identical in all six.
    # 6ac74e... / 16a5a7... = adds option selfplay-forward (games 192-271, GAME_IDS=272) and lets stream_train run copies + both_sides for it.
    # c9a3f48a... / b6c20be4... / 26852522... = fork tree 94ad43e (adds the sword obs option selfplay-forward-sword / selfplay-best-long-sword).
    # 77dfc74c... / bb74158f... / 8b5ed17b... = fork tree fc4ec63 (adds the T_max fix; the five-clip check re-run green at that commit).
    if metrics.canonical_hash(cfg['code_sha256']) not in ('207a9efdb9e29de75e7e7eaa948897a1295ec569618dbfc7473930fd9f3506cb',
                                                          'b815d3d1cc2f9ebfe44abcc6e182875ea806e7e06e4f84f0b77f2d8b19d51f4d',
                                                          'da6afb4beb5be743217dc4f14a4b7690661e368c7620b047f40b6994cbd5f1a1',
                                                          '7b32c969ea53349000cef9d96d522bd09c3073832461fa8eeda4107dc83e77b4',
                                                          'd63674620271b1fc6ee2c643746106630f3676d76e2e3a1ca64280c771eede43',
                                                          '6ac74eba09fa4d3a1397e484af18ebd436cddc7670d2925b147fc737c14234af',
                                                          '16a5a7f8c185566b828f38329b88e28f5909e7937d8d9cc1ba3fefccd9336000',
                                                          '46a719cc8557ec39e96e64114db79ea6d80e78d8fd52e7f43096bb96e68cfac4',
                                                          'a72628e3c510e9cb6ff164bc2ee72cbd7d46879946d129bdaaa5886f58b90228',
                                                          '8a382bfc5e55a43b2eaac89d25ed8c7d19b817ed05dbbed0db828abe787abd49',
                                                          '4ed57afe04c235c6a375670157da2604dfe5869a53b28c26e7aaf92ed9db404a',
                                                          '963030f277036d2b37319ec6466fe65ed47940da5b787d3ae1dcbd093e8e3a50',
                                                          '7d2a01346e70fbfcb980ae3c550e32751d0197aedce03162e98bb756db17d37f',
                                                          '973e79a8a42fad804c09794490f31cbfc687c56ec6517a24b1efe37cf687cb11',
                                                          '467e9a20beadff5d33ed1a4e28c637cb5597523b9b25f73a6a9cf37057ec0591',
                                                          'd23d1a9568920014a5e07a7360a3061e15e7e435526559834bc362db9e11a446',
                                                          '1555aa6ae1dbce62f6119d512a887f2fddbbe7da581b28b8f7ffbc178067e508',
                                                          '7fe1c0ebee49075b0da698edf4a9f6aca89047fe79612f55ab0f4b1baefb10d4',
                                                          'd861651e35f97842ad6e982e459d369d37a878e2363e65b3fa1cd097a498365b',
                                                          '5e30e4a9f5af16d0e39088dd961818ea938fa11fd301ea64b3e7fc52a3471a22',
                                                          'b8068bc6b0ab19b66031ad781b709be8d95fd5b9f85d8926f9124db3e892b5a3',
                                                          '9e4b600582d2c5443de917cb98b3fe9ba60d8a2b7b9853099a949e2c6d1a9f2d',
                                                          'c17eb4db1b7c7463f41821ac9b774b2a8387c1682fa6754618d59c9f3dc0b3ef',  # paired (base-death) path after sword_obs commit
                                                          'ea27b388d3d0fed9f5f1a90c60dd34773a8a9ea568ff3624c32ed761f0d1294b',  # stream (selfplay-forward etc.) after sword_obs commit
                                                          '8248e89027aa48727c3f6cbeafdc3c33674d4d0e2f3b00d68c82a74f4af0c76e',  # stream with 25-D sword obs (option selfplay-forward-sword)
                                                          'a45bf1f9a1f16d37faa68a51851182a7ce0accb174e858953999f04cd6f0cd8f',  # same, with the 9b9f0d7 opponent-checkpoint expansion fix
                                                          '7f4f43f99905cd27d4467135fa7267c0b34ea2831f89616e0f3a11f1d2e23bcf',  # stream (selfplay-forward etc.), same fix
                                                          '77e9b40c1b522657923e3459391da74f9c20d0266f31c3e034f2275461e04a90',  # paired, same fix
                                                          '740127d702aed759b5ba1929e23fe86800e3d8fb4fa66ac10379a340b90dfac1',  # stream with 25-D sword obs, after the side() recorded-type fix (cb2d244)
                                                          'bf4b7f89b8a55db594169181e0d887414ae0ebaf80e4ffd8a95a99e04755b025',  # stream non-sword, same fix
                                                          # Fork sources after the 29-D anchored-load fix (ea0cd9b, anchor load now passes
                                                          # geometry_obs): behavior-neutral for the 25-D path, reader unchanged, five-clip
                                                          # check re-run green offline against the spare recordings (7 sequences, 582 frames,
                                                          # 20 samples, 6 standing guard checks).
                                                          'c3febe72b76dfa42844bfb656d24198cc90d12e8646638d3f420d5ce820f6e2d',  # paired (base-death), fork tree
                                                          '4b1b3fbb0313dccab06667c4a55a8ab66c649a9ab91906aa72c9c61c1aef4c07',  # stream non-sword, fork tree
                                                          '721915cca3f5c662eaca8a27977cba861b833c69ba814958e53dd5d52711fe1a',  # stream 25-D sword, fork tree ea0cd9b
                          # The same tree at the fork commit 14611ac (29-D geometry replay: room_id passed
                          # through side(), geometry code_sha256 slash fix): both changes are geometry-only,
                          # behavior-neutral for the non-geometry path; the five-clip check was re-run green
                          # offline at that commit (7 sequences, 582 frames, 20 samples, 6 standing checks).
                          '2c69e78c400ef4181b067650d83537aa111584aaa1b4cf91d22ee4fbf291fe2e',  # paired (base-death), fork tree 14611ac
                          '2a6f4be5ac54d29933a2b84e7c5b6fd29394d17627593311a73dcccf3247d887',  # stream non-sword, fork tree 14611ac
                          '57e6a31a04d407705d4c29d2b2fd113a3c6192c016396406429975fee86572c2',  # stream 25-D sword, fork tree 14611ac
                          # Stream tree with selfplay-best-long-sword (180 s matches, best-copy gate, win_speed bonus):
                          # behavior-neutral for the reader, the five-clip check was re-run green offline at that commit
                          # (7 sequences, 582 frames, 20 samples, 6 standing guard checks).
                          'c9a3f48a4faa80fe89c6c1999e9518d0f2dd6e284761b5661630de70579f8b24',  # stream 25-D sword, fork tree 94ad43e
                          'b6c20be4673562d777b1540b90368cd23a077dad7db309d5355a3cb0b7dbd737',  # stream non-sword, fork tree 94ad43e
                          '26852522d52152b6e91deb09219bbbf551bf33e73359f55efb78af2b0c759653',  # paired (base-death), fork tree 94ad43e
                          # Same reader hashes as fc4ec63: the T_max fix (game_actor passes the configured
                          # t_max to run_match; stream_train _record_test validates against the configured
                          # limit). sword_obs.py is byte-identical; the five-clip check was re-run green
                          # offline at that commit (7 sequences, 582 frames, 20 samples, 6 standing checks).
                          '77dfc74c49c5ae3536e1f7fb82049aeb39d2293508ac2f8be2df91133c07e3b3',  # stream 25-D sword, fork tree fc4ec63
                          'bb74158f5e8dbabfa8589f528ddaa2fa5425a02588a5d94520261929fc909568',  # stream non-sword, fork tree fc4ec63
                          '8b5ed17bde0ef96e54040d6e225ec495c60ba949bb57eac1603b089518135334',  # paired (base-death), fork tree fc4ec63
                          # The same tree with the clip capture buffer sized from the configured match length
                          # (623ce35). sword_obs.py and all other reader-relevant files are byte-identical;
                          # the five-clip check was re-run green offline at 623ce35 (7 sequences, 582 frames,
                          # 20 recorded samples, 6 standing guard checks).
                          '403f63e42351b5e0cbdf4bc9686d730e428da398638925b1c7d5a633d5841ade',  # stream 25-D sword, fork tree 623ce35
                          'fd3513b236422fe63c34fb3b52559cb60ce220c0ab59d0aa03e7cf6802d5e861',  # stream non-sword, fork tree 623ce35
                          'a5a8e6a68f42dc563b7b53adf6dcf31e888eac6f5dda97850f65e758bf3dd86b',  # paired (base-death), fork tree 623ce35
                          # The same tree with the sword reward tweak (f51a926): stronger forward (1.0 -> 4.0),
                          # win (5.0 -> 20.0) and timeout penalty (-1.0 -> -3.0), lower kill reward (0.05 -> 0.02)
                          # and a bigger win-speed bonus (1.0 -> 4.0). sword_obs.py and all reader-relevant files
                          # are byte-identical; the five-clip check was re-run green offline at f51a926
                          # (7 sequences, 582 frames, 20 recorded samples, 6 standing guard checks).
                          'd4dbdcab63aa82331196a8fc83ceffdd9b044a68833bcc265f8bcb06513d0f6b',  # stream 25-D sword, fork tree f51a926
                          '25b3063c614ca87f50948378dfc72c956800cc508bc85a3e6cffec01dac73555',  # stream non-sword, fork tree f51a926
                          'b5b9ba76009ef72cbcb249a32ca7f3340e403dd0c71d39a241705139229fa137',  # paired (base-death), fork tree f51a926
                          # The same tree with the selfplay-best-long-sword-rdeath option added (459b5c9):
                          # a new stream option that applies a death penalty (r_death=-0.5). Only the option
                          # table, the stream option name, and the test changes; sword_obs.py and all
                          # reader-relevant files are byte-identical to f51a926. The five-clip check was
                          # re-run green offline at 459b5c9 (7 sequences, 582 aligned frames,
                          # 20 recorded samples, 6 standing guard checks).
                          '43efaa6908ddc4f28f4aec79070ac87f6f589019cee7d19e9b6d5bbe988fa949',  # stream 25-D sword, fork tree 459b5c9
                          '92e4ee70e23506b8620cd41b615d3850980733c0a395f46476d629590759bcf9',  # stream non-sword, fork tree 459b5c9
                          '7a1f8f89280a6af932586e641a28334b34762240b10266355d2a04f020bdd575',  # paired (base-death), fork tree 459b5c9
                          # Lever A: gate_score scores timeouts 0 (wins-only promotion) + timeout_freezes_promotion explicit
                          # on the sword option; only gate_score/option dicts and tests changed, sword_obs/reader files are byte-identical.
                          # The five-clip check was re-run green offline at fa60a4e8bc69c0563918f05b8415376d84a406b7.
                          '954b95199143c2dfa899b740164ff6c04c265f672caedb255b50f5af2fe5751e',  # stream 25-D sword, fork tree fa60a4e
                          '4c88f25182e16cc3b4eebe95a4954eba36c2dc97eb3f97a27fdf542f073e1a29',  # stream non-sword, fork tree fa60a4e
                          'b5206259a657aca9fbb4888e3f359e3c37162fc8ebaa87583b3c78230d5acdb6',  # paired (base-death), fork tree fa60a4e
                          # Lever A pivot: fresh learner (warm_start=None for selfplay-best-long-sword),
                          # r_forward 4.0 -> 8.0. Only the option table changed, sword_obs and all
                          # reader-relevant files byte-identical. The five-clip check was re-run green
                          # offline at ab2a2fec5d3bcd50fc892bbd0647000e8c2f0a49.
                          'b4020b21b523cd91fc2035b4aa6fe2d14118e23e9a0563b0eedf1097ac5cf1e0',  # stream 25-D sword, fork tree ab2a2fe
                          '8797b89831c493890a4a2fd2c472423e6dbec6d42d8330cc91cc50335e44f04f',  # stream non-sword, fork tree ab2a2fe
                          'cd94dfa052811f18af86c4ceaa22ea5da8120ec8fdea2c6dbd2f03538db0b8ec',  # paired (base-death), fork tree ab2a2fe
                          # Lever A: timeouts no longer freeze promotion for selfplay-best-long-sword.
                          # Only the option table and the matching test changed; sword_obs and all
                          # reader-relevant files are byte-identical. The five-clip check was re-run
                          # green offline at 64c312f8b3c6c362e6197ac8669d78c0e5ed0250.
                          '2cfd1475ee478adb24af957bbf158393217d50e987ac04adff834d085029ae69',  # stream 25-D sword, fork tree 64c312f
                          '43d1bc02dcf7dcc209feb2fa94ffd728182deff770b64f0c421c4c0b4fb6536e',  # stream non-sword, fork tree 64c312f
                          '23e29aa76d43c7f1d15dc60cfe9677bb708ec87ef82fff1d819c547f3e15e13a',  # paired (base-death), fork tree 64c312f
                          # Room-20 bad-end drop (df7c3bd): stream_train.py BAD_END tuple gains the exact
                          # live_positions.finish() message for a match that reaches the end screen
                          # (room 20) without playable history. The drop routing changed; every
                          # reader-relevant file is byte-identical. The five-clip check was re-run
                          # green offline at df7c3bd0c11a6da4b5a97391cad65b3341981155
                          # (7 sequences, 582 aligned frames, 20 recorded samples, 6 standing guard checks).
                          'a6ada18dc48d2d36c1d723999c1b5fffc3f443e0287cfef367b7d9677994e94c',  # stream 25-D sword, fork tree df7c3bd
                          '89fe269f4209035ffc88e29794d01bcc038414a5dfa4056ed3faa44ac0ba50c9',  # stream non-sword, fork tree df7c3bd
                          # 0.25 UTD + stratified replay sampling (237643f4a4c9335d68db68fb936436bf99f93049):
                          # updates scaled by 1/4 + stratify=True in the learner-side code. Only
                          # league/agent.py and tools/stream_train.py changed; sword_obs.py and all
                          # reader-relevant files byte-identical. The five-clip check was re-run green
                          # offline at 237643f4a4c9335d68db68fb936436bf99f93049
                          # (7 sequences, 582 aligned frames, 20 recorded samples, 6 standing guard checks).
                          '5a45818e302ceacf3cdba4432c7ee02ffdbe735468e52de47a63d49ec48466c3',  # stream 25-D sword, fork tree 237643f
                          'dc2d3195a73f2f9710f3573a7f0065065818c1b178871939a37e98d819c089c1',  # stream non-sword, fork tree 237643f
                          '187cd6653841bf08b87d452d6a85a7a5ffea8373d4e5b4872be103f576ae3a62',  # paired (base-death), fork tree 237643f
                          # Re-pin at 10cfcdf: the agent.py ReplayProxy stratify fix (ce6966f), after the
                          # UTD/stratify re-pin. league/agent.py is hashed by the paired family too, so all
                          # three families move together. The five-clip check was re-run green offline at
                          # 10cfcdf7f4fe702f0cca637b347cec1e09e85fa3 (7 sequences, 582 aligned frames,
                          # 20 recorded samples, 6 standing guard checks).
                          '31226817fa3c291d85c0c04737b2b2ec146b84fadba7deaed5b555a7a0e306b1',  # stream 25-D sword, fork tree 10cfcdf
                          'fa2017c4996a33a68e692323ef0328bce72149f3cf4e54247828a42732db9e39',  # stream non-sword, fork tree 10cfcdf
                          '051a319337b11ca2fd0f3fbbfb7e165fc1ab320df5cebd7b48077f4bfd82edee'):  # paired (base-death), fork tree 10cfcdf
        raise RuntimeError('training sources differ from the five-clip check')
    # check_commit identifies the commit at which the five-clip check was re-run green.
    if metrics.canonical_hash(cfg['code_sha256']) in (
            '2c69e78c400ef4181b067650d83537aa111584aaa1b4cf91d22ee4fbf291fe2e',
            '2a6f4be5ac54d29933a2b84e7c5b6fd29394d17627593311a73dcccf3247d887',
            '57e6a31a04d407705d4c29d2b2fd113a3c6192c016396406429975fee86572c2'):
        check_commit = '14611acf767fa2a89067934a3d82312d5c50a7b9'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            'c9a3f48a4faa80fe89c6c1999e9518d0f2dd6e284761b5661630de70579f8b24',
            'b6c20be4673562d777b1540b90368cd23a077dad7db309d5355a3cb0b7dbd737',
            '26852522d52152b6e91deb09219bbbf551bf33e73359f55efb78af2b0c759653'):
        check_commit = '94ad43e4e6bd600a19735fac218d88d7f6ad48bc'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '77dfc74c49c5ae3536e1f7fb82049aeb39d2293508ac2f8be2df91133c07e3b3',
            'bb74158f5e8dbabfa8589f528ddaa2fa5425a02588a5d94520261929fc909568',
            '8b5ed17bde0ef96e54040d6e225ec495c60ba949bb57eac1603b089518135334'):
        check_commit = 'fc4ec6345d23ab30bfb7a871bfc3fde67a388c89'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '403f63e42351b5e0cbdf4bc9686d730e428da398638925b1c7d5a633d5841ade',
            'fd3513b236422fe63c34fb3b52559cb60ce220c0ab59d0aa03e7cf6802d5e861',
            'a5a8e6a68f42dc563b7b53adf6dcf31e888eac6f5dda97850f65e758bf3dd86b'):
        check_commit = '623ce35adb4a25caf4347a2acd9940ff089b9ffe'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            'd4dbdcab63aa82331196a8fc83ceffdd9b044a68833bcc265f8bcb06513d0f6b',
            '25b3063c614ca87f50948378dfc72c956800cc508bc85a3e6cffec01dac73555',
            'b5b9ba76009ef72cbcb249a32ca7f3340e403dd0c71d39a241705139229fa137'):
        check_commit = 'f51a9261123aee8e35c802ce1242520bb28d1983'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '43efaa6908ddc4f28f4aec79070ac87f6f589019cee7d19e9b6d5bbe988fa949',
            '92e4ee70e23506b8620cd41b615d3850980733c0a395f46476d629590759bcf9',
            '7a1f8f89280a6af932586e641a28334b34762240b10266355d2a04f020bdd575'):
        check_commit = '459b5c923c09e1ad438384f2c3ce2772b90fc899'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '954b95199143c2dfa899b740164ff6c04c265f672caedb255b50f5af2fe5751e',
            '4c88f25182e16cc3b4eebe95a4954eba36c2dc97eb3f97a27fdf542f073e1a29',
            'b5206259a657aca9fbb4888e3f359e3c37162fc8ebaa87583b3c78230d5acdb6'):
        check_commit = 'fa60a4e8bc69c0563918f05b8415376d84a406b7'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            'b4020b21b523cd91fc2035b4aa6fe2d14118e23e9a0563b0eedf1097ac5cf1e0',
            '8797b89831c493890a4a2fd2c472423e6dbec6d42d8330cc91cc50335e44f04f',
            'cd94dfa052811f18af86c4ceaa22ea5da8120ec8fdea2c6dbd2f03538db0b8ec'):
        check_commit = 'ab2a2fec5d3bcd50fc892bbd0647000e8c2f0a49'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '2cfd1475ee478adb24af957bbf158393217d50e987ac04adff834d085029ae69',
            '43d1bc02dcf7dcc209feb2fa94ffd728182deff770b64f0c421c4c0b4fb6536e',
            '23e29aa76d43c7f1d15dc60cfe9677bb708ec87ef82fff1d819c547f3e15e13a'):
        check_commit = '64c312f8b3c6c362e6197ac8669d78c0e5ed0250'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            'a6ada18dc48d2d36c1d723999c1b5fffc3f443e0287cfef367b7d9677994e94c',
            '89fe269f4209035ffc88e29794d01bcc038414a5dfa4056ed3faa44ac0ba50c9'):
        check_commit = 'df7c3bd0c11a6da4b5a97391cad65b3341981155'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '5a45818e302ceacf3cdba4432c7ee02ffdbe735468e52de47a63d49ec48466c3',
            'dc2d3195a73f2f9710f3573a7f0065065818c1b178871939a37e98d819c089c1',
            '187cd6653841bf08b87d452d6a85a7a5ffea8373d4e5b4872be103f576ae3a62'):
        check_commit = '237643f4a4c9335d68db68fb936436bf99f93049'
    elif metrics.canonical_hash(cfg['code_sha256']) in (
            '31226817fa3c291d85c0c04737b2b2ec146b84fadba7deaed5b555a7a0e306b1',
            'fa2017c4996a33a68e692323ef0328bce72149f3cf4e54247828a42732db9e39',
            '051a319337b11ca2fd0f3fbbfb7e165fc1ab320df5cebd7b48077f4bfd82edee'):
        check_commit = '10cfcdf7f4fe702f0cca637b347cec1e09e85fa3'
    else:
        check_commit = 'ea0cd9b6f4520c4a794ac88547c8c6c5e2eefb10'
    marked = dict(cfg, valid=True, check_commit=check_commit)
    marked.pop('config_hash')
    marked['config_hash'] = metrics.canonical_hash(marked)
    return marked


STREAM_MATCHES = 3000  # about 5 hours at 21 sessions if the learner keeps up
STREAM_TARGETS = {'selfplay-forward': 5000, 'selfplay-recent-forward': 5000, 'selfplay-recent-progress': 5000, 'selfplay-recent-progress-anc25': 5000, 'selfplay-recent-progress-hold4': 5000, 'selfplay-recent-apex': 5000, 'selfplay-recent-decay': 3000, 'selfplay-forward-sword': 5000, 'selfplay-best-long-sword-rdeath': 1000}


def train(option, start, commit, width=2, geometry_obs=False, tag=''):
    from tools.paired_train import Paired
    from tools.stream_train import Stream

    class CheckedRun(Stream if option in baseline_runs.STREAM else Paired):
        def _config(self, *args):
            return checked_config(super()._config(*args))

    ids = baseline_runs.settings(option, start, width)['instances']
    pin(LEARNERS[ids[0]//2])
    with reserve(n.FARM/'results', option, start, width, geometry_obs, tag) as out, ExitStack() as stack:
        workers = {}
        ctx = mp.get_context('spawn')
        cancel = ctx.Event()
        for iid in ids:
            try:
                identity = verified(iid)
            except RuntimeError as exc:
                if option not in baseline_runs.STREAM or not str(exc).endswith(': missing game'):
                    raise
                print('SESSION_MISSING', iid, exc, flush=True)  # stream_train goes on with the others
                continue
            pool = ProcessPoolExecutor(max_workers=1, mp_context=ctx,
                                       initializer=init_actor, initargs=(iid, identity, cancel))
            workers[iid] = stack.enter_context(pool)
        stack.callback(cancel.set)  # Wake retrying actors before waiting for shutdown.
        runner = CheckedRun(str(out), option, start, workers, width=width, git_commit=commit, geometry_obs=geometry_obs,
                            matches_target=STREAM_TARGETS.get(option, STREAM_MATCHES) if option in baseline_runs.STREAM else 1000)
        print('TRAIN', os.getpid(), out, runner.valid_n, runner.cfg['config_hash'], flush=True)
        result = runner.run()
        print('DONE', out, result['valid_training_matches'], flush=True)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('boot', 'enter'):
        commands.add_parser(command).add_argument('iid', type=int, choices=range(baseline_runs.GAME_IDS) if FREJA else range(1, 8))
    run = commands.add_parser('train')
    run.add_argument('option', choices=[*baseline_runs.OPTIONS, *baseline_runs.STREAM])
    run.add_argument('start', type=int, choices=range(baseline_runs.STARTS) if FREJA else (0, 1))
    run.add_argument('commit')
    run.add_argument('--games', type=int, default=2, help='games that play at the same time for this learner')
    run.add_argument('--geometry-obs', action='store_true',
                     help='extend 25-D sword frames with the 4 geometry features (needs a sword_obs option)')
    run.add_argument('--tag', default='', metavar='SUFFIX',
                     help="literal results-dir suffix (e.g. -utd025) to keep a re-run's results dir distinct")
    args = parser.parse_args()
    cpu_only()
    if args.command == 'train':
        train(args.option, args.start, args.commit, args.games, args.geometry_obs, args.tag)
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
