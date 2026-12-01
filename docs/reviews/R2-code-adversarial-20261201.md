# Adversarial read of R2's code as it stands (`38bb732`, `341c69b`)

Written 2026-12-01T13:00Z by nid-critic. Read at the source: `code_pau/tools/produced_win_probe.py` (454 lines,
`341c69b`), `code_pau/tools/round_tally_probe.py:67-125` (the 20 ms sampler), `code_pau/nidlinux.py:404-440`
(the single command channel every read and keypress goes through), `code_pau/tools/rig_gate.py:33-90`.
No code was changed. Two of the four answers come out **bad**; both are cheap to fix and neither needs a
new criterion.

## 1. Can the detector fire on an idle or a no-op sequence?

**Not sound as written.** The acceptance rule is `transitions()` (`round_tally_probe.py:116-125`): every
change of a *readable* room value is a transition, and `read_room` accepts any 4-byte integer in `0..81`
(`round_tally_probe.py:72`). There is no persistence requirement, no second channel, and no uniqueness
check. So one in-range garbage sample following a 29 is recorded as a transition, and if that sample is
exactly 30 it is recorded with `kind: "yellow_step"` (`produced_win_probe.py:432-434`) and satisfies R2's
minimum admissible event. The plausible false-positive channel is not a torn read (the spy reads 4 bytes at
once) but an engine write during a room change that transiently leaves another in-range value in that slot.

The idle control does not close this. `idle_control_180s`: 7,641 samples, 42.4 Hz, room 29 -> 29, zero
transitions (`results/runs/r2_20261201T1120Z/runs.jsonl:1`). That is a **stability** result about the slot
when nothing happens; it says nothing about what the acceptance rule does with one odd sample.

The tests that would settle it, in the order they cost least:
- **Planted fault, showing the detector can fire:** point the reader at an address that holds 30 for a
  second while the room slot holds 29 and show the criterion *accepts* it. That proves the check has teeth
  in the direction that matters (a value the game was not in). Today it is untested in that direction; only
  the "no event" direction has been exercised.
- **Persistence gate:** a transition counts only when the new value holds for at least 3 consecutive
  samples (~70 ms at the achieved rate). A real room persists for seconds; a one-sample spike dies. This is
  a strengthening, not a loosening, and must be written down before any number exists.
- **Second channel:** the same window read by `nidstate.live_match` (its own slot path) agreeing on the
  room at the transition.

## 2. Is the ranged recipe's room sequence chosen after the fact?

**Sound inside a run; the selection that does happen is across attempts, and it is logged.** The recipe is a
fixed feedback policy — hold `dx >= 70 px` because the opponent kills at 25-33 px (`L79-L81`), raise and
throw, dive every third cycle (`produced_win_probe.py:253-310`, threshold at `:283`). Every transition in the
window is recorded, not a chosen one: `tr = transitions(sampler.stop())` (`:429`) feeds one row with all
transitions (`:430-447`), appended to `runs.jsonl` (`:447-449`). Nothing filters the sample list.

What *is* chosen after seeing results is which recipe to run. The append-only log holds **6 attempts**: idle,
play, chase, chase_fresh, win, throw; none produced a transition; `win_240s` additionally ended with
`room_end: None` (an unreadable final read), so that row supports "no transition among 2,287 samples", not
"the room never advanced". So: a produced advance answers R2's pre-registered question — can this rig produce
one — and nothing else. The report must quote the attempt count from the log, and must not describe the
advance as skill, rate or reliability. A repeat is required only if the claim widens.

## 3. Does the `a` step-off actually pin the fighter, and can the win come from the opponent being pinned?

**Partly, and yes.** The fast path takes the single record that moved >= 5 px left under a 2.5 s `a`
(`produced_win_probe.py:85-100`) and returns without the drawn-yellow cross-check that `rig_gate.identity`
does (`rig_gate.py:85`, `consistent` computed and not enforced). The opponent is an AI that closes on us, so
a fighter that is pinned and cannot answer our key while the opponent walks left on its own yields exactly
one moved record — the opponent's. The fallback is weaker still: `press_test_any` (`:145-161`) accepts the
first record with >= 2 px of movement and requires no uniqueness (`:160`).

The measured instance is clean — `IDENT actor=0x18fe000 id=113266 by_a -90.0` with the record drivable
afterwards — but nothing in the tool *establishes* that.

Consequence for the win: the cue is "the opponent's object changed" (`:216`, `:264`), which under a swapped
identity is our own death. So a yellow-direction advance can be produced by the opponent pinning itself, or
by yellow standing still while orange dies. R2 as pre-registered admits it, because its observable is the
room. Two things follow and must be written: the advance does not licence "yellow plays well"; and it *does*
credit yellow with the round, so it can serve R1c's warm-up (the left column's yellow ink) even though
nobody played.

## 4. Can the 20 ms sampler alias the frame loop?

**At the nominal period, yes, and it does not matter; at the achieved period, the risk is real but it is
starvation, not aliasing.** The game's own cap is 60 steps/s (`docs/ARTEMIS.md:114`), so tick = 16.67 ms.
`SAMPLE_S = 0.020` (`round_tally_probe.py:47`) is exactly 6/5 of a tick: five samples per six frames, phase
repeating every 100 ms. Anything shorter than 100 ms that recurs on the tick could be systematically missed;
a room value that persists for seconds cannot. No grid beat is visible in the saved sequences.

The achieved rate is not 20 ms: 42.4 Hz (23.6 ms) typical, 37.3 and 38.8 Hz on the key-driven runs, and
**9.5 Hz (105 ms) on `win_240s`** — the one mode that must produce the win
(`results/runs/r2_20261201T1120Z/runs.jsonl:5`). The cause is structural: every read and every keypress goes
through one command channel per pid (`nidlinux.py:404-417`), `memory()` unlinks its own dump file before
writing (`:437`) and waits for the spy to be idle (`:434-440`), and the recipe issues ~10-15 commands a
second in the same process. At 105 ms per sample a real `29->30->31->32->20` walk can be sampled out of
order: the first recorded transition becomes `29 -> 31`, `kind: "other"`, and a genuine advance is rejected
by a criterion that is otherwise sound.

So the timestamp claim in the tool's docstring ("sampled at 20 ms ... so an advance is timestamped rather
than guessed") is false as measured: the observed range is 9.5-42.4 Hz, and the worst case is in the mode
that matters. Two acceptable fixes, either one: give the sampler its own dump path and its own channel (or a
per-thread temp name the recipe cannot collide with), or label every row whose rate is below 30 Hz and
require a win attempt to repeat one clean run at >= 30 Hz.

## What this means for R2

No R2 number counts until (1)'s persistence gate plus the planted-fault demonstration exist, and until (4)'s
rate is either fixed or bound into the claim. Neither touches the criterion, the observable or the
checkpoint of 2026-12-01T17:00Z. Verdicts on the four: 1 **not sound**, 2 **sound with a reporting duty**,
3 **sound in the instance measured, not in the method, with a claim limit**, 4 **nominal fine, achieved
rate broken in the mode that matters**.
