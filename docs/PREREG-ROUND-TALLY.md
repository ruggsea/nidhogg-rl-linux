# Pre-registration R1: do the three score copies count real rounds?

Written 2026-11-30T22:29Z (23:29 Vienna), **before any round of this test is played**.
Criterion frozen at this timestamp. The first five admissible rounds decide; nothing is
re-read, re-filtered or re-analysed after the result.

## The claim under test

Pau's state feed carries a score field (`code_pau/nidlinux.py:476` `STATE_FMT`, `:479`
`FLAG_SCORE`, `:495` `score_orange`, `:526` unpacked from `f[14]`), and Pau's notes list three
dword copies at `0xf3c6368`, `0xf3c63e8`, `0xf3c6468` (stride `0x80`, region `0xece0000`) which
he records as tracking 0→1→2 (`code_pau/docs/TMP_CURRENT_STATE.md:52`).

What this project refuted on artemis (`docs/PROVEN.md:79-90`) is that **writing** `0xd5f57c8`
moves the HUD. That is a different claim from whether **reading** a memory location yields a
tally that counts real rounds. This test asks the second question only.

**One fact must be stated because it changes the wiring.** In our fork the spy's score slot
does **not** carry a score: `code_pau/nidmem.py:31-33` documents that the room index
(`ROOM_OFF = 0x1ace918`) is published there, and `Mem.track` passes `self.room_addr` into that
slot (`nidmem.py:96-98`). The spy reads one tracked dword for it (`spy/nidspy.zig:363-365`).
So in this tree `NidState.score_orange` **is the room index**, and it is not evidence for a
round tally. The test therefore reads the three copies directly and keeps the room read on a
separate direct read.

## What is read, and how

| what | address | width | how |
|---|---|---|---|
| copy A | `0xf3c6368` | u32 (4 B LE) | `n.memory(pid, addr, 4)` direct read |
| copy B | `0xf3c63e8` | u32 | same |
| copy C | `0xf3c6468` | u32 | same |
| copy A−0x80, C+0x80 | `0xf3c62e8`, `0xf3c64e8` | u32 | same, to catch a stride slip |
| room index | `exe_base(pid) + 0x1ace918` | int32 | direct read, the independent end evidence |
| HUD bars | screen frame | orange px count, yellow px count | the display oracle, `gameshot`/frame grab |
| score slot of the feed | re-tracked to `0xd5f57c8` for this test only | u32 | `n.track(pid, p1, p2, 0xd5f57c8, tick)`; secondary observation, not part of the pass condition |

Sampling interval: **20 ms** for the direct reads (all five addresses in one `n.memory_many`
batch), and the spy's own **one sample per game tick** for tick/seq. Both streams are logged
with host time, tick number and room. A round's window starts when the forfeit key sequence
begins and ends 3 s after the room index changes.

## Precondition (checked before round 1, and after each round)

The three copies read a value in `0..2` and are equal to the displayed tally at match start
(0-0 at a fresh match), and the same three addresses are inside a mapped region whose base is
`0xece0000`. If any of the three reads outside `0..2`, or the region is not there, **the test
does not run**; the outcome is recorded as "addresses not reproducing on pippi" and Ruggero
decides what that means. It is not counted as a failed outcome source. (On artemis they read
2,2,2 at boot, `docs/PROVEN.md:31`, which is exactly this case.)

## How a round is forced, and how we know it ended

Forcing, documented direction: P1 is yellow and WASD (`nidmem.py:26-30`), and a **yellow
forfeit pays orange +1 bar** (`docs/PROVEN.md` §2, direction unchanged by the artemis
refutation). The forfeit input is the one in `code_pau/game_rounds_forfeit.py:42-54`:
`Escape` 150 ms, 0.8 s, `Down` 120 ms, 0.35 s, `Down` 120 ms, 0.35 s, `Return` 120 ms, 0.8 s,
`Return` 120 ms. Between rounds the match is re-entered with `nidstate.enter_match_v2` until
the room index reads an arena (`26..77`, `nidmem.py:34`).

Independent evidence that the round really ended — **none of it is a score copy**:

1. **Room change.** The int32 room index leaves arena 29 and lands on `20` (`rMatchStats`) or on
   another arena room (`nidmem.py:34,36`; `train_win.py:216`: forfeit from an arena → `rMatchStats`
   20 is a loss). Required: exactly one transition within 3 s after the last `Return`, and the
   room reads an arena again before the next round starts.
2. **HUD bar count.** The orange bar rectangle's pixel count rises by one bar and the yellow bar
   is unchanged (the display oracle used by the artemis refutation). Recorded before and after
   every round. The two colours are read from the frame, not from a memory label.
3. Both fighters' published `x` fall outside the round's last arena range after the transition
   (the records are re-initialised). This is supporting evidence only.

## A round is inadmissible if any of these holds

1. No room transition within 15 s of the forfeit keys (the round did not end).
2. A room transition with no forfeit in the preceding 5 s (spontaneous), or more than one
   transition within 3 s of the first.
3. The room read is not an arena at round start, or not the same arena the round was played in.
4. The spy's state file stalls (`seq` unchanged for > 1 s) or the game pid changes inside the
   round window.
5. The HUD bar count does not change while the room transition occurs (a transition that ends
   nothing, e.g. back to READY) — this is not a round.
6. Fewer than 60 direct-read samples inside the round window.
7. The precondition fails at the round start (see above).

An inadmissible round is replaced until 5 admissible rounds exist. Every inadmissible round is
listed with its reason and its numbers; they are not deleted and not silently re-run.

## Pass / fail, frozen

- **PASS:** in **5 of 5** admissible rounds, exactly one of the three copies steps by exactly
  `+1` between the last pre-transition sample and the first post-transition sample, no copy
  steps by more than 1 or in a round where it did not step before, and the HUD bar of the
  colour that actually won rises by exactly one bar. 5 of 5, not 4 of 5.
- **FAIL:** 4 of 5 or fewer. Equivalently: any admissible round in which no copy steps, or a
  copy steps by something other than +1, or two copies step, or a copy steps when the room did
  not change.
- **Counter steps in the wrong colour.** If a copy steps at every round end but the colour it
  belongs to is not the colour that won (e.g. the incrementing copy is the one whose bar did
  not move, or the mapping yellow/orange is inverted against the HUD), that is a **colour
  mapping error, not a missing outcome**: the tally exists and Ruggero is told so in those
  words, with the mapping he would need to adopt. It is not a PASS, and it is not the same
  finding as FAIL.
- **Addresses not reproducing** (precondition): neither PASS nor FAIL of the deal — recorded
  separately, and the test does not run.

## Numbers that must be written down afterwards, per round and in one table

Per round: round number; wall clock start of the forfeit and of the transition; room before and
after; HUD orange px and yellow px before and after (and the derived bar counts); copy A, B, C
values before and after, plus the A−0x80 and C+0x80 neighbours; the score-slot value from
`0xd5f57c8` before and after; number of 20 ms samples; `seq`/`tick` at both ends; which copy
stepped and by how much. In one summary: `n_rounds_admissible`, `n_rounds_passed`,
`copies_that_stepped` (name and count), `rounds_with_no_step`, `rounds_with_wrong_colour`,
`precondition_result`, and the verbatim PASS / FAIL / COLOUR-MAPPING / PRECONDITION line.

## Freeze and consequence

This criterion is frozen at 2026-11-30T22:29Z. No address is added, no round is excluded after
the fact, no threshold is moved. If it fails, this is the **fourth failed outcome source** of
the project, and Ruggero decides whether Nidhogg pauses.

Execution is handed to the engineer session (`state/mail/engineer.md`, same timestamp) with this
document attached. The engineer may write the runner; the critic does not run the game, does not
edit the runner, and judges only the recorded numbers.
