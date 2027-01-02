"""league/agent.py - canonical obs (t_remaining, arrow_owner), episode_id-clamped stack, n-step Double-DQN.

Built per PLAN_SELFPLAY.md (d625ba3) and DECISIONS.md (e5b0d2f + 5d69fea):
  * Observation vector: delegates to slots.canonical_obs (10-D, incl. t_remaining / T_max
    in [0, 1] and arrow_owner in {-1, 0, +1}, mirror-invariant under dir_of[slot]).
  * ReplayBuffer (~300k single frames): stores (episode_id, step_idx, room_id, obs, action,
    reward, next_obs, done, slot, opp_id); k-frame stacking and n-step returns strictly respect
    episode_id, step_idx contiguity, done=1 termination, and ring-buffer boundaries.
  * DoubleDQN: pure-NumPy 1-step/n-step Double-DQN with Huber loss, Adam, hard target sync,
    and atomic .npz save/load (backwards-compatible with 5-field S2 meta).
"""
from __future__ import annotations

import hashlib
import os
import random
import numpy as np

from league import slots

OBS_DIM = slots.OBS_DIM
N_ACTIONS = len(slots.ACTIONS)
T_MAX = 90.0
DEFAULT_GAMMA = 0.999
DEFAULT_K = 4
DEFAULT_N_STEP = 1
def obs_vector(slot, dir_val, me_rec, them_rec, room_idx, arrow_owner=0, t_remaining=T_MAX, t_max=T_MAX):
    """Canonical mirror-invariant float32[OBS_DIM] observation incl. t_remaining/T_max & arrow_owner."""
    return slots.canonical_obs(
        slot, dir_val, me_rec, them_rec, room_idx,
        arrow_owner=arrow_owner, t_remaining=t_remaining, t_max=t_max,
    )
def stack_obs(ep_frames, k=DEFAULT_K, obs_dim=OBS_DIM):
    """Stack last k frames within one episode, clamping prefixes < k to ep_frames[0]."""
    if not ep_frames:
        return np.zeros(k * obs_dim, dtype=np.float32)
    n = len(ep_frames)
    out = [np.asarray(ep_frames[max(0, n - k + i)], dtype=np.float32) for i in range(k)]
    return np.concatenate(out, axis=0)
class ReplayBuffer:
    """Fixed-capacity ring buffer of single frames with episode_id-clamped k-frame stacking."""

    def __init__(self, capacity=300_000, obs_dim=OBS_DIM, k=DEFAULT_K):
        self.capacity = int(capacity)
        self.obs_dim = int(obs_dim)
        self.k = int(k)
        self.episode_id = np.full(self.capacity, -1, dtype=np.int64)
        self.step_idx = np.zeros(self.capacity, dtype=np.int32)
        self.room_id = np.zeros(self.capacity, dtype=np.int16)
        self.obs = np.zeros((self.capacity, self.obs_dim), dtype=np.float32)
        self.next_obs = np.zeros((self.capacity, self.obs_dim), dtype=np.float32)
        self.action = np.zeros(self.capacity, dtype=np.int64)
        self.reward = np.zeros(self.capacity, dtype=np.float32)
        self.done = np.zeros(self.capacity, dtype=np.float32)
        self.slot = np.zeros(self.capacity, dtype=np.int8)
        self.opp_id = [""] * self.capacity
        self._ptr = 0
        self._size = 0

    def __len__(self):
        return self._size

    def push(self, episode_id, step_idx, room_id, obs, action, reward, next_obs, done, slot, opp_id):
        i = self._ptr
        self.episode_id[i] = int(episode_id)
        self.step_idx[i] = int(step_idx)
        self.room_id[i] = int(room_id)
        self.obs[i] = np.asarray(obs, dtype=np.float32)
        self.next_obs[i] = np.asarray(next_obs, dtype=np.float32)
        self.action[i] = int(action)
        self.reward[i] = float(reward)
        self.done[i] = 1.0 if done else 0.0
        self.slot[i] = int(slot)
        self.opp_id[i] = str(opp_id)
        self._ptr = (i + 1) % self.capacity
        if self._size < self.capacity:
            self._size += 1

    def stack_at(self, idx):
        """Return (s_stack, ns_stack) at ring index `idx`, clamped at episode_id boundaries."""
        ep = int(self.episode_id[idx])
        s0 = int(self.step_idx[idx])
        full = self._size == self.capacity
        max_back = ((idx - self._ptr) % self.capacity) if full else idx
        frames = [None] * self.k
        frames[-1] = self.obs[idx]
        clamp_idx = idx
        broken = False
        for off in range(1, self.k):
            if not broken and off <= max_back:
                j = (idx - off) % self.capacity if full else (idx - off)
                if self.episode_id[j] == ep and self.step_idx[j] == s0 - off:
                    clamp_idx = j
                    frames[self.k - 1 - off] = self.obs[j]
                    continue
                broken = True
            frames[self.k - 1 - off] = self.obs[clamp_idx]
        s_stack = np.concatenate(frames, axis=0)
        ns_stack = np.concatenate(frames[1:] + [self.next_obs[idx]], axis=0)
        return s_stack, ns_stack

    def nstep_at(self, idx, n_step=1, gamma=DEFAULT_GAMMA):
        """Return (s_stack, R_n, ns_stack, boot_done, discount) masked at episode_id/done/ring seams."""
        s, ns = self.stack_at(idx)
        if n_step <= 1:
            d = float(self.done[idx])
            return s, float(self.reward[idx]), ns, d, (0.0 if d > 0.5 else float(gamma))
        ep = int(self.episode_id[idx]); s0 = int(self.step_idx[idx]); full = self._size == self.capacity
        max_fwd = ((self._ptr - 1 - idx) % self.capacity) if full else (self._size - 1 - idx)
        ret, g, last_j = 0.0, 1.0, idx
        for h in range(min(int(n_step), max_fwd + 1)):
            j = (idx + h) % self.capacity if full else (idx + h)
            if h > 0 and (self.episode_id[j] != ep or self.step_idx[j] != s0 + h):
                break
            ret += g * float(self.reward[j]); g *= float(gamma); last_j = j
            if self.done[j] > 0.5:
                return s, ret, self.stack_at(j)[1], 1.0, 0.0
        return s, ret, self.stack_at(last_j)[1], 0.0, g

    def sample(self, batch_size, rng=None, stratify=False, n_step=1, gamma=DEFAULT_GAMMA):
        """Sample batch: 5-tuple when n_step==1, 6-tuple (incl. discount) when n_step>1."""
        if self._size == 0:
            raise ValueError("cannot sample from empty ReplayBuffer")
        n = int(batch_size); r = rng if rng is not None else np.random.default_rng(); idxs = None
        if stratify and n >= 24:
            v = np.arange(self._size); d = v[self.done[:self._size] > 0.5]; w = v[(self.done[:self._size] <= 0.5) & (np.abs(self.reward[:self._size]) >= 0.01)]
            if len(d) >= 8 and len(w) >= 8:
                if isinstance(r, random.Random): pick = lambda p, k: [int(p[r.randrange(len(p))]) for _ in range(k)]
                else: pick = lambda p, k: [int(x) for x in r.choice(p, size=k, replace=True)]
                idxs = pick(d, 8) + pick(w, 8) + pick(v, n - 16)
        if idxs is None:
            idxs = [r.randrange(self._size) for _ in range(n)] if isinstance(r, random.Random) else r.integers(0, self._size, size=n).tolist()
        if int(n_step) <= 1:
            pairs = [self.stack_at(idx) for idx in idxs]
            return (np.stack([p[0] for p in pairs], axis=0).astype(np.float32), self.action[idxs],
                    self.reward[idxs], np.stack([p[1] for p in pairs], axis=0).astype(np.float32), self.done[idxs])
        rows = [self.nstep_at(idx, n_step=n_step, gamma=gamma) for idx in idxs]
        return (np.stack([x[0] for x in rows], axis=0).astype(np.float32), self.action[idxs],
                np.asarray([x[1] for x in rows], dtype=np.float32),
                np.stack([x[2] for x in rows], axis=0).astype(np.float32),
                np.asarray([x[3] for x in rows], dtype=np.float32),
                np.asarray([x[4] for x in rows], dtype=np.float32))
def match_diagnostics(learner, trs, k=DEFAULT_K):
    if not trs: return {"q_mean": None, "q_max": None, "action_spread": None, "q_t20": None, "action_entropy": None, "greedy_entropy": None}
    O = np.stack([np.asarray(t[3], dtype=np.float32) for t in trs]); n = len(O); step = max(1, n // 128)
    mk = lambda idxs: np.stack([np.concatenate([O[max(0, i - j)] for j in range(k - 1, -1, -1)], axis=0) for i in idxs])
    Q = learner.q_values(mk(range(0, n, step))); Qt = learner.q_values(mk(range(max(0, n - 20), n)))
    a = np.asarray([int(t[4]) for t in trs]); pa = np.bincount(a, minlength=N_ACTIONS) / n; pg = np.bincount(Q.argmax(axis=1), minlength=N_ACTIONS) / len(Q)
    ent = lambda p: float(-sum(float(x) * np.log2(float(x)) for x in p if x > 0))
    return {"q_mean": float(Q.mean()), "q_max": float(Q.max()), "action_spread": float((Q.max(axis=1) - Q.min(axis=1)).mean()),
            "q_t20": float(Qt.mean()), "action_entropy": ent(pa), "greedy_entropy": ent(pg)}
def _init_mlp(dims, rng):
    params = []
    for li in range(len(dims) - 1):
        fan_in, fan_out = dims[li], dims[li + 1]
        std = np.sqrt(2.0 / fan_in) if li < len(dims) - 2 else 0.01
        w = rng.normal(0.0, std, size=(fan_in, fan_out)).astype(np.float64)
        b = np.zeros(fan_out, dtype=np.float64)
        params.append([w, b])
    return params
def _forward_mlp(params, x, cache=False):
    h = np.asarray(x, dtype=np.float64)
    acts = [h]
    zs = []
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        for li, (w, b) in enumerate(params):
            z = h @ w + b
            zs.append(z)
            h = np.maximum(z, 0.0) if li < len(params) - 1 else z
            acts.append(h)
    return (h, acts, zs) if cache else h

class DoubleDQN:
    """Pure-NumPy 1-step Double-DQN agent with target network sync and atomic save/load."""

    def __init__(self, obs_dim=OBS_DIM, k=DEFAULT_K, n_actions=N_ACTIONS, hidden=(128, 128),
                 gamma=DEFAULT_GAMMA, lr=3e-4, target_sync_every=500, grad_clip=10.0, seed=0, n_step=DEFAULT_N_STEP):
        self.obs_dim, self.k, self.n_actions = int(obs_dim), int(k), int(n_actions)
        self.hidden = tuple(int(h) for h in hidden)
        self.gamma, self.lr, self.target_sync_every, self.grad_clip = float(gamma), float(lr), int(target_sync_every), float(grad_clip)
        self.n_step, self.train_steps = int(n_step), 0
        if self.n_step < 1: raise ValueError(f"n_step must be >= 1, got {n_step}")
        dims = [self.obs_dim * self.k, *self.hidden, self.n_actions]
        self.params = _init_mlp(dims, np.random.default_rng(seed))
        self.target_params = [[w.copy(), b.copy()] for w, b in self.params]
        self._m = [[np.zeros_like(w), np.zeros_like(b)] for w, b in self.params]
        self._v = [[np.zeros_like(w), np.zeros_like(b)] for w, b in self.params]

    def sync_target(self):
        for (tw, tb), (w, b) in zip(self.target_params, self.params): np.copyto(tw, w); np.copyto(tb, b)

    def q_values(self, stacked_obs, target=False):
        x = np.asarray(stacked_obs, dtype=np.float64); single = x.ndim == 1
        if single: x = x[None, :]
        q = _forward_mlp(self.target_params if target else self.params, x, cache=False)
        return q[0] if single else q

    def act(self, stacked_obs, eps=0.0, rng=None):
        r = rng if rng is not None else random
        if eps > 0.0 and (r.random() if hasattr(r, "random") else float(r.uniform())) < eps:
            return int(r.randrange(self.n_actions) if hasattr(r, "randrange") else r.integers(0, self.n_actions))
        return int(np.argmax(self.q_values(stacked_obs)))

    def compute_loss_and_grads(self, states, actions, rewards, next_states, dones, discounts=None):
        """1-step or n-step Double-DQN Huber loss and exact parameter gradients."""
        s, ns = np.asarray(states, dtype=np.float64), np.asarray(next_states, dtype=np.float64)
        act, rew, dn = np.asarray(actions, dtype=np.int64), np.asarray(rewards, dtype=np.float64), np.asarray(dones, dtype=np.float64)
        bsz = len(act); ar = np.arange(bsz)
        best_next = np.argmax(_forward_mlp(self.params, ns), axis=1)
        q_next_tgt = _forward_mlp(self.target_params, ns)[ar, best_next]
        disc = ((1.0 - dn) * self.gamma) if discounts is None else np.asarray(discounts, dtype=np.float64)
        target = rew + disc * q_next_tgt
        q_pred_all, acts, zs = _forward_mlp(self.params, s, cache=True)
        err = q_pred_all[ar, act] - target; abs_e = np.abs(err)
        loss = float(np.mean(np.where(abs_e <= 1.0, 0.5 * err * err, abs_e - 0.5)))
        dz = np.zeros_like(q_pred_all); dz[ar, act] = np.where(abs_e <= 1.0, err, np.sign(err)) / bsz
        grads = [None] * len(self.params)
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            for li in range(len(self.params) - 1, -1, -1):
                w, _ = self.params[li]; grads[li] = [acts[li].T @ dz, dz.sum(axis=0)]
                if li > 0: dz = (dz @ w.T) * (zs[li - 1] > 0.0)
        return loss, grads, float(q_pred_all[ar, act].mean())
    def update_batch(self, states, actions, rewards, next_states, dones, discounts=None):
        loss, grads, mean_q = self.compute_loss_and_grads(states, actions, rewards, next_states, dones, discounts=discounts)
        if not np.isfinite(loss):
            raise FloatingPointError(f"non-finite DQN loss: {loss}")
        sq = sum(float(np.sum(gw * gw) + np.sum(gb * gb)) for gw, gb in grads)
        norm = np.sqrt(sq)
        scale = min(1.0, self.grad_clip / max(norm, 1e-12)) if self.grad_clip > 0 else 1.0
        self.train_steps += 1
        b1, b2, eps = 0.9, 0.999, 1e-8
        lr_t = self.lr * np.sqrt(1.0 - b2 ** self.train_steps) / (1.0 - b1 ** self.train_steps)
        for li in range(len(self.params)):
            for idx_p in (0, 1):
                g = grads[li][idx_p] * scale
                self._m[li][idx_p] = b1 * self._m[li][idx_p] + (1.0 - b1) * g
                self._v[li][idx_p] = b2 * self._v[li][idx_p] + (1.0 - b2) * (g * g)
                self.params[li][idx_p] -= lr_t * self._m[li][idx_p] / (np.sqrt(self._v[li][idx_p]) + eps)
        if self.target_sync_every > 0 and self.train_steps % self.target_sync_every == 0:
            self.sync_target()
        return {"loss": loss, "mean_q": mean_q, "grad_norm": float(norm), "train_steps": self.train_steps}
    def train_step(self, replay: ReplayBuffer, batch_size=64, rng=None, stratify=False):
        return self.update_batch(*replay.sample(batch_size, rng=rng, stratify=stratify, n_step=self.n_step, gamma=self.gamma))
    def save(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        payload = {"meta": np.array([self.obs_dim, self.k, self.n_actions, self.target_sync_every, self.train_steps, self.n_step], dtype=np.int64),
                   "hidden": np.array(self.hidden, dtype=np.int64), "fmeta": np.array([self.gamma, self.lr, self.grad_clip], dtype=np.float64)}
        for li, ((w, b), (tw, tb), (mw, mb), (vw, vb)) in enumerate(zip(self.params, self.target_params, self._m, self._v)):
            payload.update({f"w{li}": w, f"b{li}": b, f"tw{li}": tw, f"tb{li}": tb, f"mw{li}": mw, f"mb{li}": mb, f"vw{li}": vw, f"vb{li}": vb})
        tmp = f"{path}.tmp.{os.getpid()}.npz"; np.savez(tmp, **payload)
        with open(tmp, "rb") as fh: os.fsync(fh.fileno())
        os.replace(tmp, path)
    @classmethod
    def load(cls, path):
        with np.load(path) as z:
            meta = [int(v) for v in z["meta"]]
            obs_dim, k, n_actions, sync_every, train_steps = meta[:5]
            n_step = meta[5] if len(meta) > 5 else 1
            hidden, (gamma, lr, grad_clip) = tuple(int(v) for v in z["hidden"]), [float(v) for v in z["fmeta"]]
            obj = cls(obs_dim=obs_dim, k=k, n_actions=n_actions, hidden=hidden, gamma=gamma, lr=lr, target_sync_every=sync_every, grad_clip=grad_clip, n_step=n_step)
            obj.train_steps = train_steps
            for li in range(len(obj.params)):
                obj.params[li] = [z[f"w{li}"].copy(), z[f"b{li}"].copy()]; obj.target_params[li] = [z[f"tw{li}"].copy(), z[f"tb{li}"].copy()]
                obj._m[li] = [z[f"mw{li}"].copy(), z[f"mb{li}"].copy()]; obj._v[li] = [z[f"vw{li}"].copy(), z[f"vb{li}"].copy()]
        return obj
TR_FIELDS = ("episode_id", "step_idx", "room_id", "obs", "action", "reward", "next_obs", "done", "slot", "opp_id")
def learner_hash(l):
    h = hashlib.sha256(repr([l.obs_dim, l.k, l.n_actions, list(l.hidden), l.gamma, l.lr, l.target_sync_every, l.grad_clip, getattr(l, "n_step", 1), l.train_steps]).encode())
    for g in (l.params, l.target_params, l._m, l._v):
        for layer in g:
            for a in layer: h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()
def write_transitions(path, trs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.npz"
    np.savez(tmp, **{k: np.asarray([tr[i] for tr in trs]) for i, k in enumerate(TR_FIELDS)})
    with open(tmp, "rb") as fh: os.fsync(fh.fileno())
    os.replace(tmp, path)
def read_transitions(path):
    with np.load(path, allow_pickle=False) as z: cols = [list(z[k]) for k in TR_FIELDS]
    return [tuple(cols[i][j] for i in range(len(TR_FIELDS))) for j in range(len(cols[0]))]
class ReplayProxy:
    def __init__(self, buf, stratify=False): self.buf, self.trs, self.stratify = buf, [], bool(stratify)
    def __len__(self): return len(self.buf)
    def push(self, *tr): self.trs.append(tr); self.buf.push(*tr)
    def sample(self, batch_size, rng=None, stratify=None, n_step=1, gamma=DEFAULT_GAMMA):
        return self.buf.sample(batch_size, rng=rng, stratify=self.stratify if stratify is None else bool(stratify), n_step=n_step, gamma=gamma)
def rng_state(r):
    v, i, g = r.getstate(); return [v, list(i), g]
def rng_restore(r, st): r.setstate((st[0], tuple(st[1]), st[2]))
