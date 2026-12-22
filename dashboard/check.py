"""Read the source independently. Check the HTML table, strip, clips and both plotted lines."""
from datetime import datetime
from html import unescape
import json
from math import ceil, floor, fsum
import os
from pathlib import Path
import re
from urllib.request import urlopen

import numpy as np
import runs


def records(folder, states):
    cfg = json.loads((folder/'run_config.json').read_bytes())
    state = json.loads(states[folder] if states else (folder/'runner_state.json').read_bytes())
    offset = state['offsets']['matches.jsonl']
    limit = offset['bytes'] if isinstance(offset, dict) else offset
    raw = []
    if limit:
        with (folder/'matches.jsonl').open('rb') as f:
            raw = list(map(json.loads, f.read(limit).splitlines()))
    matches = [r for r in raw if r['outcome'] != 'aborted']
    assert len(matches) == state['valid_n']
    return cfg, state, matches, len(raw)-len(matches)


def values(row):
    return [unescape(re.sub('<[^>]+>', '', value)).strip() for value in re.findall('<td>(.*?)</td>',row)]


def check_rows(html, folder, cfg, state, rows, aborted, base):
    n = len(rows)
    results = [r['outcome'] for r in rows]
    counts = [results.count(kind) for kind in ('win','loss','timeout')]
    kills, deaths, total = ('kills','deaths','return') if base else ('kills_ours','kills_theirs','return_total')
    stats = [sum(r[k] for r in rows) for k in (kills, deaths)]
    stats.append(sum(r['room_transitions'] for r in rows) if all('room_transitions' in r for r in rows) else None)
    returns = [m[total] for m in rows]
    steps = moves = keys = 0
    has_steps = not base or len(state.get('transitions',[])) == n
    if has_steps:
        for row in rows:
            gm = row['match_number'] if base else row['global_match']
            with np.load(folder/'transitions'/('m%05d.npz'%gm), allow_pickle=False) as t:
                x, y = t['obs'].T, t['next_obs'].T
                valid = np.logical_and.reduce([~t['done'].astype(bool), x[7]==1, x[6]==y[6]])
                steps += int(np.count_nonzero(valid))
                moves += int(np.count_nonzero(valid & (y[2]-x[2] > 0)))
                a = t['action']
                keys += int(np.count_nonzero(valid & ((a==1)|(a==7)|(a==8))))
    rates = [str(n), f'{fsum(returns)/n:+.2f}', *[f'{100*c/n:.1f}' for c in counts],
             *[f'{x/n:.2f}' if x is not None else '—' for x in stats],
             *[f'{100*x/steps:.1f}%' if steps else '—' for x in (moves, keys)]]
    date = datetime.fromisoformat(state['finished_at'].replace('Z','+00:00')).date()
    raw = [str(date),str(aborted),*map(str,counts),*[str(x) if x is not None else '—' for x in stats],
           *[f'{x:,}' if has_steps else '—' for x in (steps,moves,keys)]]
    assert rates in html and raw in html, (folder.name, rates,raw)
    return results, returns


def check_plots(html, groups):
    actual = {(k,int(w)): coords for w,k,coords in re.findall(
        r'data-window="(\d+)" data-series="([a-z0-9_-]+)">.*?<polyline points="([^"]+)"', html)}
    expected = {}
    for group in groups:
        if not group:
            continue
        xmax = max(len(data[0]) for data in group.values())
        means = {k:[fsum(v[max(0,i-50):i])/min(50,i) for i in range(10,len(v)+1)] for k,(_,v) in group.items()}
        ys = [0]+[y for seq in means.values() for y in seq]
        low, high = floor(min(ys)*2)/2, ceil(max(ys)*2)/2
        for key,(out,_) in group.items():
            if means[key]:
                expected[key,50] = [((i/xmax)*363+43,266-242*(v-low)/(high-low or 1))
                                    for i,v in enumerate(means[key],10)]
                expected[key,100] = [((i/xmax)*363+43,417-108*out[max(i-100,0):i].count('timeout')/min(100,i))
                                     for i in range(10,len(out)+1)]
    assert actual.keys()==expected.keys()
    for key, points in expected.items():
        coords = np.array([p.split(',') for p in actual[key].split()],float)
        np.testing.assert_allclose(coords,points,atol=.005001,rtol=0)
    return sum(map(len,expected.values()))


def verify(html, root, history=None, hosted=False, states=None):
    dirs = {str(k):path for parent in (history,root) if parent for k,path in runs.folders(parent)
            if (path/'runner_state.json').exists()}
    tables = [values(row) for row in re.findall('<tr[^>]*>(.*?)</tr>',html,re.S)]
    old, new, clips = {}, {}, set()
    for k, d in dirs.items():
        cfg,s,rows,aborted = records(d,states)
        base = k.startswith('base-')
        if base:
            assert cfg.get('valid') is True and cfg['config_hash'] == s['config_hash']
            new[k] = ([], [])
        if base and cfg.get('terminal'):
            term = cfg['terminal']
            scores = [term['win'],term['loss'],term['timeout'],cfg['r_kill'],cfg.get('r_death',-cfg['r_kill'])]
            rows_of_scores = re.findall('<tr class="reward">(.*?)</tr>',html)
            assert scores in [[float(x) for x in values(t)] for t in rows_of_scores]
        if not rows:
            continue
        (new if base else old)[k] = check_rows(tables,d,cfg,s,rows,aborted,base)
        if not base:
            continue
        for row in rows:
            gm = row['match_number']
            game = str(row['game_instance'])
            parent = d/('game-'+game)/'clips' if base else d.with_name(d.name+'_clips')
            movie = parent / f'{gm:06}.mp4'
            if movie.exists():
                meta=json.loads(movie.with_suffix('.json').read_bytes())
                assert meta['outcome']==row['outcome']
                if base:
                    assert all(meta[key]==row[key] for key in ('option','game_instance','random_start','match_number'))
                clips.add(f'{k}/'+(game+'-' if base else '')+str(gm))
    assert 'v11' not in html and '/clip/11' not in html
    if not new:
        assert 'Baseline restarting after a counting fix' in html and 'UTC' in html
        assert '<details class="earlier"><summary>Earlier runs (before the position fix)' in html
        assert not re.search(r'data-clip=|<video|<svg|data-strip=|base-death-|v11|Watch live',html)
        print(f'Restart notice and {len(old)} collapsed historical runs verified')
        return
    assert set(re.findall('data-clip="(.*?)"',html)) == clips
    strips = re.findall(r'data-strip="(.*?)".*?class="strip"[^>]*>(.*?)</div>', html, re.S)
    assert {k for k,_ in strips} == set(new)
    for key, marks in strips:
        assert re.findall('<i class="([a-z]+)"',marks) == new[key][0]
        w,l,t = [new[key][0].count(x) for x in ('win','loss','timeout')]
        assert f'{w+l+t} matches · {w} W / {l} L / {t} T' in html
    assert old or new
    points = check_plots(html,[old,new] if 'class="intro"' in html else [new])
    print(f'{len(dirs)} runs, {len(clips)} clips, {points} plotted points agree')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    port = int(os.environ.get('NID_VIEW_PORT',8793))
    def snapshot():
        return {d: (d/'runner_state.json').read_bytes() for src in (runs.HISTORY,runs.ROOT) if src
                for _,d in runs.folders(src) if (d/'runner_state.json').exists()}

    for path in ('/', '/b'):
        # Read exactly the bytes the page saw, even when a new pair arrives during verification.
        for attempt in range(3):
            before = snapshot()
            with urlopen(f'http://127.0.0.1:{port}'+path,timeout=30) as response:
                html = response.read().decode()
            if before == snapshot():
                verify(html, runs.ROOT, runs.HISTORY, states=before)
                break
        else:
            raise SystemExit('Run changed during every page fetch. Check again.')
