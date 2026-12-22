# PREREG — Option 2 (R2) produced win archive (2026-12-01)

> Moved verbatim from `docs/PREREG-OPTION2-PRODUCED-WIN.md` (`1a030a4`, 99 lines, 8 headings = 1 `#` + 7 `##` + 0 `###`, body sha256 `6f2ba0159419763e11dd7795b478129d71b11e1353ca3db6f6a489fc19f2b9cd`) on 2026-12-11. Pre-league Option 2 (R2) produced-win pre-registration (`tools/round_tally_probe.py` / `train_win`), closed in `docs/history/R2_VERDICT.md` and superseded by `PLAN_SELFPLAY.md` (`0fb45d9` / `d625ba3`). Nothing was deleted.

---

# R2 — a produced win: the game's own stage advance out of arena 29, read with Pau's readers

2026-12-01T10:45Z. Approved as option 2 of `docs/history/NOON_R1_PACKAGE.md` by Ruggero's "1 and 2" (2026-12-01,
11:30 Vienna; `DECISIONS.md` 10:30Z). Written **before any attempt**. Runs on the rig time R1e does not
use and never delays R1e; if both want the rig at once, R1e wins.

## What it is asking

Not "can a policy win" — that is training. It asks the smaller question everything else depends on: **can
this rig produce one round end in which yellow wins, and can that win be read as an event?** Until that
exists, every win-rate, reward and BEST statement is on a signal no producer has ever fired (L48, L53).

## What counts as a produced win — the exact observable

The **game's own room index**, advanced out of arena 29 in the direction the match machine assigns to
yellow, timestamped by a sampler: `29 → 30` is the minimum admissible event (a win path started), and the
full sequence `29 → 30 → 31 → 32 → 20` is a completed yellow win (`docs/STATE.md:17`: "yellow win =
29,30,31,32,20", derived from the binary's room table; `20` = `rMatchStats`). The orange direction is
`29 → 28 → 27 → 26 → 20` and is **not** a win for us — it is the same event with the sign reversed, and it
counts only as evidence that the mechanism works.

**Which reader, and it already exists** (build on Pau's code, nothing new written):

- `code_pau/nidstate.py:1181` `room_index(i)` — the verified room variable (`ROOM_OFF` off `exe_base`),
  proven equal to the spy's own room read (`state/round_source_proof_20261128T062640Z.json`:
  `mem_room == spy_room == 29`).
- `code_pau/tools/outcome_events.py:37` `round_boundary(prev, cur)` — already returns
  `{"kind": "round_advance", "from", "to", …}` for arena→arena and `round_match_end` for arena→20, and
  already ignores menu/lobby rooms. `ARENA_ROOMS` at `:24`.
- `code_pau/tools/round_tally_probe.py:92-114` — the 20 ms room sampler (`Rooms`), which is what makes the
  event timestamped rather than a guess between two screenshots.

**No new detector is proposed.** A kill is **not** required and not sufficient: the machine says a kill only
gives the lead and the lead is what moves the stage (`docs/STATE.md:17`), so the advance already carries the
kill's effect; and the separate kill readers are not clean (`outcome_events.InstanceDeathTracker` cannot yet
separate a death from a spawn cycle — L54, L56; the sprite channel is dead — L54). If an advance fires, the
instance-id reader is used only as **corroboration**, never as the primary signal: a death event from
`InstanceDeathTracker` within 5 s before the advance is recorded beside it, and its absence does not
invalidate the advance.

## Admissibility of one produced win

A single event counts only if all of these hold, and each is recorded with its timestamp:

1. The sampler is running **before** the first key press and its rate is reported (~50 Hz).
2. The room at the sample before the advance is **29 or another arena** (`26..77`), and the advance is exactly
   one of `29→30`, `30→31`, `31→32`, `32→20` for yellow (or the mirror for orange). Anything else is not a
   win and is reported as what it is.
3. **The pid is unchanged** across the advance; a recreate or relaunch mid-event invalidates it.
4. **Keys were held** in the interval, by the documented play recipe, and the recipe is reported verbatim.
5. The screen at the advance is an arena, not a menu: the same frame's room is read from memory, and a
   pre-advance frame is kept (`docs/PROVEN.md:33`-style pixel check is not needed for this; the room index is
   the source).

## The idle control

Same entry, same match, **no keys pressed for 180 s**, sampler running throughout: **zero advances**. This
is the control that separates "the stage moves when someone wins the lead" from "the room index drifts". It
must be run in the same session as the attempt, before or after, and the sample count reported. (A partial
version already exists: 5,455 samples at room 29 holding `Right` with no transitions, L105.)

A second control, cheap and specific: **the wrong-direction recipe must not produce a yellow-direction
advance**. If it does, the direction does not carry the winner and the table at `STATE.md:17` is wrong for
this build.

## What would falsify it

- **No advance in the time-box** → not produced. Written up as "the rig cannot produce a win", with the
  recipes tried, the sample counts and the frames. Option 2 stops (see the checkpoint).
- **An advance in the idle control** → the room index moves without play; the signal is not an outcome and
  the whole route is refuted for this purpose.
- **An advance while no keys are held, or with a pid change, or from a non-arena room** → artifact, not a win;
  reported as an artifact with its timestamps.
- **An advance in the orange direction only, never yellow** → the mechanism works but the recipe for yellow
  does not; reported as such, and it does not count as a produced win for us.

## Time-box, as calendar dates, with the reason

- **Checkpoint: 2026-12-02T17:00Z** (19:00 Vienna, Wednesday). **If no advance has been produced by then,
  option 2 stops there** and is written up as not produced — not extended by default, not "one more day".
  Reason: the reader already exists, so the first question ("does any key sequence advance the stage at all")
  is a one-hour question, not a research question; 30 hours is generous for a play recipe plus a control.
- **Stop date: 2026-12-04T17:00Z** (18:00 Vienna, Friday). Reason: the package priced this at **1 to 3 days
  of rig work with unknown chance**; 3 days from approval is 2026-12-04, and a Friday evening stop means the
  result is written before the weekend rather than decaying over it. Nothing is extended past it without
  Ruggero.

Between the checkpoint and the stop date the only work allowed is: finish a near-miss where an advance was
seen but not admitted (e.g. an advance with a pid change). No new mechanism, no new recipe family after the
checkpoint.

## Why nothing in Pau's tree was used instead

Grepped before writing this: `scripts/tally.py` and `scripts/score_state.py` read the **HUD digits** (a win
counter on the READY screen, not the stage); `scripts/phase_b2.py` is the instance-list/phase explorer and
carries `forfeit_to_ready`, not an advance reader; `scripts/watch_slots.py` is a spy watch-slot dump;
`outcome_events.py` and `nidstate.py` are the two that do read rooms, and they are what this document uses.
Nothing in his tree needed writing; the only thing missing is a **play recipe that wins**, which is a control
problem, not a reader problem.
