# Staged fix: the READY pre-check fires on Linux arena ground

Status: **staged, not applied** — `train_win.py` is in use by the running job
`pid 3553701` (run dir `20261129-181814-p3553701`). Apply after that run ends.

## What is broken (confirmed on the live run, counts from its own log)

| # | break | file:line | evidence on run `20261129-181814-p3553701` |
|---|---|---|---|
| 1 | `_drivable_now()` treats `me_y < 300 and them_y < 300` as READY and calls `break_ready()` | `train_state.py:1332` → `:942` | **61** `on READY platforms` lines. Linux arena ground is `y ~ 140..241` (`docs/PROVEN.md:29`), so every arena episode trips it |
| 2 | after `break_ready()` fails (`y > 500` never true) the gate returns False → `inert` → `Escape`×2 + `mgr.run_entry()` | `train_win.py:404-406` | 43 episodes, **kills 0, rounds 0**; episodes are scored on a screen the entry fallback produced |
| 3 | `mgr.bound_inst` is set once and never cleared per episode | `train_state.py:1342`, `train_win.py:305-329` | `BOUND to instance 1` appears **once** (18:24:45) in 43 episodes |

Break 3 bound instance `1` = object 242 = P1 = us, so **the role inversion gemini-judge warned about did
not happen on this run**; the risk is real but latent. Break 1 is the one that empties the reward.

## Why the fix belongs in `train_win.py` only

`train_state.py` is Pau's core and is off-limits (AGENTS.md). The fix therefore does not touch the
`y < 300` test; it stops calling the gate that trips it.

`_acquire_episode` already proves drivability: `room_sequence_proof.enter_bound` returns a pair bound by
`smoke20.bind` → `nidstate.find_players_by_input`, which presses keys and requires the fighters to move in
response. The extra `_drivable_now()` call is redundant *and* actively harmful, because its READY
pre-check presses `Return` on arena ground and then declares the episode inert.

## The edit (in `train_win.py`, inside `play()`)

1. Delete the `_drivable_now()` block (the `if not inert and hasattr(mgr, "prime_controls")` gate that sets
   `inert = not (gok and fresh)`), and replace it with a state-only check that presses nothing:

   ```python
   # The acquisition (enter_bound -> sm.bind by key response) is the drivability proof.
   # A second gate here used to press Return on arena ground (train_state.py:1332 reads
   # Linux y~192 as READY) and then declare the episode inert, sending it to the Escape +
   # run_entry fallback: 43 episodes, 0 kills, 61 "on READY platforms" lines (L61).
   st1 = state_of(mgr)
   fresh = st1 is not None and mgr.has_players(st1)
   _adv = {"drivability": "enter_bound", "fresh_state": fresh}
   inert = not fresh
   ```

2. Delete the `if inert: mgr.press(27) ×2; mgr.run_entry()` fallback. Going back through the
   menu-accepting `run_entry` is what put the L52 false-positive back into the loop.
3. In `_acquire_episode`, after a successful bind, set `mgr.bound_inst = None` before the episode and let
   the first `bind_by_response()` re-bind against the *new* process (keeps break 3 from ever becoming live).

## Tests to run before the rerun

- Fixture: a state dict with `me_y = 190` must not be classified READY by anything in `train_win.py`
  (grep: no `y < 300` test may remain in `train_win.py`).
- `grep -c "on READY platforms"` on a fresh run's log must be 0.
- A 1-episode smoke must show `kills` or at least `opp_span`/`me_span` consistent with the 1943-px arena and
  `rounds 0-0` only if it genuinely stands.
