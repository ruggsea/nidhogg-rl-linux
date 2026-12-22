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
    version: int
    date: str
    starts: int
    n: int
    aborted: int
    wins: int
    losses: int
    timeouts: int
    rooms: int
    moves: int
    go: int
    keys: int
    clips: dict
    outcomes: tuple
    reward: tuple
    crashed: bool
    steps: tuple


ROOT = Path(os.environ.get('NID_RESULTS', Path.home() / 'nf-p/pau86/results'))
HISTORY = Path(os.environ['NID_HISTORY']) if os.environ.get('NID_HISTORY') else None


def folders(root):
    for path in root.glob('s3_v*'):
        m = re.fullmatch(r's3_v([1-9][0-9]*)', path.name)
        if m and int(m[1]) >= 3 and not path.is_symlink() and path.is_dir():
            yield int(m[1]), path


def active(root, proc_root=Path('/proc')):
    # A running game, recent timestamps and even a failure report can all outlive a run.
    for version, path in sorted(folders(root), reverse=True):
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


def source(root, v):
    if HISTORY and not (root / f's3_v{v}' / 'runner_state.json').is_file():
        return HISTORY
    return root


def clip_path(root, v, gm):
    return source(root, v) / f's3_v{v}_clips' / f'{gm:06}.mp4'


def recorded(root, v, matches):
    clips = {}
    folder = root / f's3_v{v}_clips'
    if folder.is_symlink():
        return clips
    for meta in folder.glob('*.json'):
        if meta.is_symlink() or not re.fullmatch(r'[0-9]{6}', meta.stem):
            continue
        gm = int(meta.stem)
        movie = clip_path(root, v, gm)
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
    if not state['global_match']:
        require(state['valid_n'] == 0)
        return matches, 0, 0, [], None, (), False
    with (path / 'matches.jsonl').open('rb') as src:
        for gm in range(1, state['global_match'] + 1):
            r = json.loads(next(src, b''))
            require(r['global_match'] == gm and r['config_hash'] == cfg['config_hash'])
            if r['outcome'] == 'aborted':
                continue
            require(r['outcome'] in ('win', 'loss', 'timeout') and r['reportable'])
            matches[gm] = {k: r[k] for k in ('global_match', 'config_hash', 'outcome', 'room_transitions', 'steps')}
    require(len(matches) == state['valid_n'])
    end = datetime.fromisoformat(state['finished_at'].replace('Z', '+00:00'))
    terminal = cfg.get('terminal')
    reward = () if not terminal else tuple(float(terminal[k]) for k in ('win', 'loss', 'timeout')) + (float(cfg['r_kill']),)
    date = end.astimezone(timezone.utc).date().isoformat()
    return matches, state['global_match'] - len(matches), len({cfg['seed']}), state['transitions'], date, reward, crashed


def read(root):
    rows = []
    versions = {v for v, _ in folders(root)}
    if HISTORY:
        versions.update(v for v, _ in folders(HISTORY))
    for v in sorted(versions, reverse=True):
        base = source(root, v)
        path = base / f's3_v{v}'
        if path.is_symlink() or not (path / 'runner_state.json').exists():
            continue
        sig = tuple(stamp(path / name) if (path / name).exists() else None for name in
                    ('runner_state.json', 'matches.jsonl', 'run_config.json', 's3_summary.json'))
        matches, aborted, starts, transitions, date, reward, crashed = committed(path, sig)
        if not matches:
            continue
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
        rows.append(Run(v, date, starts, len(matches), aborted, *counts,
                        sum(int(r['room_transitions']) for r in matches.values()), moves, go, keys,
                        recorded(base, v, matches), tuple(r['outcome'] for r in matches.values()), reward, crashed, tuple(steps)))
    return rows
