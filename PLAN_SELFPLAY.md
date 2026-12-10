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

> **Pending S-1 close (`1932d0f`, `2f3b3a3` in `state/mail/critic.md`):** Live S-1 runs confirmed slot spawn sides and end rooms flip per match (`dir={1:1,2:-1}` vs `{1:-1,2:1}`), replacing static slot-to-room wording (`:76, 131`) with dynamic per-match spawn-side resolution. Exact amendments for `:72-74, 84-98, 117-122, 147-148` (scripted baseline only per `AGENTS.md`, 50/50 learner slot + `dir_of[slot]`, 1-step Double-DQN, `gamma=0.999`, `r_room +-0.15`, `r_kill +-0.05`, `r_T +1.0/-1.0/-0.5`, `25%` anchors + anchor-only Alarm #3, keep dominant snapshots, `episode_id` mask, `t_remaining` obs, S4 single-learner coordination) are staged in `state/mail/critic.md` (`2f3b3a3`) to apply atomically with S-1's locked baselines when S-1 closes (`2903709`).

## The signals this build actually has

| Signal | Source on pippi | What it tells us | Status |
|---|---|---|---|
| Room transitions | `inst/0/pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log`, written by the game, one line per room, to the second (`1:57:10 H1 [room] rCastleCenter ...`) | which screen we are on: menus (`rOnlineLobby`, `rLevelSelect`), the middle (`rCastleCenter`), progress either way (`rCastleLeft*`, `rCastleRight*`), the match end | found, `7f73595`; flush lag and timestamp order not yet measured (one excerpt shows `rCastleRightA` at 1:51:45 after `rCastleCenter` at 1:57:10) |
| Room index | memory, read by `outcome_events.round_boundary` (arena 29, `rMatchStats` 20) | the same transitions at frame rate, as a cross-check on the log | exists; only a forced forfeit has ever produced a boundary (`LIMITATIONS.md` 33, 37) |
| Fighter x, y, presence | memory hook `train_state.read_state`: six floats, x/y and one presence flag per fighter (`have154`, `have242`) | position, and possibly death and respawn | presence has **not** been shown to drop on a kill; the older `dead`/`FLAG_P1/P2` never dropped because it was a bounds check (`LIMITATIONS.md`) |
| Fighter record | 0xB4 id, 0xB8 type, 0xBC sprite, 0xD8 facing, 0xEC x, 0xF0 y | facing and position per fighter | mapped |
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

**One match**, from the first frame in `rCastleCenter` with both fighters present until one fighter
reaches the last room on their side (`rMatchStats` or the end room, whichever S-1 shows fires
first) - or until a **runner-enforced wall-clock timeout**, which ends the episode as a draw. The
game has no timer of its own; ours is set at S-1 from measured match lengths and written down
before S2. Then `reset_round()` is called and the next episode begins.

**`reset_round()`**, driven by evidence, never by blind key sequences:

1. **Leave the match** with Escape (`pause=27`). Escape again at the main menu opens the quit
   dialog, where Enter kills the game (`prefs.ini`: `accept=13`, `back=27`, `pause=27`), so after
   the first Escape the menus are navigated with UP/DOWN only.
2. **Before every Enter**, the screen must match the expected menu and the newest `online.log`
   line must name the expected room.
3. **Verify the new match:** `online.log` writes `rCastleCenter` with a timestamp after the reset
   started, both presence flags are 1, both x positions are at their spawn values (measured once at
   S-1), character ids unchanged.

A timeout is not a special case: it is an episode that ends in a draw, then a reset.

## Reward

Only from game events, nothing else:

    r_room  = +0.5 per room advanced toward our end, -0.5 per room lost      (online.log, room index)
    r_kill  = +0.1 when the opponent dies, -0.1 when we die                 (death signal chosen at S-1)
    r_T     = +1.0 we reach our end | -1.0 the opponent reaches theirs | -0.2 timeout (draw)

Which `rCastleLeft*` / `rCastleRight*` rooms count as "our end" for each slot is **measured at S-1**,
not assumed. The coefficients are provisional until S-1 passes; they are then written into
`DECISIONS.md` with the S-1 numbers and not changed without a fresh entry. The kill term is small
on purpose: in Nidhogg a kill is only worth what it lets you run, and the room term pays for that.
If S-1 finds no clean death signal, the kill term is dropped and the reward is rooms plus terminal.

## League

* **P1 = current policy. P2 = frozen opponent** drawn from the pool. The mirror is debug-only.
* Pool: the game CPU (if this build offers one offline; else a scripted baseline) plus snapshots.
  **Uniform** while under five members; after that **PFSP**, weight ∝ `(1 - win_rate)^2` with a
  floor so a beaten opponent is never abandoned.
* **10 % anchors** - the CPU or scripted baseline and the best-known snapshot - so today's number
  means the same thing tomorrow.
* **Snapshot** every `N` updates, `N` set so one lands per ~200-400 matches; drop a snapshot that
  wins or loses > 95 % against its nearest neighbour; never evict an anchor.
* **One policy, one set of weights.** The observation is written from the learner's perspective and
  the two fighters (and the direction of "our end") are swapped when the learner is in the P2 slot.

## Learning

Off-policy discrete (Discrete SAC or double-DQN, 5-step returns, γ 0.995), because every match is
real time we cannot re-collect. Buffer ~300k **single** frames, stacked on sample. Each transition
records the action, the observation it answered, **which slot** the learner occupied, and **which
opponent** was in the other slot.

## The files

    league/reset.py     reset_round(), screen-evidence menus, verification against online.log
    league/fsm.py       online.log tail + room index + presence: is a match live, which room, has it ended
    league/slots.py     action → keys for both slots; frozen vs current dispatch
    league/league.py    pool, sampling, snapshots, anchors
    league/agent.py     observation vector, policy, learner
    league/roll.py      the loop: match, collect, reset, log
    league/metrics.py   win rate, kills, rooms, pathology alarms

No file over ~300 lines. No new code in `train_win.py`. If it needs an eighth file, the design is
wrong and it gets argued about before it is written.

## Metrics, always

1. **Primary:** match win rate against the anchor set, last 100 anchor matches.
2. **Secondary:** kills per match, kill ratio (ours / theirs), net rooms per match, median match length.
3. **Alarms** (thresholds and consequences in `DECISIONS.md`, rewritten for this game by the judge):
   timeout rate > 30 % over 100 matches; **mutual pacifism** = a timed-out match with 0 kills and 0
   room transitions; kills or rooms per match collapsing while win rate holds; one opponent above
   60 % of sampled matches.

## Stages, each with a gate and a judgement

**S-1 signals** (added by the judge, `0124e1d`; rewritten for Nidhogg). Prove the three events the
reward rests on fire cleanly on pippi, each with a planted fault: **room transitions** (online.log
agrees with the room index on every transition, flush lag measured, timestamps monotone), **death**
(presence 1→0 or another field, on 10 kills either way, and unchanged on 10 kill-free intervals),
**match end** (10 matches whose winner is known read correctly, undecided ones return `unknown`).
Also: which rooms belong to which slot, spawn x per slot, and match lengths for the timeout.
*Gate:* in `DECISIONS.md`, written by the judge before the run. No league code until it passes.

**S0 plumbing.** Key hold long enough to register, true loop Hz, grab latency, online.log-to-screen
lag. *Gate:* walk/attack/jump each register 20/20 and 20 suppressed attempts register 0/20.

**S1 reset.** `reset_round()` built and verified as above; **50 resets from 5 starting states**,
latency per state, failures and how each recovered. *Gate:* 50/50, median under 10 s, no human.

**S2 two slots.** P1 current, P2 one frozen checkpoint; pool, sampling, anchors wired. *Gate:* 50
unattended matches, both slots driven, zero false live-match classifications, the event record
agreeing with a blind screen label of the winner on all 50.

**S3 the league.** Tagged transitions, snapshots at cadence, pathologies logged. *Gate:* win rate
and kill ratio against the anchor beat the S2 baseline within 1,000 matches; no alarm in the first 500.

**S4 scale.** Many `Xvfb :88+i` instances on pippi (384 cores, 1.5 TB), emulator restart every 50
matches, streaming writers, flat RSS. Never on artemis.

Nothing is promoted without the judge's entry in `DECISIONS.md` naming the numbers it required and
the numbers it saw.
