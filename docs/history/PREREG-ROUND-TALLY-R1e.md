# PREREG — R1e two-colour forfeit tally archive (2026-12-01)

> Moved verbatim from `docs/PREREG-ROUND-TALLY-R1e.md` (`4943fe8`, 165 lines, 10 headings = 1 `#` + 9 `##` + 0 `###`, body sha256 `0dd3c0f5073b1cfc2f6d1cb882dd443d8d2d6bfc2ac82f5ea5e294fc41379580`) on 2026-12-10. Pre-league R1e two-colour forfeit round-tally preregistration, superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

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
- **Arm B — orange forfeits (P2).** New input, same effect: the forfeit sequence driven so that the game
  attributes the pause to **orange**. Yellow wins. **This arm does not exist yet** — `forfeit()` has no
  colour parameter (`:42-51`) and the probe hardcodes `"forfeiting": "yellow"`
  (`code_pau/tools/round_tally_probe.py:211`, no flag at `:297-301`).

  **Two routes to an orange forfeit, and only these two.**
  *B1 — P2's keys.* **Measured and closed** (2026-12-01T10:25Z, `results/runs/p2menu_20261201T1025Z/`):
  `Down` and `Return` (P2's proven keys) open nothing, `Escape` (P1's) opens the pause menu — the control
  that makes the two nulls real — and its first item is **CHANGE COLOR**. L106.
  *B2 — CHANGE COLOR, with P1's keys.* Ruled in on 2026-12-01T10:55Z (`DECISIONS.md`) as one bounded run: if
  the swap makes P1's own forfeit read `ORANGE Forfeits?`, arm B is alive without any P2 input. Three
  controls are required in that run before any counted round: (1) the swap is reversible and the menu is
  read both ways; (2) after the swap, one forfeit is read on **both** rects at both ends, because a swap that
  moves the number in the *player's* column instead of the *colour's* is R1's COLOUR-MAPPING outcome and is
  decided by that verdict, not by argument; (3) the dialog text and the single transition to `20` are read
  from the same frame and the same sampler window. If any of the three fails, B2 closes and this document is
  R1c unchanged — no number.

  What is known about P2's keys, and it is not encouraging: P2's keys are the **arrows**
  (`code_pau/nidmem.py:27`), so `Down` is already P2's key, and **no P2-specific `Escape` or `Return` is
  documented anywhere** (`docs/PROVEN.md:27`, `nidstate.py:767-768`). A prior record exists:
  `state/mail/engineer.md` (2026-12-01T02:30Z) reports `Escape, Down, Down, Return` raising
  `YELLOW Forfeits?`, and `Right, Right, Left, a, d` inside that dialog **leaving the name unchanged**, with
  the engineer concluding that no orange forfeit is reachable through that menu. R1e therefore treats its
  own premise as **already contradicted once**, and step 1 below is designed to settle it rather than
  assume it away.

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

**Precondition on the starting tally, stated because the second review found it missing:** the orange
number must already be **≥ 1** at the first start read, because an orange forfeit can only raise yellow and
yellow's rounds can only raise orange — from a fresh 0–0 session the schedule can never make both numbers
non-zero. Measured `orange 4, yellow 0` on 2026-12-01T00:33Z (`round_tally_20261201T003209Z/r1_start_0.png`),
so the precondition holds for the session on instance 0. If the first start read is 0–0, that session is
**void for R1e** (recorded as such, run restarted from a session where orange ≥ 1); it is not replaced into
a deadlock and it does not license a criterion change.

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
   arm is never inferred afterwards, and the summary is computed **per arm** — a `+1` in yellow after a
   yellow-side loss is a pass, not a colour swap. The current summary
   (`code_pau/tools/round_tally_probe.py:341-355`) scores `passed` only for `y == 0 and o == 1` and would
   label every valid arm-B round `mapping: "swapped"`; that has to be fixed before a number exists, and it
   is a fix to the scoring of the criterion, not to the criterion. The same applies to the continuity check
   (`:197-200`, yellow only, and `want_y = prev_end + prev_delta` double-counts) and to the attempt cap
   (`:326`, `3 * rounds`, no colour schedule).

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

- **The assumption it rests on:** that **P2's keys can operate the forfeit menu**, so orange can
  forfeit. This is measured first, before any counted round, **inside a live arena round** — that is where
  the documented forfeit menu lives (`docs/PROVEN.md:169`; `code_pau/tools/round_tally_probe.py:222-229`),
  not on the READY screen, and the second review caught that my first draft had put it on the wrong
  screen. One pause press attributed to P2, **one frame read**, about a minute: does a pause menu open,
  and does it read `ORANGE Forfeits?` rather than `YELLOW Forfeits?`. If it opens with the yellow name, the
  dialog's name field is tested with **one** further key and one frame; the prior record above says this
  has already failed for five keys. **If no orange pause is reachable, R1e is not runnable and is recorded
  as blocked on that measurement** — not retried blind, and the DISPLAY-UNUSABLE verdict stands unchanged.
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
- **A run that ends with 0 admissible rounds is not automatically "DISPLAY-UNUSABLE".** The second review
  pointed out that a tally which never counts a forfeited win keeps `ready` false forever and would look
  identical to an unreadable display. So when no round is admissible, the per-round numbers are reported
  and the finding is named: **"the tally does not count forfeited wins"** (numbers present, both rects
  drawn, delta 0) is a different result from **"the display cannot be read"** (rects empty or the screen
  unreadable). Which one it is decides what R1e says, and neither licenses a criterion change.

## The question this document is reviewed against

> Does this change loosen the criterion? PASS if it does not, FAIL if it does, citing file:line.

## Provenance

R1 `docs/PREREG-ROUND-TALLY.md` (`1787f76`, frozen 00:05Z) → R1b (`6ff9d74`, refused
`bf8b55f`) → R1c (`1821442`, PASS `0c92950`, frozen `12a00ec`) → **R1e (this document)**, second
review PASS on the criterion question with four amendments accepted before any round
(`docs/reviews/R1e-gemini-judge.md`). Chosen as
option 1 of `docs/history/NOON_R1_PACKAGE.md` (`8c7e9aa`) on 2026-12-01T11:27Z; options 2 and 3 stay with
Ruggero. R1d (`c38948f`) froze the warm-up variant that measurement then closed (LIMITATIONS 105);
R1e is not that variant — it does not need a won round, only a forfeited one.
