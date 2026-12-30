"""One locked game per worker process. Parent owns scheduling and all learning."""
from contextlib import ExitStack
import json
from pathlib import Path
import random
import subprocess
import tempfile
import threading
import time

import numpy as np

from tools import clip_recorder as clips
from tools.s0_measure import TimedFrameStream
from tools import baseline_runs, v11_watch
from league import agent, metrics, reset, roll
import nidlinux as n

ALL_KEYS = sorted({key for keys in roll.slots.KEYS.values() for key in keys.values()} | {'Escape', 'Return', 'Up', 'Down'})


class _Capture:
    """Start at the first policy tick. Sample independently of rollout overruns."""
    def __init__(self, grabber, buf_seconds=None):
        self.grabber = grabber
        self.times, self.frames = [], []
        self.stop = threading.Event()
        self.thread = self.error = None
        self.buf_seconds = float(buf_seconds) if buf_seconds is not None else clips.DEFAULT_BUF_SECONDS
        self.crop = (grabber.x, grabber.y, grabber.w, grabber.h)
        if (grabber.w, grabber.h) != (320, 200) or not grabber.window_name.startswith('Nidhogg'):
            raise RuntimeError('missing native game window')

    def _grab(self):
        g = self.grabber
        before = time.monotonic()
        frame = g.grab_rgb()
        if len(frame) != 320*200*3 or (g.x, g.y, g.w, g.h) != self.crop:
            raise RuntimeError('invalid game capture')
        self.times.append((before + time.monotonic()) / 2)
        self.frames.append(frame)

    def _record(self):
        period = 1 / clips.DEFAULT_FPS
        due = self.times[0] + period
        try:
            while not self.stop.wait(max(0, due-time.monotonic())):
                if len(self.frames) >= clips.DEFAULT_FPS * self.buf_seconds:
                    raise RuntimeError('clip buffer exhausted')
                self._grab()
                due += period
                now = time.monotonic()
                if due <= now:
                    due = now + period
        except Exception as exc:
            self.error = exc

    def tick(self, start, deadline, step_dt, replay):
        # Supplying this callback disables run_match's local training branch.
        if self.thread is None:
            self.start = start
            self._grab()
            self.thread = threading.Thread(target=self._record, daemon=True)
            self.thread.start()
        if self.error:
            raise self.error

    def finish(self):
        self.end = time.monotonic()
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=2)
            if self.thread.is_alive():
                raise RuntimeError('capture did not stop')
        if self.error:
            raise self.error

    def save(self, game, rec, tags):
        reason = clips.save_reason(rec)
        if not reason:
            return
        if not self.frames:
            raise RuntimeError('match has no recorded ticks')
        dest = game / '.pending'
        dest.mkdir(exist_ok=True)
        g = self.grabber
        with tempfile.TemporaryDirectory(dir=game, prefix='.encode-') as tmp:
            meta = clips.write_clip_pair(tmp, rec, reason, self.times, self.frames, 320, 200,
                                         clips.DEFAULT_FPS, self.start, self.end, g.display_name,
                                         g.window_name, self.crop, encode_fn=clips.encode_mp4)
            stem = f"{rec['episode_id']:06d}"
            metrics.atomic_json(Path(tmp)/f'{stem}.json', {**meta, **tags})
            for ext in ('mp4', 'json'):
                name = f'{stem}.{ext}'
                (Path(tmp)/name).replace(dest/name)


class FrameRate:
    """How many pictures per second the game really draws, measured for 2 s at 3, 33 and 63 s into a match.

    The match code acts 15 times per second also when the game itself runs slowly, and a slow game moves the fighters
    slowly: on 2026-12-23 runs at 13-47 pictures per second instead of 60 could hardly cross three rooms in 90 s."""
    SECONDS, CAPTURE = 2, 120

    def __init__(self, display, crop):
        self.display, self.crop, self.values = display, crop, []
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        wait = 3
        while not self.stop.wait(wait) and len(self.values) < 3:
            x, y, w, h = self.crop
            try:
                raw = subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-f', 'x11grab', '-video_size', f'{w}x{h}',
                                      '-framerate', str(self.CAPTURE), '-i', f'{self.display}+{x},{y}', '-t', str(self.SECONDS),
                                      '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, timeout=20).stdout
            except subprocess.TimeoutExpired:
                continue
            if self.stop.is_set():  # the match ended while measuring
                return
            self.values.append(pictures_per_s(raw, w, h, self.SECONDS))
            wait = 28

    def finish(self):
        self.stop.set()
        self.thread.join(timeout=5)
        return list(self.values)


def pictures_per_s(raw, w, h, seconds):
    frames = np.frombuffer(raw[:len(raw) - len(raw) % (w*h)], np.uint8).reshape(-1, h, w).astype(np.int16)
    return round(int((np.abs(np.diff(frames, axis=0)).max((1, 2)) > 4).sum()) / seconds, 1)


def publish(out, rec):
    """Publish metadata last, only once the learner has committed this episode."""
    if not clips.save_reason(rec):
        return
    game = Path(out) / f"game-{rec['game_instance']}"
    dest = game / ('eval_clips' if rec.get('eval_type') else 'clips')
    dest.mkdir(exist_ok=True)
    stem = f"{rec['episode_id']:06d}"
    files = [(game/'.pending'/f'{stem}.{ext}', dest/f'{stem}.{ext}') for ext in ('mp4', 'json')]
    video, meta = [src if src.exists() else dst for src, dst in files]
    info = json.loads(meta.read_text())
    keys = ('run_name', 'option', 'random_start', 'game_instance', 'match_number', 'episode_id', 'outcome', 'config_hash')
    if (any(info.get(k) != rec.get(k) for k in keys) or info['display'] != f":{88+rec['game_instance']}"
            or info['video_sha256'] != clips.file_sha256(video)):
        raise RuntimeError('clip identity or hash mismatch')
    for src, dst in files:
        if src.exists():
            if dst.exists():
                raise RuntimeError('refusing to overwrite published clip')
            src.rename(dst)


def _archive_previous(game, episode):
    previous = [game/'.pending'/f'{episode:06d}.{ext}' for ext in ('json', 'mp4')]
    if any(p.exists() for p in previous):
        archive = Path(tempfile.mkdtemp(dir=game, prefix='superseded-'))
        for p in previous:
            if p.exists():
                p.rename(archive/p.name)


def _close_stream(stream):
    stream.close()
    stream.proc.wait(timeout=3)
    stream.proc.stdout.close()


def play(cfg, iid, episode_id, learner, opp, opp_policy, eps, rng_seed, out, training=True):
    """Return a match record and raw transitions. No replay or exploration in evaluation."""
    if type(iid) is not int or iid not in range(baseline_runs.GAME_IDS) or type(episode_id) is not int or episode_id < 1:
        raise ValueError('invalid game or match number')
    ids = cfg.get('instances')
    if not isinstance(ids, list) or any(type(i) is not int for i in ids):
        raise ValueError('invalid game assignment')
    expected = baseline_runs.settings(cfg['option'], cfg['seed'], width=len(ids))
    if iid not in expected['instances'] or any(cfg[k] != v for k, v in expected.items()):
        raise ValueError('game does not belong to configured run')
    game = Path(out) / f'game-{iid}'
    game.mkdir(parents=True, exist_ok=True)
    display = f':{88+iid}'
    tags = dict(run_name=cfg['run_name'], option=cfg['option'], random_start=cfg['seed'],
                game_instance=iid, match_number=episode_id)
    def attempt():
        if n._display_of(iid) != display:
            raise RuntimeError('wrong farm display')
        with ExitStack() as stack:
            fs = TimedFrameStream(iid)
            stack.callback(_close_stream, fs)
            deadline = time.monotonic()+3
            while fs.frame is None:
                if time.monotonic() >= deadline:
                    raise RuntimeError('no game frames')
                time.sleep(.02)
            env = roll.LiveMatchEnv(iid=iid, frame_stream=fs)
            # nidlinux._game_pid can fall back to another display. Never send there.
            if [pid for pid, d in n._scan_games() if d == display] != [env.pid] or env.reset_env.pid != env.pid:
                raise RuntimeError('ambiguous game or display mismatch')
            pid = env.pid
            born = n._proc_starttime(pid)
            environ = dict(s.split('=', 1) for s in n._env_of(pid).split('\0') if '=' in s)
            prefix = Path(environ.get('WINEPREFIX', ''))
            if not born or environ.get('DISPLAY') != display or prefix != n.FARM/'inst'/str(iid)/'pfx':
                raise RuntimeError('wrong game prefix or display')

            def pinned():
                if n._proc_starttime(pid) != born:
                    raise RuntimeError('game disappeared or was replaced')
                return pid

            pinned()
            roll.fsm._PINNED[iid] = pinned
            stack.callback(roll.fsm._PINNED.pop, iid)
            _archive_previous(game, episode_id)
            env.position_dir = str(game/'positions')
            env.position_attempt = cfg.get('_position_attempt')
            session = reset.ResetSession(env.reset_env, expected_type_of={1: 155, 2: 244})
            session.load_tolerant = True
            grabber = clips.X11Grabber(display_name=display)
            stack.callback(grabber.close)
            t_max = cfg.get('T_max', roll.T_MAX)
            capture = _Capture(grabber, buf_seconds=max(t_max + 30.0, clips.DEFAULT_BUF_SECONDS))
            if capture.crop[:2] != (fs.gx, fs.gy):
                raise RuntimeError('policy and recording window mismatch')
            def dispatch(commands):
                n._wait_idle(pid, 1.0)
                roll.fsm.send_pinned(pid, '\n'.join(commands))
                n._wait_idle(pid, 1.0)

            env.dispatcher = roll.slots.SlotDispatcher(pid, hold_ms=roll.slots.HOLD_MS, send_fn=dispatch)
            # An actor that was killed in a match leaves its keys down, and the game then never leaves the lobby.
            dispatch([f'ku {key}' for key in ALL_KEYS])
            stack.callback(capture.finish)
            stack.callback(lambda: env.dispatcher.release_all() if n._proc_starttime(pid) == born else None)
            replay = agent.ReplayProxy(agent.ReplayBuffer(capacity=1500, obs_dim=cfg.get('obs_dim', agent.OBS_DIM))) if training else None
            rate = FrameRate(display, capture.crop)
            stack.callback(rate.finish)
            rec = roll.run_match(env, session, env.dispatcher, episode_id, learner, opp,
                                 opp_policy=opp_policy, replay=replay, rng=random.Random(rng_seed),
                                 train=training, eps=eps if training else 0., tick_fn=capture.tick,
                                 t_max=t_max,
                                 r_kill=cfg['r_kill'], r_death=cfg['r_death'], terminal=cfg['terminal'],
                                 gamma=cfg['gamma'], pbrs=cfg['pbrs'], sword=bool(cfg.get('sword_obs', False)),
                                 geometry=bool(cfg.get('geometry_obs', False)))
        rec.update(tags, config_hash=cfg.get('config_hash'), frames_per_s=rate.finish())
        capture.save(game, rec, tags)
        return rec, replay.trs if training else []

    def reenter():
        import nidstate  # bound to this game by paired_launch.init_actor
        return nidstate.enter_match_v2(iid, verbose=False)

    return v11_watch.retry(attempt, recover=reenter)
