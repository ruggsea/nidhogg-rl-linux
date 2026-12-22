# Version A: checking a training run

## Verdict

Keep A for comparing runs. Replace its opening for someone checking whether the
current trainer needs attention. Assume the operator checks between matches and
wants to decide whether to watch, wait or investigate.

## What works

Keep the real recordings, their outcome labels and the separate play button for
live footage. Keep the counts, the distinction between an action and movement,
and the fixed slots in the strip. A short run no longer fills the screen.

## Severity-ranked issues

- High: replace the running label as the only evidence of progress. A process
  can stay alive without finishing a match. Show the last saved result, when
  the page checked it, and which result to inspect next.
- High: fix the split between the header, the headline and the recording. Each
  can refer to a different run. Label the run wherever the subject changes.
- Medium: fix the latest short run. Scaling a handful of matches to a hundred
  can exaggerate a single loss. Start with counts. Keep rates for history.
- Medium: replace the repeated crash lines in the main scan path with a single
  current exception. Older failures belong beside the older results.
- Low: move the reward explanation below the result that it describes.

## Gestalt assessment

The yellow row, strip and large player pull the eye to the previous run. A small
status in the opposite corner cannot correct that grouping. Put the current
run and last result together, followed by matched columns for comparison.
Separate the player from the numbers with space. Label recordings explicitly.

## Chart/KPI fixes

Keep the strip to show when results occurred, with a stated sample and counts.
Keep room crossings, GO movement and GO choices together, with the same units
and step exclusions in both rows. Compare equal-length openings, not a few new
matches with a whole old run. Keep full-run rates and denominators in details.
Do not treat mixed opponents as evidence of winning against a fixed opponent.

## Layout, color, and interaction polish

Keep the game palette and type. Reserve prominent warning text for the active
problem. Put status, time and the next step above playback on narrow screens.
Keep keyboard selection, native playback and the current clip during refresh.

## Strategic concerns

The operator can identify an interruption. Only the engineer can diagnose or
restart it. Game controls, alert assignment and suppression are out of scope.

## What context would change this

A fixed-opponent evaluation would need separate results per random start. An
agreed maximum pause between matches would replace the provisional delay rule.

## Suggested next step

Compare how quickly a reader can identify which run is advancing and find its
last result. For agreed limits and responsibilities: Run Dashboard Spec Grill.

# B: operational redesign

- Current job: compare completed runs and select footage.
- Mismatch: the latest run may be absent from the headline while it needs attention.
- New dashboard objective: show whether the latest run is saving matches.
- Audience and decisions: the operator checks progress, then watches or asks the
  training engineer to inspect a delay. Check again at the next refresh. There
  is no agreed response deadline or automatic escalation.
- KPI model: trainer identity, time of last saved match, valid matches against the
  configured target, last outcome, and the same number of opening matches from
  the previous run. Missing data stays unknown, never zero wins by assumption.
- Proposed structure: status and action first, counts and comparison beside the
  real game, chronological strip next, then full history and definitions.
- Chart and interaction model: fixed slots reveal clusters, aligned numbers allow
  exact comparisons. Open history for earlier failures. Watch only on request.
  Refresh the result without resetting the player. A failed refresh warns above
  the old values. Restore normal status on the next successful check.
- Migration from current dashboard: keep A intact, reuse its source reader and
  playback. No commands, mute, acknowledgement or reset. The trainer already
  records results. No separate incident log or frozen status.
- Risks/tradeoffs: a long reset or evaluation can delay results. Three match
  time limits without a result means stale, not proof of failure. A recorded
  error after exit means crash unless it was a deliberate alarm stop. Without
  a reliable process record the status is unknown. A new run can have no saved
  matches yet. The page must not label a previous clip as live.
