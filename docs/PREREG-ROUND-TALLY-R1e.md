# R1e — R1c unchanged, plus forfeits by both colours: the round tally read where both numbers are drawn

2026-12-01T10:25Z. **The criterion is R1c's, reused verbatim** (`docs/PREREG-ROUND-TALLY-R1c.md`,
`1821442`, PASS `0c92950`, frozen `12a00ec`). R1e changes **one input**: which side forfeits. Every
gate, threshold, read instant, reader, room rule, bar tolerance, transition rule and admissibility
item is R1c's, unchanged. **Nothing is loosened**: no threshold moves, no check is dropped, no read
is taken on a different screen, and no round is easier to admit — the only difference is that a
round can now also end with the orange fighter forfeiting, which is what makes the yellow number
non-zero and therefore drawn.

## Why an orange forfeit is the missing piece

`ready: true` needs **both** digit rects drawn (`code_pau/scripts/tally.py:63`,
`ready = drawn == 2`), a rect is drawn only for a side that has a win (frames: a `4` is 90 px, a
`1` is 24 px, a `0` is 0 px — `results/runs/round_tally_20261201T003209Z/`), and with a P1-only
forfeit orange won every round while yellow's number stayed 0 (LIMITATIONS 101, 104). R1e supplies
the other arm: rounds that yellow wins by forfeit, so the yellow number rises above 0 and its rect
is drawn.

## What is measured

The game's own round tally, read off the **READY screen** with Pau's readers, before and after each
round: `code_pau/scripts/tally.py` (`yellow`, `orange`, `ready`) as the primary reader and
`code_pau/scripts/score_state.py`'s bar count as the secondary (`BAR_ROWS (17,30)`, `:32`), on the
same frame. The round's winner is known **independently of the counters**: the side that forfeited
lost, and the round end is exactly one room transition to `20 rMatchStats` within 3 s of the
forfeit keys.

## The arms

- **Arm A — yellow forfeits (P1).** Documented, already used: `code_pau/game_rounds_forfeit.py:42-51`,
  `Escape, Down, Down, Return, Return`. Orange wins.
- **Arm B — orange forfeits (P2).** New input, same effect: the same five keys delivered as P2's.
  Yellow wins. **This arm does not exist yet** — `forfeit()` has no colour parameter
  (`:42-51`) and the probe hardcodes `"forfeiting": "yellow"` (`code_pau/tools/round_tally_probe.py:211`,
  no flag at `:297-301`).

## Rounds

**Five admissible rounds.** The planned sequence of forfeiting colours is fixed before the first
round and recorded in the run directory: **round 1 orange, then alternating, finishing 2 orange and
3 yellow (O, Y, O, Y, Y)**. Round 1 is played with an orange forfeit so that yellow's number is off
zero from round 2 onward; after that the arms interleave so neither colour's arm is a single
unrepeated event. An inadmissible round is replaced by a round with **the same forfeiting colour**
as the one it replaces, so the arm mix is not altered after the fact. Rounds whose forfeit colour
was chosen to repair an inadmissible round are listed with the round they replaced.

Rounds 1 (and any round whose start read still shows a zero) are expected to be inadmissible under
R1 item 1: `ready` is false while a colour has zero wins. That is R1's arithmetic, not a new
condition; R1c already says these rounds are replaced.

## What makes a round admissible — R1c's conditions, unchanged

1. **`ready: true` at both reads** (`tally.py:63`), start READY and end READY. `ready: false`
   makes the round inadmissible — not a note, not advisory.
2. **Bars agree within ±1** with `tally.py` on the same frame (`score_state.py:45-58`); a larger
   disagreement is an inadmissibility.
3. **Exactly one room transition to `20 rMatchStats` within 3 s** of the forfeit keys, and no
   transition with no forfeit in the preceding 5 s.
4. **Room checks from the 20 ms sampler**: an arena room (`26..77`) at the round start (first
   sample after `Return` into the match) and the same room at the forfeit.
5. **The end read is taken on the winner/READY screen** after the round end: forfeit → one
   transition to 20 → `Return` → READY reached within 15 s → read there. If READY is not reached
   within 15 s the round is inadmissible.
6. **Known ends only**: each round is ended by the documented forfeit; no round ends by crash
   (`pid_changed`), by timeout, or by an unattributed transition.
7. **Continuity**: the pid is unchanged across the round, the sample count is non-trivial, and the
   start read's tally equals the previous round's end read (item 7 of R1).
8. **Both colours' arms are named in the row**: `forfeiting` records `yellow` or `orange`, so the
   arm is never inferred afterwards.

## The criterion — R1c's, verbatim in effect

**PASS = in 5 of 5 admissible rounds the winning colour's number increases by exactly `+1` and the
losing colour's by `0`**, where the winner is fixed by the forfeit and the transition.

- **4 of 5 or fewer → FAIL.**
- **A consistent `+1` in the losing colour → COLOUR-MAPPING** (the rects are swapped).
- **Five attempts with no admissible round → DISPLAY-UNUSABLE**, as before.
- **A `+1` in the winning colour in some rounds and `0` in others → FAIL** (the tally does not
  count forfeited wins reliably), and this is reported per round with its numbers.

No address, threshold, reader, tolerance or read instant changes after the first round. Nothing is
deleted or re-read at a different place.

## What would falsify it

- **The assumption it rests on:** that **P2's keys can operate the pause menu**, so orange can
  forfeit. This is measured first, before any round: **one key press on the READY screen and one
  frame read** (about a minute). Only the arrows are proven for P2 (`docs/PROVEN.md:27`); no record
  in `docs/` or `state/` shows P2 in that menu. If the press does not open the menu, **R1e is not
  runnable and is recorded as blocked on that measurement** — it is not retried blind, and the
  DISPLAY-UNUSABLE verdict stands unchanged.
- **Falsified by an admissible orange-forfeit round in which the yellow number does not rise by
  exactly one.** That would mean the READY tally does not count a forfeited win, and R1e's premise
  is false. Reported per round, not averaged.
- **Falsified by an orange forfeit that does not end the round the documented way** (no transition
  to `20 rMatchStats` within 3 s): then arm B has no adjudicable end, and if no admissible orange
  round can be produced in the run, R1e reports the yellow arm alone — which is R1c's state, i.e.
  no number — rather than relaxing the transition rule.
- **Falsified by a tally that resets to 0–0 at every READY screen**: then both numbers can never be
  non-zero on one screen, the gate stays unreachable, and that is an instrument limit to report,
  not a reason to change the gate.
- **Falsified by the bar cross-check disagreeing in the same way in every round** on the colour
  that just won: then the secondary reader contradicts the primary systematically and that is a
  finding to report before any PASS.

## The question this document is reviewed against

> Does this change loosen the criterion? PASS if it does not, FAIL if it does, citing file:line.

## Provenance

R1 `docs/PREREG-ROUND-TALLY.md` (`1787f76`, frozen 00:05Z) → R1b (`6ff9d74`, refused
`bf8b55f`) → R1c (`1821442`, PASS `0c92950`, frozen `12a00ec`) → **R1e (this document)**. Chosen as
option 1 of `docs/NOON_R1_PACKAGE.md` (`8c7e9aa`) on 2026-12-01T11:27Z; options 2 and 3 stay with
Ruggero. R1d (`c38948f`) froze the warm-up variant that measurement then closed (LIMITATIONS 105);
R1e is not that variant — it does not need a won round, only a forfeited one.
