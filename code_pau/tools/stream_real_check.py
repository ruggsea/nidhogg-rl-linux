"""Rebuild the learner's side of real matches from their position logs and compare with the stored transitions.
Usage: python3 -m tools.stream_real_check RUN_FOLDER [MATCHES]"""
import json, sys
from pathlib import Path
import numpy as np
from league import agent
from tools.stream_train import side

run, count = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 20
cfg = json.loads((run/'run_config.json').read_text())
rows = [json.loads(x) for x in (run/'matches.jsonl').open()]
picked = [r for r in rows if r['outcome'] != 'timeout'][:count//2] + rows[-(count - count//2):]
s2 = agent.DoubleDQN.load(cfg['anchors']['s2_anchor']['path'])
steps = 0
for r in picked:
    records = [json.loads(x) for x in (run/r['position_log']).open()]
    mine = side(cfg, r, records, r['learner_slot'], s2, r['episode_id'])
    old = agent.read_transitions(run/'transitions'/f"m{r['global_match']:05d}.npz")
    assert len(mine) == len(old)
    for a, b in zip(mine, old):
        assert a[1] == b[1] and a[2] == b[2] and np.array_equal(a[3], b[3]) and np.array_equal(a[6], b[6]), (r['global_match'], a, b)
        assert abs(a[5] - b[5]) < 1e-6 and a[7] == b[7], (r['global_match'], a, b)
    other = side(cfg, r, records, 3 - r['learner_slot'], s2, 1)
    assert np.isfinite([t[5] for t in other]).all()
    steps += len(mine)
print('OK', len(picked), 'matches', steps, 'moments', {o: sum(r['outcome'] == o for r in picked) for o in ('win', 'loss', 'timeout')})
