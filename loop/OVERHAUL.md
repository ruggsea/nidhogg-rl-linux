# Overhaul — the state path, cheapest failure first

Written 2026-12-04 by pi (Ruggero: "make an overhaul and fix the thing and steer the people"),
after Gemini read the tree independently. Every claim below carries a file and line.

Why an overhaul and not another patch: three training runs (14:50, 15:07, 15:21) wrote `meta.json`
and zero rows, and `rounds_won` is 0 with no observed round transition. The fixes the project has
been cycling on — the 6 px identity floor (`code_pau/train_win.py:760/784/786`) and the `fast_state`
re-bind — both act on how an existing row is judged. With no window there is no row to judge, so
neither can unblock anything until step 1 passes. `9844e41` (2026-12-04T09:36) already names the
mechanism: the game process holds no X11 socket, and `:88` was owned by an Xvfb started Nov 25,
with five leftovers on `:10 :89 :90 :91`.

Also settled, so nobody re-opens it: the `4.53e-41` is **not** a `.so`/`STATE_FMT` layout
mismatch. `code_pau/spy/selftest.py:38-44` documents it as a self-test that passed the address of
the float instead of the `0x200` record base; the spy round-trips a tracked value and the 128-byte
`STATE_FMT` (`code_pau/nidlinux.py:530`) still unpacks the live state file.

## Steps

| # | hours | change | proving command |
|---|---|---|---|
| 1 | 2–3 | `code_pau/nidlinux.py`: `_ensure_display` (:54) must not accept a display whose Xvfb it did not start, and `clean_farm` (:84) must kill only this farm's stale Xvfb; after launch, refuse to continue unless the game pid holds an X11 socket fd | one launch log with `census -> N records` (N ≥ 1), `winex11>=1 libx11>=1`, room in 26..77, and zero `nodrv_CreateWindow` lines |
| 2 | 3 | `code_pau/spy/nidspy.zig:404`: score-only tracking never publishes; add a bounds check in `doDump`; rebuild `nidspy.so` in the same tick | `python3 code_pau/spy/selftest.py` passes a score-only publish test |
| 3 | 2 | `code_pau/nidstate.py`: restore `type_of_record` and `instances_of_type` from `origin/main`; re-arm `code_pau/tools/fast_state.py` when a fighter id changes or opponent x stays 0 for 0.5 s | `python3 code_pau/scripts/identity_live.py 0` exits 0 |
| 4 | 3 | `code_pau/train_win.py`: identity move floor 6 px, `global _OUR_KEY` in `round_now`, and `entry_health.stuck` as the only relaunch trigger (the four remaining sites in `docs/STATE.md` item 1) | `pyflakes code_pau/*.py` clean and `python3 code_pau/train_acquire_test.py` passes |
| 5 | ≤12 | walk live objects 106, 155, 244 at 60 Hz across a 45 s zero-input idle control and a controlled kill; record both in `state/rounds.jsonl` | separation of idle vs kill reproducible twice, or the stop rule fires |
| 6 | 4 | after 5 passes only: 2 generations, 1 instance, non-null verified outcome rewards | `state/rounds.jsonl` has rows with a verified outcome term |

**Stop rule:** if step 5 finds no clean idle-vs-kill separation within 12 hours of work, write
`loop/VERDICT.md` and halt. Do not start a seventh approach to the same channel.

## What is banned until step 5 passes

- No win rate, no "best policy", no training-progress number. `outcome_term` is `absent`.
- No new one-off probe scripts in `code_pau/tools/`.
- No 4th patch of the same check: the 3-try stop rule in `LIMITATIONS.md:32`.
- No launch that has not passed step 1's precondition.

## Host

The farm is pippi, not artemis: `LIMITATIONS.md:1-2` pins the game to pippi
`~/nf-p/{pau86,code_pau,venv}`, display `:88`. `loop/driver_prompt.md` still opens with "nidhogg on
artemis" and points at `docs/ARTEMIS.md`; step 1's log path is whatever the farm writes, not
`/tmp/nidart*` on artemis.
