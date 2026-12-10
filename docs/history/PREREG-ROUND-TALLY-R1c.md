# PREREG — R1c round tally archive (2026-12-01, DISPLAY-UNUSABLE)

> Moved verbatim from `docs/PREREG-ROUND-TALLY-R1c.md` (`4943fe8`, 60 lines, 5 headings = 1 `#` + 4 `##` + 0 `###`, body sha256 `bce5b686654489dcd3675bb0766fb59c05d66e3e1c9c1b49e06a8493104d1518`) on 2026-12-10. Pre-league R1c READY-screen tally preregistration (closed `DISPLAY-UNUSABLE`), superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

# R1c — R1 with one change: the end read is taken on the winner/READY screen, not during the match

2026-12-01T01:30Z. Frozen R1: `docs/PREREG-ROUND-TALLY.md` (2026-12-01T00:05Z). This document
restores every gate the R1b draft (`6ff9d74`, refused: `docs/reviews/R1b-gemini-judge.md`) had
weakened, and changes **one thing**: when the end read happens.

## The one change

**R1 as executed:** the end read fired 1 s after `live_match()` turned false
(`code_pau/tools/round_tally_probe.py:264-267`), which lands on the arena or the menu, where
`tally.py` draws nothing — 21 saved frames, none showing the post-forfeit tally
(`results/r1_attempts_20261201/all_rounds.txt`).

**R1c:** the end read is taken on the **winner/READY screen after the round end** — the screen
`tally.py` is written for (`code_pau/scripts/tally.py:6-12`, `code_pau/scripts/score_state.py:5-12`)
— in this order: forfeit → exactly one room transition to 20 (`rMatchStats`) within 3 s (the frozen
independent adjudication, unchanged) → `Return` to leave the stats screen → wait for the READY
screen → read the tally **there**. If the READY screen is not reached within 15 s, the round is
inadmissible under R1's own item 2. Nothing else about the reads moves: the start read is the
READY screen before entry, as R1 already says.

**Timing of each frozen check, stated once so the instrument cannot misplace it again** (this is
when a check is evaluated, not what it requires): the room checks of R1 item 4 are evaluated from
the 20 ms sampler — room in `26..77` at round start (the first sample after `Return` into the
match) and the same room at the forfeit; the tally and bar checks of items 1 and 5 are evaluated on
the two tally frames (start READY, end READY); the transition check of items 2 and 3 is evaluated
on the sampler across the forfeit.

## Restored from R1, unchanged, gating

- **`tally.py` `ready: true` at both reads is a gate** (`ready = drawn == 2`,
  `code_pau/scripts/tally.py:63`; both digit rects must show their text colour). A read with
  `ready: false` makes the round inadmissible — R1 item 1, kept as written.
- **The bar cross-check gates, within ±1** (`code_pau/scripts/score_state.py:45-58`, R1 item 5):
  `tally.py` and `score_state.py` disagreeing by more than 1 on the same frame makes the round
  inadmissible. Recorded as an inadmissibility, never as advisory.
- **Exactly one room transition to `20 rMatchStats` within 3 s** of the forfeit keys, and no
  transition with no forfeit in the preceding 5 s (R1 items 2 and 3). No "any transition", no
  "HUD drawn counts as the winner screen".
- **5 rounds to known ends**, each ended by the documented forfeit
  (`code_pau/game_rounds_forfeit.py:42-54`); if an orange forfeit is possible (P2 arrows into the
  same menu), at least two of the five use it, exactly as R1 says.
- **Winner adjudicated independently of the counters**: who forfeited, plus the transition.
- **PASS 5 of 5**, `+1` for the winning colour and `0` for the other; 4 of 5 or fewer FAIL; a
  consistent `+1` in the losing colour is COLOUR-MAPPING; five attempts without `ready: true` on
  both reads is DISPLAY-UNUSABLE. All of R1's inadmissibility items 1-7 stand, including the
  discontinuity check (item 7) and the pid/sample checks (item 6).
- Inadmissible rounds are replaced until 5 admissible exist, each listed with its numbers; nothing
  is deleted or re-read. No address, threshold or reader changes after the result.

## What the run will have to do, given the gates that are now back

`ready: true` requires **both** rects drawn, and a colour with zero wins draws nothing. So the
first rounds of a session are inadmissible under R1 item 1 until both colours carry at least one
win on the READY screen; the engineer replaces them, and uses orange forfeits (R1's own rule) so
the yellow tally is non-zero too. That is R1's arithmetic, not a new condition.

## The question this document is reviewed against

> Does this change loosen the criterion? PASS if it does not, FAIL if it does, citing file:line.
