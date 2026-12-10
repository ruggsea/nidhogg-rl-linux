# PREREG — R1d round tally warm-up archive (2026-12-01)

> Moved verbatim from `docs/PREREG-ROUND-TALLY-R1d.md` (`4943fe8`, 72 lines, 8 headings = 1 `#` + 7 `##` + 0 `###`, body sha256 `ef4038c58300c43a5c61874fa783742f5453377ea6aa4281bf64e456fa5ef880`) on 2026-12-10. Pre-league R1d warm-up round-tally preregistration, superseded by `PLAN_SELFPLAY.md` (`0fb45d9`). Nothing was deleted.

---

# R1d — R1c unchanged, plus one yellow round won as a WARM-UP outside the counted five

2026-12-01T04:40Z. Critic ruling `6edc69b` (`state/mail/engineer.md` §03:05Z). Frozen R1c:
`docs/PREREG-ROUND-TALLY-R1c.md` (`1821442`, PASS `0c92950`, executed `53d0ca0`, verdict
`149a446` DISPLAY-UNUSABLE). This document changes **no gate**. It adds one step before the
measurement and states the condition under which that step has succeeded.

## Why this exists

R1c's verdict was `DISPLAY-UNUSABLE` by arithmetic, not by a bad read: `ready = drawn == 2`
(`code_pau/scripts/tally.py:63`) needs both HUD digit rects drawn, a colour with zero wins draws
nothing (`tally.py:27,54-63`), and the only forfeit this stack could send was P1's, so the yellow
tally stayed 0 and orange took every round. If yellow wins one round first, both rects carry a
digit and the five counted forfeit rounds run exactly as R1c froze them.

## The one addition, and where it sits

**A warm-up round, won as yellow, outside the five counted rounds.** It is not adjudicated, not
counted, and not one of the five: a win walks `29→30→31→32→20` (`docs/STATE.md` §2026-11-28T18:30Z),
several room transitions inside the 3 s window that allows exactly one, and it ends with no forfeit
to derive a winner from. Counting it would break two R1c gates; the critic's ruling says the same in
one line. The counted rounds remain five forfeit rounds, unchanged, and `PASS 5 of 5` is still the
only pass condition.

## Hard precondition, measured before any counted round

1. **One yellow win, proven from the 20 ms room sampler as `29→30→31→32→20`.** The sampler is the
   same thread and the same reader R1c uses (`round_tally_probe.py:92-114`, `nidmem_room`); the
   sequence must be read from it, not inferred from a screenshot or from a keys-response test.
2. **After that round, the READY screen shows yellow ≥ 1 with both digit rects drawn**
   (`tally.py` `ready: true` at tolerance 40, the frozen reader).

Both must hold. If either fails, the warm-up has not happened and **no counted round is played**.

## The 15-minute cap

Attempts are capped at **15 minutes** of wall clock from the first entry attempt, per the ruling.
When the cap is reached without the precondition:

- play no counted round; nothing is adjudicated; there is no per-round table;
- report what the sampler showed (distinct rooms, transitions with their times, the fighter x's
  before and after each driven interval, and the last READY tally read);
- **the R1c verdict stands unchanged: DISPLAY-UNUSABLE, instrument limit.**

## What is not changed, stated so it cannot drift

- `code_pau/tools/round_tally_probe.py` is not edited for R1d. The counted rounds, if they happen,
  run the `53d0ca0` code path exactly as frozen.
- No address, threshold, reader, tolerance, sample rate or transition rule moves. `MATCH_STATS=20`,
  `BAR_TOL=1`, `MIN_SAMPLES=60`, `SAMPLE_S=0.020`, `TALLY TOL=40`, `ready = drawn == 2`.
- The warm-up is driven with the same key path as everything else (`spy` injection inside the game
  process, `nidlinux.spy_key`/`spy_keydown`/`spy_keyup`); no new input route, no memory writes.
- Roles are tested before any play, because they swap between rounds (§02:30Z): a key press that
  moves the drawn fighter decides which keys drive us, and the test is recorded with its pixels.
- Ops rules unchanged: keys only in an arena room (26..77), the game slot held, all rolls detached.

## Outcomes, fixed in advance

| what the sampler shows | what it means | verdict |
|---|---|---|
| `29→30→31→32→20`, READY yellow ≥1, both rects drawn | warm-up proven | run the five counted rounds, unchanged |
| any motion but no room advance in 15 min | a yellow win needs kills this stack has never produced (L48) | no counted round; DISPLAY-UNUSABLE stands |
| no fighter answers the keys (dx 0 px) | the frozen-arena state again (L52/L53) | no counted round; DISPLAY-UNUSABLE stands |
| room advance to something other than 30, or straight to 20 | not the documented yellow path | no counted round; report the sequence as measured |

## The question this document is reviewed against

> Does this change loosen the criterion? PASS if it does not, FAIL if it does, citing file:line.

The critic's ruling (`6edc69b`) is the review of this freeze: it states the same three things — every
gate unchanged, one warm-up outside the five, and a 15-minute cap with the existing verdict standing
on timeout.
