"""Read only committed S3 training matches, never evaluations or saved models."""
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re

import numpy as np


@dataclass
class Run:
    version: object
    date: str
    starts: int
    n: int
    aborted: int
    wins: int
    losses: int
    timeouts: int
    rooms: object
    moves: int
    go: int
    keys: int
    clips: dict
    outcomes: tuple
    reward: tuple
    crashed: bool
    steps: tuple
    seed: int
    folder: Path
    returns: tuple
    kills: int
    deaths: int
    target: int
    saved: datetime
    limit: float
    running: bool = False

    @property
    def baseline(self):
        return next((k for k in OPTIONS if str(self.version).startswith(k)), None)

    @property
    def label(self):
        if self.baseline:
            return OPTIONS[self.baseline]
        if self.version == '11_try1':
            return 'Earlier run v11 (first attempt)'
        return f'Earlier run v{self.version}'

    @property
    def name(self):
        return f'{self.label} · start {self.seed}'


OPTIONS = {'base-death-cost': 'Baseline: death costs 0.05', 'base-death-free': 'Baseline: death free'}
EARLIER = 'Earlier runs (before the position fix)'


ROOT = Path(os.environ.get('NID_RESULTS', Path.home() / 'nf-p/pau86/results'))
HISTORY = Path(os.environ['NID_HISTORY']) if os.environ.get('NID_HISTORY') else None


def folders(root):
    for path in root.iterdir():
        if path.is_symlink() or not path.is_dir():
            continue
        m = re.fullmatch(r's3_v([3-9]|10|11|11_try1)', path.name)
        if m:
            yield int(m[1]) if m[1].isdigit() else m[1], path
        if re.fullmatch(r'base-death-(?:cost|free)-s[01]', path.name):
            yield path.name, path


def order(version):
    if str(version).startswith('base-death-'):
        return 0, str(version)
    return 1, -float('10.5' if version == '11_try1' else version)


def active(root, proc_root=Path('/proc')):
    # Only the single game attached to this viewer has a known display.
    if not root.is_dir():
        return None
    for version, path in folders(root):
        if version != 11:
            continue
        try:
            event = json.loads((path / 'resume.jsonl').read_bytes().splitlines()[-1])
            proc = proc_root / str(int(event['pid']))
            if event['validation'] != 'ok' or proc.stat().st_uid != os.getuid():
                continue
            args = (proc / 'cmdline').read_text().split('\0')
            target = args[args.index('--out') + 1]
            if '-m' in args:
                i = args.index('-m') + 1
                trainer = args[i] == 'tools.v11_watch' or args[i:i+2] == ['league.train', 'run']
            else:
                trainer = 'run' in args and args[args.index('run')-1].endswith('league/train.py')
            if trainer and (proc / 'cwd' / target).resolve() == path.resolve():
                return version
        except (OSError, KeyError, IndexError, ValueError):
            continue
    return None


def require(ok):
    if not ok:
        raise ValueError('inconsistent result files')


@lru_cache(maxsize=8192)
def movement(path, digest, frames, stamp):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest)
    with np.load(BytesIO(raw), allow_pickle=False) as t:
        before, after, done, action = (t[k] for k in ('obs', 'next_obs', 'done', 'action'))
    require(before.shape == after.shape == (frames, 10) and action.shape == done.shape == (frames,))
    # slots.canonical_obs mirrors x for leftward play. Exclude room resets and terminal steps.
    go = (before[:, 7] == 1) & (before[:, 6] == after[:, 6]) & (done == 0)
    moves = after[go, 2] > before[go, 2]
    return int(moves.sum()), len(moves), int(np.isin(action[go], [1, 7, 8]).sum())


def clip_path(path, gm):
    if isinstance(gm, str):
        game, number = gm.split('-')
        return path / f'game-{game}' / 'clips' / f'{int(number):06}.mp4'
    return path.with_name(path.name + '_clips') / f'{gm:06}.mp4'


def recorded(path, matches):
    clips = {}
    folder = path.with_name(path.name + '_clips')
    if folder.is_symlink():
        return clips
    for meta in folder.glob('*.json'):
        if meta.is_symlink() or not re.fullmatch(r'[0-9]{6}', meta.stem):
            continue
        gm = int(meta.stem)
        movie = clip_path(path, gm)
        if gm not in matches or movie.is_symlink() or not movie.is_file() or not movie.stat().st_size:
            continue
        data = json.loads(meta.read_bytes())
        if (all(data.get(k) == matches[gm][k] for k in ('global_match', 'config_hash', 'outcome'))
                and data.get('window_name', '').startswith('Nidhogg') and data.get('crop_box', [])[2:] == [320, 200]):
            clips[gm] = data['outcome']
    return clips


def stamp(path):
    st = path.stat()
    return st.st_ino, st.st_mtime_ns, st.st_size


@lru_cache(maxsize=32)
def committed(path, signature):
    cfg = json.loads((path / 'run_config.json').read_bytes())
    state = json.loads((path / 'runner_state.json').read_bytes())
    require(cfg['kind'] == 's3_training' and cfg['config_hash'] == state['config_hash'])
    require(cfg['obs_dim'] == 10 and cfg['actions'] == 9 and type(cfg['seed']) is int)
    summary = path / 's3_summary.json'
    crashed = False
    if summary.exists():
        report = json.loads(summary.read_bytes())
        if report['commit_seq'] == state['commit_seq']:
            failure = report.get('error') or {}
            crashed = bool(failure) and 'first_500_alarm' not in failure.get('message', '')
            require(report['valid_training_matches'] == state['valid_n'] and report['config_hash'] == state['config_hash'])
    require(not state.get('unreportable_windows'))
    matches = {}
    terminal = cfg.get('terminal')
    reward = ()
    if terminal and 'r_kill' in cfg:
        kill = float(cfg['r_kill'])
        death = cfg.get('r_death', -kill if path.name.startswith('s3_v') else None)
        if death is not None:
            reward = tuple(float(terminal[k]) for k in ('win', 'loss', 'timeout')) + (kill, float(death))
        require(all(np.isfinite(reward)))
    if state['global_match']:
        with (path / 'matches.jsonl').open('rb') as src:
            matches = read_matches(src, state, cfg)
    require(len(matches) == state['valid_n'])
    end = datetime.fromisoformat((state['finished_at'] or state['started_at']).replace('Z', '+00:00'))
    return matches, state, cfg, end.astimezone(timezone.utc), reward, crashed


def read_matches(src, state, cfg):
    matches = {}
    for gm in range(1, state['global_match'] + 1):
        r = json.loads(next(src, b''))
        require(r['global_match'] == gm and r['config_hash'] == cfg['config_hash'])
        if r['outcome'] == 'aborted':
            continue
        require(r['outcome'] in ('win', 'loss', 'timeout') and r['reportable'])
        require(np.isfinite(r['return_total']))
        matches[gm] = {k: r[k] for k in ('global_match', 'config_hash', 'outcome', 'room_transitions',
                                         'steps', 'return_total', 'kills_ours', 'kills_theirs')}
    return matches


def parallel_clips(path, data):
    clips = {}
    for key, row in data.items():
        movie = clip_path(path, key)
        meta = movie.with_suffix('.json')
        if not movie.is_file() or not meta.is_file() or not movie.stat().st_size:
            continue
        if any(f.is_symlink() for f in (movie, meta, movie.parent, movie.parent.parent)):
            continue
        info = json.loads(meta.read_bytes())
        if all(info.get(k) == row[k] for k in ('option','random_start','game_instance','match_number','outcome')):
            if info.get('window_name','').startswith('Nidhogg') and info.get('crop_box',[])[2:] == [320,200]:
                clips[key] = row['outcome']
    return clips


def paired_running(path):
    try:
        event = json.loads((path / 'resume.jsonl').read_bytes().splitlines()[-1])
        proc = Path('/proc') / str(int(event['pid']))
        if proc.stat().st_uid != os.getuid() or event['validation'] != 'ok':
            return False
        args = (proc / 'cmdline').read_text().split('\0')
        if '--out' in args:
            return (proc / 'cwd' / args[args.index('--out')+1]).resolve() == path.resolve()
        if '--option' in args and '--start' in args:
            return path.name == args[args.index('--option')+1] + '-s' + args[args.index('--start')+1]
    except (OSError, KeyError, ValueError, IndexError):
        pass
    return False


@lru_cache(maxsize=24)
def parallel_data(path, signature):
    state = json.loads((path / 'runner_state.json').read_bytes())
    cfg = json.loads((path / 'run_config.json').read_bytes())
    opt, start = cfg['option'], cfg['random_start']
    require(opt in OPTIONS and cfg['run_name'] == OPTIONS[opt] and type(start) is int)
    require(path.name == f'{opt}-s{start}')
    require(state.get('config_hash') == cfg.get('config_hash'))
    offset = state['offsets']['matches.jsonl']
    size = int(offset['bytes'] if isinstance(offset, dict) else offset)
    require(size >= 0)
    raw = b''
    if size:
        with (path / 'matches.jsonl').open('rb') as src:
            raw = src.read(size)
        require(len(raw) == size and raw.endswith(b'\n'))
    data = {}
    lines = raw.splitlines()
    if isinstance(offset,dict) and 'lines' in offset:
        require(offset['lines'] == len(lines))
    for line in lines:
        row = json.loads(line)
        require(all(row[k] == cfg[k] for k in ('run_name','option','random_start')))
        game, match = row['game_instance'], row['match_number']
        require(type(game) is int and game in cfg['instances'] and type(match) is int and match >= 1)
        require(row.get('config_hash', cfg.get('config_hash')) == cfg.get('config_hash'))
        if row['outcome']=='aborted':
            continue
        key = f'{game}-{match}'
        require(key not in data and row['outcome'] in ('win','loss','timeout'))
        require(np.isfinite(row['return']) and all(type(row[k]) is int and row[k]>=0 for k in ('kills','deaths')))
        data[key] = {k: row[k] for k in ('option','random_start','game_instance','match_number','outcome','kills','deaths','return')}
        data[key]['room_transitions'] = row.get('room_transitions')
    require(len(data) == state['valid_n'])
    return cfg, state, data, len(lines)-len(data)


def parallel_run(path, signature):
    cfg, state, data, aborted = parallel_data(path, signature)
    end = state.get('finished_at') or state.get('started_at')
    saved = (datetime.fromisoformat(end.replace('Z', '+00:00')).astimezone(timezone.utc) if end
             else datetime.fromtimestamp((path/'runner_state.json').stat().st_mtime, timezone.utc))
    scores = tuple(float(cfg['terminal'][k]) for k in ('win','loss','timeout')) + (float(cfg['r_kill']),float(cfg['r_death']))
    require(all(np.isfinite(scores)))
    outcomes = tuple(r['outcome'] for r in data.values())
    rooms = [r['room_transitions'] for r in data.values()]
    movement_rows = []
    transitions = state.get('transitions', [])
    if transitions and len(transitions) == len(data):
        for rec, tr in zip(data.values(), transitions):
            gm = tr['global_match']
            require(gm == rec['match_number'])
            item = path / 'transitions' / f'm{gm:05}.npz'
            movement_rows.append((rec['room_transitions'], *movement(item,tr['sha256'],tr['frames'],stamp(item))))
    go_stats = [sum(step[i] for step in movement_rows) for i in (1,2,3)]
    return Run(path.name, saved.date().isoformat(), 1, len(data), aborted,
               *(outcomes.count(k) for k in ('win','loss','timeout')),
               sum(rooms) if None not in rooms else None, *go_stats,parallel_clips(path,data),outcomes,scores,False,tuple(movement_rows),
               cfg['random_start'],path,tuple(r['return'] for r in data.values()),sum(r['kills'] for r in data.values()),
               sum(r['deaths'] for r in data.values()),cfg.get('matches_target'),saved,cfg.get('T_max'),paired_running(path))


def read(root):
    return snapshot(root)[0]


def snapshot(root):
    rows = []
    latest_reward = None
    paths = {v: path for base in (HISTORY, root) if base for v, path in folders(base)
             if (path / 'runner_state.json').is_file()}
    for v in sorted(paths, key=order):
        path = paths[v]
        sig = tuple(stamp(path / name) if (path / name).exists() else None for name in
                    ('runner_state.json', 'matches.jsonl', 'run_config.json', 's3_summary.json'))
        if path.name.startswith('base-death-'):
            rows.append(parallel_run(path, sig))
            continue
        matches, state, cfg, saved, reward, crashed = committed(path, sig)
        transitions = state['transitions']
        if latest_reward is None:
            # The restart config applies even before there is a row for the new run.
            latest_reward = reward
        require([t['global_match'] for t in transitions] == list(matches))
        moves = go = keys = 0
        steps = []
        for t in transitions:
            gm = t['global_match']
            tr = path / 'transitions' / f'm{gm:05}.npz'
            require(matches[gm]['steps'] == t['frames'])
            a, b, c = movement(tr, t['sha256'], t['frames'], stamp(tr))
            steps.append((matches[gm]['room_transitions'], a, b, c))
            moves += a
            go += b
            keys += c
        counts = [sum(r['outcome'] == k for r in matches.values()) for k in ('win', 'loss', 'timeout')]
        rows.append(Run(v, saved.date().isoformat(), len({cfg['seed']}), len(matches),
                        state['global_match'] - len(matches), *counts, sum(x[0] for x in steps), moves, go, keys,
                        recorded(path, matches), tuple(r['outcome'] for r in matches.values()), reward, crashed,
                        tuple(steps), cfg['seed'], path, tuple(r['return_total'] for r in matches.values()),
                        sum(int(r['kills_ours']) for r in matches.values()), sum(int(r['kills_theirs']) for r in matches.values()),
                        int(cfg['matches_target']), saved, float(cfg['T_max'])))
    return rows, latest_reward or ()
