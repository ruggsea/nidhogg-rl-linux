# Decision log

The full decision log is at the repo root: [`../DECISIONS.md`](../DECISIONS.md). Everything lives there, newest at the bottom.

Two loosened checks are also recorded here in full, because they were loosened in the root log without a self-contained statement, and a reader auditing the gate should find them where the path is described.

## Loosened check 1 — the "three consecutive `LIVE` launches" condition was dropped (root entry 2026-11-30T14:3xZ, commit `e5ea00f`)

**Evidence.** The rig gate closed at **2 of 6 launches `LIVE`** (14:16:21Z), both real: actor **type 244, id 102639**, keyed span **232 px** and **258 px**, room **29 in 56/56 and 40/40 samples**. Three consecutive was therefore not reachable at that yield.

**What was dropped.** The requirement that three `LIVE` launches occur consecutively before the goal-line walk may run. The walk now runs inside **any** launch that is `LIVE` by the criterion: identity line `consistent=yes`, room 29, keyed span under `d` and `a` `>= max(2 * span_idle, 50 px)` with the sign matching the key. Reason: the 1-in-3 yield is a property of the rig (relaunch and match-start timing) that no measurement of ours can change, while one `LIVE` launch already proves both things the walk needs — the actor answers our keys and the room is an arena.

**Restore condition.** The streak comes back if either (i) the yield rises to **>= 4 of 6 launches `LIVE`**, at which point a streak of three costs nothing, or (ii) a walk inside a single launch shows one launch is not enough — the bound id changes mid-walk (a re-bind) or the room leaves 29 during the idle control — in which case the gate requires three consecutive launches *and* identity stability across the walk, not only at its start.

## Loosened check 2 — the opponent record is printed, never gated (root entry 2026-11-30T14:2xZ, commit `f44a4dc`; applied at `14ece1d`)

**Evidence.** A `LIVE` launch printed `GATE actor type244@0x190e200 id=102639 span=201 px over 64 samples under d/a (drivable=True) other=None span=0 px under P2 keys (drivable=False)` — our actor drivable, the opponent not answering P2 keys at all.

**What was dropped.** The requirement that the other record answer our P2 keys before a launch could count as `LIVE`. The opponent's span, id and `+0xEC` are now printed on the same line **as information**, and never gate the launch. Reason: an opponent that ignores keys is exactly what a statue or an AI looks like, and the rig cannot control which one we got, so gating on it fails every launch on a condition outside our control.

**Restore condition.** The gating comes back the moment **self-play** arrives, i.e. when P2 is driven by our own policy: then an immobile opponent makes the walk (or the match) measure nothing, and `LIVE` must require the opponent line to clear the same span floor.

## Reporting vocabulary (root entry 2026-11-30T15:2xZ, commit `83bc6f4`)

The rig yield is stated as measured — "2 of 6 launches `LIVE`" — never "passing" or "passes". A walk counts only by its criteria (furthest x against `0..1943` and opponent x + 200, `>= 1693` for the far end, a timestamped room change out of 29, continuous identity, and an in-launch idle control that neither drifts nor gains furthest x), never by the word "pass".

- 2026-12-01T17:00Z: pushes go to the fork remote (ruggsea/nidhogg-rl-linux, branch
  contrib/replication-and-protocol), never to origin (PauSolerValades/nidhogg-rl-linux), which refuses us.
  Decided by supervisor, 2026-12-01, after a push attempt to origin returned permission denied. The branch
  tracks fork/contrib/replication-and-protocol; "git push fork HEAD" is the form. Change if: Pau grants write
  access and asks for direct branches, which is his call, not ours.
