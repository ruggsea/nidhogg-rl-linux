"""Opt-in Castle observations. No game inputs or memory writes. See docs/SWORD_FIELDS.md."""
import math
import struct

import numpy as np

from league import agent, fsm

HAND = {155: 154, 244: 243}
FLYING, DROPPED, FLOOR = 1., .5, -1.
DIM = 25
UNKNOWN = (-2., 0., 0., 0., 0., 0.)

GEOMETRY_DIM = 4
DIM_GEOMETRY = DIM + GEOMETRY_DIM
UNKNOWN_GEOMETRY = (0., 0., 0., 0.)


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


def extend(base, rows, me, them, direction, room_id=None, rooms=None):
    """Append features to a single frame, using the reset binding, never address order.

    room_id is the current room index; the optional scene-extent geometry extension
    (4 features) is appended only when room_id is not None. The 25-D frame is layout
    stable: 10 base + 2 x 7 fighter + 3 blade, then optionally 4 geometry.
    """
    if set((me,them)) != set(HAND) or np.shape(base) != (10,) or not np.isfinite(base).all():
        raise ValueError('invalid base observation or fighter pair')
    player = _one(rows, me)
    blade = loose(rows, player['x'], player['y'], direction) if player else (0.,0.,0.)
    feats = (*fighter(rows,me,direction), *fighter(rows,them,direction), *blade)
    if room_id is not None:
        feats = (*feats, *geometry_features(room_id, player, direction, rooms=rooms))
    return np.asarray((*base, *feats), np.float32)


def pair_frames(obs_me, obs_opp, recs, type_of, dir_of, learner_slot, opp_slot, room_id=None, rooms=None):
    """Both fighters' frames extended, using the reset binding, never address order.

    room_id is forwarded to extend; when provided, both frames gain the 4-D
    geometry extension (29-D total). Extend this signature - never the other way.
    """
    rows = recs + [b for r in recs if (b := r.get("body"))]
    return (extend(obs_me, rows, type_of[learner_slot], type_of[opp_slot], dir_of[learner_slot], room_id=room_id, rooms=rooms),
            extend(obs_opp, rows, type_of[opp_slot], type_of[learner_slot], dir_of[opp_slot], room_id=room_id, rooms=rooms))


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


def _clip_px(px, window):
    if not math.isfinite(px):
        return 0.
    return float(np.clip(px / window, -1., 1.))


_SCENE_ROOM_CACHE = None


def _scene_room():
    global _SCENE_ROOM_CACHE
    if _SCENE_ROOM_CACHE is None:
        from league import geometry, fsm
        _SCENE_ROOM_CACHE = {"room_id": None, "name": "scene", "world": "scene", "layout": "open",
                             "is_arena": False, "width": fsm.X_MAX, "height": fsm.Y_MAX,
                             "f4": 0, "f5": 0, "source": "scene", "instances": None,
                             "grid": geometry._extent_grid(fsm.X_MAX, fsm.Y_MAX)}
    return _SCENE_ROOM_CACHE


def geometry_features(room_id, fighter, direction, rooms=None):
    """Scene-extent geometry extension: (floor, ceiling, ahead, behind).

    Signed, window-clipped distances in the direction-mirrored frame of this
    slot (floor positive = down, ceiling positive = up, ahead positive = forward,
    behind positive = back). The window is the 2.5-body band (±125 px) of the
    sensor in league/geometry.py. Distance values come from the extent grid of the
    given room (or the scene extents when no rooms are injected - the same
    world extents the ten-D base features already use); no collision tiles are
    shipped by the ROOM chunk, so these are heuristic extent facts, not measured
    walls. Returns UNKNOWN_GEOMETRY (four 0.0) when the room cannot be read or
    when the fighter is outside the room extents - never a guessed edge distance.

    Never raises for a bad room, out-of-extent fighter or unreadable dict.
    """
    from league import geometry, fsm
    if direction not in (-1, 1):
        raise ValueError(f"invalid dir_val: {direction}")
    if fighter is None:
        return UNKNOWN_GEOMETRY
    try:
        x = float(fighter["x"]); y = float(fighter["y"])
    except (KeyError, TypeError, ValueError):
        return UNKNOWN_GEOMETRY
    if not (math.isfinite(x) and math.isfinite(y)):
        return UNKNOWN_GEOMETRY
    mirror = x if direction > 0 else (fsm.X_MAX - x)
    room = (rooms.get(room_id) if rooms else None) or _scene_room()
    width, height = room["width"], room["height"]
    if not (width > 0 and height > 0):
        return UNKNOWN_GEOMETRY
    # Mirror the world position into the room's own x-axis (same convention as
    # canonical_obs's me_pos, divided by the room's own width).
    nx = mirror / width
    ny = y / height
    if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
        return UNKNOWN_GEOMETRY
    window = geometry.WINDOW_BODIES * geometry.BODY_SIZE
    rec = geometry.room_sensor(room["room_id"], nx, ny, direction,
                              rooms={room["room_id"]: room})
    floor = rec.get("floor_dist_down")
    ceiling = rec.get("ceiling_dist")
    ahead = rec.get("wall_dist_ahead")
    behind = rec.get("wall_dist_behind")
    if floor is None or ceiling is None or ahead is None or behind is None:
        return UNKNOWN_GEOMETRY
    return (_clip_px(floor, window), -_clip_px(ceiling, window),
            _clip_px(ahead, window), -_clip_px(behind, window))


def expand_geometry(parent):
    """Grown-geometry sibling of expand(): copy the 25-D sword parent's online
    weights unchanged, and leave the four new geometry columns at zero (they are
    untrained; the 10-D base and all sword features keep the trained weights).
    """
    if parent.obs_dim == DIM_GEOMETRY:
        raise ValueError('parent is already geometry-expanded')
    if parent.obs_dim != DIM:
        raise ValueError('expected a twenty-five-input parent')
    child = agent.DoubleDQN(obs_dim=DIM_GEOMETRY, k=parent.k, hidden=parent.hidden, n_actions=parent.n_actions,
                            lr=parent.lr, gamma=parent.gamma, grad_clip=parent.grad_clip,
                            target_sync_every=parent.target_sync_every, n_step=parent.n_step)
    for j, ((w, b), (src, bias)) in enumerate(zip(child.params, parent.params)):
        if not np.isfinite(src).all() or not np.isfinite(bias).all():
            raise ValueError('nonfinite weights')
        if j == 0:
            w.fill(0.)
            w.reshape(parent.k, DIM_GEOMETRY, -1)[:, :DIM] = src.reshape(parent.k, DIM, -1)
        else:
            w[:] = src
        b[:] = bias
    child.sync_target()
    return child


def load(path, sword=False, geometry=False):
    """Load a checkpoint, expanding it through the sword and geometry layouts."""
    pol = agent.DoubleDQN.load(path)
    if sword and pol.obs_dim != DIM and pol.obs_dim != DIM_GEOMETRY:
        pol = expand(pol)
    if geometry and pol.obs_dim != DIM_GEOMETRY:
        pol = expand_geometry(pol)
    return pol
