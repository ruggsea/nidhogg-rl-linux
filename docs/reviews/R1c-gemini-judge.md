# Second review: R1c (R1 with the end read moved to the winner/READY screen) — gemini-4-hydrogen-xhigh

- **Model:** `gemini-4-hydrogen-xhigh` (via `~/.local/bin/gemini-judge`, plan mode, read-only)
- **When:** 2026-12-01T01:40Z
- **Repository read:** `~/Projects/nidhogg-pau` at `1821442`
- **Files put in front of it, in one call:** `docs/PREREG-ROUND-TALLY.md` (frozen R1),
  `docs/PREREG-ROUND-TALLY-R1c.md` (the change), `results/r1_attempts_20261201/all_rounds.txt`
  (five logged attempts, 10 rounds), `code_pau/scripts/tally.py`, `code_pau/scripts/score_state.py`,
  `code_pau/tools/round_tally_probe.py`.
- **Question (the only one):** does the change in `PREREG-ROUND-TALLY-R1c.md` loosen the criterion
  of `PREREG-ROUND-TALLY.md`? PASS if it does not, FAIL if it does, citing file:line.

## Answer, verbatim

**PASS** — `docs/PREREG-ROUND-TALLY-R1c.md` does not loosen the frozen criterion of `docs/PREREG-ROUND-TALLY.md`. It makes no round easier to admit, lowers no threshold, removes or weakens no admissibility check, and makes no failure mode unnameable.

1. **End read moved onto the READY screen (`docs/PREREG-ROUND-TALLY-R1c.md:14-20` vs `docs/PREREG-ROUND-TALLY.md:1, 18-20, 40-41, 61-63`)**
   - **What changed:** R1 specifies reading `scripts/tally.py` at round start and round end `"when the READY/winner screen is up"` (`docs/PREREG-ROUND-TALLY.md:40-41`) to measure the `"tally bars on the READY screen; delta per round"` (`:19-20`). In execution, `code_pau/tools/round_tally_probe.py:264-272` took `row["end"]` (`e2`) 1.0 s after `live_match()` turned false and **before** pressing `Return` (`:270`) to leave `rMatchStats`, landing on non-READY screens (`room` 29, 20, or 4) where `tally.py` draws nothing (`results/r1_attempts_20261201/all_rounds.txt:3-29`; `code_pau/scripts/tally.py:2, 12-14`; `code_pau/scripts/score_state.py:14`). R1c takes the end read on the READY screen after `Return` from `20 rMatchStats`, requiring READY to be reached within 15 s or the round is inadmissible under R1 item 2 (`docs/PREREG-ROUND-TALLY-R1c.md:14-20`).
   - **Why it does not loosen:** Reading on READY tests the exact HUD tally R1 is about (`docs/PREREG-ROUND-TALLY.md:1, 19-20`), while still requiring the round end itself to occur via the frozen transition to `20 rMatchStats` before `Return` (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 37-39`), and adding an explicit 15 s timeout to reach READY (`:18-19`).

2. **All frozen admissibility checks (items 1–7) are retained as gating (`docs/PREREG-ROUND-TALLY-R1c.md:22-49`)**
   - **`tally.py` `ready: true` gate (R1 item 1):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:17-18, 73-74`; `code_pau/scripts/tally.py:54-63`; `code_pau/tools/round_tally_probe.py:154-155`). Both digit rects (`(56,14,80,30)` and `(214,14,238,30)` at `code_pau/scripts/tally.py:27`) must show their text colours (`drawn == 2`) at both start and end READY frames (`docs/PREREG-ROUND-TALLY-R1c.md:25-26, 31-33`). Five attempts without `ready: true` on both reads still terminate as `DISPLAY-UNUSABLE` (`docs/PREREG-ROUND-TALLY.md:106-108`; `docs/PREREG-ROUND-TALLY-R1c.md:45-46`).
   - **`score_state.py` bar cross-check ±1 (R1 item 5):** Retained as gating (`docs/PREREG-ROUND-TALLY.md:22-25, 80-82`; `code_pau/scripts/score_state.py:45-58`; `code_pau/tools/round_tally_probe.py:45, 184-190`; `docs/PREREG-ROUND-TALLY-R1c.md:25-26, 34-36`), not advisory. Both `start` and `end` reads remain bound by R1 item 5's screen requirement and bar agreement (`docs/PREREG-ROUND-TALLY-R1c.md:17-20, 46`).
   - **Independent `20 rMatchStats` transition gate (R1 items 2–3):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:57-63, 75-77`; `code_pau/tools/round_tally_probe.py:43, 163-177`). Requires **exactly one** room transition to `20 rMatchStats` within 3 s of the forfeit keys (`code_pau/game_rounds_forfeit.py:42-54`), no transition without a forfeit in the preceding 5 s, and no second transition within 3 s of the first (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 26-27, 37-39, 46`).
   - **Arena start and same-room stability (R1 item 4):** Retained in full (`docs/PREREG-ROUND-TALLY.md:54-55, 78-79`). R1c evaluates item 4 from the 20 ms sampler starting at the first sample after `Return` into the match (`26..77`) through the forfeit in that same room (`docs/PREREG-ROUND-TALLY-R1c.md:23-25`). This corrects `code_pau/tools/round_tally_probe.py:156-159, 180-181`, which tested `row["start"]["room"]` (from pre-entry READY, `room: 4` in `results/r1_attempts_20261201/all_rounds.txt:3, 11, 14, 17, 20, 26`) against `26..77` and `room_at_forfeit`, rather than loosening R1's requirement that the round start and stay in the same arena room.
   - **PID/sample count (R1 item 6) and continuity (R1 item 7):** Explicitly retained (`docs/PREREG-ROUND-TALLY.md:83-86`; `code_pau/tools/round_tally_probe.py:46, 178-183, 191-194`; `docs/PREREG-ROUND-TALLY-R1c.md:46-47`).

3. **Thresholds, failure naming, and non-deletion are unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-56` vs `docs/PREREG-ROUND-TALLY.md:65-69, 88-108, 122-124`)**
   - Pass remains **5 of 5** admissible rounds (`+1` winner, `0` loser); `<= 4 of 5` (including `0`, `+2`, negative, or losing-colour deltas) remains `FAIL`; consistent `+1` in the losing colour remains `COLOUR-MAPPING`; 5 attempts without `ready: true` on both reads remain `DISPLAY-UNUSABLE`; orange forfeits (`>= 2` of 5 if possible via P2 arrows) and non-deletion/no-re-reading remain unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-49`).
   - Because R1c keeps `ready: true` (`drawn == 2`) gating on both reads rather than admitting `0-0` starts with a `>= 1` winner-bar admissibility condition, rounds where both colours start `>= 1` and produce `0`, `+2`, or losing-colour `+1` deltas remain admissible and properly named as `FAIL` or `COLOUR-MAPPING` (`docs/PREREG-ROUND-TALLY.md:73-74, 95-100`; `docs/PREREG-ROUND-TALLY-R1c.md:31-33, 44-46, 53-56`).
