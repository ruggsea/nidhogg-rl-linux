# B: compare two ways to score a fight

## Concept

Start with the decision: has either reward rule changed how the fighters play,
and are both runs still producing matches? Put the experiments side by side,
with the same scales and an explicit time for the last result. The film is
supporting evidence. This view has no headline about one historical run.

## Best for

An operator checking training between matches and a reviewer comparing starts
at the same match number. It is an operational view first. Refresh visible data
every half minute. Keep the chosen run, playback position and keyboard focus.

## Main story

Compare “Baseline: death costs 0.05” with “Baseline: death free”. Collapse
“Earlier runs (before the position fix)” in the filter and the results table.
A rising return can come from collecting kills while matches still time out.
Show the two curves together. The reader should be able to compare them without
switching tabs or studying the scoring rules first.

## Audience

The operator checks for delays and tells the training engineer which run needs
attention. The reviewer checks wins, deaths and timeouts before judging a rule.
Only the training team changes settings or restarts a game.

## Key questions answered

Which runs are active? When did each save a match? Do returns rise while timeouts
fall? How often does each fighter kill or die? Is the clip from this run?

## Layout

A compact masthead holds the single run selector. Put exceptions and a concise
line per current run above the paired plots. Show a short comparison of results
under the plots, then group film and scoring notes together. Keep the long
history in an expandable section. On phones keep status first and stack charts
on the same scales. No sideways page scroll.

## Visuals

Aligned line charts show mean return over the last 50 matches, then timeouts per
100 over the last 100. Start a line only once its window is full. Show a count
and the missing window where there is not enough data. Mark random starts by
line pattern and label. Keep the exact table for lookup. Omit the strip in B:
its outcome sequence duplicates the timeout plot and takes space from the two
options. Use a real recording to check what the scores mean.

## Context shown

List matches, target, last save, start and reward rule. Show all available
starts separately. The opening windows of a new run carry no claim of success.
An absent option has no line. Older rules can have a different reward scale.

## Color and emphasis

Use quiet type for normal states. Give a delay or failure a strong text label
and one next step. A line pattern and direct label reinforce each chart color.
Keep the game palette for the footage. The page needs no decorative movement.

## Tradeoffs

A process that is alive can still stall. Warn after three match time limits
without a save. Allow for resets and evaluations. A recorded failure after exit
is a crash unless the trainer stopped by design. A clean finish is stopped.
Unconfirmed process state is unknown. A new run can have no saved matches.
A failed refresh leaves the previous values and a warning. A successful check
clears it. Inspect the row, the full counts and a clip, then ask the engineer
to check any persistent delay or crash. No response deadline is agreed.

## What to avoid

No guessed scores, silently combined starts, artificial game imagery or rankings
across different rewards. No alert suppression, acknowledgement, assignment,
freeze or game controls. This read-only viewer has no separate incident log.
