# R1e — second review by gemini-judge (model `gemini-4-hydrogen-xhigh`)

Prompt: does R1e loosen the criterion R1c froze? Plus three questions: (a) can the pre-committed colour
sequence bias the admitted rounds, (b) are the falsifiers sufficient to catch a tally that does not count
forfeited wins, (c) any claim the code does not support. Run 2026-12-01T10:22Z, repo
`~/Projects/nidhogg-pau`, `docs/PREREG-ROUND-TALLY-R1e.md` + `docs/PREREG-ROUND-TALLY-R1c.md` +
`code_pau/scripts/tally.py` fed in.

## Verdict on the criterion question

**PASS.** "Every gate, threshold, read instant, tolerance, transition rule, and admissibility condition in
R1c is preserved unchanged." The three checks spot-named: `ready: true` at both reads
(`docs/PREREG-ROUND-TALLY-R1e.md:22-25, 54-57`, `code_pau/scripts/tally.py:63`); bars ±1
(`score_state.py:45-58`); read instant and transition rule (`R1e:25-27, 58-64` vs
`R1c:14-27, 37-39`); admissibility, PASS 5 of 5, FAIL, COLOUR-MAPPING, DISPLAY-UNUSABLE
(`R1e:65-84` vs `R1c:40-49`). Adding the P2 pre-check and per-row `forfeiting` "adds constraints rather
than making any round easier to admit".

## Answered in writing, and what was changed because of it

**(a) Deadlock risk.** "In a fresh 0–0 match, Round 1 (O) goes 0–0 -> 1–0 (orange = 0, so ready is false) …
its replacement must also be O (1–0 -> 2–0, …), keeping orange at 0 indefinitely and guaranteeing
DISPLAY-UNUSABLE." **Accepted.** R1e now states the precondition it was silently assuming: orange ≥ 1 at
the start read (measured `orange 4` on 2026-12-01T00:33Z), and a 0–0 session is void for R1e rather than
replaced into a deadlock.

**(b) Falsifier gap.** "A tally that simply does not count forfeited wins at all from 0–0 (or 0–N) stays at
0, keeps ready false, produces 0 admissible rounds, and terminates as DISPLAY-UNUSABLE rather than FAIL —
indistinguishable from an unreadable display." **Accepted.** R1e now requires, when a run ends with 0
admissible rounds, the per-round numbers to be reported and says in terms that "the tally does not count
forfeited wins" and "the display cannot be read" are different findings.

**(c)1 and (c)2 — claims the code does not support.** Accepted and corrected:
`Down` is already P2's down key (`code_pau/nidmem.py:27`), so "the same five keys delivered as P2's" was
wrong; no P2-specific `Escape` or `Return` is documented anywhere. The pause menu is opened **inside a live
arena round** (`docs/PROVEN.md:169`, `code_pau/tools/round_tally_probe.py:222-229`), not on the READY
screen; R1e's step 1 is moved there. And a prior record exists: `state/mail/engineer.md` (02:30Z) shows
`Right, Right, Left, a, d` inside the `YELLOW Forfeits?` dialog leaving the name unchanged, with the
engineer concluding "no orange forfeit is reachable through that menu" — now cited in R1e as prior
evidence against its own premise.

**(c)3 — probe code that would mis-score arm B.** Accepted; these are not criterion changes but they must
be right before a number exists:
- `code_pau/tools/round_tally_probe.py:341-355` scores `passed` only for `y == 0 and o == 1` and labels the
  reverse as `mapping: "swapped"` — every valid arm-B round (`y == 1, o == 0`) would be reported FAIL.
- `:197-200, 275-276` checks continuity on yellow only and computes `want_y = prev_end + (prev_delta or 0)`,
  double-counting the previous delta.
- `:326` caps attempts at `3 * a.rounds` and has no colour schedule.
- `:238-249` sends extra recovery keys and resets `forfeit_end`; `:254-260` stops the sampler at the first
  transition, which can truncate the 3 s window; `:128-147` uses 60 `wait_ready` iterations of
  `on_ready_screen()` (pixel pads, no room check).

## Raw answer

Kept in the shell history of the run; the body above is the reviewer's text with file:line preserved.
