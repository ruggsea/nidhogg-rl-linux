# nid-league — the self-play loop

Named 2026-12-10. Ruggero: **both fighters driven, one by the current policy and one by an older
policy or checkpoint**, the way self-play is normally done. Written to be small enough to read in
one sitting: **six files, no inheritance, no plugin layer, nothing kept because it already exists.**

## Thrown away

Not deprecated, not flagged off — **deleted**, with one line here saying why, so nobody rebuilds it.

| Removed | Why it did not work |
|---|---|
| `_P2_MIRROR` as the opponent | P2 pressed P1's own action: the game was symmetric by construction, so wins were coin flips and a terminal reward carried no information. Kept only as a `--mirror` debug switch for harness tests. |
| Window-based episodes (5-30 s) | Boundaries were arbitrary, so credit assignment had no anchor; windows cut across rounds and across resets. |
| Proxy rewards: travel, proximity, button press, block | Each taught its pathology — pacing, hugging, whiff-mashing, turtling — and the camera made travel meaningless anyway. |
| The 150 px liveness floor | It certified walking. 16 of 54 admissions had the opponent never on screen; 6-9 % of episodes are frozen by the harness. |
| `opp_span`, `drawn_*_delta` as measurements | `opp_span` reads 0 whenever the opponent is off camera; the deltas are entry probes, not series. |
| The in-memory artefact assembly | That is what killed the 39-hour teacher dump: 18 GB of targets held in RAM at the end. Everything now streams to disk. |
| Training inside `train_win.py` | 3,700 lines where input, FSM, rewards and logging are one function chain. Nothing new goes in it. |

If a line of the old code is kept, **the commit says which measurement justifies it.**

## What one episode is

**One round.** It starts when a round is live and ends when the round resolves — KO either way,
double KO, or the timer. Then `reset_round()` is called and the next episode begins.

**One primitive makes that possible.** `reset_round()`: pause → main menu → same characters → match,
then **verify** — both bars full, timer at its start and counting, round 1, character id unchanged.
Menus are driven by screen evidence, never blind key sequences. A timeout is not a special case: it
is an episode that ends in a draw, then a reset.

## Reward

From the internal log, not from pixels:

    r_t = dHP(opponent) - 0.85 * dHP(self)      # HP normalised to [0,1], per log interval
    r_T = +1.0 win | -1.0 KO loss | -1.2 timeout loss | -0.2 draw

The 1.2 on a timeout loss is deliberate: with γ < 1 losing late is already cheaper than losing
early, and the terminal term must not reward stalling further.

## League

* **P1 = current policy. P2 = frozen opponent** drawn from the pool.
* Pool: the CPU plus snapshots. **Uniform** while under five members; after that **PFSP**,
  weight ∝ `(1 - win_rate)^2` with a floor so a beaten opponent is never abandoned.
* **10 % anchors** — fixed CPU difficulty and the best-known snapshot — so today's number means the
  same thing tomorrow.
* **Snapshot** every `N` updates, `N` set so one lands per ~200-400 rounds; drop a snapshot that
  wins or loses > 95 % against its nearest neighbour; never evict an anchor.
* **One policy, one set of weights.** The observation is written from the learner's perspective and
  the two fighters are swapped when the learner is in the P2 slot. Two heads is over-engineering.

## Learning

Off-policy discrete (Discrete SAC or double-DQN, 5-step returns, γ 0.995), because every round is
real time we cannot re-collect. Buffer ~300k **single** frames, stacked on sample. Each transition
records the action, the observation it answered, **which slot** the learner occupied, and **which
opponent** was in the other slot.

## The files

    league/reset.py     reset_round(), screen-evidence menus, verification
    league/fsm.py       two questions only: is a round live, has it ended
    league/slots.py     action → keys for both slots; frozen vs current dispatch
    league/league.py    pool, sampling, snapshots, anchors
    league/agent.py     observation vector, policy, learner
    league/roll.py      the loop: round, collect, reset, log
    league/metrics.py   win rate, damage ratio, pathology alarms

No file over ~300 lines. No new code in `train_win.py`. If a file needs a seventh, the design is
wrong and it gets argued about before it is written.

## Metrics, always

1. **Primary:** win rate against the anchor set, last 100 anchor rounds.
2. **Secondary:** damage ratio per round; median round length.
3. **Alarms:** timeout rate > 30 % over 100 rounds; mutual pacifism (both sides under 5 % max HP in
   a timed-out round); damage ratio collapsing while win rate holds; one opponent above 60 % of
   sampled rounds.

## Stages, each with a gate and a judgement

**S0 plumbing.** Key hold long enough to register, log flush prompt, true loop Hz, grab latency.
*Gate:* walk/attack/block registers 20/20, log-to-screen lag under 100 ms.

**S1 reset.** `reset_round()` built and verified; **50 resets from 5 starting states**, latency per
state, failures and how each recovered. *Gate:* 50/50, median under 10 s, no human needed.

**S2 two slots.** P1 current, P2 one frozen checkpoint; pool, sampling, anchors wired. *Gate:* 50
unattended rounds, both slots driven, zero false live-round classifications, log damage agrees with
the visual winner on all 50.

**S3 the league.** Tagged transitions, snapshots at cadence, pathologies logged. *Gate:* damage
ratio against the CPU anchor beats the S2 baseline within 1,000 rounds; no alarm in the first 500.

**S4 scale.** Many `Xvfb :88+i` instances on pippi (384 cores, 1.5 TB), emulator restart every 50
rounds, streaming writers, flat RSS. Never on artemis.

Nothing is promoted without the judge's entry in `DECISIONS.md` naming the numbers it required and
the numbers it saw.
