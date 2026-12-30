"""Opt-in Castle observations. No game inputs or memory writes. See docs/SWORD_FIELDS.md."""
import math
import struct

import numpy as np

from league import agent, fsm

HAND = {155: 154, 244: 243}
FLYING, DROPPED, FLOOR = 1., .5, -1.
DIM = 25
UNKNOWN = (-2., 0., 0., 0., 0., 0.)


def decode(blob):
    """Decode one sampled object. FC and 100 are previous coordinates, not speeds."""
    rec = fsm.decode_record(blob)
    if not rec or rec['dw1'] != fsm.LIVE_DW1 or not fsm.sane(rec):
        return None
    rec['prev_x'], rec['prev_y'] = struct.unpack_from('<ff', blob, 0xFC)
    return rec


def _one(rows, kind, rid=None):
    candidates = [r for r in rows if r['type'] == kind and (rid is None or r['id'] == rid)
                  and r['dw1'] == fsm.LIVE_DW1 and fsm.sane(r)]
    return candidates[0] if len(candidates) == 1 else None


def _motion(r, axis):
    delta = r[axis] - r['prev_' + axis]
    return delta / 8. if math.isfinite(delta) and abs(delta) <= 8 else 0.


def fighter(rows, kind, direction):
    """Guard, possession, two local velocity components, posture and strike."""
    if kind not in HAND or direction not in (-1, 1):
        raise ValueError('invalid binding')
    player = _one(rows, kind)
    if not player:
        return UNKNOWN
    body = _one(rows, 74, player['id'] + 1)
    hand = _one(rows, HAND[kind], player['id'] + 2)
    if not body or abs(body['x'] - player['x']) > 8 or abs(body['y'] - player['y']) > 8:
        return UNKNOWN
    spr = body['spr']
    if spr == 297:
        return (-2., 0., 0., 0., -2., 0.)
    guard, held = -2., 0.
    if hand and abs(hand['x']-player['x']) <= 48 and abs(hand['y']-player['y']) <= 48:
        held = {580: 1., 21: -1.}.get(hand['spr'], 0.)
        # Wind-up, jumping and attacking can put the hand at a normal guard height.
        height = player['y'] - hand['y']
        for sprite, offset, level in ((461,25,1.), (465,19,0.), (463,12,-1.)):
            if held == 1 and spr == sprite and abs(height-offset) <= 1:
                guard = level
    pose = -1. if spr == 255 else 1. if spr in (344,299,301) else 0.
    action = 1. if spr == 356 and held == -1 else -1. if spr in (441,445) and held == 1 else 0.
    return guard, held, direction*_motion(player,'x'), _motion(player,'y'), pose, action


def loose(rows, x, y, direction):
    """Prioritize a thrown sword, then a moving drop, then a floor pickup."""
    candidates = []
    for r in rows:
        if r['dw1'] != fsm.LIVE_DW1 or not fsm.sane(r):
            continue
        dx, dy = r['x']-x, r['y']-y
        if r['type'] in (153,242) and r['spr'] == 211:
            state = FLYING
        elif (r['type'] == 65 and r['spr'] == 211
              and math.isfinite(r['prev_x']) and math.isfinite(r['prev_y'])
              and (r['x'] != r['prev_x'] or r['y'] != r['prev_y'])):
            state = DROPPED
        elif r['type'] == 167 and r['spr'] == 580:
            state = FLOOR
        else:
            continue
        candidates.append((-state, dx*dx+dy*dy, -r['id'], dx, dy))
    if not candidates:
        return 0., 0., 0.
    neg, _, _, dx, dy = min(candidates)
    return direction*dx/400., dy/200., -neg


def extend(base, rows, me, them, direction):
    """Append features to a single frame, using the reset binding, never address order."""
    if set((me,them)) != set(HAND) or np.shape(base) != (10,) or not np.isfinite(base).all():
        raise ValueError('invalid base observation or fighter pair')
    player = _one(rows, me)
    blade = loose(rows, player['x'], player['y'], direction) if player else (0.,0.,0.)
    return np.asarray((*base, *fighter(rows,me,direction), *fighter(rows,them,direction), *blade), np.float32)


def pair_frames(obs_me, obs_opp, recs, type_of, dir_of, learner_slot, opp_slot):
    """Both fighters' frames extended, using the reset binding, never address order."""
    rows = recs + [b for r in recs if (b := r.get("body"))]
    return (extend(obs_me, rows, type_of[learner_slot], type_of[opp_slot], dir_of[learner_slot]),
            extend(obs_opp, rows, type_of[opp_slot], type_of[learner_slot], dir_of[opp_slot]))


def expand(parent):
    """Copy the winning policy's online weights, preserving the original per-frame layout."""
    if parent.obs_dim != 10:
        raise ValueError('expected a ten-input parent')
    child = agent.DoubleDQN(obs_dim=DIM, k=parent.k, hidden=parent.hidden, n_actions=parent.n_actions,
                            lr=parent.lr, gamma=parent.gamma, grad_clip=parent.grad_clip,
                            target_sync_every=parent.target_sync_every, n_step=parent.n_step)
    for j, ((w,b),(src,bias)) in enumerate(zip(child.params,parent.params)):
        if not np.isfinite(src).all() or not np.isfinite(bias).all():
            raise ValueError('nonfinite weights')
        if j == 0:
            w.fill(0.)
            w.reshape(parent.k,DIM,-1)[:,:10] = src.reshape(parent.k,10,-1)
        else:
            w[:] = src
        b[:] = bias
    child.sync_target()
    return child


def load(path, sword=False):
    """Load a checkpoint, expanding it to the 25-D sword layout when sword is on."""
    pol = agent.DoubleDQN.load(path)
    return expand(pol) if sword and pol.obs_dim != DIM else pol
