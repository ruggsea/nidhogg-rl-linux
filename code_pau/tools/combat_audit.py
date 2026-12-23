"""Replay the live death counter against a hand-labelled Castle recording and its position log."""
import argparse
import bisect
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from league import fsm, metrics
from tools.combat import Combat
from tools.s0_measure import arrow_and_dir_frame


def arrows(video, meta):
    if metrics.file_sha256(video) != meta['video_sha256']:
        raise ValueError('wrong recording')
    times = meta['frame_rel_t_s']
    if len(times) != meta['frame_count'] or not all(a < b for a,b in zip(times, times[1:])):
        raise ValueError('bad recording timestamps')
    owners = []
    cmd = ['ffmpeg', '-v', 'error', '-i', str(video), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as stream:
        for _ in times:
            pixels = stream.stdout.read(320*200*3)
            if len(pixels) != 320*200*3:
                raise ValueError('short recording')
            color, _ = arrow_and_dir_frame(np.frombuffer(pixels, np.uint8).reshape((200,320,3)))
            owners.append({'yellow': 1, 'orange': 2, None: 0}[color])
        if stream.stdout.read() or stream.wait():
            raise ValueError('extra frames or decoding failure')
    return owners


def game_rooms(path, start):
    # Use the independent game log, from the recorded round's center to its next stats screen.
    found = []
    for line in path.read_text().splitlines():
        m = re.match(r'^(\d+):(\d+):(\d+) H\d+ \[room\] (\w+)', line)
        if not m:
            continue
        h, minute, s = map(int, m.groups()[:3])
        stamp = h*3600 + minute*60 + s
        if not found and stamp == start and m[4] == 'rCastleCenter':
            found.append(m[4])
        elif found:
            if m[4] == 'rMatchStats':
                return found
            if m[4] != found[-1]:
                found.append(m[4])
    raise ValueError('missing game log or stats')


def audit(root, item):
    name, game, episode = item['run'], item['game'], item['episode']
    d = root/name
    match = json.loads((d/'matches.jsonl').read_text().splitlines()[episode-1])
    stem = d/f'game-{game}'/'clips'/f'{episode:06d}'
    meta = json.loads(stem.with_suffix('.json').read_text())
    if (match['match_number'] != episode or match['game_instance'] != game or
            any(meta[k] != match[k] for k in ('option','random_start','game_instance','match_number',
                                              'learner_slot','config_hash','room_seq'))):
        raise ValueError('incorrect match identity')
    path = d/match['position_log']
    if metrics.file_sha256(path) != match['position_sha256']:
        raise ValueError('incorrect position file')
    owners = arrows(stem.with_suffix('.mp4'), meta)
    detector = Combat()
    rooms, events, flips = [], [], []
    for step, line in enumerate(path.read_bytes().splitlines()):
        r = json.loads(line)
        if r['episode_id'] != episode or r['step'] != step:
            raise ValueError('wrong step')
        room = r['room']
        if not rooms or rooms[-1] != room:
            rooms.append(room)
        if r.get('event') == 'terminal':
            break
        t = r['monotonic_ns']/1e9 - meta['match_start_mono_s']
        frame = bisect.bisect_right(meta['frame_rel_t_s'], t)-1
        prev = detector.owner
        deaths = detector.step(room, r['players'], owners[frame] if frame >= 0 else 0)
        if prev != detector.owner:
            flips.append([frame, detector.owner])
        for slot, cause in deaths.items():
            events.append([frame, slot, cause])
    h,m,s = map(int, item['center_utc'].split(':'))
    names = game_rooms(root/f'game-{game}-online.log', h*3600+m*60+s)
    if rooms != match['room_seq'] or names != [fsm.ROOM_MAP[k] for k in rooms]:
        raise ValueError(f'room disagreement: {rooms} {names}')
    if step != match['steps']:
        raise ValueError('incomplete position log')
    # Compare one-to-one within the labelled interval plus up to five 15 Hz frames
    # for the interval between visible impact and the confirmed death animation.
    remaining = events.copy()
    for lo, hi, victim, cause in item['hand']:
        hit = next((e for e in remaining if e[1:] == [victim, cause] and lo-5 <= e[0] <= hi+5), None)
        if hit is None:
            raise ValueError(f'unmatched hand label: {lo,hi,victim,cause}')
        remaining.remove(hit)
    if remaining:
        raise ValueError(f'unmatched counter events: {remaining}')
    return dict(run=name, game=game, episode=episode, learner=match['learner_slot'], rooms=names,
                old=[match['kills_ours'],match['kills_theirs']], events=events, go=flips,
                video_sha256=meta['video_sha256'], position_sha256=match['position_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('labels', type=Path)
    args = parser.parse_args()
    cases = json.loads(args.labels.read_text())
    results = [audit(args.archive, case) for case in cases]
    if len({r['video_sha256'] for r in results}) != 5:
        raise ValueError('expected five distinct recordings')
    for result in results:
        print(json.dumps(result))
