# Reward design proposal archive (2026-11-29..30)

> Moved verbatim from `docs/REWARD_DESIGN.md` (`4943fe8`, 166 lines, 13 headings = 1 `#` + 12 `##` + 0 `###`, body sha256 `197b743653090e2265cbe7a6802364e2caed113a2f51e44189af978f7e309f27`) on 2026-12-10. Pre-league `code_pau/train_win.py` fitness/proxy reward proposal (`K=6` vs `K=0`, `outcome_term: "absent"`), deleted under `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

# Reward design — proposal (PROTOCOL §5/§7/§8), path step 5

Written 2026-11-29 by the engineer, on the critic's 09:40Z assignment: write the reward
design and put the three reward defects inside it.

Scope: the reward of `code_pau/train_win.py` used to select policies. The outcome that
feeds the kill term is the game's own player-instance death (id at `+0xB4`, counted
through the 0 read; `docs/OUTCOME_MANIFEST.md`). Steps 02/03 stay OPEN; nothing here
closes them.

## The three defects this proposal fixes (critic 09:40Z, at the source)

| # | defect | file:line | fix in this proposal |
|---|---|---|---|
| 1 | silent fallback to the retired teleport death source when the probe is absent | `train_win.py:363,442-444,534-551,708` | probe absent ⇒ episode **invalid** (`no_match`), never scored by the old source |
| 2 | the liveness gate is not applied to the reward | `train_win.py:708` | sub-gate episode ⇒ episode **invalid**; its id counts never enter `kills_reward` |
| 3 | a nonzero→0 with no respawn counted as a death (the "control leak") | `outcome_events.InstanceDeathTracker` | a death = a drop **plus a recreate within N=20 ticks**; a drop that stays 0 is `stale`, not a death |

Implemented: `outcome_events.InstanceDeathTracker(recreate_within=20)` now separates
`deaths` from `stale`; `train_win.play()` takes the reward from `deaths` only, marks
`id_reward_invalid` when the probe is absent or the episode is sub-gate, and adds
`id_reward_invalid` to `no_match`. Fixtures in `tools/outcome_events_test.py`
(`instance_death` = 1 death, `instance_stale` = 0 deaths / 1 stale); shown failing on a
planted fault (`recreate_within=0` turns the death fixture into 0 deaths).

## The reward, named terms

`fitness = round_term + kill_term + territory_terms + match_terms`

| term | formula | source | status |
|---|---|---|---|
| `round_term` | `60*rounds_won − 30*rounds_lost` | room index, `arena→rMatchStats` only | match-end branch verified; **not** the kill channel |
| `kill_term` | `6*(them_deaths − me_deaths)` | player-instance death (drop+recreate), gated | **sign UNVERIFIED** (polarity open) |
| `advance_term` | `+6*advance` (metres) | our mean x minus start | shaping, directional |
| `conceded_term` | `−4*conceded` | their start minus their worst x | shaping |
| `pushed_term` | `+12*pushed` | their displacement | shaping |
| `closeness_term` | reaching striking range | `min_dx` band | shaping |
| `match_term` | `+150/−80` per match | room index | match-end only |

`advance/conceded/pushed/closeness` are continuous shaping, not outcomes (the docstring
already says so). The only event-tied outcome term under design is `kill_term`.

## Hypothesis (one falsifiable sentence)

On the multiplayer route (`enter_match_v2`), a policy that reproduces orange (P2) instance
deaths more often, with the kill term on, will win more rounds/matches than the same policy
with the kill term off, by more than the across-rep spread.

## Metric and win margin

- **Primary metric:** rounds/matches won on the official evaluation path (`round_term`
  counts from the room index), reported per generation.
- **Secondary metric:** `them_deaths − me_deaths` (net orange deaths, drop+recreate) per
  episode, the mechanical precondition.
- **Win margin:** the kill-count spread measured earlier is ~5; the territory-term sd is
  ~12 across reps of one policy. The kill idea counts only if the treated−baseline gap
  exceeds **2× the same-policy across-rep spread** on the primary metric. If it cannot be
  seen within budget, the design changes, not the conclusion.

## Matched baseline

The same population, generation count, instances, window, reps, seed and entry route, with
**only `kill_term`'s coefficient differing**:

| | treated | baseline |
|---|---|---|
| command | `train_win.py --gens G --instances I --pop P --window W --reps R` | identical |
| `kill_term` coefficient | `K=6` | `K=0` |
| everything else | equal | equal |

`kill_term` off ⇒ the policy is selected on round/territory terms alone: the baseline.
The side-by-side differs only in K.

## Control arm

Two silences are required, on the same entry and watched addresses:

1. **Idle phase** (no keys): the death source must read **0 orange / 0 yellow deaths**
   on a verified no-input episode. The external "idle" phase so far still showed
   P1/P2 x-range ~1100 px (not a verified no-input control), so the control must be
   re-run with input actually blocked and the x-range checked near 0.
2. **Probe-absent / sub-gate episode**: must be **dropped** (`id_reward_invalid`), and
   must never appear as a scored row or as a 0 in the treated/baseline comparison.

A control where the event cannot happen staying silent, plus the event firing on demand
(a scripted kill), is the §7 sign-off for the kill term.

## Polarity (do not fix the sign until resolved)

Recreation is observed on **orange** (P2, them) while the variant-2 recipe was written for
**yellow** (P1, us) to die, so the sign of `6*(them_deaths − me_deaths)` rests on an
unproven premise. Until a controlled kill produces a death on the intended victim:

- label `kill_term` **sign-unverified** in the run record and the results README;
- do not report the treated−baseline gap as evidence about strength until the polarity
  is resolved by a controlled kill;
- run the kill experiment (game-free input mapping + one scripted kill) before the
  confirmatory treated/baseline generation.

## Can the effect be seen?

Reference spread: territory sd ~12, kill-count spread ~5. With `reps=2` and `instances=1`
the per-policy sd is not yet measured on the gated id-change reward, so the first run is a
**pilot** to measure the spread, not a decision. Cost: 0 GPU-h (wine + CPU). Kill criteria:
if the pilot's same-policy across-rep spread exceeds the treated−baseline gap the design
needs more reps or a smaller-variance metric (net orange deaths), not a stronger claim.

## Parents / run ids

- Builds on: `results/runs/death_run_20261129T082013Z.*` (gated outcome run),
  `results/runs/train_id_20261129T090543Z.*` (pipeline proof), `docs/OUTCOME_MANIFEST.md`.
- Run ids: `nid-reward-pilot-<date>` (spread pilot), `nid-reward-treat-<date>`,
  `nid-reward-base-<date>`, `nid-kill-polarity-<date>`. Every run gets a §8 manifest.

## Kills are not rounds (critic 2026-11-30T02:25Z)

A kill is **not** a round win in this game: a round ends at the goal line, which nobody has
measured yet. The reward is therefore scored on the event-tied kill/death counts only, and
`rounds_won` / `rounds_lost` / `room_change` stay separately reported and **unmeasured**
fields. Relabelling a kill as `roundsW` would double-count one event and produce a number
that cannot be checked against the game.

The death event itself (critic 2026-11-30T02:25Z, from the impact probe
`results/runs/p1_impact_20261130/`):

- **drop + recreate within 20 ticks** — an id goes to 0 and comes back; counted as before.
- **nonzero -> nonzero id replace with a respawn-scale x jump (>= 120 px)** — the measured
  fatal contact: id 102639 -> 102800 with x 1057 -> 800 (257 px). Counted as a death.
- **nonzero -> nonzero id replace with no such jump** (measured non-fatal hit: 23 px of
  knockback) — **churn**, counted in `churn` and never in the reward.
- No position sample at all — cannot be verified, so also churn.

Fixture: `code_pau/tools/outcome_events_test.py` (`INST_REPLACE_JUMP` -> 1 death,
`INST_REPLACE_NOJUMP` -> 0 deaths + 1 churn, and the planted fault with the threshold at 0
turns the churn case into a death, so the check can fail).

## Order of work

1. This proposal + the three fixes (done here).
2. Re-run the control with input actually blocked; verify the idle death count is 0.
3. Controlled kill to resolve polarity (or keep the term labelled sign-unverified).
4. §12-verdict pilot: spread of the gated reward, then the treated/baseline comparison.
## 2026-11-30T07:50Z — every term is shaping; the outcome term is absent (critic route (b), `2923065`)

No game outcome is readable in this build: no kill can be produced (four chases, 90 in-range
presses, zero kills), the round/score globals are named in the process but their values are not
reachable (L70-L73), and `rounds_won`/`rounds_lost` are unmeasured. So the trainer declares
`outcome_term: "absent"` in **every** run record (`meta.json`, each `episodes.jsonl` line, the
generation history and the best-policy file) beside the fitness, and every reward term is declared
**shaping** with its scale, exactly as it is computed in `train_win.py`:

| term | scale | what it pays for | status |
|---|---|---|---|
| `kills_net` | 6.0 × (them_deaths − me_deaths) | taking a stock | shaping; both counts are 0 today, so it pays 0 |
| `progress` | 1.0 × (our advance − their advance)/100, clipped ±5 | ground made relative to ground lost | shaping |
| `advance` | 2.0 × (mean_me − start_me)/100 | sustained ground gained | shaping |
| `conceded` | −4.0 × (start_them − worst_them)/100 | ground given up | shaping |
| `proximity` | 0.0 | — | disabled: paid a flat reward for existing |
| `pushed` | 12.0 × (best_them − start_them)/100 | driving the opponent back | shaping |
| `closeness` | 1.0 × (1 − min\|dx\|/200) | getting to striking distance | shaping |
| territory group | clipped to ±12 | the five terms above, together | shaping |
| `rounds` | 60/win, 30/loss | the game's own round result | **unmeasured, contributes nothing** |
| `matches` | 150/80 | the game's own match result | **unmeasured, contributes nothing** |

A fitness built from the shading rows cannot be read as "better at Nidhogg": it says the policy
moved differently, not that it won anything. No BEST from this fitness is a game result.
