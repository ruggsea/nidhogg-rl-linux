"""Independent comparison of the served page with committed training files. CPU only."""
from datetime import datetime
from html import unescape
import json
from pathlib import Path
import re
from urllib.request import urlopen

import numpy as np


def numbers(html):
    text = unescape(re.sub('<[^>]+>', ' ', html)).replace(',', '')
    return re.findall(r'[0-9]+(?:[.][0-9]+)?', text)


def verify(html, root):
    expected, details, clips, bars, wins = [], [], [], [], []
    versions = sorted([int(d.name[4:]) for d in root.iterdir() if d.is_dir() and
                       re.fullmatch('s3_v[1-9][0-9]*', d.name) and int(d.name[4:]) >= 3], reverse=True)
    summaries = 0
    for version in versions:
        d = root / f's3_v{version}'
        state = d / 'runner_state.json'
        if not state.exists():
            continue
        s = json.loads(state.read_bytes())
        if not s['valid_n']:
            continue
        date = datetime.strptime(s['finished_at'], '%Y-%m-%dT%H:%M:%SZ').strftime('%Y-%m-%d').split('-')
        starts = len({json.loads((d / 'run_config.json').read_bytes())['seed']})
        with (d / 'matches.jsonl').open() as f:
            raw = [json.loads(next(f)) for _ in range(s['global_match'])]
        rows = [r for r in raw if r['outcome'] != 'aborted']
        n = len(rows)
        assert n == s['valid_n']
        report = d / 's3_summary.json'
        if report.exists():
            res = json.loads(report.read_bytes())
            if res['commit_seq'] == s['commit_seq']:
                assert res['valid_training_matches'] == n
                summaries += 1
        results = [r['outcome'] for r in rows]
        w, l, t = [results.count(kind) for kind in ('win', 'loss', 'timeout')]
        assert w + l + t == n
        if not expected:
            latest = [version, n, starts, w, l, t]
            source = date
            assert results == re.findall('<i class="([a-z]+)"', html)
            assert ('Most matches time out.' in html) == (t > n / 2)
        rooms = steps = moves = keys = 0
        for row in rows:
            gm = row['global_match']
            rooms += row['room_transitions']
            with np.load(d / 'transitions' / f'm{gm:05}.npz', allow_pickle=False) as z:
                a, b = z['obs'].T, z['next_obs'].T
                valid = np.logical_and.reduce([~z['done'].astype(bool), a[7] == 1, a[6] == b[6]])
                steps += int(np.count_nonzero(valid))
                moves += int(np.count_nonzero(valid & (b[2] - a[2] > 0)))
                act = z['action']
                keys += int(np.count_nonzero(valid & ((act == 1) | (act == 7) | (act == 8))))
            movie = root / f's3_v{version}_clips' / f'{gm:06}.mp4'
            if movie.exists():
                meta = json.loads(movie.with_suffix('.json').read_bytes())
                assert meta['global_match'] == gm and meta['outcome'] == row['outcome']
                clips.append((version, gm, row['outcome']))
        expected.extend([version, n, starts, *[f'{100*x/n:.1f}' for x in (w,l,t)], f'{rooms/n:.2f}'])
        if steps:
            expected.extend(f'{100*x/steps:.1f}' for x in (moves, keys))
        details.extend([version, *date, n, starts, len(raw)-n, w, l, t, rooms, moves, steps, keys])
        if steps:
            details.append(f'{100*keys/steps:.1f}')
        bars.append((rooms/n, moves, keys, steps))
        wins.append((version, w/n))
    assert expected, 'no results to compare'
    top = max(x[0] for x in bars) or 1
    meters = [(float(a),float(b)) for a,b in re.findall('<progress .*?value="(.*?)" max="(.*?)"',html)]
    assert meters == [pair for room,m,k,g in bars for pair in [(room,top), (m,g), (k,g)] if pair[1]]
    clips.sort(reverse=True)
    assert re.findall('data-clip="(.*?)"', html) == [f'{v}/{m}' for v,m,_ in clips]
    playlist = html.split('<div class="playlist">')[-1]
    assert re.findall(r'<small>v[0-9]+ &middot; (.*?)</small>', playlist) == [c[2] for c in clips]
    media = []
    if clips:
        v, m, outcome = clips[0]
        assert f'src="/clip/{v}/{m}"' in html and f'Match {m} &middot; {outcome}</p>' in html
        media = [v, m, *[x for v,m,_ in clips for x in (m,v)]]
    # Fixed S3 and per-100 units. Include the comparative sentence only when drawn.
    comparison = []
    if 'more rooms per match' in html:
        assert bars[0][0] > bars[1][0] and wins[0][1] <= wins[1][1]
        comparison = [wins[1][0]]
    active = re.search('Training v([0-9]+)</b>', html)
    current = [int(active[1])] if active else []
    if current:
        assert current[0] in versions
    wanted = list(map(str, [*current, *comparison, 3, *latest, *media[:2], *current, *media[2:],
                            100, *expected, 3, *source, *details]))
    got = numbers(html)
    if got != wanted:
        mismatch = next((i for i,(a,b) in enumerate(zip(got,wanted)) if a!=b), min(len(got),len(wanted)))
        raise ValueError(f'number {mismatch}: page {got[mismatch:mismatch+3]}, files {wanted[mismatch:mismatch+3]}')
    print(f'{len(got)} numbers, {len(bars)} runs, {summaries} current reports, {len(clips)} clips agree')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    with urlopen('http://127.0.0.1:8791/', timeout=10) as response:
        verify(response.read().decode(), Path.home() / 'nf-p/pau86/results')
