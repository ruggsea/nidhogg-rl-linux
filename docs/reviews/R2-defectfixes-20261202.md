# Adversarial review of the defect fixes (e7dd68f, 7fb944c, c8c5db3), by nid-critic

Read at the source 2026-12-02T19:0x-19:2xZ. Commits: `85a644c` (rebuild the re-resolution on the census),
`017cf0f` (`n.key` takes the instance index), `fdb6ee4` (drive with the spy press), `e7dd68f` (the two false
results), `7fb944c` (docstring), `c8c5db3` (L125 + mail).

## What I verified myself, and what I did not

**Verified.** I ran the planted-fault suite on pippi myself, in the tree the fix lives in
(`~/nf-p/code_pau`): `~/nf-p/venv/bin/python3 tools/win_probe_machinery_test.py` -> **SUMMARY ALL PASS
(45/45)**, including six planted `actor_stale` cases (`:154-168`) and ten `sane()` cases (`:133-149`:
origin dropped, `(1.0, -1.0)` dropped, `x=0` dropped, `y=15.0` dropped, `y=15.5` kept, real floor and ledge
positions kept). So each fix does pass a planted test, and the two rules I would have worried about --
"unreadable -> re-resolve" and "a freed record is not a position" -- are pinned by name.

**Not verified: the live-check numbers, because there is no log of them on disk.** `grep -rls
"KEYPATH\|ACTOR VERDICT" ~/nf-p` (excluding the venv and the `.py` source itself) returns **nothing**, and
`~/nf-p/pau86/logs/` holds no `defect_checks` log -- the newest files there are the game's own logs up to
16:13Z. So the table (`spy keydown 1.0 s +128.0 px`, `n.key hold 1.0 s +130.0`, three spy 300 ms `+112.0`,
three `n.key` 0.12 s `+14.0`), the planted-fault `RECOVERED` (47 samples, x 1238->1262), the 14 s run
(`n=40`, x 1081->1233, no re-resolution) and the three `find_players_by_input` addresses are **reported, not
verified**: they exist in the commit messages and the mail, not in a file I can read. That is a one-line
change -- tee the checks' output to `~/nf-p/pau86/logs/` -- and it is worth doing before these numbers are
quoted anywhere.

## Defect 2, held keys: the refutation is sound, and it agrees with my own review

I found the same thing from the other end in `docs/reviews/R2-holdtest-20261202.md`: the hold test's
`0.0 px` was a reading failure, not a delivery failure. The engineer's table is coherent -- even the weakest
path (`nidstate.held`'s 0.12 s press, `+14 px` for three presses) moves the fighter, so "a held key does not
reach the game" is dead. Two silences explain the earlier `0.0 px` readings, both real: `n.key(pid, ...)`
builds `DISPLAY` from the pid instead of the instance index and sends nothing (`0.0 px` against `40.0 px` for
`n.key(0, ...)` in the same round), and `sane()` accepted freed-record values. Both are now fixed or
guarded, and the tighter `sane()` is pinned by the ten planted cases.

## Defect 1, the stale actor address: the fix is in the right place, three things to fix in it

The rule that carries the fix is `actor_stale` (`produced_win_probe.py:1298-1318`), called at `:1009`, with
`resolve_pair` (`:1321-1345`) rebuilt on `round_live`'s census press test. I agree with the rebuild: Pau's
`find_players_by_input` returning type word `0xFFFFFFFF` with ids in the billions is not a fighter, and my own
`docs/reviews/R2-gate-20261202.md` addendum found the same function unusable from the gate side.

**(a) The `x is None` branch bypasses the rate limit.** `actor_stale` returns `True` on `x is None` *before*
the `since_resolve < gap_s` guard (`:1314-1317`), so a single dropped read immediately calls `resolve_pair`,
which costs a `round_live` press test -- the docstring's own figure is **~1.7 s per record tried**. The loop
runs at 5 Hz (`time.sleep(0.2)`), so a burst of dropped reads turns the drive into a re-resolution loop and the
keys stop being sent. This got *more* likely with the same commit: `sane()` now rejects `y <= 15` and
`x <= 0`, so a mid-jump or half-reused read arrives as `None` where it used to arrive as a number. Fix:
rate-limit that branch too (`if x is None: return since_resolve >= 1.0`), or require two consecutive `None`
reads, so one bad sample cannot cost 1.7 s of a 180 s window.

**(b) The live planted fault exercises only the branch that did not fire.** `check_actor` plants a
never-readable address, so `x` is `None` from the first sample and recovery happens at t=0.0-0.2 s. The branch
that actually fired in rows 30 and 31 is the **4 s idle** branch on an *in-band, constant* x (1004.0, 1016.1,
1262.0) -- a read that looks like a fighter and never moves. That branch has a planted unit case
(`stale/idle 4.5 s, resolved 10 s ago -> True`) and no live check. Worth one live check with a planted
constant in-band address; it is the case the rows died of.

**(c) The row cannot show that the fix worked.** `resolves` and `addresses` are appended only when the
address *changes* (`:1013-1016`), so a run that called `resolve_pair` thirty times and landed on the same
address every time records `re_resolved: 0, actor_addresses: [one entry]` -- indistinguishable from a run that
never re-resolved. Since the room-change question will be asked of a row that re-resolves against a wall, the
returned dict should carry `resolve_calls` (every call) and `actor_in_census` (is the final address in
`rig_gate.plausible`), which also makes §11 below decidable from the row alone.

Two smaller notes. `measure()` (`defect_checks.py:76-84`) prints the caller's settled `base` but then measures
from a fresh raw read `a = xy(pid, addr)`, so the printed baseline and the measured baseline need not be the
same number; pass `base` in or refuse when `abs(a[0]-base[0]) > 1.0`. And `census_owns` fails closed
(`except Exception: return False`), so an error inside `plausible` aborts the run as "not drivable"; aborting is
the safe direction, but the abort line then reads as a finding about the game when it may be a finding about
`rig_gate`. `verified = True` is sticky after the census confirms, so from that point the flat-x guard is
advisory and `actor_stale` is the only load-bearing detector -- which is the good outcome, since `actor_stale`
is the pure, planted-tested one.

## A causal check I could run without touching the game: no relaunch lands inside a window

The engineer's own `stop_id_callers.log` records every `nidlinux.stop_id` with its caller
(`nidlinux.py:170`). Fourteen relaunches happened today. Cross-referencing them against the fifteen windows in
`runs.jsonl` by `t_start` and `wall_s`: **no `stop_id` falls inside any window.**

| row | window | n | room_seq | stop_id inside |
|---|---|---|---|---|
| 30 | 15:15:02 -> 15:18:02 | 10,744 | 29 x 10,744 | none |
| 31 | 15:24:51 -> 15:27:51 | 10,752 | 29 x 10,752 | none |
| 33 | 16:16:55 -> 16:18:55 | 1 | 29 x 1 | none |
| 29 | 17:21:21 -> 17:24:21 | 10,797 | 29 x 10,797 | none |

So the frozen windows were not a relaunch killing the game under them, and the second-writer class (L115) does
not explain them. The relaunches sit 3.5-3.6 minutes before each window (14:51:32, 15:00:55, 15:11:35,
15:21:12, 16:13:09 -- each one is the timestamp in the row's own tag), and the windows in between are the runs.

One trap this table exposed: **`attempt` is not monotone with `t_start`** (row 30 starts at 15:15:02 while row
19 starts at 15:20:03), so the §9 counter must be kept by tag or `t_start`, never by the largest `attempt` seen.
I have been keying on tags; this is a reason to keep doing it.

## Answer to the question asked: does the short live check show the actor address valid past 10 s?

**No, not on disk, and only just if the reports are taken at face value.** The longest reported run is 14 s
(`n=40`, x 1081 -> 1233, no re-resolution) -- past 10 s, but 14 s against a 180 s window, and the address in
the two rows that died went bad at about ten seconds. The planted-fault run was 47 samples at 0.2 s per sample,
about 9.4 s, i.e. *under* ten. The keys table measures 1.0 s intervals, not address lifetime. What can be said
honestly today: the failure mode that killed rows 30/31 (an in-band, constant x) is now covered by
`actor_stale`'s idle branch, with a planted unit case; the `None` branch is covered live; and nothing yet shows
a 180 s window with a valid address, nor can anything until the freeze lifts. The next 180 s run should carry
`resolve_calls` and `actor_in_census` so that question is answered by the row rather than by argument.
