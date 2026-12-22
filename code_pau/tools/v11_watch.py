"""One CPU trainer per farm. Recover ordinary reset failures from committed state."""
import argparse
import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from league import metrics, reset, train


@contextmanager
def exclusive(path):
    with path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def retryable(exc):
    return type(exc) is reset.ResetError and str(exc).startswith('reset_round unverified:') and any(
        reason in str(exc) for reason in ('no_progress_', 'escape_used_but_not_paused_', "['timeout']"))


cancel = None  # Shared by the two spawned workers only.

def retry(attempt, pause=time.sleep, recover=None):
    failures = 0
    while True:
        if cancel is not None and cancel.is_set():
            raise RuntimeError('paired attempt cancelled')
        try:
            return attempt()
        except reset.ResetError as exc:
            if not retryable(exc):
                raise
            print(metrics.now_iso(), 'RESET_RETRY in 30s:', exc, flush=True)
            failures += 1
        if cancel is None:
            pause(30)
        elif cancel.wait(30):
            raise RuntimeError('paired attempt cancelled')
        if recover is not None and failures % 2 == 0:
            # A reset cannot leave the title screen. The normal entry can (game 37, 2026-12-22).
            print(metrics.now_iso(), 'REENTER', recover(), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--git-commit', required=True)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--matches', type=int, default=1000)
    ap.add_argument('--recorder-pid', type=int, required=True)
    a = ap.parse_args()
    if os.environ.get('CUDA_VISIBLE_DEVICES') != '':
        raise SystemExit('CPU only: set CUDA_VISIBLE_DEVICES empty')
    out = a.out.resolve()
    root = Path(os.environ['NIDFARM']).resolve() / 'results'
    if out != root / 's3_v11':
        raise SystemExit('unexpected output directory')
    def attempt():
        args = (Path('/proc') / str(a.recorder_pid) / 'cmdline').read_bytes().split(b'\0')
        if not any(x.endswith(b'clip_recorder.py') for x in args) or os.fsencode(out) not in args:
            raise RuntimeError('missing v11 recorder')
        # Preserve evidence before Trainer restores committed file offsets.
        if (out / 's3_failure.json').exists():
            prev = json.loads((out / 's3_failure.json').read_text())
            if prev['type'] != 'ResetError' or not retryable(reset.ResetError(prev['message'])):
                raise RuntimeError('refusing automatic resume after non-reset failure')
            archive = root / 's3_v11_resets' / str(time.time_ns())
            archive.mkdir(parents=True)
            for name in ('s3_failure.json', 's3_summary.json', 'runner_state.json', 'run.log'):
                (archive / name).write_bytes((out / name).read_bytes())
        tr = train.Trainer(str(out), git_commit=a.git_commit, seed=a.seed, matches_target=a.matches, v11=True)
        tr.reset_sess.load_tolerant = True
        print(metrics.now_iso(), 'TRAIN', os.getpid(), tr.valid_n, tr.cfg['config_hash'], flush=True)
        res = tr.run()
        print(metrics.now_iso(), 'DONE', res['valid_training_matches'], res['PASS'], flush=True)
        return 0 if res['PASS'] else 1
    with exclusive(root / '.s3_v11.lock'):
        return retry(attempt)


if __name__ == '__main__':
    raise SystemExit(main())
