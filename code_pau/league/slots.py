"""league/slots.py - dynamic dir_of[slot], canonical obs/actions, atomic spy_edge dispatch, scripted baseline.

Built per PLAN_SELFPLAY.md (d625ba3) + fd9f4fe + 1a030a4 + S0 HOLD_MS=80:
  * Dynamic per-match slot binding from untouched spawn_x ({897.0, 1023.0} +- 10 px):
      left_spawner (dir=+1) -> end_room=32 (rCastleRightEnd)
      right_spawner (dir=-1) -> end_room=26 (rCastleLeftEnd)
  * Exclusive batched kd/ku (`spy_edge`) actuation via nidspy with HOLD_MS=80 ms tracking
    (atomic across P1+P2; impulsive attack/jump keys release for >=1 step before re-triggering).
  * Mirror-invariant canonical observations (dx, dy, me_x_norm, facings, room_d, arrow_rel, t_rem).
  * Deterministic scripted baseline operating in canonical space for either slot and direction.
"""
from __future__ import annotations

import math
import random
import time

import numpy as np

from league import fsm

HOLD_MS = 80
SPAWN_LEFT_X = 897.0
SPAWN_RIGHT_X = 1023.0
SPAWN_TOL = 10.0

KEYS = {
    1: {"left": "a", "right": "d", "up": "w", "down": "s", "attack": "f", "jump": "g"},
    2: {"left": "Left", "right": "Right", "up": "Up", "down": "Down", "attack": "m", "jump": "n"},
}

# Room distance d in {-3..+3} for dir=+1; rCastleSuddenDeath (33) maps to d=0 (1a030a4).
ROOM_BASE_D = {26: -3, 27: -2, 28: -1, 29: 0, 30: 1, 31: 2, 32: 3, 33: 0}

ACTIONS = (
    "idle",
    "advance",
    "retreat",
    "up",
    "down",
    "attack",
    "jump",
    "advance_attack",
    "advance_jump",
)
ACTION_SEMANTICS = {
    "idle": (),
    "advance": ("advance",),
    "retreat": ("retreat",),
    "up": ("up",),
    "down": ("down",),
    "attack": ("attack",),
    "jump": ("jump",),
    "advance_attack": ("advance", "attack"),
    "advance_jump": ("advance", "jump"),
}
IMPULSIVE_ROLES = frozenset({"attack", "jump"})
OPPOSITE_KEY = {
    "a": "d", "d": "a", "w": "s", "s": "w",
    "Left": "Right", "Right": "Left", "Up": "Down", "Down": "Up",
}
OBS_DIM = 10


def bind_match_dirs(spawn_x_by_slot):
    """Bind per-match dir_of[slot], end_room_of[slot], and end_room_slot from rCastleCenter spawns."""
    if 1 not in spawn_x_by_slot or 2 not in spawn_x_by_slot:
        raise ValueError(f"missing slot in spawn_x_by_slot: {spawn_x_by_slot}")
    x1, x2 = float(spawn_x_by_slot[1]), float(spawn_x_by_slot[2])
    if not (math.isfinite(x1) and math.isfinite(x2)) or abs(x1 - x2) < 20.0:
        raise ValueError(f"ambiguous spawn_x separation: {spawn_x_by_slot}")
    left_slot = 1 if x1 < x2 else 2
    right_slot = 3 - left_slot
    dir_of = {left_slot: 1, right_slot: -1}
    end_room_of = {left_slot: 32, right_slot: 26}
    end_room_slot = {32: left_slot, 26: right_slot}
    return dir_of, end_room_of, end_room_slot


def arena_d(room_idx, dir_val):
    """Signed room coordinate d in {-3..+3} relative to a fighter with dir_val in {+1, -1}."""
    if dir_val not in (-1, 1):
        raise ValueError(f"invalid dir_val: {dir_val}")
    if room_idx not in ROOM_BASE_D:
        return 0
    return ROOM_BASE_D[room_idx] * dir_val


def potential(room_idx, dir_val, done=False):
    """Ng et al. (1999) PBRS potential: Phi(d)=0.15*d on arena rooms, 0.0 on terminal/room 33."""
    if done or room_idx not in ROOM_BASE_D:
        return 0.0
    return 0.15 * float(arena_d(room_idx, dir_val))


def pbrs_room_reward(room_prev, room_next, dir_val, done=False, gamma=0.999):
    """Compute gamma * Phi(s') - Phi(s) with Phi(terminal)=0.0 on done=True (1a030a4)."""
    phi_prev = potential(room_prev, dir_val, done=False)
    phi_next = potential(room_next, dir_val, done=done)
    return gamma * phi_next - phi_prev


def choose_slots(rng=None, mirror=False):
    """Return (learner_slot, opp_slot) with 50/50 P1/P2 randomization unless mirror debug is set."""
    if mirror:
        return 1, 2
    r = rng if rng is not None else random
    learner = r.choice((1, 2))
    return learner, 3 - learner


def action_name(action_id):
    if isinstance(action_id, str):
        if action_id not in ACTION_SEMANTICS:
            raise ValueError(f"unknown action: {action_id}")
        return action_id
    return ACTIONS[int(action_id)]


def action_keys(slot, action_id, dir_val):
    """Map canonical action to (keysyms, impulsive_keysyms) for `slot` and `dir_val`."""
    if slot not in KEYS:
        raise ValueError(f"invalid slot: {slot}")
    if dir_val not in (-1, 1):
        raise ValueError(f"invalid dir_val: {dir_val}")
    name = action_name(action_id)
    km = KEYS[slot]
    out, imp = [], []
    for role in ACTION_SEMANTICS[name]:
        if role == "advance":
            sym = km["right"] if dir_val > 0 else km["left"]
        elif role == "retreat":
            sym = km["left"] if dir_val > 0 else km["right"]
        else:
            sym = km[role]
        out.append(sym)
        if role in IMPULSIVE_ROLES:
            imp.append(sym)
    return tuple(out), tuple(imp)


def _norm_face(rec, dir_val):
    f = rec.get("facing") if rec else None
    if f is None:
        return 0.0
    fv = float(f)
    return fv * dir_val if (math.isfinite(fv) and abs(fv) <= 1.0) else 0.0


def canonical_obs(slot, dir_val, me_rec, them_rec, room_idx, arrow_owner=0, t_remaining=90.0, t_max=90.0):
    """Build mirror-invariant float32[OBS_DIM] observation for `slot` with `dir_val`."""
    if dir_val not in (-1, 1):
        raise ValueError(f"invalid dir_val: {dir_val}")
    me_alive = 1.0 if me_rec is not None else 0.0
    them_alive = 1.0 if them_rec is not None else 0.0
    me_x = float(me_rec["x"]) if me_rec else 0.0
    me_y = float(me_rec["y"]) if me_rec else 192.0
    them_x = float(them_rec["x"]) if them_rec else me_x
    them_y = float(them_rec["y"]) if them_rec else me_y
    me_face = _norm_face(me_rec, dir_val)
    them_face = _norm_face(them_rec, dir_val)
    dx = (them_x - me_x) * dir_val / 400.0 if (me_rec and them_rec) else 0.0
    dy = (them_y - me_y) / 200.0 if (me_rec and them_rec) else 0.0
    me_pos = (me_x if dir_val > 0 else (fsm.X_MAX - me_x)) / fsm.X_MAX if me_rec else 0.5
    room_d = float(arena_d(room_idx, dir_val)) / 3.0
    if arrow_owner == slot:
        arrow_rel = 1.0
    elif arrow_owner == (3 - slot):
        arrow_rel = -1.0
    else:
        arrow_rel = 0.0
    t_frac = max(0.0, min(1.0, float(t_remaining) / max(1e-6, float(t_max))))
    return np.array(
        [dx, dy, me_pos, me_y / fsm.Y_MAX, me_face, them_face, room_d, arrow_rel, t_frac, me_alive - them_alive],
        dtype=np.float32,
    )


def scripted_action(obs, step_idx=0):
    """Deterministic scripted baseline operating on canonical_obs -> action index."""
    dx = float(obs[0]) * 400.0
    arrow_rel = float(obs[7])
    # Opp has GO arrow or is far ahead: advance toward opp / end room; hop every 12th step.
    if arrow_rel < -0.5 or dx > 46.0:
        return ACTIONS.index("advance_jump") if (step_idx % 12 == 11) else ACTIONS.index("advance")
    # Opp is behind us: run forward if we own the GO arrow, else turn/retreat to engage.
    if dx < -18.0:
        if arrow_rel > 0.5:
            return ACTIONS.index("advance_jump") if (step_idx % 12 == 11) else ACTIONS.index("advance")
        return ACTIONS.index("retreat")
    # In fencing range [-18, 46]: lunge/attack and mix guard height deterministically.
    if dx > 22.0:
        return ACTIONS.index("advance_attack") if (step_idx % 2 == 0) else ACTIONS.index("advance")
    phase = step_idx % 4
    if phase in (0, 2):
        return ACTIONS.index("attack")
    return ACTIONS.index("up") if phase == 1 else ACTIONS.index("down")


class SlotDispatcher:
    """Atomic batched kd/ku dispatcher over nidspy with per-key HOLD_MS=80 minimum hold."""

    def __init__(self, pid, hold_ms=HOLD_MS, send_fn=None):
        self.pid = int(pid)
        self.hold_s = float(hold_ms) / 1000.0
        self._send_fn = send_fn
        self.held = {1: set(), 2: set()}
        self.hold_until = {}   # (slot, keysym) -> timestamp
        self.impulsive_held = set()

    def _emit(self, cmds):
        if not cmds:
            return
        payload = "\n".join(cmds)
        if self._send_fn is not None:
            self._send_fn(cmds)
            return
        fsm.n._wait_idle(self.pid, 1.0)
        fsm.n._send(self.pid, payload)
        fsm.n._wait_idle(self.pid, 1.0)

    def apply(self, actions_by_slot, dir_of, now=None):
        """Translate canonical actions for slots {1, 2} into one atomic ku/kd spy_edge batch."""
        t = time.monotonic() if now is None else float(now)
        desired = {1: set(), 2: set()}
        impulsive = {1: set(), 2: set()}
        for sl in (1, 2):
            if sl in actions_by_slot and actions_by_slot[sl] is not None:
                keys, imp = action_keys(sl, actions_by_slot[sl], dir_of[sl])
                desired[sl].update(keys)
                impulsive[sl].update(imp)

        ups, downs, just_released = [], [], set()
        for sl in (1, 2):
            for k in sorted(list(self.held[sl])):
                exp = self.hold_until.get((sl, k), 0.0)
                is_imp = (sl, k) in self.impulsive_held
                # Release if no longer desired (once hold_s elapsed) or if impulsive hold expired.
                if t >= exp and (k not in desired[sl] or is_imp):
                    ups.append(f"ku {k}")
                    self.held[sl].discard(k)
                    self.hold_until.pop((sl, k), None)
                    self.impulsive_held.discard((sl, k))
                    just_released.add((sl, k))
            for k in sorted(desired[sl]):
                opp = OPPOSITE_KEY.get(k)
                # Keep impulsive keys released >=1 step and never hold opposing directional keys.
                if (k not in self.held[sl] and (sl, k) not in just_released
                        and (opp is None or opp not in self.held[sl])):
                    downs.append(f"kd {k}")
                    self.held[sl].add(k)
                    self.hold_until[(sl, k)] = t + self.hold_s
                    if k in impulsive[sl]:
                        self.impulsive_held.add((sl, k))

        cmds = ups + downs
        self._emit(cmds)
        return cmds

    def release_all(self):
        """Release every held key in one atomic batch."""
        known = {k for sl in (1, 2) for k in self.held[sl]}
        cmds = [f"ku {k}" for k in sorted(known)]
        self.held = {1: set(), 2: set()}
        self.hold_until.clear()
        self.impulsive_held.clear()
        self._emit(cmds)
        return cmds
