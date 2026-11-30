# Verified state, and what is not verified

> **2026-11-30T09:20Z (Ruggero 09:35Z directive) — the role swap is why kills were invisible: the kills were sitting on the object the code called "me".** Roles corrected everywhere (reader, observation, reward terms, liveness gate, death watch, bridge): **P1 = object 155**, the fighter our keys move and the drawn yellow; **P2 = object 244**, the opponent and the drawn orange (L76). A route-(b) stopgap run then went out on the corrected roles (`~/nf-p/pau86/logs/train_stopgap_roles2_20261130T090244Z.log`, wrapper 3214840, trainer 3214842, records `results/runs/20261130-090244-p3214842`, instance 0, display `:88`), reading the instance id and the collapse sprite of both objects every tick. Eight episodes, all with `outcome_term="absent"`: **g0i2r1 reports 3 id-change events on object 244 and 0 on object 155** — ids 102750 (155, unchanged all episode) and 102639 -> 102966 -> 103074 (244), the 244 slot moving 0x190e200 -> 0x190c600 -> 0x1903e00 with 3 zero reads — and every other episode reports 0 events on both objects; g0i2r0 0 events both. Under the old mapping those same 3 events were read as 3 deaths for us and 0 kills, so the counters were inverted, not missing (L77). **Open:** the 3 events are not yet proven kills — no collapse sprite on 244 and nothing else corroborates them; a kill versus the game re-creating the opponent at a screen change is the next question (DECISIONS 09:20Z). **Open, separate defect:** the policy's reader still sometimes locks onto a different 155 instance and freezes its x mid-episode (g0i1r0 me=[994..994], g0i2r1 me=[1131..1131] in the state file while the probe measured 1112 -> 862 and 1335 -> 814), so those rows are `invalid:actor-attribution` and not evidence that our fighter stood still. All-idle control before the run (40.2 s, 799 samples): 0 collapse onsets, 0 id changes, ids constant — the detector invents nothing when nothing happens. Nothing here is a Nidhogg result: the outcome term is absent by declaration (L74).

> **2026-11-29T00:57Z (Ruggero audit) — outcome source pivots to the player-instance DEATH detector; the room-index advance recipe is refuted.** The verified room-index reader is kept for the **match end only** (arena→20 fired on the game's forfeit; the 29→17 menu control is silent). It cannot be the primary signal: with entry passing and fighters bound, **both** the `P2 Left / P1 d (tap w)` recipe and its control left the room at **29 for 180 s, 0 room steps** (L53; `results/runs/room_sequence_variant2_20261129T001421Z.json`, `..._control_...json`). Per L46 the edge is closed without the lead, a lead needs a kill, and no kill has ever been produced (L48) — so the signal has no producer to fire on. Outcome = the **game's own death event read from the player instance**: object 244 `YellowPlayer` / 155 `OrangePlayer`, instance id at `+0xB4`, sprite index at `+0xBC` (collapse sprite 243 `sManCollapse`), validated with an all-idle control (0 collapse onsets, constant ids). The 18:30Z banner below is superseded on the outcome source.

> **2026-11-28T18:30Z (Ruggero 19:10) — different way; no 4th outcome patch.** The outcome check failed 3 ways (FLAG, room-index-as-round-end, kill signature). A Fable agent derived the match machine from the game binary + data (`~/.pi/agent/handoff/nid-rounds/ROUND_STATE_MACHINE.md`): there are **no rounds inside a match** — a kill only gives the lead; the match ends only when the leader is eaten on the last screen. `dead`/`myroundswon`/`hisroundswon` do not exist in the binary (L51; the macOS `FindOrAllocValue` hook invented them). Signal tonight = **room index only** with a per-stage table: castle 26..29..32, 20 = stats; yellow win = 29,30,31,32,20; orange win = 29,28,27,26,20; anything else = no outcome. Cheapest proof (assigned to nid-engineer): P2 holds `Left`, P1 holds `d` → expect 29,28,27,26,20; control P2 holds `Right` → stays 29. Then the section-4 discovery plan (each step with a control shown failing), then one short real training run through `enter_match_v2` on the room-index outcome. Also: `nidmem` object labels are wrong — 74 is `FleshCollisionMask`, 155/244 are `OrangePlayer`/`YellowPlayer`, not a held sword or a body (L51).

## Path to training (Ruggero 2026-11-27g — keep this list true)
1. **DONE** (2026-11-28): critic ruled the PR-B diff (6bb5bcd) and the engineer committed the staged work (c36795e).
2. **PARTLY DONE; SOURCE PIVOTED (2026-11-29T00:57Z)** — the verified room-index reader (`outcome_events.round_boundary`, claim rc=0 / falsifier rc=1 `state/_claim_room_rounds.sh`) stays as the **match-end branch only** (arena→20; menu control silent). The primary outcome source is now the **player-instance death detector** (object 244/155, id `+0xB4`, collapse sprite `+0xBC`), because the room index stays 29 under both step-4 recipes with a bound pair (L53) and no kill has ever been produced (L46/L48). `smoke20` still records room-index boundaries; `who_won` stays None; forfeit ends stay `via: forfeit`. Next: step-0 `parse_names` control, then the death detector with an all-idle control, then one variant-2 run with the detector. Steps 02/03 stay open.
3. **PARTLY DONE** (2026-11-28T15:55Z): winner honesty fixed — `smoke20` leaves `who_won`/`who_won_source` None and never infers a winner (commit 60db70a; L38-39 closed). 20-episode rerun through `enter_match_v2` (`--p1 goal --p2 idle --seconds 40`, no forfeit, `results/runs/smoke20_20261128T142245Z.jsonl`): 20/20 entered, P1 crossed 0..1943 px, **0 room-index round boundaries** (0 in-play advances). The pipeline records real outcomes when a boundary occurs; the open problem is a real match end in play, and the kill reads are retired (L51, banner).
3b. **Kill hypothesis CUT** (2026-11-28T17:14Z): 20 x 40 s `--p1 kill` (`results/runs/smoke20_20261128T164557Z.jsonl`) gave **0 `vanish` kill events** and 250 one-sample >300 px jumps that are a read artifact (the same counter fires for P1, `teleport_p1` 5-21/episode, P2 idle). T1: 41 settled swings, 36 in the measured band [15,25), 0 kills in every cell (`results/figures/kill_t1_20261128T164557Z.png`). Sword height x distance is cut (L48). Superseded by the banner: use the room-index outcome table; no more kill detectors.
4. Open PR B to Pau (new branch from Pau `origin/main`; helper + test + short docs only).
5. Reward designs.
No new pre-checks or probes outside these five. A step that fails 3 times is cut down or done another way. "Nidhogg is working" means (a) a multiplayer-route training run is writing real outcomes, or (b) there is exactly one named blocker on this path, with an owner and a next action, less than 60 minutes old.

Every line here was measured on the real game. The second half lists the checks that are
**not** done, because knowing which claims are load-bearing matters more than the claims.

> **2026-11-27 farm integrity (read first):** I1 **SUPPORTED**. I2 **REFUSED** (pulse/continuous/block-hold; next = Critic plan balanced two-key). Fork goal: finish Pau's training setup → then reward designs. See state/mail/engineer.md.

> **Path blocker (2026-11-28T10:20Z, owner: nid-engineer): path step 2 CUT to the round counter.** `smoke20` is wired to `OutcomeTracker`; the 08:35Z rerun entered 19/20 but read 0 outcomes. Root cause: `FLAG_P1/P2` is `nidspy.zig:225` `inRange()`, a mapping-bounds check (`:353,355`), 1 for the whole match, so the debounced death (`outcome_events.py:60-70`) cannot fire. Confirmed live: `score_hunt_20261128T095632Z.json` watched 251 addresses for 150 s, `flags_seen [[1,1]]` every sample, no round ended. Cut (Orchestrator): step 2 = round counter only (room index); winner/kill dropped until a reproducible kill. Claim rc=0 / falsifier rc=1: `state/_claim_flags_constant.sh` / `state/_falsify_flags_constant.sh`. Path step 3 cannot pass until the round counter gives ≥1 event on a real round end.

## Multiplayer entry (Ruggero 2026-11-27d — write once)

**Canonical train entry** = game **MULTIPLAYER** local versus (policy vs policy / self-play), not TRAINING-vs-CPU.

| | |
|---|---|
| Function | `code_pau/nidstate.enter_match_v2(i)` (~58 s; PROVEN.md §1) |
| Menu path | title → Enter×3 → READY (both on pads) → stage select → Enter → live match |
| Body | `enter_ready` → park yellow/orange at wall∓0.333·W → stage select → Return → sleep 3s → `in_match` |
| P1 keys | a/d walk, w/s sword, f attack, g jump |
| P2 keys | arrow Left/Right (needed for self-play) |
| Not this | `train_state._try_entry` / SINGLE PLAYER → TRAINING / `run_entry` / partner_downs |

**2026-11-26 13:29Z** `train_win` "no fighters after entry sequence" was the **TRAINING** menu path (`_try_entry` n_lead/S cache), not multiplayer/`enter_match_v2`. Fixing train entry means wiring Pau's multiplayer route into the trainer, not more TRAINING variants.

## Verified by measurement

| Claim | Evidence |
|---|---|
| Keys control the fighter | Holding `A`: me_x 142 → 8. Holding `D` 20 s: 8 → 245 (+237 px, ~12 px/s) |
| Strikes land only at close range | At dx=22: CPU 246 → 297 (+51 px). At dx=59: 0 px in 15 s |
| Running alone cannot win | 120 s of holding right: start 114, peak 480, end 71 — pushed back |
| Entry lands in TRAINING (active CPU) | CPU moves 29–244 px while the agent does nothing; ARCADE shows 0 px |
| A Training match is one round | Accept presses never restart a round; re-entry per episode is required |
| State reads at ~40 Hz | 2,400+ samples per 60 s episode |
| The game runs at 47.7 fps at speed 180 | vs a throttled 23.8 fps before the latency-critical activity assertion |
| Console keys/values are exact | player positions correlate with visible gameplay; `A` moves left, `D` right |

## Current performance (honest)

* **Rounds won: 0.** In every run, to date.
* Rounds lost: 0 in most runs; 10 in the run where the agent was rewarded for closing
  distance (it rushed in and died).
* Best policy behaviour measured so far: `min_dx` 15–26 px (it does reach striking range)
  and `pushed` up to 3.00 (300 px of CPU displacement) — i.e. it can win exchanges
  occasionally, but not convert them into rounds.
* Fitness numbers (`best 12.13`, etc.) are a *designed reward*, not a win rate. They are not
  comparable across reward changes.

## Checks that have NOT been done (be appropriately paranoid here)

1. **Is the opponent really the CPU?** Entry goes through the Training menu, and the
   opponent moves on its own (29–244 px measured while we stand still), which a waiting
   room does not do. But we have never read the CPU's personality/difficulty setting back
   out of the game, so "it is the CPU" is inference, not proof.
2. **Are kills and deaths counted correctly?** No. `kills`/`deaths` are always 0 because
   death detection was never made reliable (see `docs/EXPERIMENTS.md`). Round outcomes are
   counted from goal-line crossings between consecutive samples, which caught a phantom
   10-win generation once and was then tightened — but it is still a heuristic.
3. **Is the agent improving?** Mixed. Behavioural metrics improve and then regress when the
   reward changes (min_dx 90 → 15–26 px is a real behavioural change). Win rate — the only
   metric that matters — has been 0 throughout, so "improving" cannot be claimed yet.
4. **Are the weights meaningful?** The population is diverse (12 nets, 5 distinct actions on
   a fixed observation, mean pairwise weight distance 30.3), but no analysis of what the
   trained weights encode has been done. That was planned as a later phase.
5. **Is the game fully decompiled?** No. We have the symbol table (142,869 symbols, 28,289
   `gml_*`), so scripts can be named and called, and `startMatch`'s one-int signature was
   recovered from its call site. We cannot yet read GML variables by name, and the room list
   is not recoverable from strings.

## Environment pitfalls that produced false conclusions

* The off-screen window is occluded and throttled to ~24 fps; screenshots can take minutes
  when the machine is loaded, which once made entry "hang for 18 minutes".
* The game's own `online.log` revealed that a recovery heuristic had walked into the online
  lobby — a failure that looked exactly like a broken key sequence.
* Stale game processes from Steam's re-exec chain inflated load to 19 and made timing
  assumptions fail intermittently.
* Files in `/tmp` persist across launches (`nid_state_*.txt`, `nid_inject_*.log`), which
  caused a readiness check to read previous runs' frame counters.
