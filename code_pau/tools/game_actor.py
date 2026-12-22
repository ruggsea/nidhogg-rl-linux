"""One locked game per worker process. Parent owns scheduling and all learning."""
from contextlib import ExitStack
import json
from pathlib import Path
import random
import tempfile
import threading
import time

from tools import clip_recorder as clips
from tools.s0_measure import TimedFrameStream
from tools import baseline_runs, v11_watch
from league import agent, metrics, reset, roll
import nidlinux as n


class _Capture:
    """Start at the first policy tick. Sample independently of rollout overruns."""
    def __init__(self, grabber):
        self.grabber = grabber
        self.times, self.frames = [], []
        self.stop = threading.Event()
        self.thread = self.error = None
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
                if len(self.frames) >= clips.DEFAULT_FPS * clips.DEFAULT_BUF_SECONDS:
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


def stress_settings(width):
    if width not in (2, 4, 8, 16, 32, 64):
        raise ValueError('invalid stress width')
    return dict(baseline_runs.settings('base-death-cost', 0), kind='t1_stress', valid=False,
                run_name=f'T1 stress {width}', instances=list(range(width)))


def playable_seconds(rec):
    return next((e['elapsed_s'] for e in rec['room_events'] if e['room'] in (26, 32)), rec['duration_s'])


def play(cfg, iid, episode_id, learner, opp, opp_policy, eps, rng_seed, out, training=True):
    """Return a match record and raw transitions. No replay or exploration in evaluation."""
    stress = cfg.get('kind') == 't1_stress'
    if type(iid) is not int or type(episode_id) is not int or episode_id < 1:
        raise ValueError('invalid game or match number')
    ids = cfg.get('instances')
    if not isinstance(ids, list) or any(type(i) is not int for i in ids):
        raise ValueError('invalid game assignment')
    expected = stress_settings(len(ids)) if stress else baseline_runs.settings(cfg['option'], cfg['seed'], width=len(ids))
    if iid not in expected['instances'] or any(cfg[k] != v for k, v in expected.items()):
        raise ValueError('game does not belong to configured run')
    game = Path(out) / f'game-{iid}'
    game.mkdir(parents=True, exist_ok=True)
    display = f':{88+iid}'
    tags = dict(run_name=cfg['run_name'], option=cfg['option'], random_start=cfg['seed'],
                game_instance=iid, match_number=episode_id)
    def attempt():
        started = time.monotonic()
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
            capture = _Capture(grabber)
            if capture.crop[:2] != (fs.gx, fs.gy):
                raise RuntimeError('policy and recording window mismatch')
            def dispatch(commands):
                n._wait_idle(pid, 1.0)
                roll.fsm.send_pinned(pid, '\n'.join(commands))
                n._wait_idle(pid, 1.0)

            env.dispatcher = roll.slots.SlotDispatcher(pid, hold_ms=roll.slots.HOLD_MS, send_fn=dispatch)
            stack.callback(capture.finish)
            stack.callback(lambda: env.dispatcher.release_all() if n._proc_starttime(pid) == born else None)
            replay = agent.ReplayProxy(agent.ReplayBuffer(capacity=1500)) if training else None
            overruns = ticks = 0
            def timed_tick(start, deadline, dt, buffer):
                nonlocal overruns, ticks
                if v11_watch.cancel is not None and v11_watch.cancel.is_set():
                    raise RuntimeError('T1 cancelled')
                capture.tick(start, deadline, dt, buffer)
                ticks += 1
                overruns += int(time.monotonic() > deadline)
            rec = roll.run_match(env, session, env.dispatcher, episode_id, learner, opp,
                                 opp_policy=opp_policy, replay=replay, rng=random.Random(rng_seed),
                                 train=training, eps=eps if training else 0., tick_fn=timed_tick if stress else capture.tick,
                                 r_kill=cfg['r_kill'], r_death=cfg['r_death'], terminal=cfg['terminal'],
                                 gamma=cfg['gamma'], pbrs=cfg['pbrs'])
        rec.update(tags, config_hash=cfg.get('config_hash'))
        if stress:
            seconds = playable_seconds(rec)
            if not seconds > 0 or ticks != rec['steps'] or ticks / seconds < 14:
                raise RuntimeError(f'T1 game {iid} episode {episode_id} below 14 Hz: {ticks} ticks in {seconds}s')
            rec.update(valid=False, playable_s=seconds, tick_overruns=overruns, tick_skips=rec['steps']-ticks)
        capture.save(game, rec, tags)
        if stress:
            rec['game_wall_s'] = time.monotonic() - started
        return rec, replay.trs if training else []

    return attempt() if stress else v11_watch.retry(attempt)
