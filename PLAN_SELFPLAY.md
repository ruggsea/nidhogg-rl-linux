# nid-league — the self-play loop

Named 2026-12-10. Ruggero: **both fighters driven, one by the current policy and one by an older
policy or checkpoint**, the way self-play is normally done. Written to be small enough to read in
one sitting: **seven files, no inheritance, no plugin layer, nothing kept because it already exists.**

Amended 2026-12-10 21:10 CET (orchestrator, on Ruggero's steer via pi-chief). The first version
(`d006b5f`) described a generic fighting game - HP bars, a round timer, `dHP` rewards. **Nidhogg has
none of these.** It is a one-hit-kill fencing tug-of-war: a kill gives the killer the right of way,
the killer runs through rooms toward the far end, the dead fighter respawns ahead to block, and the
match is won by reaching the last room on your side. The engineer found this from the build itself
(`7f73595`): no HP field in the game log, no HP in the memory hook, and no bars on screen in a
live arena frame. Everything below is written for that game.

> **Amended & locked at S-1 close (2026-12-11, `5564d21` / `DECISIONS.md`):** S-1 passed (`74/74` room transitions, `20/20 + 0/10 + 0/30` deaths on `+0xB4` `idchange`, `10/10 + 5/5` match end, `5/5` planted faults caught `rc=2`). Slot spawn sides and end rooms flip per match (`dir_of[slot]`), `T_max = 90 s`, spawn `x` is `{936.7, 1063.0} +- 10 px`, and the `2f3b3a3` reward, discount, algorithm, and league amendments are applied below.

## The signals this build actually has

| Signal | Source on pippi | What it tells us | Status |
|---|---|---|---|
| Room transitions | `inst/0/pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log` (via `league/fsm.py` `LogTailer`), written by the game, one line per room from `rOnlineLobby (4)` onward | menus (`rOnlineLobby`, `rLevelSelect`), `rCastleCenter`, progress (`rCastleLeft*`, `rCastleRight*`), `rMatchStats` | **S-1 verified (`5564d21`):** `74/74` vs `round_boundary`, lag median `-17.33 ms` / p95 `-15.35 ms`, `45/45` logs monotone (`1:51:45` was `online_prev.log` glob order) |
| Room index | memory, read via `nid_watch_<pid>` / `ROOM_OFF` (`0`-filtered before `round_boundary`) | frame-rate transitions and dynamic end-room cross-check | **S-1 verified:** `74/74` match `online.log`; dynamic end-room rule (`left->32`, `right->26`, `10/10`) |
| Fighter death (`+0xB4` `idchange`) | pinned slot record `+0xB4` instance ID at `league/fsm.py` `Fighters` | death and respawn per slot | **S-1 verified:** `20/20` kills victim-only, `0/10` kill-free, `0/30` room transitions (`dw1` dropped `9/30` on room advances; `present` missed `1/20`) |
| Fighter record | `+0xB4` id, `+0xB8` type, `+0xBC` sprite, `+0xD8` facing, `+0xEC` x, `+0xF0` y (`sane()` `ID_MIN..ID_MAX=90000..200000`) | spawn side, facing, and position per slot | **S-1 verified:** key-proven role binding (`d/a`, `Left/Right`); spawn `x` `{936.7, 1063.0} +- 10 px` |
| Screen | streaming ffmpeg grab, 33.3 ms per frame (30 Hz), `bf6c120` | menu evidence for `reset_round()`, blind labels for the gates | measured |

**There is no HP signal, and none will be searched for.** One hit kills. The engineer's proposal to
scan the fighter record for HP or to read pixel health bars (`7f73595`) is closed: the quantity does
not exist in this game.

## Thrown away

Not deprecated, not flagged off - **deleted**, with one line here saying why, so nobody rebuilds it.
Reasons corrected per the judge's audit (`1b94fa6`).

| Removed | Why it did not work |
|---|---|
| `_P2_MIRROR` as the opponent | Mirror play produced **no decided round at all**: 0 round boundaries in 25 s, and 0 in-play advances in 20 episodes, every outcome the game's own forfeit (`LIMITATIONS.md` 33, 37). A terminal reward from it was absent, not noisy. Kept only as a `--mirror` debug switch for harness tests. |
| Window-based episodes (5-30 s) | There was no in-play boundary to anchor them on, so windows could not respect a round or a reset. |
| Proxy rewards: travel, proximity, press, block | No term was ever tied to a game event: travel was measured through a camera factor defined from the pair it explained (`a1fdf64`, `87c57b9`), proximity shipped at 0.0, and the reward was frozen for that reason (`f6ead71`). |
| The 150 px liveness floor | It certified walking: 16 of the 54 rows it admitted sat beside an opponent whose sprite never moved in frame (`d79cca0`); 6-9 % of direction-held episodes freeze (`ac7e684`). In the league there is no liveness label left for it to gate. |
| `opp_span`, `drawn_*_delta` as measurements | `opp_span` reads 0.0 or above 1e6 in 39 of 157 rows; the deltas are two-point entry probes, not series. |
| Holding a run's whole output in memory until the end | Nothing can be checked until it finishes, and a crash loses all of it. Every writer streams to disk. (The "39-hour teacher dump" anecdote in the first version belongs to persona-encoder and is dropped here.) |
| Training inside `train_win.py` | 3,973 lines where input, FSM, rewards and logging are one function chain. Nothing new goes in it. |
| HP rewards, HP bars, a round timer | The game has none (see above). |

If a line of the old code is kept, **the commit says which measurement justifies it.**

## What one episode is

**One match**, from the first frame in `rCastleCenter (29)` with both fighters present until one fighter
reaches the last room on their spawn-side attack direction (`left_spawner -> 32 rCastleRightEnd -> 20 rMatchStats`;
`right_spawner -> 26 rCastleLeftEnd -> 20 rMatchStats`) - or until a **runner-enforced wall-clock timeout
`T_max = 90 s`** (locked from S-1 match lengths `31.89..35.95 s`, median `33.65 s`, p95 `35.85 s`), which ends the
episode as a draw. Then `reset_round()` is called and the next episode begins.

**`reset_round()`**, driven by evidence, never by blind key sequences:

1. **Leave the match** with Escape (`pause=27`). Escape again at the main menu opens the quit
   dialog, where Enter kills the game (`prefs.ini`: `accept=13`, `back=27`, `pause=27`), so after
   the first Escape the menus are navigated with UP/DOWN only.
2. **Before every Enter**, the screen must match the expected menu and the newest `online.log`
   line must name the expected room.
3. **Verify the new match:** `online.log` writes `rCastleCenter` after the reset started (tracked via
   `LogTailer` offset/header), both pinned fighter records are live (`dw1 == 0x6FFF`), `{spawn_x[1], spawn_x[2]}`
   match `{936.7, 1063.0} +- 10 px` (binding `dir_of[slot]`), and character/type IDs match.

A timeout is not a special case: it is an episode that ends in a draw, then a reset.

## Reward

Only from game events, nothing else (locked at S-1 close in `DECISIONS.md`):

    r_room  = +-0.15 per room advanced toward our end vs lost                  (room index / online.log)
              (or PBRS gamma * Phi(room') - Phi(room), Phi(d) = 0.15 * d for d in {-3..+3}, d=0 on room 33, Phi(terminal) = 0 on done=True)
    r_kill  = +0.05 when the opponent dies, -0.05 when we die                 (+0xB4 idchange)
    r_T     = +1.0 we reach our end | -1.0 the opponent reaches theirs | -0.5 timeout (draw)

Which `rCastleLeft*` / `rCastleRight*` rooms count as "our end" for each slot is **bound per match
from initial spawn `x`** (`left_spawner dir=+1 -> 32 rCastleRightEnd`; `right_spawner dir=-1 -> 26
rCastleLeftEnd`), not hardcoded by slot. The kill term is small on purpose: in Nidhogg a kill is only
worth what it lets you run, and the room/terminal terms pay for that without outweighing `r_T`.

## League

* **50/50 P1/P2 learner slot randomization** across matches (the other slot runs the frozen opponent);
  mirror is debug-only (`--mirror`).
* Pool: a deterministic scripted baseline in `league/slots.py` plus snapshots (**multiplayer 2P versus
  only; never `TRAINING`-vs-CPU per `AGENTS.md`**). **Uniform** while under five members; after that
  **PFSP**, weight ∝ `(1 - win_rate)^2` with an explicit **floor `>= 0.05`** (uniform mix floor) so
  beaten or cyclic opponents are never abandoned.
* **25 % anchors** — the deterministic scripted baseline and the fixed S2 anchor snapshot — so today's
  number means the same thing tomorrow (`~125` anchor matches inside S3's first 500 matches).
* **Snapshot** every `N` updates (`~200–400` matches). Evaluate each candidate `S_new` over `K = 20`
  matches against its nearest active predecessor `S_prev`: discard `S_new` if it loses `> 95 %`
  (`<= 1/20`); if `S_new` wins `> 95 %` (`>= 19/20`), **keep `S_new` and evict `S_prev`**; never
  evict an anchor.
* **One policy, one set of weights.** Observations (`dx`, `facing`, `r_room`) and `advance`/`retreat`
  keys (`league/slots.py`) are canonicalized by **S-1-measured per-match `dir_of[slot] in {+1, -1}`**
  (verified by a unit test on live S-1 P1/P2 spawns).

## Learning

**Double-DQN with 1-step off-policy TD targets, `γ = 0.999`** (half-life `692.8` steps = `46.2 s` at
15 Hz; avoids Discrete SAC survival entropy bonus and 5-step multi-opponent off-policy bias). Buffer
~300k **single** frames storing `(episode_id, step_idx, room_id, obs, action, reward, done, slot, opp_id)`.
Stack `k` frames on sample with an **`episode_id` boundary mask** (clamp `j < idx` across
`episode_id` boundaries to frame `0` of `episode_id[idx]`, zero bootstrap on terminal `done`), and
include **`t_remaining / T_max` in `[0, 1]`** inside `agent.py`'s observation vector so `r_T = -0.5`
is Markovian.

## The files

    league/reset.py     reset_round(), screen-evidence menus, verification against online.log
    league/fsm.py       online.log tail + room index + pinned Fighters: is_live, which_room, has_ended
    league/slots.py     scripted baseline + dir_of[slot] canonicalized action -> keys; dispatch
    league/league.py    pool, 25% anchors, PFSP (floor >= 0.05), dominant-snapshot retention
    league/agent.py     observation vector (incl. t_remaining), episode_id stack, Double-DQN
    league/roll.py      single-process loop (S0-S3); multi-iid async / queue single-learner (S4)
    league/metrics.py   win rate, kills, rooms, anchor-only Alarm #3, pathology alarms

No file over ~300 lines. No new code in `train_win.py`. If it needs an eighth file, the design is
wrong and it gets argued about before it is written.

## Metrics, always

1. **Primary:** match win rate against the anchor set, last 100 anchor matches.
2. **Secondary:** kills per match, kill ratio (ours / theirs), net rooms per match, median match length.
3. **Alarms** (thresholds and consequences in `DECISIONS.md`):
   timeout rate > 30 % over 100 matches; **mutual pacifism** = >= 10 % of timed-out matches with 0 kills
   and 0 room transitions; **Alarm #3** (on trailing **anchor matches, `>= 50` matches**): kills or
   rooms per match down > 30 % while win rate holds; **pool collapse**: one opponent > 60 %.

## Stages, each with a gate and a judgement

**S-1 signals — PASS (2026-12-11, `5564d21`).** Proved on `pippi`: `74/74` room transitions (`0` mismatches,
median lag `-17.33 ms`, p95 `-15.35 ms`, `45/45` logs monotone), `20/20 + 0/10 + 0/30` deaths on `+0xB4`
`idchange`, `10/10 + 5/5` match end (`10/10` blind banners vs per-match `end_room_of[slot]`), `5/5` planted
faults caught `rc=2`. Locked: dynamic `dir_of[slot]` end rooms, spawn `x` `{936.7, 1063.0} +- 10 px`, `T_max = 90 s`.

**S0 plumbing (Next).** Key hold long enough to register, true loop Hz, grab latency, `online.log`-to-screen
lag. *Gate:* walk/attack/jump each register 20/20 and 20 suppressed attempts register 0/20.

**S1 reset.** `reset_round()` built and verified as above; **50 resets from 5 starting states**,
latency per state, failures and how each recovered. *Gate:* 50/50, median under 10 s, no human.

**S2 two slots.** 50/50 learner/opponent slot dispatch (`league/slots.py` scripted baseline + frozen
checkpoint), pool, 25 % anchors, sampling wired. *Gate:* 50 unattended matches, both slots driven,
zero false live-match classifications, event record agreeing with blind screen labels on 50/50.

**S3 the league.** Tagged transitions, snapshots at cadence, pathologies logged. *Gate:* win rate
and kill ratio against the anchor beat the S2 baseline within 1,000 matches; no alarm in the first 500.

**S4 scale.** Many `Xvfb :88+i` instances on pippi (384 cores, 1.5 TB), emulator restart every 50
matches, streaming writers, flat RSS. Never on artemis.

Nothing is promoted without the judge's entry in `DECISIONS.md` naming the numbers it required and
the numbers it saw.
