# DIALOGUE — outside reviews (Ruggero 2026-11-29: gemini-judge next to the cs2 section-E reviewer)

Question, answer, and what was done about it. A FAIL is answered in writing here before the verdict.

## 2026-11-29T19:40Z — gemini-judge on train_id_long_20261129T162759Z (run 20261129-162759-p3192159)

**Tool:** `gemini-judge /Users/ruggsea/Projects/nidhogg-pau "<question>"` (model `gemini-4-hydrogen-xhigh`, plan mode, read-only).
**Question:** Is the recorded cause of the run's death at ~17:37Z (silent stop in the relaunch path, exit code not captured) supported? Is it supported that the 14 episodes never reached an arena and that `screen_kind`'s `>1200` menu cut misfiles the READY screen? Is the rerun order sound (enter_bound + refuse unless arena room AND below menu x band)? PASS/FAIL/CANNOT-TELL with file:line.

**Answer (verbatim summary):**
- (1) Death cause — **CANNOT-TELL**. `run.log:677-680` ends at `game_pid_after 3508999 wait_s 62`; no traceback, no exit code, no signal/OOM line and no timestamp on those lines. The code after that print runs a silent window (`entry_health.py:104` sleep 8, `room_sequence_proof.py:80` settle_ready, `nidstate.py:1237-1262` enter_match_v2) with zero stdout, so a kill, a `BaseException`, or a crash cannot be told apart.
- (2) "Never reached an arena" — **FAIL**. `episodes.jsonl` me_span_range starts at `285.3` (g0i2r2) and `-45.4` (g0i3r0); `opp_span` reaches `1628 px`; `docs/PROVEN.md:73` / `nidstate.py:598` give the Linux castle room width `0..1943`. `screen_kind`'s `arena = x 0..512` docstring (`train_state.py:487`) and `>1200` menu cut (`:493`) are stale: they falsely reject valid `x>1200` arena positions (6/14) and do not reject narrow (`<=1200`) READY. The breaks are post-acquisition: `train_state.py:1332` `y<300` misreads Linux arena ground `y~192` as READY; `mgr.bound_inst` is set once (`:1342`) and never cleared across relaunches (`train_win.py:305-329`), inverting me/them (bound to instance 2 = P2 while `train_win.py:755` drives P1); `train_win.py:403-406` still falls back to `Escape`x2 + `mgr.run_entry()`; `nid_state_bridge.py:87-113` races `sm.bind` over `/tmp/ax_*.bin`.
- (3) Rerun order — **FAIL**. A `<=1200` x-band refusal is unsound (arena is `0..1943`). `enter_bound` + room check alone does not fix `play()`, which breaks the acquired arena at `train_win.py:359` (`start_from_round_boundary` presses Return), `:390` (`_drivable_now` → `train_state.py:1332,942`), `:403-406` (`inert` fallback), and via stale `mgr.bound_inst`. Missing: per-line timestamps + exit code in the log; per-episode `room_index`/acquisition trace; per-launch binding reset; removal of stale macOS height/width assumptions (`y<300`, `y>500`, `x 0..512`, `>1200`); fuller manifest hashes.

**What was done about it (answer in writing, per the rule):**
1. The death-cause record is corrected to **CANNOT-TELL** (`LIMITATIONS.md` 60, `DECISIONS.md` 19:25Z). `run_detached.sh` now logs `run_exit rc=<n>` for future runs.
2. The "never reached an arena / READY coords" claim is **retracted** (`LIMITATIONS.md` 60). The run did acquire a real arena; the breakage is after acquisition.
3. The rerun order is **not** adopted as stated. A `<=1200` x-band refusal is dropped. The next step is the two concrete fixes the review named — `train_state.py:1332` READY test (arena ground `y~192`) and clearing `mgr.bound_inst` per episode (`train_win.py:305-329`) — which are read-only-diagnosed here and need the critic's sign-off because they touch `train_state.py` entry/round-start logic. Steps 02/03 stay OPEN.

## 2026-11-29T19:48Z — gemini-judge on train_id_long_20261129T181814Z (run 20261129-181814-p3553701)

**Tool:** `gemini-judge /Users/ruggsea/Projects/nidhogg-pau "<question>"` (model `gemini-4-hydrogen-xhigh`, plan mode, read-only).
**Question:** Does the log support the escalation claim that this run "acquires NOTHING" (40 "RELAUNCH stuck"/"game pid None", every episode `rounds 0-0 matches 0-0`)? If those are real arena fights, which two code sites keep `kills=0` / `id transitions=0` / `rounds 0-0`? Which next step does the evidence support: (A) drive the longer run from the death_run harness envelope, (B) a different entry route, or (C) keep the current route and fix post-acquisition faults? PASS/FAIL/CANNOT-TELL with file:line.

**Answer (verbatim key points):**
- **(a) FAIL — the claim is not supported.** "RELAUNCH stuck"/"game pid None" are normal relaunch-loop prints (`train_win.py:317` -> `room_sequence_proof.py:79` -> `entry_health.py:91`, `nidlinux.py:145-147`); acquisition succeeded: 12/15 episodes `id_change.live=true` (`p1x_range` 978.1–1841.9), 9 `screen=arena`, `opp_span` to 1742 px, `them=[201..1943]` vs castle width `0..1943` (`docs/PROVEN.md:73`); 5/15 `no_match:false`.
- **(b) Top two causes:** (1) `train_win.py:751-756` + `neuro.py:22`: `ACTIONS=[65,68,70,71,0]` (A,D,F,G,nothing) — no `w`/`s` and **zero P2 keys**; `enter_match_v2` enters 2P local versus with no CPU AI (`train_state.py:810`: "In ARCADE the CPU slot is a second idle human"), so P2 is a statue, and no kill exists against an idle P2 (L48), so `ROOM_OFF` stays 29 and `rounds 0-0`. (2) `train_state.py:1332` `y<300` misreads Linux arena ground `y~192` as READY (log "on READY platforms (y=192/208)"), `break_ready` presses Return x2 mid-arena; stale `mgr.bound_inst` (`train_win.py:305-329`) never reset across relaunches inverts me/them; `train_win.py:403-406` Escape x2 + `run_entry` fallback; stale `screen_kind >1200` cut (`train_state.py:493`); `nid_state_bridge.py:87-113` `/tmp/ax_*.bin` race.
- **(c) Evidence supports (C).** Not (A): `play()` already uses the same `enter_bound(relaunch=True)` envelope, and `death_run` only runs fixed `variant2` keys. Not (B): `enter_bound` already acquires real arenas (12/15 live here); a 4th entry route breaks L8/L20 and fixes nothing. **FAIL.**

**What was done about it (answer in writing, per the rule):** the escalation's "acquires NOTHING" is retracted — acquisition works; the `0-0` is zero **kills/rounds**, not zero matches. Ruling is **(C)**: keep the current route. Next step (engineer mail 2026-11-29T19:48Z): drive P2 from a policy (self-play — the opponent Pau's setup still lacks, `PAU_TRAIN_SETUP.md` §b) and fix the two post-acquisition faults (`train_state.py:1332`, reset `mgr.bound_inst` per episode); drop the Escape/`run_entry` fallback and the stale `>1200` cut. No fourth entry patch, no new pre-check. Steps 02/03 stay OPEN.

## 2026-11-29T21:53Z — gemini-judge on the pending 21:5xZ rerun order: FAIL, and the answer changes the order

**Question (read-only, one call):** does deleting the `y<300` READY pre-check break round-start; which of the three fixes most easily corrupts the reward; is the P2 Left/Right mirror enough to avoid the statue discard and does it deadlock? PASS/FAIL/CANNOT-TELL.

**Answer (key points, verbatim):** (a) no `y` cutoff separates READY from arena ground — real fights were measured at `max_y=128/160` and live ground at `max_y=192..257`; the minimal separator is `has_players(st)` **and control non-response** (`A_px == 0`), since live `y~192` fights move (`gate_px 344.5/1028.6`). (b) the `bound_inst` fix is the one that silently corrupts: `state_of` feeds territory/progress and `obs_vector`; if it stays stale across `enter_bound(relaunch=True)` or binds **P2 (155) instead of P1 (244)** — consistent with `g0i0r1`/`g0i1r0` where `me_span_range` is 0 while `p1x_range` is 978/1217 — me/them invert with `no_match=False`. (c) the mirror is **not** enough: attack-heavy seeds drop `F`/`G` for P2 and go statue again, `Seed 1` pins both to opposite walls and `Seed 0/3` stalemate head-to-head, and without x-mirroring P2's state the signed-`dx` seeds break symmetry. Also: raising `screen_kind`'s cutoff past 1943 disables menu filtering (menus sit at 1288-1365, inside the castle range); at ~250 s/episode the 64-episode order is ~4.4 h before anything is gated. **FAIL**.

**What I did about it (written answer, per the rule).**
1. **Adopted (a) verbatim.** Do not delete `break_ready`; change its *condition*. READY = both fighters present **and** a held direction produces no motion (`A_px == 0`, i.e. the existing gate result), never a `y` threshold.
2. **Adopted (b) and extended it.** Clearing `mgr.bound_inst` per episode is not enough: also **assert the bound instance is P1 (244/yellow)** and log it per episode. `g0i0r1`/`g0i1r0` (me span 0 while p1x span 978/1217) are the signature of an inverted bind, so this is a live defect, not a hypothetical.
3. **Rejected the mirror as insufficient; rule a fixed opponent instead.** P2 has no measured attack key, so a "mirrored policy" is never symmetric — it is a walker that can deadlock or pin. Use a **fixed, non-learned P2 script that closes on P1's x each tick** (`Left`/`Right` only). It cannot statue (`_th_span` grows by hundreds of px), cannot pin to a wall, and needs no P2 attack mapping — still ~10 lines, still inside Ruggero's "Left/Right only".
4. **Honoured (c) on cost, not on scope.** Keep ONE run; cut it so it gates early: `--gens 2 --instances 1 --pop 6 --reps 1` (≈36 episodes, ~2.5 h) through `run_detached.sh`. Not a new check, same single longer run.
5. Fix (3) as ruled: drop the `>1200` menu cut rather than raise it (raising past 1943 disables filtering, as the answer notes).

## 2026-11-29T23:28Z — gemini-judge on the 43.455 row: FAIL, and it is right — the arithmetic kills my "flap" hypothesis

**Question:** with orange_deaths 7, orange_transitions 8, orange_zero_reads 66 in one 30 s episode, is same-id-return (my proposed `flap`) the mechanism, and does requiring a changed id risk dropping real kills? PASS/FAIL.

**Answer (key points, verbatim):** (b) "**No — 7 deaths is not plausible.** In `update()`, each `drop+recreate` (`0 -> nonzero`) death costs 2 transitions … thus `orange_transitions=8`, `orange_deaths=7`, `orange_zero_reads=66` mathematically forces 7 `replaced` (`nonzero -> nonzero`, L181-L187) swaps plus one 66-tick start/end zero block (not `0 -> same_id` flaps)". (a) "Cannot verify from these files alone: if `ids` tracks a monotonic instance ID it should change on destroy+recreate, whereas if it tracks a heap/object address (or an instance respawns without recreation), allocator reuse can return `cur == pend[0]` on a real death and make the `flap` rule drop real kills." (c) "Yes: `cur != pend[0]` risks undercounting … while leaving the `replaced` path (L181-L187) that produced these 7 deaths unguarded. Corroborate kills with a per-kill death/corpse `sprite` … rather than `room advance` or `round counter`". **FAIL**.

**What I did about it.** My `flap` rule is withdrawn as a *decision*: the budget of 8 transitions cannot pay for 7 drop+recreate deaths (2 transitions each), so at least 3 came through `replaced`, and the judge is right that I cannot tell from these files whether a replaced id is a real death (address reuse) or churn. Changing the counting semantics on that guess would risk deleting real kills — exactly the failure mode I have been ruling against. So the order is: **record the sequence first, decide from it.** No semantics change this round.

## 2026-11-30T01:15Z — gemini-judge on the P2 mirror smoke (Q/A + what was done)

**Q.** We added a P2 key mirror in `train_win.play()` (our P1 action a/d/f/g also presses P2 Left/Right/m/n). A control test pressing P2 Left, then Right, then Left for 2.5 s each gave p2_x = 1008 -> 1024 -> 1104 (deltas +16, +80: no direction reversal). In an earlier 40 s idle phase with NO keys pressed p2_x_range was 1191 px. Does this establish that the match our acquisition produces is P1-vs-CPU rather than 2P local versus, so the mirror cannot work? What is the cheapest decisive test, and what should we run next?

**A (condensed, advice not evidence).** No — the measurement cannot carry that claim. `p2_x` was read from `/tmp/nid_state_0.txt`, which carries the *named* objects 242/154, and the fighter we can command is object 155/244, so the number read is not the fighter pressed. Also `enter_match_v2` itself walks orange onto its pad with `P2_KEYS = ("Left","Right")` (`nidstate.py:768-1261`), so arrows do reach P2 somewhere; and each `mgr.press` is two sequential blocking 0.12 s holds, so a 2.5 s "hold" is a series of taps, not a walk. Decisive test: one ~20 s single episode on **direct 155/244 object watches** (`score_hunt.set_watch` on `+0xEC`/`+0xF0`/`+0xB4`, which writes `/tmp/nid_watch_<pid>` so the bridge cannot overwrite), Phase A 5 s no-input baseline (both move = attract mode; P1 flat + orange walks = P1-vs-CPU; both flat = 2P local), then Phase B Left/Right/a/d reversals with `p1_id`/`p2_id` unchanged. Do not run another batch or add more mirror logic before Phase A+B. Flaws it named in the mirror as written: `d`->`Right` walks P2 *away* from P1 rather than toward it; `m`/`n` were never verified on this build.

**What was done.** (1) The mirror is kept in the code exactly as the critic specified (`_P2_MIRROR = {65: 37, 68: 39, 70: 77, 71: 78}`, applied right after the P1 press; `train_win.py` md5 `3326f23510f06a00cc2c5046ae14e334`) and the one longer run is relaunched with it. (2) The smoke numbers are recorded as **inconclusive**, not as evidence of P1-vs-CPU. (3) `tools/p2_control_test.py` is rewritten to gemini's Phase A/B shape on direct object watches next. (4) The wrong-direction mapping is recorded as a defect of the mirror as specified.

## 2026-11-30T01:22Z — the decisive P2 test, run on direct 155/244 watches

Command: `~/nf-p/venv/bin/python tools/p2_control_test.py` (rewritten as gemini-judge asked: `score_hunt.set_watch` on `155+0xEC/+0xF0/+0xB4` and `244+0xEC/+0xF0/+0xB4`, which writes `/tmp/nid_watch_<pid>` so the bridge cannot overwrite it).

Output, verbatim:

```
pid=1362047 how=already p1(244)@0x190e200 p2(155)@0x190da00 ids p1=102639 p2=102642
PHASE A idle 5s n=167 p1_x 1032.0..1032.0 (range 0.0) p2_x 1025.0..1025.0 (range 0.0) p1_ids=[102639] p2_ids=[102642]
PHASE A verdict: 2P local versus (neither moves)
PHASE B (p1_x, p2_x, ids after each hold):
  Left: p1_x=1032.0 p2_x=1025.0 p1_id=102639 p2_id=102642
  Right: p1_x=1032.0 p2_x=1025.0 p1_id=102639 p2_id=102642
  Left: p1_x=1032.0 p2_x=1025.0 p1_id=102639 p2_id=102642
p2 deltas +0.0 then +0.0 -> P2 IGNORES KEYS; p2 ids during reversals=[102642]
PHASE B verdict: arrows do not drive orange
RESULT: phase A = 2P local versus (neither moves) | phase B = arrows do not drive orange
```

Read as it is:
- **P1 does not move in Phase A** (244 held exactly 1032.0 for 167 samples).
- **P2 does not move in Phase A** (155 held exactly 1025.0): no CPU AI is driving orange on this frame, which is what makes the rule say "2P local versus".
- **Under Left / Right / Left P2 does not move at all** (deltas 0.0) and the ids of both fighters are unchanged (102639 / 102642): the arrow keys do not reach orange, and nothing dies or respawns.
- Caveat that keeps this from being a clean answer: because P1 is equally frozen, the same observation fits "2P local versus with dead keys" and "a parked frame where both player records exist but the game takes no input". The acquisition log line on this very run was `stage select during park (yellow=True orange=True); keep screen` — consistent with the second.

## 2026-11-30T05:5xZ — gemini-judge outside view on retiring the id path and reading the game's own score variable

**Question:** is retiring the id/death path right, or does it discard a signal that only needs the right object; what is the cheapest decisive check that a value read by name-slot index is the round/score variable; which traps in trusting the game's own `kills`/`deaths` are not yet written down? PASS/FAIL.

**Answer (key points, verbatim).** (a) "Retiring the id/death detector path is the right call and throws away no working signal: the driven record family has no id in `0x200` bytes, the 155/244 family agrees `0/1066` with the bridge and 155 churns ids at `0.0 px`, 90 in-range `f` presses gave 0 kills, and kills are not round/match wins." Plus a correction I took: "a second fighter *does* exist/move and `244` respawned when P1 died, so 'no second killable fighter' overclaims — what failed is an on-demand kill and an id on the driven family". (b) the decisive check is three boundaries: idle arena-29 control, menu-exit 29->17 control, then a forfeit match end 29->20 (`rMatchStats`) — the value must stay constant in the first two, step only at the third, and name the non-forfeiting player, with the `yellowInstance`/`orangeInstance` slots agreeing with the bound ids. (c) traps: kill-farming (kills never end a match, so `kills - deaths` pays for camping over crossing); per-instance arrays and match-cumulative counters (so read per bound player, use a within-episode delta); `deaths` may conflate suicides and off-screen scroll deaths. **Verdict: "Retiring the id/death detector is sound, but the replacement as stated cannot pass … zero values have been read … ten failed hashes do not prove a parallel slot-indexed value array." FAIL.**

**What I did.** Retired the path in `DECISIONS.md` as a decision (not parked), adopted the judge's correction into the reason, wrote the three-boundary test as the *only* way the score variable may enter, and wrote both reward traps down before any reward touches the term. `f7954f2`/`4e89a5c`/`59708de`'s "pending Ruggero word" parking is withdrawn in the same entry.
