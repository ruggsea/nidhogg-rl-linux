"""One isolated CPU stress level. The caller owns processes and host safety."""
import math
from pathlib import Path
import time

from league import metrics, train
from tools import game_actor, paired_train


MEASURED = 20


def check_cancel(cancel):
    if cancel.is_set():
        raise RuntimeError('T1 cancelled')


class Stress(paired_train.Paired):
    def _config(self, *args):
        self.settings = game_actor.stress_settings(len(self.workers))
        cfg = super()._config(*args)
        cfg.pop('config_hash')
        cfg.update(self.settings, measured=MEASURED, reset_retry=False)
        cfg['code_sha256']['../tools/t1_run.py'] = metrics.file_sha256(__file__)
        cfg['config_hash'] = metrics.canonical_hash(cfg)
        return cfg

    def _collect(self):
        batch = super()._collect()
        check_cancel(self.cancel)
        if [r['game_instance'] for r, _ in batch] != self.cfg['instances']:
            raise RuntimeError('incomplete stress round')
        games = []
        for row, _ in batch:
            seconds, wall = row['playable_s'], row['game_wall_s']
            if not all(math.isfinite(x) and x > 0 for x in (seconds, wall)):
                raise RuntimeError('invalid game timing')
            hz = row['steps']/seconds
            if hz < 14 or row['tick_skips']:
                raise RuntimeError(f"game {row['game_instance']} below 14 Hz or skipped ticks: {hz}")
            row.update(measured=row['episode_id'] <= MEASURED, step_hz=hz, valid=False)
            games.append({k: row[k] for k in ('episode_id', 'game_instance', 'measured', 'duration_s',
                          'game_wall_s', 'playable_s', 'steps', 'step_hz', 'tick_overruns', 'tick_skips', 'read_drops')})
        self.round_info = dict(games=games, slowest_game_s=max(g['game_wall_s'] for g in games),
                               collection_s=time.monotonic()-self.round_start)
        self.learning_start = time.monotonic()
        return batch

    def _learn(self, row, trs):
        check_cancel(self.cancel)
        super()._learn(row, trs)
        check_cancel(self.cancel)
        info = self.round_info
        info['learner_s'] = time.monotonic()-self.learning_start
        if info['learner_s'] > info['slowest_game_s']:
            raise RuntimeError(f"learner {info['learner_s']}s exceeds slowest game {info['slowest_game_s']}s")


def run_level(out: Path, ids: list[int], workers: dict, commit: str, cancel) -> dict:
    """Use a fresh directory, a dedicated executor per game, and a shared cancellation event."""
    try:
        check_cancel(cancel)
        expected = game_actor.stress_settings(len(ids))['instances']
        if ids != expected or set(workers) != set(ids) or len({id(w) for w in workers.values()}) != len(ids):
            raise ValueError('T1 requires consecutive IDs and separate workers')
        tr = Stress(str(out), 'base-death-cost', 0, workers, git_commit=commit, new_run=True,
                    baseline_path=train.LOCKED_BASELINE, baseline_sha=train.LOCKED_BASELINE_SHA)
        tr.cancel = cancel
        rounds = []
        start = time.monotonic()
        while tr.valid_n < MEASURED:
            check_cancel(cancel)
            tr.round_start = time.monotonic()
            tr._match_once()
            check_cancel(cancel)
            info = tr.round_info
            info.update(round_number=len(rounds)+1, wall_s=time.monotonic()-tr.round_start)
            rounds.append(info)
            metrics.append_fsync(out/'rounds.jsonl', info)
        wall = time.monotonic()-start
        result = dict(valid=False, width=len(ids), measured=MEASURED, completed=tr.valid_n,
                      extras=tr.valid_n-MEASURED, rounds=rounds, wall_s=wall,
                      matches_per_hour=3600*tr.valid_n/wall, measured_per_hour=3600*MEASURED/wall,
                      min_step_hz=min(r['step_hz'] for r in tr.matches), reset_errors=0,
                      config_hash=tr.cfg['config_hash'], train_steps=tr.learner.train_steps)
        metrics.atomic_json(out/'t1.json', result)
        return result
    except BaseException:
        cancel.set()
        raise
