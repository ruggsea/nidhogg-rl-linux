# Task: one measurement, then stop. No code changes, no rounds, no long runs.

Machine: pippi, local shell (you are already on it). Repo `/home/ruggsea/nf-p/code_pau`, venv
`/home/ruggsea/nf-p/venv`, game display `DISPLAY=:88`. The game is already running and a state
bridge is tracking it.

Question, and it is the only question: **in a live arena round, does a pause press read
`ORANGE Forfeits?` or `YELLOW Forfeits?`** — i.e. can the orange (P2) side forfeit at all?

Do exactly this, in this order, and nothing else:

1. Confirm the live state, do not change it:
   `cd /home/ruggsea/nf-p/code_pau && ~/nf-p/venv/bin/python -c "import nidstate as s; print(s.live_match(0))"`
   and read the room with `~/nf-p/venv/bin/python -c "import nidmem_room as mr, game_linux as g; print(mr.read_room(g._pid(0)))"`.
   If it is not in an arena (room not in 26..77), get into one the documented way
   (`nidstate.enter_match_v2(0)`, ~72 s), then wait 3 s past the intro.

2. Make a run directory `results/runs/r1e_menu_<UTC>/` and take a frame before anything:
   `export PATH=$HOME/nf-p/nidroot/wrap-bin:$PATH` then use the repo's frame helper
   (`nidlinux.frame(0, path)` or `ffmpeg -f x11grab -video_size 640x480 -i :88 -frames:v 1 out.png`).

3. Send **one** pause press as P2 and one frame after it:
   use `~/nf-p/venv/bin/python -c "import nidlinux as n; n.spy_key(<pid>, 'Escape', ms=150)"` (same call the
   forfeit helper uses at `game_rounds_forfeit.py:42-51`), then a frame `menu_a.png`.
   Say in your report what the dialog says: `ORANGE Forfeits?` or `YELLOW Forfeits?`.

4. If and only if a dialog opened with the **yellow** name, send **one** further key and a frame:
   `Down` (`menu_b.png`), and then `Right` (`menu_c.png`). Nothing else. Do not press `a` or `d`.

5. Report, in this order: the room, the three or four frame paths, and for each frame the exact dialog
   text you can see. Then stop. Do not enter another match, do not play, do not run `round_tally_probe.py`,
   do not edit any file.

Stop rules: if a frame shows a language list, a slider, or an options menu instead of a forfeit dialog,
say so and stop after that frame. If the game is not running, say so and stop — do not launch it.
If `spy_key` raises, report the exception text and stop.

## Trap that cost two runs on 2026-12-01

A probe that launches the game must **refuse to start when a live instance already exists**: two runs were
spent with the probe relaunching over the game it had just started (`code_pau/tools/p2_menu_probe.py`, commit
`1951936`). Check for a live instance first and exit saying so; never launch over one.
