"""Check synchronized frame samples from the isolated :96 game. No live process access."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from tools.sword_obs import fighter, extend


def recorded(row):
    out = []
    for r in row['records']:
        if r['type'] not in (155, 244, 154, 243, 74, 153, 242, 65, 167):
            continue
        obj = {k: r[k] for k in ('id', 'type', 'spr', 'dw1', 'x', 'y', 'facing')}
        obj['prev_x'], obj['prev_y'] = struct.unpack('<ff', struct.pack('<II', *r['fields'][18:20]))
        out.append(obj)
    return out


def check(root):
    labels = json.loads(Path(__file__).with_name('sword_samples.json').read_text())
    clips = {}
    for name in sorted({k.split('/')[0] for k in labels}):
        directory = root / name
        frames = list(map(json.loads, (directory/'frames.jsonl').read_bytes().splitlines()))
        if len(list(directory.glob('????.png'))) != len(frames):
            raise ValueError(f'{name}: frame count differs')
        for i, row in enumerate(frames):
            if row['frame'] != i or (i and row['t'] <= frames[i-1]['t']):
                raise ValueError(f'{name}: frame order differs at {i}')
            with Image.open(directory / f'{i:04d}.png') as im:
                if im.size != (320, 200):
                    raise ValueError('unexpected resolution')
                im.verify()
            obs = extend(np.zeros(10), recorded(row), 244, 155, 1)
            if not np.isfinite(obs).all():
                raise ValueError(f'{name}: nonfinite features at {i}')
        clips[name] = frames
    for key, sample in labels.items():
        name, frame = key.split('/')
        if recorded(clips[name][int(frame)]) != sample:
            raise ValueError(f'{key}: saved fields do not match trace')
    # Fixed camera, standing guard only. Inspect the blade pixels between hand and tip.
    for frame, kind, expected in ((5,244,0),(15,244,1),(48,244,-1),(48,155,-1),(59,155,0),(75,155,1)):
        guard, held = fighter(labels[f'guard01/{frame}'], kind, 1)[:2]
        with Image.open(root/'guard01'/f'{frame:04d}.png') as im:
            rgb = np.asarray(im.convert('RGB'))
        blade = rgb[140:163, 109:130] if kind == 244 else rgb[140:163, 197:221]
        white = (blade.min(axis=2) > 200) & (np.ptp(blade, axis=2) < 25)
        peak = int(white.sum(axis=1).argmax()) + 140
        if (held != 1 or guard != expected or white.sum(axis=1).max() < 5
                or abs(peak - {1:144, 0:151, -1:159}[expected]) > 1):
            raise ValueError(f'guard01/{frame} type {kind}: pose or blade mismatch at {peak}')
    return len(clips), sum(map(len, clips.values())), len(labels)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('recordings', type=Path)
    counts = check(parser.parse_args().recordings)
    print('%d sequences, %d aligned frames, %d recorded samples, 6 standing guard checks' % counts)
