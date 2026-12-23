"""One line per run without rounds: progress, speed, results. Usage: python3 -m tools.stream_status RESULTS_FOLDER"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools import baseline_runs
from tools.stream_train import steps_per_s


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float('nan')


for run in sorted(p for o in baseline_runs.STREAM for p in Path(sys.argv[1]).glob(f'{o}-w*-s*')):
    rows = [json.loads(x) for x in (run/'matches.jsonl').open()] if (run/'matches.jsonl').exists() else []
    tests = [json.loads(x) for x in (run/'eval_matches.jsonl').open()] if (run/'eval_matches.jsonl').exists() else []
    lost = [json.loads(x) for x in (run/'dropped.jsonl').open()] if (run/'dropped.jsonl').exists() else []
    drops = [d['reason'].split(':')[0] for d in lost]
    if not rows:
        print(run.name, 'no matches yet, tests', len(tests)); continue
    at = [datetime.fromisoformat(r['finished_at'].replace('Z', '+00:00')) for r in rows]
    now = datetime.now(timezone.utc)
    last = rows[-100:]
    speed = [v for v in map(steps_per_s, last) if v]
    frames = [v for r in last for v in r.get('frames_per_s') or []]
    print(f"{run.name}: {len(rows)} matches, {sum((now-t).total_seconds() < 1800 for t in at)*2}/h, last {(now-at[-1]).total_seconds():.0f}s ago,"
          f" steps_per_s mean {mean(speed):.2f} min {min(speed, default=0):.2f}, pictures per s mean {mean(frames):.1f} min {min(frames, default=0):.1f}, against copies {mean(r['opp_id'].startswith('copy_') for r in last):.2f},"
          f" dropped { {d: drops.count(d) for d in set(drops)} }, failure {(run/'s3_failure.json').exists()}")
    for opp in ('scripted_anchor', 's2_anchor'):
        part = []
        for p in sorted({t['test_point'] for t in tests}):
            t = [x for x in tests if x['test_point'] == p and x['opp_id'] == opp]
            part.append(f"{p}: {sum(x['outcome'] == 'win' for x in t)}/{len(t)} wins, rooms {mean(x['net_rooms'] for x in t):+.2f}"
                        + (f", {again} played again" if (again := sum(d.get('test_point') == p and d['opp_id'] == opp for d in lost)) else ''))
        print('   tests', opp, '|', ' | '.join(part))
