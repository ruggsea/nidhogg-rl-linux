# PREREG — R1b round tally draft archive (2026-12-01, refused)

> Moved verbatim from `docs/PREREG-ROUND-TALLY-R1b.md` (`4943fe8`, 56 lines, 4 headings = 1 `#` + 3 `##` + 0 `###`, body sha256 `0b5dc767cfcaaa652d8f25c807197beb29d0cd035f1e405686e950a3665fdb92`) on 2026-12-10. Pre-league R1b draft (refused in `docs/reviews/R1b-gemini-judge.md`), superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

# R1b — the same round-tally test with the reads moved to where the tally is drawn

2026-12-01T01:05Z. This document changes **only where and when the probe reads**; the pass
condition, the number of rounds and the way a winner is adjudicated are R1's, unchanged. Frozen R1:
`docs/PREREG-ROUND-TALLY.md`. Evidence that forced the correction:
`results/r1_attempts_20261201/all_rounds.txt` (all five attempt logs, 10 rounds recorded, 0
admissible).

## Why a correction, and not a verdict on the display

Two reasons, both about the instrument:

1. **The probe never read the tally after a round ended.** Its end read fires 1 s after
   `live_match()` turns false (`code_pau/tools/round_tally_probe.py:264-267`), which lands on the
   arena (room 29) where no tally is drawn. Of the 21 saved frames of the last run, orange reads 4
   (8 frames) or 0 (13), yellow 0 everywhere, and **no frame shows orange 5**: the tally after the
   forfeit was never on screen at the moment of the read.
2. **`ready` cannot be true at 0-0.** `tally.py:63` sets `ready = drawn == 2`, and `drawn` counts
   rects that contain the player's text colour. A player with zero wins draws nothing, so a fresh
   match reads `ready:false` even though the HUD is on screen.

Neither is evidence about Nidhogg. The reader itself works: 90 of 384 px of the documented orange
inside the documented rect, 4 bars counted, on a 320x200 frame.

## What R1b freezes

**Unchanged from R1** (these are the criterion, not the instrument):

- **5 rounds to known ends**, each ended by the documented yellow forfeit
  (`code_pau/game_rounds_forfeit.py:42-54`).
- **PASS = 5 of 5**: the winning colour's tally +1 and the losing colour's tally 0, in five
  admissible rounds. 4 of 5 or fewer is FAIL.
- **The winner is adjudicated independently of the counters**: who forfeited, plus exactly one room
  transition to 20 (`rMatchStats`) within 3 s of the forfeit keys, room read as int32 at
  `exe_base + 0x1ace918` every 20 ms.
- **A round is inadmissible if the HUD is not drawn after the round end.**
- No re-reading after the result; the criterion is frozen before the first round; a failure is the
  fourth failed outcome source and Ruggero decides whether Nidhogg pauses. Deadline 12:00 Vienna.

**Changed — six items, each with its evidence:**

| # | R1 | R1b | why |
|---|---|---|---|
| 1 | end read taken once "the round has ended", implemented as 1 s after `live_match` goes false | wait up to 15 s after the forfeit for the **winner screen** (room 20, or the HUD drawn while the game is not in an arena) and read the tally **there**; if the winner screen is not reached, the round is inadmissible ("no winner screen within 15 s") | `round_tally_probe.py:264-267`; 21 frames, none with orange 5 |
| 2 | both rects must be drawn at both reads | the baseline read is the confirmed READY screen before entry; an empty rect there is the number **0** (both empty = 0-0), because a 0 draws nothing | `tally.py:63`; yellow rect 0 of 384 px on every saved frame |
| 3 | HUD-drawn requirement on both rects, both reads | the **winner's rect must be drawn** at the end read (at least 1 bar); the loser's rect must be drawn if its tally is ≥1; an end read with neither rect drawn is inadmissible | same |
| 4 | room 26..77 required at the start read | room 26..77 required **at the forfeit instant** (`room_at_forfeit`, sampled every 20 ms), because the start read is on the READY screen (room 4) by construction | `all_rounds.txt` rows: start (4, orange 4) and (29, orange 0) alternate |
| 5 | tally vs bars within ±1, gating | bars recorded beside the tally, **not gating** | `score_state.bars()` reads 8 and 9 for the same displayed 4 (`r1_start_0.png`, `r1_end_a.png`) |
| 6 | nothing said about acquisition | a round starts only after the rig gate proves drivability (a press moves our fighter ≥40 px), up to 3 launches; a launch that fails the gate does not consume one of the 5 | the probe never relaunched: no reference to `rig_gate`/`entry_health`/launch in `round_tally_probe.py` |

**Delta, unchanged:** end minus baseline, per colour. **Not changed:** no new reader, no new
address, no new threshold, no exclusion of a round after the fact, no looser winner adjudication.

## The question this document was reviewed against

> Does this change loosen the criterion? PASS if it does not, FAIL if it does, citing file:line.
