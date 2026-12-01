# The round-tally test: what happened, what it found, what it would cost to finish

2026-12-01T03:10Z. One page, four parts, nothing else.

## 1. Three sentences to quote

R1 was a pre-registered test written before any round: read the game's own round tally off the READY screen with Pau's readers, forfeit five rounds as yellow, and require the winner's number to go up by exactly one and the loser's by zero in 5 of 5 rounds, with the winner decided by the forfeit and the room transition rather than by the tally; R1b was the first attempt to fix when the read happens and an independent review refused it as a loosening of the criterion; R1c is R1 restored check for check with only the read moved to the READY screen, and the review passed it.

What was found is a property of the game's display, measured on 22 saved frames: the two score numbers are drawn only on the READY screen, and a number is drawn only for a side that has at least one win, so with the only forfeit we can send being yellow's, orange wins every round, yellow's number is never drawn, and the test's admission condition (`ready` true, which needs both numbers drawn) can never be met.

The verdict is DISPLAY-UNUSABLE: the test itself is correct and passed its independent review, ten rounds were recorded across five attempts and none could be admitted, the reader works (it read orange 4 from 90 of 384 pixels of the documented colour), so this is a limit of the test's inputs, not evidence against the display and not a failed outcome source.

## 2. Evidence

- A rectangle counts as drawn only if it contains that side's text colour: `code_pau/scripts/tally.py:50-56` (`if mask.any(): drawn += 1`), and `:63` `out["ready"] = drawn == 2`.
- Both score rectangles are drawn only on the READY screen: `docs/PROVEN.md:33` ("P1 `[56,14,80,30]`, P2 `[214,14,238,30]`, drawn only on READY"), confirmed from our own frames (table below).
- The zero is not rendered: the rect of a side with 0 wins holds exactly 0 of 384 pixels of its text colour in all 22 frames; a rect showing `1` holds 24 px, showing `4` holds 90 px.
- The last R1b attempt's five rounds, `results/r1_attempts_20261201/all_rounds.txt`, and why each was inadmissible (the other five rounds, from four earlier attempts, were rejected for the same `ready` reason):
  - round 1 (`:17`): `ready` false at both reads; start read in room 4 (not an arena); round end read in room 4, not 20; room changed between the start read and the forfeit; bars disagree on orange at start (4 vs 8) and at the end read (4 vs 9).
  - round 2 (`:20`): `ready` false at both reads; start read in room 4; no transition recorded; room changed; bars disagree on orange at start (4 vs 9).
  - round 3 (`:23`): `ready` false at both reads; start read in room 20; no transition recorded; room changed.
  - round 4 (`:26`): `ready` false at both reads; start read in room 4; no transition recorded; room changed; bars disagree on orange at start (4 vs 9).
  - round 5 (`:29`): `ready` false at both reads; start read in room 20; no transition recorded; room changed; bars disagree on yellow at the end read (0 vs 2).
- Room ids actually read, per round (`code_pau/results/runs/round_tally_20261201T003209Z/rounds.jsonl`; start / at forfeit / end): 1: 4 / 29 / 4; 2: 4 / 29 / 29; 3: 20 / 29 / 20; 4: 4 / 29 / 29; 5: 20 / 29 / 29. The arena is 29; 4 is READY; 20 is the stats screen.
- Frames, same run directory: `r1_start_0.png` (yellow 0 of 384 px, orange 90 of 384, orange reads 4), `r1_end_a.png` and `r1_end_b.png` (same, room 4), `r2_start_0.png` (orange 90), `r3_start_0.png` (0 and 0, room 20), `r3_next_0.png` (orange 90).
- The only forfeit we can send is P1's: `code_pau/game_rounds_forfeit.py:42-51` presses `Escape, Down, Down, Return, Return` for yellow; `code_pau/tools/round_tally_probe.py:211` hardcodes `"forfeiting": "yellow"`; no colour option at `:297-301`.
- Independent reviews: `docs/reviews/R1b-gemini-judge.md` (FAIL, four points), `docs/reviews/R1c-gemini-judge.md` (PASS), model `gemini-4-hydrogen-xhigh` both times.

## 3. Three ways to unblock it, priced

1. **A documented orange (P2) forfeit path.** What is unproven: whether P2's keys open the pause menu at all — only `Left/Right` arrows are proven for P2 (`docs/PROVEN.md:27`), and no record in `docs/` or `state/` shows P2 in that menu, so the claim "the menu is P1's" is an assumption. Cost: one minute on the machine to answer that question; about 1 hour of code if the answer is yes (a P2 key set in `game_rounds_forfeit.py`, a colour flag in the probe, confirming the forfeit dialog), plus one run of five rounds, roughly 1 hour of machine time. What it would prove: whether the game's round tally can be read at all with both numbers on screen — the only one of the three options that leaves the criterion untouched.
2. **A two-sided round end.** What it needs from the rig: a round in which both sides score, which on this game means a win for our fighter, which means four screen advances, each requiring a kill. The rig has never produced one: 0 kills in 20 episodes (LIMITATIONS 48), crossing the arena for 180 s gave 0 room steps (LIMITATIONS 53), the sprite channel is dead (54) and the id channel is unattributed (56). Cost: 1 to 3 days of rig work to build a screen-advance/kill detector, with an unknown chance of success. What it would prove: that a win can be produced at all; it feeds the admission condition rather than changing it.
3. **A reader that does not require both rectangles** (read the winner's number, treat an undrawn rectangle as 0). What it would weaken: `ready` would no longer prove the HUD is drawn, so a blank or black screen would read "0-0" and a zero delta would become unfalsifiable — this is exactly the loosening the independent review refused in R1b (point 1). Cost: about 30 minutes of code plus a new review. What it would prove: nothing about the display.

## 4. Recommendation, and what pausing costs

**Recommend option 1, the orange forfeit path.** It is the only option that leaves the criterion intact, it costs about 2 hours in total (one minute to test the P2 menu, one hour of code if it works, one hour of rounds), and it restores the one missing ingredient — a yellow win on the screen — without moving any check. Option 2 needs a capability the rig has never had and cannot be priced reliably; option 3 buys a number by weakening the test that produces it.

If Nidhogg stays paused here, what is lost is the measurement of whether the game's own round count can serve as a training reward: the fork's training loop keeps running on a fitness that only counts movement (LIMITATIONS 74), which cannot tell a policy that wins a round from one that merely survives, and the fork's own goal — finishing Pau's training setup — stalls at the reward question with no number either way.
