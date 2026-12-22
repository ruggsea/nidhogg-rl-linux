# PREREG — R1 READY-screen round tally archive (2026-12-01)

> Moved verbatim from `docs/PREREG-ROUND-TALLY.md` (`4943fe8`, 129 lines, 8 headings = 1 `#` + 7 `##` + 0 `###`, body sha256 `8f5c99af2d565afd49502fc08c14e898bd5d94d0d46360f14d642844adc71cce`) on 2026-12-10. Pre-league R1 READY-screen round-tally preregistration (`scripts/tally.py`), superseded by `PLAN_SELFPLAY.md` (`0fb45d9`) and S-1 (`e5b0d2f`). Nothing was deleted.

---

# Pre-registration R1: does the READY-screen tally move with the winner?

Written 2026-12-01T00:05Z (01:05 Vienna), **before any round of this test is played**.
Supersedes the 2026-11-30T22:29Z version, which put the three memory copies first. Per
Ruggero (23:50Z) this is built on Pau's own ground-truth readers, in his order: the HUD tally
first, the memory copies second.

Criterion frozen at 2026-12-01T00:05Z. The first five admissible rounds decide; nothing is
re-read or re-analysed afterwards.

## Ground truth, in Pau's order of authority

**Primary — `scripts/tally.py`.** Its header says what it is for: "This reads the two documented
digit rectangles with the documented TEXT COLOURS, so a glyph of the wrong colour cannot be
mistaken for a bar" (`scripts/tally.py:6`), and it returns `{"ready", "yellow", "orange"}`
(`:12`). The rectangles are `yellow (56,14,80,30)`, `orange (214,14,238,30)` (`:27`) with text
colours `(166,166,0)` / `(166,104,42)` (`:28`). `ready` is true only when both rectangles show
their own text colour, i.e. the HUD is actually drawn (`:63`). This is the reward source Pau's
plan names for the interim loop (`docs/PLAN_memory_remaining.md` §0 table: reward = "count tally
bars on the READY screen; delta per round").

**Secondary — `scripts/score_state.py`.** Counts the tally bars from the frame: blocks
`yellow (30,95)`, `orange (196,255)`, in the row band that only a bar occupies,
`BAR_ROWS (17,30)` (`:31-32`), counted in `bars()` (`:45-58`). Used as a second read of the same display, so
that a `tally.py` failure can be attributed to the glyph reader rather than to the display.

**Second check, not first — the memory copies.** `0xf3c6368` / `0xf3c63e8` / `0xf3c6468` (u32,
stride `0x80`) and Pau's `0xd5f57c8`, the same four addresses `score_state.py` tests
(`scripts/score_state.py:30`). They are read at the same two instants as the tally and reported
beside it. **They cannot make a failing tally pass.**

The rule behind the order is Pau's: "Reward must be observed, not written — read the tally or
detect the winner screen" (`docs/TMP_CURRENT_STATE.md:93`), and the interim loop "must not gate a
first training run" (`docs/PLAN_memory_remaining.md` §0, last line), with the section-5
checklist closing "one interim path exists (screenshot phase oracle) so the trainer is never
blocked" (`:243`).

## What is measured, and when

- `scripts/tally.py 0` (live grab) at **round start** and at **round end**, in both cases only
  when the READY/winner screen is up: the pair of reads is what a round delta is.
- `scripts/score_state.py 0` (bars only, no `--poke`) immediately after each of those two reads.
- The four dwords (three copies plus `0xd5f57c8`), u32 LE, in one batched direct read at the same
  two instants.
- The room index, int32 at `exe_base(pid) + 0x1ace918` (`code_pau/nidmem.py:31,36`), read
  directly every 20 ms through the round so the transition time is known to 20 ms.
- Frame times, and one screenshot path per read pair, kept.

## How a round is forced, and how the winner is adjudicated

Forcing: the documented forfeit input, `code_pau/game_rounds_forfeit.py:42-54` — `Escape` 150 ms,
0.8 s, `Down` 120 ms, 0.35 s, `Down` 120 ms, 0.35 s, `Return` 120 ms, 0.8 s, `Return` 120 ms.
Documented direction: **a yellow (P1, WASD) forfeit pays orange +1** (`docs/PROVEN.md` §2; the
artemis refutation of writing `0xd5f57c8` did not change the direction). Between rounds the match
is re-entered with `nidstate.enter_match_v2` until the room index is an arena (`26..77`).

Winner, adjudicated without the tally:
1. **Who forfeited** — the keys in the sequence above are P1's, and a forfeit is a loss for the
   side that takes it (`train_win.py:5,216`: a forfeit from an arena is a loss). So yellow loses
   and **orange wins the round**, by construction.
2. **That the round ended** — exactly one room transition within 3 s after the last `Return`
   (arena 29 → `20 rMatchStats`, `nidmem.py:34,36`), and the room reads an arena again before the
   next round starts.

If the game offers no way to forfeit as orange (the pause menu is P1's), then all five rounds are
orange wins and the colour mapping rests on the HUD's own labels: a delta that appears only in
the `yellow` field of `tally.py` while orange won is a **colour-mapping error** (see Pass/Fail).
If an orange forfeit proves possible (P2 arrows into the same menu), at least two of the five
rounds use it, and the same rule applies mirrored.

## A round is inadmissible if any of these holds

1. `tally.py` does not report `ready: true` at **both** reads of the round (the HUD is not drawn,
   or only one rectangle is).
2. No room transition within 15 s of the forfeit keys.
3. A room transition with no forfeit in the preceding 5 s (spontaneous), or more than one
   transition within 3 s of the first.
4. The room is not an arena at round start (`26..77`), or the round is not played in the room it
   started in.
5. Either read pair was taken while the room was not an arena/READY screen, or the tally read and
   the bar read disagree on the same frame (`yellow`/`orange` differ by more than 1 between
   `tally.py` and `score_state.py`).
6. The game pid changes inside the round, or the direct-read stream has fewer than 60 samples
   before the transition.
7. The tally at round start is not the previous round's tally plus the previous delta (a
   discontinuity not explained by the round just played).

Inadmissible rounds are replaced until 5 admissible rounds exist. Every inadmissible round is
listed with its reason and numbers; none is deleted or silently re-run.

## Pass / fail, frozen

- **PASS:** in **5 of 5** admissible rounds, `(tally_end - tally_start)` equals **+1 for the
  winning colour and 0 for the other**. 5 of 5, not 4 of 5.
- **FAIL:** 4 of 5 or fewer. Any admissible round whose delta is 0, +2, negative, or in the
  losing colour while the winner's stays 0 is a failure of that round.
- **Colour-mapping error:** a delta of exactly +1 in the colour that *lost*, every round, with
  the display's own labels showing the opposite. The tally exists; the field labels
  (`tally.py`'s `yellow`/`orange`) are swapped relative to the game. That is recorded in those
  words, not as PASS and not as a missing reward.
- **Second check:** the memory copies are reported with the same table. A copy that steps by +1
  at every round end in the winning colour is recorded as **corroboration**; a copy that steps in
  the losing colour, steps by other than +1, or does not step at all is recorded as a divergence
  between Pau's display oracle and the copies — it does not change the tally verdict, because a
  failure of the copies is exactly what `score_state.py --poke` found before.
- **Unreadable display:** if `tally.py` cannot produce `ready: true` on both reads for five
  attempts, no round is admissible; the outcome is recorded as "display oracle not usable on
  pippi" and Ruggero decides. It is neither PASS nor FAIL.

## Numbers that must be written down afterwards

One row per round: round number; forfeiting colour; wall clock of the forfeit, of the transition
and of both read pairs; `tally.py` `{ready, yellow, orange}` at start and end and the deltas;
`score_state.py` bar counts at start and end; the four dword values at start and end; room before
and after; screenshot paths; number of 20 ms samples; whether the round was admissible and why
not. Then one summary block: `n_admissible`, `n_passed`, `deltas_winner` (five values),
`deltas_loser` (five), `copies_agreeing` (which address, how many rounds), `mapping` (correct or
swapped), and the verbatim verdict line PASS / FAIL / COLOUR-MAPPING / DISPLAY-UNUSABLE.

## Freeze and consequence

The criterion, the reader order, the admissibility list and the 5-of-5 threshold are frozen at
2026-12-01T00:05Z. No address, round, threshold or reader is changed after the result, and no
round is re-read. If it fails, this is the **fourth failed outcome source** of the project, and
Ruggero decides whether Nidhogg pauses.

Execution is the engineer's (`state/mail/engineer.md`, same timestamp, criterion attached). The
critic does not run the game and does not write the runner; it judges the recorded numbers
against this text.
