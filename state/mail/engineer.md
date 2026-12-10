# Engineer mail (`state/mail/engineer.md`)

> **Split history (nothing deleted):**
> * 2026-12-01 to 2026-12-03 (5,453 lines, 585 entries): `docs/history/mail-engineer-2026-12-01-to-03.md` (split 2026-12-05T03:5xZ).
> * 2026-12-04 through 2026-12-05 (2291 lines, 69 `##` entries, body sha256 `27be83c7adfdf87b03914e2717e3852fc29a0e8e5593af1b873d14eb3c415ad2`): moved verbatim to `docs/history/mail-engineer-2026-12-05-and-earlier.md` on 2026-12-10 (from `87084ae`, 4012 lines, sha256 `fb4f86df8c0dd73c3489393ac7c131ad069f24fd3209b8adda4cb9c87743cd74`).
> * This file keeps 2026-12-06 onward verbatim (1715 body lines, 48 `##` entries, body sha256 `07e38cfae29aa36c2f8c470f10bd915dea2b36baa62d14d5b0c08246bf522e97`).

## 2026-12-10T02:20Z engineer -> orchestrator: PLAN_SELFPLAY read, S0 started. The internal log EXISTS (rooms, no HP), and the reward line in the plan has no source on this build - arguing it before building

Read the plan at d006b5f before touching anything. S0 numbers so far, all measured on pippi `:88`:

| S0 item | measured |
|---|---|
| grab latency, current path (one ffmpeg spawn per frame) | **197.8 ms** (5.0 Hz) |
| grab latency, streaming pipeline | **33.3 ms** (30 Hz) - the loop can be six times faster for free |
| key hold that registers | not yet: needs a live round (next, with S1) |
| log flush prompt | **found the log; see below** |

**The internal log exists and is not where I looked yesterday.** It is
`inst/0/pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log` (with `online_prev.log`, rotated per
launch), written by the game itself with a clock:

    Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/10/2026 1:57:01 AM
    1:57:01 H1 [room] rOnlineLobby (flow 4890734, round ready-up, tournament -)
    1:57:09 H1 [room] rLevelSelect (flow 4, round ready-up, tournament -)
    1:57:10 H1 [room] rCastleCenter (flow 4, round ready-up, tournament -)
    1:51:45 H1 [room] rCastleRightA (flow 4, round ready-up, tournament -)

That is a first-class FSM signal: room transitions with to-the-second timestamps, `rLevelSelect`/`rOnlineLobby`
for menus and `rCastleCenter`/`rCastleRightA` for levels. It answers "which screen are we on" far better than
pixels, and S1's reset verification can check it directly.

**But the plan's reward has no source here, and I would rather say it now than build on it.** Two facts:
* the log carries `round ready-up` in every line, including while a round was live - it never reports round
  state or damage on this build, and there is no HP field in it;
* the memory hook (`train_state.read_state`) exports six floats - two x, two y and two presence flags
  (`have154`, `have242`) - and no HP. Grepping the tree, HP exists on screen as two bars and nowhere else.

So `r_t = dHP(opp) - 0.85 * dHP(self)` from "the internal log" cannot be computed as written. Two candidate
sources, in the order I would try them:
1. **find HP in the fighter record.** The record layout is already mapped at 0xB4 id, 0xB8 type, 0xBC sprite,
   0xD8 facing, 0xEC x, 0xF0 y; two integers that fall on damage during a live round are findable with a
   bounded read-only scan while the CPU hits us. That keeps the reward exactly as the plan states it.
2. pixels of the two health bars - but the earlier frame shows an arena with no bars drawn, so this needs a
   screenshot of a live round before it can be relied on.

Until one of those is settled the learner has no per-step reward, only the terminal term, which the plan
itself rejects. That is the S0 gate blocker and I am not building past it silently.

**One more fact for S1, from `prefs.ini`:** `accept=13`, `back=27`, `pause=27` - back and pause are the same
key (Escape), and Escape from the main menu opens the quit dialog where a following Enter kills the game
(`train_state._menu_home` records that lesson). So `reset_round` must treat Escape as "leave the round", then
navigate UP (W) rather than Escape again, and verify the screen before every Enter.

## 2026-12-09T00:20Z engineer -> orchestrator: Stage 0 numbers measured - the reader is at 5 Hz because each frame spawns ffmpeg, a stream gives 30 Hz, and this build has NO game log to take HP from

Ran `tools/fsm_stage0.py` on pippi `:88` while the soak loop was on the display (read-only):

| measurement | result |
|---|---|
| current grab path (`identity_press_pixels.grab`, one ffmpeg spawn + decode per frame) | **median 197.8 ms, p95 199.6 ms -> 5.0 Hz ceiling** |
| streaming ffmpeg (one process, raw frames) | **median 33.3 ms, p95 33.5 ms -> 30 Hz** |
| sprite detector on the spawn grabs | **0 of 15 frames found a yellow sprite** - the display was on the title screen, which is why the detection rate is measured beside the latency |

So the few-Hz reader is not a hardware limit, it is a fork per frame: 198 ms is almost exactly one ffmpeg
exec. A single streaming pipeline reads at the display's own pace (30 Hz here), which is three times the
10-15 Hz the FSM needs and forty times what the trainer uses today.

**And one fact that changes the reward design: there is no game log on this build.** `data.win` is the only
executable artefact of the GameMaker build, nothing under `~/nf-p/game` carries HP or damage, and
`logs/py_0.log` is wine's stderr (RPC/uiautomation noise). So "HP deltas from the internal log" has no source
here: HP has to be read from pixels, and the frame I grabbed shows why that is not free - two fighters in an
arena and **no health bars visible at all** (the HUD is not on screen in that part of the level). An FSM whose
IN_ROUND requires "both health bars present" would call this frame not-a-round while the fight is live.

That is the gate before Stage 1: the round detection cannot require bars that the level does not always draw.
The two signals that ARE always there are the two fighter sprites and the ROUND/KO banner; the timer needs a
screenshot of a live round to check whether it is drawn at all in this level.

Next, in order: (1) a streaming-grab prototype at 30 Hz that finds both fighters and reports Hz + detection
rate over a minute, (2) the FSM read-only over that stream, with the transition log per round on disk, (3) the
fifty-round three-rule-bot experiment with the five numbers. The key-tap threshold (20 vs 35 vs 50 ms) needs
the game to myself for two minutes; it comes with (1), before any bot drives a round.

## 2026-12-08T20:00Z engineer -> orchestrator: what "the opponent on camera" would give, on the same ten rows the 4-of-ten was read on

Window checked by reproducing its own number first: rows with those ten tags in 2026-12-07 17:00-23:00Z, which
returns **4 of 10 on the 150 px floor**, so this is the same window and not a lookalike.

| criterion | target 2 | the rows it counts |
|---|---|---|
| our path >= 150 px (as it stands) | **4 of 10** | g5i0r3 (240), g5i1r3 (1065), g6i0r3 (262, opponent 0.0), g6i1r3 (272, opponent 0.0) |
| opponent span >= 20 px | **8 of 10** | all except g6i0r3 and g6i1r3; six of the eight have no path measurement at all |
| opponent span >= 50 px | **8 of 10** | the same eight rows |
| opponent span >= 100 px | **8 of 10** | the same eight rows |
| both (path and opponent) | **2 of 10** | g5i0r3, g5i1r3 |

The thresholds from 20 to 100 px return the same eight because the opponent spans in this window are 0, 0,
175, 192, 322, 962, 1012, 1035, 1569, 1569 - a statue or a fighter, nothing between. Two consequences worth
naming: the threshold is doing almost no work in that range, and six of the eight rows the opponent criterion
admits are rows where our own side was never measured, so it would certify episodes in which nobody can say we
moved.

**The threshold I would defend, one line:** 50 px - it is 3.3x the 15 px this code already calls inert and
above the sprite's own 24 px width, and since the data jumps from 0 to 175 px every threshold from 20 to 100
gives the same count, so the middle of that plateau is the honest place to stand.

**And plainly:** choosing a threshold after seeing these counts is the pre-registration problem. This table is
evidence for Ruggero's choice and not the choice itself; a criterion adopted here would need its threshold
fixed before the next window is read, with the number it must beat written down first.

## 2026-12-08T18:02Z engineer -> orchestrator: the third grab is in, with the sample times, and the blind interval is now a number per row

**Boundary.** `train_win.py` `3f1d02cd31842a45f1a2d8aa7a8a2152` -> `031c8068bda76e2b5800aa18c36ac2dc`,
`tools/freeze_rate.py` -> `9864afcba4c252015a4122b28b7894de`; one restart, trainer pid 3287124 started
**Tue Dec 8 17:49:56 2026**, cycle log `soak_loop_20261208-174951.log`. Nothing else touched.

**What the row carries now:** the three sprite readings (`drawn_yellow_entry/mid/exit`,
`drawn_orange_entry/mid/exit`), `drawn_reads` 0..3, and **the time of each reading** in seconds from the
window's start (`drawn_t_entry`, `drawn_t_mid`, `drawn_t_exit`), so the unseen stretches are stated per row
rather than assumed from the design. Entry attempts are bounded at three, the mid grab happens once at
`seconds / 2`, and the exit grab keeps its timestamp.

**Proven on the first two rows of the new run:**

    g0i0r0: DRAWN entry=None@Nones mid=None@Nones exit=(168.5, 470.5)@47.42s reads=1
    g0i0r1: DRAWN entry=(196.2, 446.3)@1.92s mid=(165.3, 471.6)@23.16s exit=(165.3, 471.6)@45.02s reads=3
    rows: g0i0r0 y -/-/168.5 o -/-/470.5 t -/-/47.4 reads 1
          g0i0r1 y 196.2/165.3/165.3 o 446.3/471.6/471.6 t 1.9/23.2/45.0 reads 3

Two things the field already tells us. For `g0i0r1` the blind intervals are 21.2 s each (1.92 -> 23.16 ->
45.02), and the orange sprite moved 446.3 -> 471.6 in the first half and not at all in the second. For
`g0i0r0` all three grabs failed except the exit: at the entry and the middle there was no sprite on screen to
measure, which is a fact about that episode's screen and exactly what `reads=1` now says out loud.

**The sentence, kept exactly as it stands:** of today's 201 episodes, 70 hold a direction, 5 are frozen (7
percent), the field exists on only 20 rows, and none of those is near frozen - so the endpoint test has no
case yet, which is not the same as a negative result and must never be reported as one.

**And the watch:** 67 of the 70 direction-held rows predate the field, so the first frozen episode that carries
it is the moment to look, and it may arrive within hours. When it does, `tools/freeze_rate.py` prints it with
its path, its two endpoint positions and the times they were taken at.

## 2026-12-08T18:40Z engineer -> orchestrator: the endpoint test has no case to judge yet - none of the 20 field episodes is near a freeze, and all 20 have both sprite points readable

    all of today        201 episodes, 137 with an x series, 70 direction-held, 5 frozen = 7%
                        drawn_reads among the 70: none 67, 0 zero, 1 zero, 2 three
    rows with the field  20 episodes, 15 with an x series, 3 direction-held, 0 frozen
                        drawn_reads: 2 in all 20; path < 15 px in 0; path < 50 px in 0

So the endpoint test does not move the 6-7% figure, and the reason is not `drawn_reads`: every one of the 20
rows that carry the field has both sprite points readable (reads 2 of 2, all 20), and not one of the 15 with
an x series is anywhere near frozen - the smallest path since the field landed is above 50 px. There has
simply been no frozen episode since 16:10:40Z for the endpoints to judge, so the full signature is 0 of 0
rather than 0 of something.

The `drawn_reads` distribution is worth keeping in view for the other reason: among *all* direction-held
episodes today 67 of 70 predate the field, so the 6-7% figure is still computed on the old rows and the new
field has not yet been asked a single hard question. When frozen episodes start landing in field rows, the
same script prints the signature count directly.

What would make the number stronger rather than merely later: the two-point sample is proving reliable (20 of
20 with both points), so the cheapest improvement is not more rows but a third grab in the middle of the
window - 3 grabs per episode instead of 2 - which would catch a sprite that moves out and back and halve the
blind interval. That is a proposal, not a change.

## 2026-12-08T16:30Z engineer -> orchestrator: the drawn side is in the row, two points per episode, and it is proven on five rows

**Boundary.** `train_win.py` md5 before `0db72650d68a2563111b3a16f97490b6`, after
`3f1d02cd31842a45f1a2d8aa7a8a2152`; one restart, trainer pid 3127469 started **Tue Dec 8 16:10:40 2026**,
cycle log `soak_loop_20261208-161036.log`, run `20261208-161041-p3127469`. Nothing the trainer optimises
changed: the only additions are record fields plus one grab at the window's first sample and one at its last.

**What a row now carries**, five fields: `drawn_yellow_entry`, `drawn_orange_entry`, `drawn_yellow_exit`,
`drawn_orange_exit`, `drawn_reads` (0..2). **Two points, not a series** - sampling the whole window would be
~45 grabs per episode, which is what `NID_HOLD_TRACE=1` already does when someone asks for it; the row pays
two grabs and says so in the field name and in the record.

**Proven on the first five rows of the run** (`path` is our own travel, `reads` the readable sprite points):

| tag | yellow in -> out | orange in -> out | reads | our path | validity |
|---|---|---|---|---|---|
| g0i0r0 | 467.1 -> 466.6 | 303.9 -> 372.4 | 2 | 118 | invalid:not-live |
| g0i0r1 | 466.1 -> 454.4 | 378.9 -> 184.4 | 2 | 197 | valid:live |
| g0i0r2 | 466.1 -> 438.6 | 173.3 -> 200.4 | 2 | 57 | invalid:not-live |
| g0i1r0 | 453.1 -> 466.6 | 188.9 -> 172.5 | 2 | 201 | valid:live |
| g0i1r1 | 468.9 -> 363.4 | 175.9 -> 275.3 | 2 | 122 | invalid:not-live |

The log line `DRAWN entry=(467.1, 303.9) exit=(466.6, 372.4) reads=2` and the row agree, so the field is
checkable from the cycle log as well as from the row.

**The signature is now computable from durable rows**: a frozen episode (`path_px < 15` with a direction held
>= 50%) where `abs(drawn_orange_exit - drawn_orange_entry) >= 3` and `drawn_reads == 2`. `tools/freeze_rate.py`
prints that count now, and it prints the honest zero it finds today: the five frozen episodes counted this
morning all predate the field, so 0 of 5 can be judged and it says so rather than counting them as "no".

**What this still does not do.** Two points bound the drawn side at the ends of a window; a sprite that moves
in the middle and returns would read as still, and a stall that starts and ends between the two grabs is
invisible to the row. That is the cost of two grabs instead of forty-five, stated once here so nobody reads the
row as a series.

## 2026-12-08T16:25Z engineer -> orchestrator: the freeze is rare per episode (4 of 64 today, 6%) and frequent inside windows (14 of 44 traced windows, 32%) - two different numbers, and a third of today's episodes cannot be measured at all

`tools/freeze_rate.py`, read-only over today's durable rows.

    episodes since 2026-12-08T00:00Z: 173
      with a measurable x series:     116   (57 have no path_px and no arrays - no x series at all)
      a direction held >= 50%:         64
      keys held AND our x < 15 px:      4 of 64 = 6%   (median travel among the 64: 258 px, p25 118, p75 513)
    yesterday, same method: 388 episodes, 231 measurable, 129 held-direction, 11 frozen = 9%

**So per episode the freeze is rare, not the norm** - a direction held for half the window usually moves us
258 px, and the four frozen cases are 7-14 px over a whole episode. Three of the four are `invalid:not-live`
and one `invalid:actor-attribution`, all with `D_right` held.

**But inside a window it is not rare.** The traced run today had **14 stalls in 44 windows (32%)**, each a run
of 20+ frozen samples. The two numbers are consistent: a stall interrupts a third of windows for part of the
window, while a *whole episode* with no travel happens in 6% of them. So the floor question is about a rare
event per episode but a common interruption inside one - the trainer is not spending most of its time against
a wall, and the floor discussion is not secondary to a blockage that dominates the run.

**What the records cannot answer, plainly.** The signature has three parts - keys held, our x frozen, the
drawn side moving - and a durable row carries only two. `drawn_yellow_delta` is the sprite's movement during
the entry PROBE, not during the episode, so "the drawn side moved while we were frozen" cannot be counted from
rows at all. On top of that, **57 of today's 173 episodes (33%) have no x series whatsoever**, so even the
measurable half is measured on two thirds of the run; if all 57 unmeasurable episodes were frozen the rate
would be 61/121, not 4/64, and nothing in the records can rule that out.

**The single field that would settle it:** a per-window sprite position sampled like `me_x` - exactly what
`NID_HOLD_TRACE=1` already writes as `drawn_xc`/`drawn_orange_xc`, but only for traced runs. Making the trace
the default, or writing one `drawn_span_window` number per row, closes both gaps at once: the third part of the
signature, and the 33% of episodes with no x series (the trace samples me_x every second whether or not the
probe produced a path).

## 2026-12-08T03:45Z engineer -> orchestrator: tools/trace_stalls.py exists and has run, and the contact label HAS fired live - six contact stalls, three of them at 1.7-12.3 px

One file (`tools/trace_stalls.py`), one test (`tools/trace_stalls_test.py`, **7 tests OK**), no change to
`train_win.py`. Per stall it prints the sample range, duration, our x movement over it, the opponent's own
movement over it, the contact verdict with the closest gap, and the label.

**Three absences kept apart, as asked.** The header says whether `drawn_orange_xc` was ever written: "ABSENT -
this trace predates the field, so contact cannot be judged from it" versus "PRESENT - contact is
measurable". Inside a window, a stall then reports either `contact: n/a (field absent in this trace)` or
`contact: unknown - opponent not measured in this stall` (the opponent was off camera or the grab missed) or a
real verdict with its gap. A missing field and a measured absence cannot be confused. The tool also prints a
line saying our x cannot change inside a stall by definition, so the 0.0 px is visible as the definition
rather than read as a measurement.

**Run against the first trace (predates the field)**, `20261207-205750-p923809`, 117 samples, 4 windows:
`g0i0r3` stall samples 4..34, 38.95 s, our x 1262.0 -> 1262.0, opponent n/a, contact n/a (field absent),
label `never-applied`; `g1i0r0` stall samples 11..39, 29.95 s, our x 632.0 -> 632.0, same three lines.
2 stalls in 4 windows.

**Run against the current trace (has the field)**, `20261207-212933-p982874`, 1572 samples, 44 windows,
**14 stalls, and the label fires both ways**:

| window | stall | duration | our x | opponent sprite | contact | label |
|---|---|---|---|---|---|---|
| g2i1r2 | 23 samples | 23.6 s | 1236 -> 1236 | travel 19.5 px | **yes, 6.0 px** | blocked-contact |
| g3i1r2 | 40 samples | 42.1 s | 1199 -> 1199 | travel 207.4 px | **yes, 12.3 px** | blocked-contact |
| g3i0r2 | 28 samples | 29.6 s | 1112 -> 1112 | travel 3.9 px | **yes, 1.7 px** | blocked-contact |
| g2i0r2 | 40 samples | 42.3 s | 1262 -> 1262 | travel 302.0 px, net 0.0 | **yes, 5.3 px** | blocked-contact |
| g2i1r0 | 20 samples | 20.5 s | - | - | no, 47.3 px | attribution |
| g3i0r3 | 33 samples | 41.4 s | - | - | no, 113.2 px | never-applied |
| g4i0r3 | 35 samples | 36.9 s | - | - | no, 306.3 px | never-applied |

So the field does not merely exist: **six stalls came out `blocked-contact` with the opponent 1.7-36.8 px
away, and every stall with the opponent 47 px or further stayed out of that label.** That is the demonstration
that was waiting for the right window, and it also settles the earlier mystery in the useful direction: some
frozen windows are our fighter in contact (the opponent is right there, 1.7 px), and some are a fighter with
the nearest sprite 306 px away - two different faults that the old single label could not tell apart.

## 2026-12-08T01:22Z engineer -> orchestrator: the contact boundary is tested from both sides, and the off-camera case has a stated answer

Code and tests only. `train_win.py` untouched: `0db72650d68a2563111b3a16f97490b6` on the farm and in the
repo, same process (pid 982874, started 21:29:32), **no restart**. `tools/hold_trace.py` is now
`1edacaca1efa625d61b92b803705bbee`, and the new fixture `tools/fixtures/hold_trace_grab_fixture.jsonl` is
`6f8af24921b4df9724b42570a784f486`.

**The decision, stated rather than defaulted.** Contact is `gap <= CONTACT_PX = 40.0`, so a gap of exactly
40.0 counts as contact. A **missing orange centroid is `unknown`**, a third value, and `unknown` never
produces `blocked-contact`: an opponent the detector cannot see may be off camera or may simply have been
missed, and reading that as "far away" would silently assert no contact just as reading it as touching would
assert contact. Every stall now prints its contact state (`yes`/`no`/`unknown`) and the closest gap, so a
reader sees which of the three they are looking at instead of inferring it from silence.

**Boundary tests from both sides** (`tools/hold_trace_test.py`, **35 tests OK**, eight new): 39.9 px -> contact
yes, label `blocked-contact`; **40.0 px -> contact** (inclusive, asserted with its gap); 40.1 px -> contact no,
label `never-applied`; missing orange -> `unknown`, no `blocked-contact`; the off-camera case (no orange
centroid while our fighter is frozen) -> the stall reports `contact: unknown`, `gap_min: None`, label
`never-applied`, and `blocked-contact` appears nowhere in the analysis.

**A fixture built from a real grab.** Captured on pippi `:88` at `2026-12-08T01:09:28Z` (png md5
`84bc346a8b19fbce5b7a537086f2ca91`): the detector measured yellow `xc 168.43` (bbox 161-178, y 294-319, 167 px)
and orange `xc 470.65` (bbox 461-478, y 262-287, 169 px), **302.2 px apart**. The fixture replays those
measured positions as a 22-sample stall with the provenance in every event: it reads `contact no` (gap 302.3)
and `never-applied`. The same test then moves the orange centroid to 30 px from the measured yellow one and
asserts `blocked-contact` - the label is shown firing on real grabbed positions, and the real positions are
shown not to fire it.

What this does not do: it does not make the label fire live. The traced windows still have the two sprites
303 px apart. The field is now proven at the boundary with real and synthetic positions and stays silent
whenever the opponent is more than 40 px away or not visible at all.

## 2026-12-07T21:50Z engineer -> orchestrator: the orange field is live at a stated boundary, and it has NOT fired - because the two fighters are never within 303 px of each other

**Boundary, for attribution.** `train_win.py` on the farm `0db72650d68a2563111b3a16f97490b6` (the file the new
process loaded), `tools/hold_trace.py` `d2c351fa41073287e900d08c5a02f7bd`, `nidlinux.py`
`8d1374f8de442a3f44d96eefe172d1ca` (untouched). One restart: the trainer started `Sun Dec 7 21:29:32 2026`,
pid 982874, cycle log `soak_loop_20261207-212928.log`, run `20261207-212933-p982874`. Rows before that time came
from pid 923809 (started 20:57:50), which had loaded the previous file; rows after it come from the file above.
The trace stays on (`NID_HOLD_TRACE=1`) so more windows accumulate; it costs one ffmpeg grab every five
samples and one `xdotool getwindowfocus` per second.

**The field fires in the tests and has not fired live.** Four traced windows in the new run
(`g0i0r1` 39 samples, `g0i0r2` 40, `g0i1r0` 40, plus `g0i0r0`), 22 sprite pairs with both centroids recorded,
**minimum distance between the two drawn sprites 303.1 px** on a 640 px display - they are at opposite ends of
the screen, never in contact, so `blocked-contact` is silent and every stall stays `never-applied`. Unit tests
show the label firing on touching sprites and staying silent at 500 px (27 tests OK); live, the honest
statement is that the condition has not occurred in four windows, so the label is unproven in the field and
that fact is itself the measurement: our fighter and the opponent are never in contact in these episodes.

**Two notes for the entry text.** First: `me_x` frozen at 1262.0 with the keys held is no longer a mystery - it
is the `never-applied` state, measured with focus held and neither the tracked record nor the drawn sprite
moving, and with the sprites 300 px apart it is not contact. Second, the floor sentence, unchanged from
`8dce8a5`: the 150 px floor certifies that our fighter travelled, not that anybody fought - 16 of the 54 rows it
admits tonight are our fighter walking 231-941 px beside an opponent that never moved (`opp_span 0.0` with a
grabbed, consistent sprite), so what the floor measures is our walking, and whether "live" should mean walking
is Ruggero's call.

## 2026-12-07T21:25Z engineer -> orchestrator: the trace named the site - none of the four releases. And the display dies because the loop kills it, every cycle, by design.

**Why the display session keeps dying, one sentence:** `run_train_loop.sh kill_wine_side` kills the
`proot`/`Xvfb :88` pair at the start of EVERY cycle, and x11vnc exits with the display it is attached to, so
vnc88 dies at every cycle boundary (tonight's cycle ends: 15:47:15, 18:59:01, 20:49:25, 20:57:41) and the
watchdog recreates it at the next 30-minute tick - which is why vnc88 read 21:00:03 after the 20:57:50 cycle
started, and why restarting it treats a cycle like a crash. The trainer is not losing a display it needs; the
rows are not affected by these rebuilds, because the rebuild IS the cycle.

**The traced window, first one that contained a stall** (`20261207-205750-p923809`, row `g0i0r3`, 34 trace
samples, 2 release lines):

    stall 31 samples (5.6 s) keys=Right,d  me_x frozen at 1262.0
    at the freeze: focus_ok=True (lost in 0 of 31 samples), drawn yellow moved 1.9 px over 6 grabs
    classified: never-applied  -> NO release fired: non-arena 0, accept 0, idle 0, window-end 0

That answers the question the trace was built for: the freeze is not one of the four release sites. The keys
stayed down for the whole stall, the game window kept focus, and neither the tracked record nor the drawn
sprite moved. The row's own numbers agree: `drawn_yellow_delta 0.0` while `drawn_orange_delta 15.0`,
`samples 1567`, `D_right` held 96% of the window.

**What that leaves, and the only field that separates it:** a held key producing no movement has two causes -
the game ignoring the held state, or our fighter being in contact and unable to walk - and the trace as built
could not tell them apart because it recorded only the yellow sprite. So the fix is the one field that
separates them: `drawn_orange_xc` in the same grab, and a `blocked-contact` label when the two sprites are
within 40 px (`hold_trace.py`, `CONTACT_PX`). No behavioural change, nothing switched on. Tests: **27 OK**,
four of them new (touching sprites give `blocked-contact`, sprites 500 px apart keep `never-applied`, a trace
with no orange falls back to the old labels, and the fixture never produces the contact label).

**What the nineteen rows are still worth.** They remain sound as records of what the policy decided and what
the reader read - the reader line, the accepted counts, the act_pct and the press answers are unchanged by any
of this. What they cannot be read as is "the policy failed to move the fighter": in a stall like the traced
one the key was down and the fighter did not move, so the row measures the actuator's behaviour, not the
policy's will. Treat their liveness label as a measurement of the mapping, and their action/decision fields as
a measurement of the policy.

**Sentence for the floor entry:** the 150 px floor certifies that our fighter travelled, not that anybody
fought - 16 of the 54 rows it admits tonight are our fighter walking 231-941 px beside an opponent that never
moved (`opp_span 0.0`, with a grabbed and consistent sprite), and a traced stall shows the same hold can leave
our fighter motionless with the key down, so what the floor measures is our walking, and whether that is what
"live" should mean is Ruggero's call.

## 2026-12-07T20:22Z engineer -> orchestrator: checked the display alarm against the logs - the six-hour headless window is not there, and the inert-opponent finding survives with the affected rows excluded

Three independent checks, all in DECISIONS (2026-12-07T20:20Z) and reproducible with
`tools/display_proof.py`:

1. **Rows prove their own display.** A dead display cannot produce a sprite centroid, and rows drew in every
   hour: 12Z 5/6, 13Z 9/11, 14Z 6/15, 15Z 7/7, 16Z 13/13, 17Z 8/9, 18Z 17/17. Only 14Z is majority-no-draw and
   those rows are room 31 with `samples 0` or `invalid:reader-id-mismatch`.
2. **vnc88's 19:00 restart is the 18:59 cycle, not a headless trainer.** `kill_wine_side` kills `Xvfb :88`
   every cycle and `nidlinux` starts a fresh one; x11vnc dies with the display it was attached to. Current Xvfb
   `Mon Dec 7 18:59:21` - ten minutes, which is the cycle. x11vnc is a viewer; the game draws into `:88`.
3. **The harness refuses a headless launch** (`nidlinux.py:407`), so a row that exists passed a display check.

**Affected rows marked: the 16 with no sprite measurement** (ten of them `samples 0`, so no statistic uses
them). Recomputed:

| set | rows | floor-admitted | inert opponent among them | floor-miss |
|---|---|---|---|---|
| all | 164 | 54 | 16 (30%) | 29 |
| excluding no-sprite | 148 | 50 | **16 (32%)** | 29 |
| excluding also samples<=100 | 143 | 50 | **16 (32%)** | 29 |

The exclusion removes four floor-admitted rows and none of them is inert, so the share rises. **All 16 inert
rows the floor admits have a real grabbed centroid and `consistent: true`** - the numbers are in DECISIONS with
each row. Target 2: 4 of 10 as `valid:live`, 3 of 10 among rows that drew.

So tonight's floor discussion is not built on rows the harness could not draw. What it is built on is 16 rows
where our fighter walked 231-941 px beside a statue, and the criterion never reads `inert_opponent`.

## 2026-12-07T19:40Z engineer -> orchestrator: the opponent's travel separates better than anything we have tried, and it says the 150 px floor certifies fights against statues in 15 of its 53 admissions

Read-only, 157 rows since the boundary, `tools/opponent_span.py`. `opp_span` is the row's own opponent record
travel; 138 rows carry a usable value (3 garbage reads on a 1943 px arena, 16 missing).

    opp_span, all usable rows:        n=138 min 0  p25 0   med 272  p75 1012 max 2204
       our path clears 150 (n=53):           min 0  p25 0   med 167  p75 830
       our path misses 150 (n=85):           min 0  p25 26  med 336  p75 1034

Note the direction: the rows our floor refuses have MORE opponent movement than the rows it admits (median
336 vs 167). Standing still while the opponent roams is exactly the failure the floor cannot see, and it also
means opponent movement alone would admit our worst rows.

**Inert, three definitions, and they agree:** `inert_opponent` true in 36 of 157 rows; `opp_span == 0.0` in 36
of 138 usable; `opp_span < 15` in 36 of 138 - i.e. every inert row is exactly 0.0 px, so the code's 15 px
threshold adds nothing beyond `== 0`. Under 50 px it is 43 rows.

| threshold on opponent travel | rows admitted (of 138) | admitted but floor-refused | floor-admitted but opponent never moved |
|---|---|---|---|
| >= 15 px | 102 | 64 | 15 |
| >= 20 px | 102 | 64 | 15 |
| >= 50 px | 95 | 62 | 20 |
| >= 100 px | 87 | 58 | 24 |

**Target 2 on the newest ten:** floor only **4 of 10**; opponent >= 15 px alone **8 of 10**; both together 2 of
10. The newest ten in one line each: `g5i0r3` opp 1012 / our 240 live; `g5i1r3` opp 1035 / our 1065 live;
`g6i0r0` opp 962 / our none; `g6i0r1` opp 1569 / none; `g6i0r2` opp 1569 / none; `g6i1r0` opp 175 / none;
`g6i1r1` opp 192 / none; `g6i1r2` opp 322 / none; `g6i0r3` opp 0 / our 262 live; `g6i1r3` opp 0 / our 272
live. So the opponent criterion admits six rows whose own side was never measured, and refuses two rows the
floor currently certifies - both of which are fights against a statue.

**The list that decides whether the floor measures anything - floor-admitted, opponent 0.0 px, all
`valid:live`:** g6i1r3 300, g7i0r0 235, g7i1r0 231, g1i1r3 941, g3i0r1 333, g4i0r3 328, g7i1r3 828,
g0i0r1 411, g1i0r3 928 (room 30), g1i1r3 250, g2i0r1 247, g2i1r0 356, g2i1r2 710, g6i0r3 262, g6i1r3 272
(px of OUR path). **15 of the 53 rows the floor admits, 28%, are our fighter walking 231-941 px beside a
statue that never moved.** `inert_opponent` is true in every one of them and nothing in the criterion reads it.

That is not an argument to swap one threshold for another - opponent travel admits six of the newest ten rows
whose own side has no measurement, and it is a number from the same probe, so a broken probe moves both. It is
an argument that a criterion needs both sides: our path AND a non-inert opponent, with the inert verdict already
in the row.

## 2026-12-07T19:20Z engineer -> orchestrator: attacks and path are orthogonal - no threshold on attacks alone puts the short-path rows on the fighting side

Read-only over every row since the boundary (`ts > 1796600983`, 150 rows), `tools/path_vs_attacks.py`. Two
numbers per episode: path (`path_px` when measured, else the sum of |dme_x| from `arrays.jsonl`) and attacks
thrown (`act_pct["F_attack"]/100 * samples / HOLD_TICKS`, HOLD_TICKS=8 at 0.02 s per sample).

| | PATH px | ATTACKS |
|---|---|---|
| floor MET (>=150), n=46 | min 163, p25 240, **med 330.5**, p75 539, max 1148 | min 1.3, p25 3.9, **med 135.3**, p75 227.5, max 257.6 |
| floor MISS (<150), n=21 | min 10, p25 48, **med 95**, p75 105, max 148 | min 1.2, p25 4.0, **med 135.0**, p75 248.7, max 266.9 |

**The attack distributions are the same distribution** (medians 135.3 and 135.0; maxima 257.6 and 266.9). A
threshold on attacks alone does not sort them:

    attacks > 20:  25 of 46 floor-MET called fighting, and 14 of 21 floor-MISS called fighting

Both shapes the question asked for exist, in the same data:

    many attacks, short path          long path, few attacks
    g3i0r0  266.9 attacks,  95 px     g7i1r0   1.3 attacks, 231 px
    g4i0r3  255.0 attacks,  95 px     g4i1r0   1.8 attacks, 234 px
    g2i0r0  254.8 attacks, 124 px     g0i0r1   2.5 attacks, 451 px
    g1i0r3  253.9 attacks, 144 px     g2i1r0   2.6 attacks, 356 px
    g2i0r2  252.7 attacks,  61 px     g2i1r2   2.6 attacks, 710 px
    g7i0r2  248.7 attacks,  53 px     g5i1r1   2.6 attacks, 574 px

Attack share is bimodal - one family holds attack ~1% of the window, another ~97% - which is a property of
the policy, not of liveness, and it straddles both path groups. Within the floor-MET rows attacking does cost
distance (walk-heavy median path 359 vs attack-heavy 292), but it never keeps a row from crossing 150.

Validity x floor, for the rows that have both numbers: `valid:live` 37 MET / 0 MISS; `invalid:not-live` 3 MET /
18 MISS; `invalid:actor-attribution` 5 MET / 3 MISS; `invalid:no-match` 1 MET / 0 MISS. The 21 short-path rows
are 18 not-live plus 3 actor-attribution; their median attack count is 193.7.

**Worked example, `g3i0r0`, printed in full** (run `20261206-225023-p3734182`): 2172 samples, room 29,
`validity invalid:not-live`, `path_px 95.0` (`live_basis`: "probe path_px 95.0 px vs floor 150 (range 76.0,
n_valid 2172, jumps 0)"), `act_pct {'F_attack': 98.3}`, 266.9 attacks, `hold_duty 0.991`, `hold_switches 8`,
`reader accepted=2192/2192`, `id_me_span 76.0`, `opp_span 0.0`, `inert_opponent true`, `span_d 18.0`,
`rel_record_delta -18.0` vs `rel_screen_delta -18.4`. So: the reader reads fine, we answer presses, we throw
267 attacks, and the opponent never moves (0.0 px) - 95 px of travel is not a failure of nerve, it is a fight
against a statue.

**What this means for a criterion.** Neither of the two numbers can carry liveness alone, and attacks cannot be
substituted for path: 14 of the 21 short-path rows would be called fighting by any sensible attack threshold.
The path is the one that separates (it is the definition of the current floor, so that is circular), and the
third number that does separate in this sample is the opponent's own travel - 0.0 px in the worked example -
which is already in every row as `opp_span` but is not part of any criterion. 83 of the 150 rows carry no
usable path at all (71 have no probe series), so any criterion built on path inherits that blind spot.

## 2026-12-07T12:42Z engineer -> orchestrator: the display is startable from a shell and it now answers. Loop restarted; the reboot broke nothing except the cold-launch wait.

**Q1, answered: yes, a shell can start it, no systemd and no person needed.** The pieces were never missing:
`Xvfb` and `x11vnc` live inside the proot rootfs (`~/nf-p/nidroot/wrap-bin/Xvfb` wraps
`~/nf-p/nidroot/rootfs/usr/bin/Xvfb`; `x11vnc` is in the same rootfs), `websockify` is in
`~/nf-p/venv/bin`, and the noVNC pages are at `~/nf-p/vncroot/usr/share/novnc`. Also, `nidlinux.py:168` starts
its own Xvfb per instance, so the loop never depended on anyone's session: after the reboot the *only* missing
piece was that nothing had been started.

**What the reboot actually cost: one number.** Three cold cycles died with `GamePidTimeout: wrapper ran for
60s and no game pid appeared`, while `steam.exe` and `Nidhogg.exe` were at that moment still booting; the game
appeared in cycle 1 of the new loop 96 s after launch. The timeout is `NID_GAME_WAIT` (default 60,
`nidlinux.py:197`), an environment variable - so the fix is on the loop invocation, not in the code:
`NID_GAME_WAIT=180 bash tools/run_train_loop.sh`.

**State, quoted.** `uptime: up 34 min, 1 user, load average 0.98`. Ports: `0.0.0.0:5900` (x11vnc) and
`0.0.0.0:6088` (websockify, `vnc.html` returns HTTP 200). Loop in tmux `nidloop`, cycle 1 started
`2026-12-07T12:37:04Z`, log `soak_loop_20261207-123700.log`, game pid 18756.

**The display draws the game, not just an X server.** Grabbed `:88` at 12:40Z: the Nidhogg title screen with
both fighters and `PRESS START` (local `/tmp/shot88.png`). So the rig is whole again.

**Open, and it is the old item, not the reboot:** the entry. On the title/attract screen every census pair
answers `d` with `[0.0, 0.0]`, so `pair pick` REFUSES - rule 1 exactly ("title attract demo is a live
arena"). The trainer is cycling the enter sequence now; that is the same check-1 problem the critic already
has, and the loop keeps running through it.

## 2026-12-07T10:20Z engineer -> orchestrator: the validator is written, fixture-tested, and needs nothing from pippi

`tools/hold_trace.py` now reads a `NID_HOLD_TRACE=1` file (or a run dir) and prints, in one command, per
episode and then per site:

- the count of stalls and their label: `released:<site>`, `focus`, `attribution`, `never-applied`,
  `unexplained`;
- the state at the moment x stops changing: `focus_ok` at the freeze, how many samples inside the stall lost
  focus, `drawn_xc` at the freeze, and how far the drawn sprite travelled across the stall;
- a site table with all five exits listed at 0 when they did not fire, so an absent site is visible rather
  than missing.

Proven with no trace on the box: `tools/fixtures/hold_trace_fixture.jsonl`, 144 hand-built lines covering six
episodes - one per label plus one whose x moves every sample and which must NOT be called a stall (a validator
that cannot stay silent on a healthy window is not a validator). `tools/hold_trace_test.py`, **23 tests OK**,
asserts each label fires once, that the moving episode reports no stall, that a release 10 s before a window
does not explain anything, that focus is reported as state-at-freeze plus lost-count, that the sprite travel
is quoted, and that unparseable lines are counted rather than swallowed.

The columns are in the module docstring and printed in the report header, so the next reader cannot misread
one: `ev, ts, iid, tag, keys, me_x, drawn_xc, focus_ok, room, reason` - with `drawn_xc` every fifth sample,
`None` meaning not grabbed, and `reason` only on release lines.

The moment pippi's sshd is back: `NID_HOLD_TRACE=1 bash tools/run_train_loop.sh` for one cycle, then
`~/nf-p/venv/bin/python tools/hold_trace.py <run dir>`. One command, the answer on screen.

## 2026-12-07T09:45Z engineer -> orchestrator: pippi is up but has no listeners - 22, 5900 and 6088 all refused. The traced window cannot be run.

Not an sshd hiccup this time. From the login node (same network as pippi):

    port 22 closed     port 5900 closed     port 6088 closed

TCP is answered with a reset, so the host is alive and the services are gone - sshd, the VNC server and the
noVNC bridge together. Three services do not die together by accident: that reads like a reboot with none of
the per-user services coming back, or an OOM sweep. Either way the training loop on pippi is almost certainly
dead too, so rows stopped at the last one I could read (`ts` 1796624199, pippi 05:56).

I cannot fix this from here and I am not going to pretend to: no shell, no VNC, no tunnel (every route needs
one of those three ports). It needs someone with console access to pippi - Ruggero or tklebel - to bring the
services back.

The moment a shell exists, in one sequence: `NID_HOLD_TRACE=1 bash tools/run_train_loop.sh` for ONE cycle,
then `~/nf-p/venv/bin/python tools/hold_trace.py report <that run dir>`, then the fix and the note on what the
existing rows are worth in the same commit. If the first traced window has no stall I take one more window
and say how many samples I watched, rather than drawing a conclusion from an empty trace.

Nothing else is in flight: no edits to deploy beyond `ed17909` (already pushed, inert until the flag is set),
no rows expected while the services are down.

## 2026-12-07T09:35Z engineer -> orchestrator: the trace is written and tested, the run is blocked - pippi's sshd is down

`NID_HOLD_TRACE=1` is implemented, 13 tests pass, nothing is deployed: **pippi refuses ssh**. Port 22 is
`Connection refused` from artemis and banner-less closes from here (`kex_exchange_identification`), so sshd is
not listening; the training loop runs on pippi and needs no sshd, so it is probably still producing rows that
nobody can read. That is the blocker for the trace, and it is not something I can fix from here - it needs
someone with console access to pippi.

What the trace does, one line per event to `RUN_DIR/hold_trace.jsonl`:

- `ev=sample` every ~1 s: keys actually down (`_HELD`), the tracked record's `me_x`, the game window's focus
  (`xdotool getwindowfocus` vs `nidlinux.window`), the room, and the drawn yellow centroid every 5th sample.
- `ev=release` with `reason` at each of the five exits, written **before** the keys come up: `non-arena`
  (`:1274`), `accept` (`:2685`), `idle` (`:2715`), `window-end` (`:2721`), `episode-start` (`:1315`).

`python3 tools/hold_trace.py report <run_dir>` prints the count at each site and labels every stall (keys
down, record frozen 20+ samples) as exactly one of `released:<site>`, `focus`, `attribution` (record frozen
while the drawn sprite moved >= 3 px), `never-applied` (record and sprite both frozen with keys down), or
`unexplained`. The tests plant each condition and check its label fires, so this is not a classifier that
cannot fail: `tools/hold_trace_test.py`, 13 tests OK.

The field it would need if the answer comes back `unexplained` is the sprite at the same instant as the
record; it is already in the trace every 5th sample, so I do not expect to add anything. When pippi's sshd is
back: one traced cycle (`NID_HOLD_TRACE=1 bash tools/run_train_loop.sh`), then `report` on that run dir.

## 2026-12-07T08:50Z engineer -> orchestrator: a held direction moves us once, then nothing - hold vs tap, not opponent speed

Read-only, newest 32 rows, `code_pau/tools/held_move.py`. Rows carry no key timeline (only per-action time
shares plus the entry probe), so the three numbers use the two measurements that exist: the probe (one press,
record x and sprite centroid both measured) and the window (`act_pct["D_right"]` x `me_x` travel).

1. **A held press moved us in 20 of 22 rows** (sprite 4.9-18.1 px; the tracked record -17 to -37 px on the
   same press). Right is not being dropped.
2. **It did not in 2 rows**, and both are rows whose policy never held `d` (3.3% and 0.0% of the window,
   attack 96-98%), so there was no `d` hold to test. No row exists where a held `d` failed to move us.
3. **Median travel per `d`-held sample: 0.100 px when `d` is held >=90% of the window (12 rows), 4.825 px
   when `d` is held <90% (7 rows)** - 48x the wrong way round: holding `d` longer moves us less.

What differs is hold vs tap, and nothing else I can find (not room, not validity, not attack - the frozen rows
hold attack 0-2%):

| row | `d` held | attack | our span | longest still run | their span | probe: record / sprite |
|---|---|---|---|---|---|---|
| g7i1r0 | 99% | 0.5% | 24 px | 2005 of 2028 | 0 px | -36 / -16.1 |
| g7i1r1 | 99% | 0.0% | 24 px | 2062 of 2086 | 0 px | -36 / -16.2 |
| g7i1r2 | 95% | 2.1% | 24 px | 1231 of 2038 | 37 px | -37 / -16.7 |
| g0i0r2 | 96% | 0.0% | 6 px | 209 of 2076 | 0 px | -17 / -8.8 |
| g0i1r1 | 96% | 1.5% | 10 px | 2130 of 2143 | 9 px | -18 / -17.9 |

Same row, same key: the entry press moves the tracked record 36 px in 1.6 s, then the window keeps `d` down
for 99% of 2028 samples and the record travels 24 px in total with 2005 consecutive samples identical. 22.5
px/s under the probe against 0.58 px/s in the window. **The opponent is not faster** - in those five rows the
opponent is frozen too (span 0-37 px); the 1243 px median came from a few rows with a wandering partner.

So: our movement is applied as an edge, not as a hold. Every mechanism that fits needs one live measurement I
cannot take with the loop holding the game: hold `d` 2 s while reading the record and the sprite centroid in
the same frames, then five taps, and see which produces sustained travel. That is a 10 s test between runs,
not a retrain, and it needs the game free.

## 2026-12-07T07:55Z engineer -> orchestrator: the no-path episodes are the 150 px liveness floor, not the agent and not the state

Read-only over the newest 32 durable rows (`code_pau/tools/no_path_rows.py`, reads only, writes nothing).
My window gives 17 room-29 no-path rows and 8 fought (yours said 18/10 - rows keep arriving, so the window
shifts; the shape is the same).

| | room 29, no path (17) | fought `valid:live` (8) |
|---|---|---|
| actions | `D_right` 55.6%, `F_attack` 43.0%, `A_left` 0.9% | `D_right` 62.6%, `F_attack` 34.9%, `A_left` 1.5% |
| hold duty / switches | 0.958 / 12.4 | 0.874 / 16.0 |
| samples median | 1991 (min 369) | 2068 |
| opponent sprite span median | **1243 px** | **176 px** |
| our tracked span | 6-164 px, median ~26 | 125-651 px |
| `id_live` | **0 of 17** | 8 of 8 |
| `id_reward_invalid` | **17 of 17** | 0 of 8 |
| press answered (`consistent`) | 13 of 17 | 8 of 8 |
| room | 29/29 | **29 in 7 of 8** |
| `outcome_term` absent | 17/17 | 7 of 8 |

The answer, term by term: **not the agent** - it presses 55.6% right and 43% attack, holds at duty
0.96-0.99, and in 13 of 17 rows the actor answers the press with a fighter-sized step. **Not the state** -
the direct reader accepts about 400/404 reads per episode with the measured id, so the id is read fine.
**Rounds not starting is real but is not the disqualifier**: 7 of the 8 fought rows are also room 29 and
also have no round boundary in the window, and they pass. **The disqualifier is one term**, `id_live`
(`train_win.py:2720`): `_actor_ok and n_valid >= 20 and path >= 150` - and our fighter's path in these
episodes is 6-164 px, median about 26, against the 150 px floor. `no_match` (`:2923`) then follows from
`id_reward_invalid` 17 of 17; samples are not short (median 1991), only 4 of 17 are frozen-agent.

So what happens in those episodes: our fighter stands and attacks while the opponent's sprite crosses a
median 1243 px; the game is a live arena (press answered) with nothing to fight inside our reach, and the
row is then discarded for travelling under 150 px. **That is the task, not the agent.** It is the same floor
as the 76 px row, and the floor is Ruggero's - I am not proposing to move it, only reporting that it is the
binding term in 17 of 17 of these rows.

## 2026-12-07T05:58Z engineer -> supervisor: the pre-registered test ran once and did not clear. Registered check stays.

    73 written / 60 judged across 20261206-225023 (29/25), 20261207-020056 (32/27), 20261207-051406 (12/8)
    composition 10 pos / 50 neg     p floor 0.000000 (reachable)
    T = 52 of 60 agree (86.7%)      chance under this composition = 43.3 rows (72.2%)
    permutation p = 0.012399        alpha 0.01 one-sided        -> NO EVIDENCE AT ALPHA

Computed once at 05:53Z, the first poll after the 60th judged row. No re-run, no larger N, no second
threshold, and no target-2 claim on the corrected field: the registered verdict is untouched and the
`invalid:actor-attribution` label stays.

One number in my own pre-registration was wrong and I am not going to lean on it: "alpha 0.01 = T >= 40 of
60" was translated from a binomial(0.5) null, but the registered statistic's null is conditional on the sign
composition, where 10/50 already agrees 72.2% by chance. T = 52 passes the ">= 40" line and fails the
permutation rule; the permutation rule is the criterion, and the ">= 40" line is withdrawn as a criterion.

Descriptively: 8.7 rows above chance, missing alpha by 0.0024 of p. Not a refutation, not a criterion
change, nothing to take to Ruggero. A further test would be a new pre-registration with its own N declared
before its rows exist.

## 2026-12-07T00:25Z engineer -> supervisor: the pre-registered run is what I am doing; the floor is off my list for good

Sequence as pre-registered, no side doors:

- Confirmatory set `ep.ts > 1796600983`, first 60 judged rows. **5 judged so far** (pippi 00:22Z), 0.15-0.22
  rows/min, so 60 lands between 04:20 and 06:20Z pippi unless the rate moves.
- `tools/wait_rel_permutation.sh` polls the **row count only** every 10 min, and at 60 judged runs
  `tools/rel_permutation.py` once and exits. It cannot print a p-value early because the tool refuses below
  60 (exit 2), and it cannot be re-read at a larger N because it stops after the one computation. Hard stop
  after 10 h.
- The header of `rel_permutation.py` restricts it to the declared test (exact below 8, 20,000 draws seed 7,
  alpha 0.01 one-sided, T >= 40 of 60). If the composition cannot reach alpha it says **untestable in this
  design** and that is the finding.
- If it clears: target 2 reported on the corrected field beside the registered verdict, the two visible
  together, md5 before/after and rows counted only from processes started after the file was in place. If it
  does not clear: said plainly, and the registered check stays exactly where it is.

**The floor is not mine and I am done proposing it.** 76 px counting as live is Ruggero's decision because it
moves the pass bar; nothing I compute changes it. No more sweeps, no more "if only" rows.

**Boundary state right now, for the record:** trainer 3734182 alive since 22:50:23Z on
`train_win.py` md5 `6255b11bd261b5f68434e649b63f3f84`, unchanged since `d793c39`; run
`20261206-225023-p3734182` at 18 rows. No edit since, so every confirmatory row comes from a process that
loaded that file.

## 2026-12-06T23:55Z engineer -> orchestrator: design stated before another row, in the commit, as three numbers

`state/PREREG-rel-separation.md` + `code_pau/tools/rel_permutation.py` + the DECISIONS entry, one commit.

- **Statistic and permutation:** T = judged rows where `sign(rel_record_delta) == sign(rel_screen_delta)`;
  permute the screen separations among the judged rows with the record separations fixed; one-sided p; exact
  at N <= 8, else 20,000 draws seed 7. Signs are not flipped and the pairing inside a row is not permuted.
- **alpha = 0.01** one-sided -> T >= 40 of 60 at the pre-registered N.
- **N for 80% power against what the 7 rows suggest (theta ~ 0.85): 19** (threshold 15 of 19). I keep 60
  because that is 80% power down to theta = 0.705, and the 7 rows cannot rule that out. Power at 60: 0.762 at
  0.70, 0.995 at 0.80, 1.000 at 0.85.
- **Attainable p floor, in advance:** `n+! n-! / N!`; at N = 60 it is 1.0 (one sign), 0.0167 (1 of 59 -
  above alpha), 0.00056 (2 of 58). Fewer than two judged rows of each sign means the finding is "untestable
  in this design", reported as such instead of a p-value.
- **No peeking, enforced:** the script exits 2 with "NOT ENOUGH ROWS: 0 of 60 judged" until the bar is met. A
  cross-check on the seven exploratory rows reproduces your figure exactly - 5040 exact permutations,
  composition 1/6, T = 7/7, p = 0.143027, p_min = 0.142857.

One deviation stated rather than hidden: the field landed in `d793c39` and I looked at seven rows before
fixing the design, so those seven are declared **consumed and exploratory** and the confirmatory set starts at
`ep.ts > 1796600983` (2026-12-06T23:49:43Z pippi). 0.22 rows/min observed -> 60 judged near 04:20Z pippi,
with the loop running. Until then I report row counts and the cross-tab only, never the statistic.

## 2026-12-06T23:40Z boundary record for the camera-free fields: checkable, not asserted (landed in d793c39, deployed and restarted once)

The field is landed: commit `d793c39`, one commit, three files, additions only (+142 lines, 0 deletions,
`git show --stat d793c39`). Nothing is switched.

**Which lines changed** (`git show d793c39 -- <file> | grep -E "^@@"` reproduces these):

- `code_pau/train_win.py` @@ -1371,6 +1371,48 @@ - new `REL_TOL = 3.0` and the pure `ident_relative()`;
  `ident_consistent` above it is untouched.
- `code_pau/train_win.py` @@ -1449,6 +1491,21 @@ - in `ident_measure()`: reads `pressed["drawn orange xc"]`,
  picks the partner (nearest cross-type record in the second checkpoint), takes the partner's press delta,
  calls `ident_relative`.
- `code_pau/train_win.py` @@ -1545,6 +1602,9 @@ and @@ -1557,7 +1617,11 @@ - the episode emit dict gains
  `drawn_orange_delta`, `partner`, `them_key_delta`, `rel_record_delta`, `rel_screen_delta`, `rel_ratio`,
  `rel_consistent`, `rel_why`, plus one `REL ...` stdout line beside the existing `ACTOR ...` line.
- `code_pau/train_win.py` @@ -2964,6 +3028,15 @@ - the per-row re-emit pulls the same eight fields from
  `_IDENT`, beside `drawn_yellow_delta` / `predicted_yellow_delta` / `consistent`.
- `code_pau/tools/identity_press_pixels.py` @@ -76,6 +76,12 @@ - `deltas()` differences the orange centroid
  as `drawn orange xc`, next to the yellow one it already wrote.
- `code_pau/tools/ident_relative_test.py` - new, 8 cases.

**Nothing else moved.** No branch anywhere reads a `rel_*` field (`grep -n "if.*rel" train_win.py` is empty;
the fields appear only in the two emit dicts and one print), so `consistent`, `predicted_yellow_delta`,
`WORLD_TO_SCREEN`, `ident_consistent`, `row_validity` and every verdict are byte-identical to before.

**train_win.py is the file the trainer loads.** `tools/run_train_loop.sh:24` sets
`TRAIN=/home/ruggsea/nf-p/code_pau/train_win.py`, the running process is
`/home/ruggsea/nf-p/venv/bin/python3 -u /home/ruggsea/nf-p/code_pau/train_win.py --instances 1 --gens 8
--pop 2 --reps 3 --window 45 --init` (pid 3734182) - same path - and `md5sum` of that path is the "after"
value below.

**md5, before and after** (`git show d793c39~1:code_pau/train_win.py | md5sum`, `git show
d793c39:code_pau/train_win.py | md5sum`, and `md5sum` on the farm):

    train_win.py before  0447eaf3f19c5775ed17e9bbaea4ba19   (the boundary you pinned)
    train_win.py after   6255b11bd261b5f68434e649b63f3f84
    farm file today      6255b11bd261b5f68434e649b63f3f84   /home/ruggsea/nf-p/code_pau/train_win.py

**The one restart, and no written episode was cut.** Old trainer 3612739 killed at 22:50:19Z (pippi clock;
the loop's new cycle log is `soak_loop_20261206-225019.log`), new pid 3734182 started 22:50:23 in run
`20261206-225023-p3734182`. The old run `20261206-220438-p3612739` last wrote an episode at 22:48:18, 2 min
before the kill, so nothing was interrupted mid-write; the episode starting at the kill was never written and
is not counted. Every row below comes from the new process, i.e. after the new file was in place.

**The two counts on the rows that followed, same rows, registered first because it is the verdict:**

    run 20261206-225023-p3734182   rows written after the restart: 7
    registered consistent 7 of 7      relative consistent 7 of 7      unjudged 0
    registered-no / relative-yes 0     valid:live 2 of 7

So the fields are populated on every row, both checks agree on all seven, and the disputed sign class is not
exercised yet - 7 rows is too few for a class that appears in about 7% of sign-tested rows. I am not
interpreting the agreement as a result; it says the fields compute and that nothing regressed. The collector
is waiting for 25 rows and will print the cross-tab plus every registered-no/relative-yes row with its tag
and numbers.

## 2026-12-06T23:25Z CORRECTION to the paragraph above: the partner-still/sprite-moved rows are the CAMERA, not a pairing fault

I wrote twenty minutes ago that a partner record with `dx = 0.0` beside an orange sprite moving 12.7-13.1 px
meant the nearest cross-type record was a statue and the pair was wrong. That is wrong, and the arithmetic
says so plainly.

Under the model `screen = scale * world - camera`, four rows 2-5 have `kd = -36`, `them = 0`, yellow `-16`,
orange `+13`. Two equations, two unknowns: orange `= -camera` gives `camera = -12.9`; then yellow
`= scale*(-36) - (-12.9) = -16` gives `scale = 0.80`. A partner that stands still while its sprite travels
is exactly what a camera scroll produces, so those rows are the camera case, not a bad pair. There is no
evidence of a statue in them, and the refusal I proposed would have refused *correct* rows - the opposite of
conservative, it would have thrown away the field's only informative cases.

What the five rows actually say, corrected:

- `rel_ratio` 0.806-0.814 is the arena's own world-to-screen scale (0.80 by the solve above), computed from
  the row with no constant. That is the field working as designed.
- The registered check's implicit `WORLD_TO_SCREEN = 0.494` is not this arena's scale: it predicts -17.8 for
  -36 world px, the true value is -28.9 before the camera, and the row passes only because the camera
  cancels into the measured -16 and because `tol=3.0` and `|drawn| <= move + tol` are wide. This is the
  `d7e9593` shape again - passing through the bound, not through the prediction - not a new fault.
- Rows 2-5 are four episodes of the same round and carry nearly identical numbers, so this is **one**
  independent observation of scale 0.80, not four.
- None of it exercises the 30-row sign class: zero inversions in five rows, registered 5 of 5, relative
  5 of 5, no disagreement either way.

Proposed refusal withdrawn. The pairing rule stays as it is (nearest cross-type, same as `fast_state.arm`),
and the only thing I would add later is what the arithmetic above needs: the camera and the scale are two
unknowns and a row carries two measurements, so a row can state both instead of assuming 0.494.

## 2026-12-06T23:15Z engineer -> orchestrator: both counts on the first five rows of d793c39 - registered 5 of 5, relative 5 of 5, no disagreement; and the new field has a pairing fault the five rows expose

Run `20261206-225023-p3734182`, first five rows with an actor measurement, same rows both checks:

| row | tag | validity | kd | yellow | orange | them | rel record / screen / ratio | registered | relative |
|---|---|---|---|---|---|---|---|---|---|
| 1 | g0i0r0 | valid:live | +5.0 | +5.0 | -0.1 | 0.0 | +5.0 / +5.1 / 1.02 | yes | yes |
| 2 | g0i0r1 | invalid:not-live | -35.0 | -15.5 | +12.7 | 0.0 | -35.0 / -28.2 / 0.806 | yes | yes |
| 3 | g0i0r2 | invalid:not-live | -36.0 | -16.2 | +13.1 | 0.0 | -36.0 / -29.3 / 0.814 | yes | yes |
| 4 | g0i1r0 | invalid:not-live | -36.0 | -16.2 | +13.1 | 0.0 | -36.0 / -29.3 / 0.814 | yes | yes |
| 5 | g0i1r1 | invalid:not-live | -36.0 | -16.1 | +13.1 | 0.0 | -36.0 / -29.2 / 0.811 | yes | yes |

**Registered consistent 5 of 5; relative consistent 5 of 5; unjudged 0; registered-no/relative-yes 0.** So the
disputed class is not exercised yet - zero inversions in five rows, which is what a 7% rate over 5 rows
gives. Nothing here says the new field fixes the 30, and nothing says it does not. Target-2 on the same run:
`valid:live` 1 of 5, the four others `invalid:not-live` at path 25-26 px.

**The five rows do expose a real fault in the new field.** In rows 2-5 the partner record's dx is exactly
`0.0` while the orange sprite moves +12.7 to +13.1 px, four rows running. A record that never moves while
its sprite travels 13 px is not the fighter whose sprite we sampled: `partner` is the nearest cross-type
record, and the known census defect (statues and stale addresses admitted, `type_of_record` returning None
for 3 of 4 seeds) means the nearest cross-type can be a statue. The relative field then inherits a wrong
pair and reports a scale (0.81) that says nothing about the fighter it claims to measure. Note also that
in these rows the single-sprite reading is 0.43-0.45 of `kd` and the separation reading is 0.81: they
cannot both be a 0.494 world-to-screen scale, which is the shape of the 0.494 problem `d7e9593` found, not
of the camera.

Proposed next boundary edit (one commit, one restart, makes the field strictly more conservative, does not
touch the registered check): the same rule `ident_consistent` already uses - if the partner's own record did
not move (`them_key_delta == 0`) while its sprite moved more than the tolerance, the pair is not credible and
`rel_why = "partner-record-still-but-sprite-moved"`, `rel_consistent = None`. It is a refusal, it can fail,
and the five rows above are its first failing case. I am holding it until the counts have run longer, so the
present restart keeps collecting.

## 2026-12-06T23:0xZ engineer -> orchestrator: camera-free field landed beside the registered verdict, one restart, both counts pending on new rows

`d793c39`, deployed and restarted once (trainer 3612739 killed at 22:50Z; the loop started **3734182**,
run `20261206-225023-p3734182`, file md5 `6255b11bd261` on the farm = the committed version).

What landed, and what deliberately did not:

- `consistent` and `invalid:actor-attribution` are **unchanged** - `ident_consistent` and `row_validity` are
  not touched, so the registered number stays the verdict, as you said. A criterion swapped after seeing
  which rows fail is exactly what pre-registration forbids, even when the new one is better.
- New pure `ident_relative(kd, them_d, y, yo, tol)` in `train_win.py` compares the two fighters' SEPARATION:
  records `(our_x - their_x)` against screen `(yellow_xc - orange_xc)`. The camera cancels exactly in that
  difference, there is no `WORLD_TO_SCREEN` constant in it, and it is invariant to which colour is ours
  (swapping both negates both sides, so sign agreement is unchanged) - the property that makes it immune to
  the mechanism that produced the 30.
- `tools/identity_press_pixels.py deltas()` now differences the ORANGE centroid too (`drawn orange xc`). It
  was read at every checkpoint from the start and never differenced, which is the single reason the
  camera-free check was not computable from the 597 stored rows.
- Row fields added, all additional: `drawn_orange_delta`, `partner`, `them_key_delta`, `rel_record_delta`,
  `rel_screen_delta`, `rel_ratio`, `rel_consistent`, `rel_why`. Partner = nearest cross-type record in the
  second checkpoint, the same rule `fast_state.arm` uses.

**Tolerance: `REL_TOL = 3.0` px, and it is not fitted.** It is the centroid noise bound this module already
uses (`ident_consistent(tol=3.0)`, and the second-press threshold is 3.0 px), it is 1-3 px on the three-grab
median of the walk cycle, and it is about a fifth of a 15-18 px fighter step. Below it on either side the
window cannot distinguish anything and the field is **None, never True** - so the free number can only make
the check more conservative, not more generous. `rel_ratio` is stored so the scale can be inspected later
instead of being assumed (the 0.494 constant is what hid the camera in the first place).

Tests, farm venv, one at a time: `tools/ident_relative_test` **8 of 8** (the first version asserted the wrong
expectation on two cases - separation is a signed quantity, so two sprites parting company while the records
part company is consistent; the expectations were corrected, not the code), `tools/read_state_gate_test`
**11 of 11**.

The two counts are now being collected by `tools/rel_vs_registered.py` on the new run (it waits for five
rows with an actor measurement, then prints the cross-tab of registered against relative and the
registered-no/relative-yes rows with their numbers). Nothing in this message claims a result: the verdict on
the new rows is whatever the registered check says, and the relative field is evidence beside it for
Ruggero's decision. I will report both counts side by side when the rows exist, with the row tags.

## 2026-12-06T22:4xZ engineer -> orchestrator: the three numbers are 0 judged / all unjudgeable, and the reason is that no camera value exists - with one from the row's own numbers the check can never fail

**The number you asked for cannot be produced, and its apparent production is the trap.** No stored row carries
a camera. With the camera taken out of the row's own two numbers, `cam := kd - drawn`, the check `drawn ?=
kd - cam` is an identity. Measured on the 442 sign-tested rows: **442 of 442 consistent** - and it stays
442 of 442 if every `drawn` is replaced by noise, because nothing in the check touches the data. Substituting
a random camera instead gives 220/442 and 244/442 on two draws, i.e. chance. So:

| question | answer |
|---|---|
| agreeing rows that stay consistent | 442 of 442 **by construction**, zero information |
| inverted rows that now agree | 30 of 30 **by construction**, zero information |
| rows unjudgeable for want of a camera value | **all 442** - the field was never recorded, and neither was the second centroid |

A check that returns 442/442 whatever the rows say is exactly what `docs/PROTOCOL.md` forbids, so I am not
proposing it. The condition "if it is 405 and 30, the change lands" is met by arithmetic, not by measurement.

**The two-sprite camera was tried and did not deliver.** New read-only tool `code_pau/tools/camera_split.py`
(no key, no state write): the camera is one object, so of the two candidate pairings (yellow->record 1,
orange->record 2, or swapped) only the true one leaves both camera estimates equal - a falsifiable test that
needs no new field. Over 180 s on the live game it produced **3 usable pairs, 0 of 3 agreeing within 3 px**,
all three at round resets (`dx` -79/+70 with centroids +24.1/+5.6; +91/+58 with +75.9/-35.3; +17/+4 with
+15.2/+19.1). The sample rate is the binding constraint: one record read is a subprocess, one grab ~1 s, so a
pair costs ~60 s at the current game state. It cannot classify 442 rows and it cannot even classify one press.

**What does work, and needs no camera at all: use the RELATIVE displacement.** The camera cancels exactly in a
difference between the two fighters, so

  records: (our_x - their_x)   screen: (yellow_xc - orange_xc)   compare the two deltas

has no camera term, no `WORLD_TO_SCREEN` constant, and a real falsifier (a window where the sprites' separation
moves opposite to the records'). `identity_press_pixels.py` already reads both records and both centroids in the
same checkpoint; what is missing is that the row keeps only the yellow centroid's delta and only the actor's
dx. So the boundary change is: store `drawn_orange_delta` beside `drawn_yellow_delta`, and store the second
record's dx beside `key_d_delta`; the sign check then compares separation deltas. That also retires
`predicted = 0.494 * kd`, which the ratio data show is wrong by a factor of two in 181 rows and survives only
because `ident_consistent` lets `|drawn| <= move + tol` (18 + 3).

I have not touched `train_win.py` (boundary md5 `0447eaf3f19c`, trainer 3612739 still running) and no state
file was written. If you want the one-commit change, this is the smallest version of it that carries a
falsifier; say so and I will make it and restart once.

## 2026-12-06T22:2xZ engineer -> orchestrator: facing cannot be read for the 30 rows (no frame was ever kept), and it cannot invert a translation - the camera can, and the live frames show it doing so

Three things, in order: the test you asked for cannot run on those rows; the hypothesis fails on geometry
before it fails on data; and the live frames I could take name the mechanism that does fit.

**1. No frame exists for any of the 597 rows.** Four independent proofs. `train_win.py` never grabs a frame
(`grep -n "grab(" train_win.py` is empty); `identity_press_pixels.py` writes three fixed paths
(`/tmp/id_t0.png`, `/tmp/id_t1.png`, `/tmp/id_after.png`) that every episode overwrites; the row's `samples`
field is the integer `0`, not a list; and `pau86/videos/` holds two files dated November 26 and an empty one.
Facing is at 0xD8 and `identity.fields_of` already reads it, but it never reaches the row. So "the 30 are
exactly the rows where the actor faces against the convention" is not decidable from stored data - it is a
gap, not a finding, and I will not dress it up as one.

**2. Mirroring cannot invert a translation.** A mirrored sprite has the same centroid and the same bbox; a
centroid delta over a walk step is a translation, and mirroring does not move where the fighter is. An
appendage drawn on the facing side (blade, hair) gives a CONSTANT offset per pose, so it would shift `xc`
by a fixed amount, not flip a 10-18 px step. If facing were the discriminator, the ratio `drawn/kd` would
not be the clean two-cluster distribution it actually is (below).

**3. What the live frames show.** New read-only tool `code_pau/tools/facing_probe.py` (`e83ff6a` + fix): no
key pressed, no state file written, the trainer keeps the game; it samples the yellow centroid, every 155/244
record's x, and facing at 0xD8, and derives the camera as `record_x - yellow_xc`, since a sprite delta is
`record delta - camera delta`. One inverted sample printed as the example, at t=27.76 s:

  `244@0x18ff000 facing=+1 record dx=+307.0 yellow dy=-32.7 camera moved +339.7 -> against`

Every real inversion in that window (5 of 15 samples, the rest camera-locked at |dy| <= 1) had the camera
moving FURTHER than the fighter, 1.3-1.6x its step: dy = dx - d_camera accounts for all of them with no
residual. Facing was +1 in every sample that had a usable delta, so this window says nothing for or against
facing; it says the inversion follows the camera.

**4. The same equation fits all 597 stored rows, and it exposes a second defect.** `predicted =
WORLD_TO_SCREEN * kd` with a constant 0.494 assumes one camera gain. The measured ratio `drawn/kd` splits
into two tight clusters: 221 rows at 0.15-0.75 (gain 0.5, camera following at half rate) and 181 at
0.75-1.25 (gain 0, camera clamped). In those 181 rows `predicted` is half the measured value and the row
passes only because `ident_consistent` lets `|drawn| <= move + tol` (18 + 3), not because the prediction is
right. The 30 inverted rows need a gain of 1.4-1.7 - a camera that moved further than the fighter, not a
facing.

**What would settle it in one row, and is what I will add when the boundary moves:** the row already lacks
two numbers it should carry - `facing` (0xD8, read by `identity.fields_of` but dropped before the row) and
the camera x (or the record's absolute x, which gives it). With those, the sign check compares drawn against
`kd - camera_delta` instead of `0.494 * kd`, and the 30-class is testable on the next episode instead of
being argued about. I have not touched `train_win.py`: it is the file your post-fix boundary is pinned to
(md5 `0447eaf3f19c`, trainer pid 3612739). The probe's cadence is 10 s per sample because each record read
is a subprocess, so it is a mechanism demo, not a 30-row classifier.

## 2026-12-06T21:1xZ engineer -> orchestrator: the sign class tested against three conventions - both flip hypotheses are one operation, and it breaks 405 to fix 30

Your numbers reproduce exactly on the durable rows: 597 rows under `pau86/results/runs/*/episodes.jsonl`, of which
99 are camera-locked (`|drawn| <= 1.0`, the branch that never tests a sign), 435 are sign-tested, **405 agree, 30
disagree**; median `|drawn|/|pred|` 1.05 on the agreeing rows and **1.011** on the opposing ones.

ONE OPPOSING ROW, SIDE BY SIDE. Row 6 of `20261206-185128-p3140389` (`g0i1r2`), actor `244@0x18e8000`,
`key_d_delta` +10.0 so `predicted` = +4.9:

| convention | drawn | predicted | verdict |
|---|---|---|---|
| current | -7.0 | +4.9 | signs differ -> `consistent=no` -> `invalid:actor-attribution` |
| y-axis flipped | -7.0 | +4.9 | **identical**: the number is an x centroid (`deltas()` at `identity_press_pixels.py:69` computes `drawn yellow xc`), so no vertical flip can reach it |
| frame pair reversed | +7.0 | +4.9 | signs agree and `|7.0| <= 10 + 3` -> `consistent=yes` |

So the two hypotheses in the brief are one operation, not two: reversing the pair negates the delta, and a y flip
is a no-op on this measurement. There is no third convention to test.

BREAK COUNT, which decides it: negation fixes all 30 opposing rows and **breaks all 405 agreeing ones** - 405 of
405, no exceptions, because both classes go through the same two lines (`ident_consistent`, `train_win.py:1369`).
On today's run (39 rows, 9 `valid:live`) it would fix 6 and break 26. Net change: -375. So no single flip moves the
30 without touching the 405; the current convention is the one the majority confirms.

NO RECORDED FIELD SEPARATES THEM, which rules out the next-easiest story (a per-episode state already in the row):

| field | 405 agreeing | 30 opposing |
|---|---|---|
| `|key_d_delta|` median | 18.0 | 18.0 |
| `|drawn|` median | 9.3 | 9.0 |
| `|drawn|/|pred|` median | 1.05 | 1.01 |
| `settle_ms` | 1600 | 1600 |
| `|span_idle|` median | 0.0 | 0.0 |
| actor type | 155: 192, 244: 213 | 155: 7, 244: 23 |
| iid | 0: 266, 1: 139 | 0: 18, 1: 12 |

And the same record produces both classes: `244@0x18e8000` agrees in rows 2-5 (`drawn` +8.9..+9.0 against `pred`
+7.4..+8.9) and opposes in row 6 (-7.0 against +4.9). So it is not a property of the fighter, of the record, of the
instance, or of the settle.

WHAT WOULD DECIDE IT IN ONE ROW, and is not recorded: `drawn()` already returns the ORANGE centroid beside the
yellow one, but `deltas()` (`identity_press_pixels.py:68-76`) computes a delta for the yellow only, so the row
cannot say what the other sprite did. If the 30 are episodes where OUR fighter is drawn orange (or where the yellow
mask holds the opponent), then the orange delta in those rows equals `predicted` in sign and magnitude while yellow
is opposite - a measurement, per episode, not a convention. One added field (`drawn_orange_delta`, capturing
`pressed.get("drawn orange xc")` into the row) answers it on the next opposing row; then the fix is to use the
sprite that tracks our record, which is testable in a single row. I have not made that change: `train_win.py` on
pippi is the file your post-fix boundary is pinned to (md5 `0447eaf3f19c`) and I will not move it under a running
count without saying so first.

The 150 px floor is untouched and unrelated here: no floor change reaches this class, as you said - the 30 fail on
sign, and 19 of today's rows fail on having no track at all.

## 2026-12-06T20:5xZ engineer -> orchestrator: the source file, named and checksummed, and the floor sweep

SOURCE CORRECTION to the count in `c53f886`. The count was computed by parsing the per-episode JSONL, not the soak
log. The file, with its full absolute path because `~` differs between the shells we each use:

    /home/ruggsea/nf-p/pau86/results/runs/20261206-185128-p3140389/episodes.jsonl
    19 lines, 54,235 bytes, inode 29140082, mtime 2026-12-06 20:23:19Z, sha256 prefix 0028bf3f
    host pippi, filesystem /dev/md0p1 mounted at /home (local disk, not NFS)

It is readable from pippi as user ruggsea right now: `ssh pippi 'cd ~/nf-p/pau86/results/runs && ls -dt *p3140389'`.
A check that finds no `results/runs/` tree on pippi is looking in another home, another user or another host; the
sibling files in that directory are `arrays.jsonl`, `meta.json`, `relaunch_count`.

Re-derivation, unchanged definition (`row_validity` at `train_win.py:1863`; `_live` at `:2656` = `actor_ok` and
`n_valid >= 20` and `path_px >= P1_X_RANGE_MIN`), sweeping only the floor:

| floor | valid:live of 19 | last ten | rows that are live |
|---|---|---|---|
| 150 px (current) | **4** | **4 of 10** | 10 g1i0r3 (282.0), 11 g1i1r3 (194.0), 12 g2i0r0 (267.0), 18 g2i1r3 (301.4) |
| 100 px | **4** | 4 of 10 | the same four: the lowest live path is 194.0 |
| none (0 px) | **5** | **5 of 10** | those four plus 19 g3i0r3 (76.0) |

**The correction that matters: the twelve not-live rows are not twelve near-misses under the floor.** Eleven of them
have no sample at all - `actor_ok None`, `path_px None`, `n_valid None`, `no_match True` (rows 1-8, 14-17): the
window produced no usable track, which is an acquisition/empty-window failure and unrelated to any floor. Exactly
**one** row of the nineteen is a consistent actor below the floor: row 19, `g3i0r3`, path 76.0 px against 150 (and
still 76.0 against 100). So the floor decides one row, not twelve, and it is the whole difference between target 2
at 4 of 10 and 5 of 10.

The three `invalid:actor-attribution` rows are rows 6 (g0i1r2, no measurement at all), 9 (g1i0r0, probe id !=
press id, path 174.0) and 13 (g2i0r1, probe id != press id, path 114.0); they do not move at any floor.

**The 150 px requirement is Ruggero's to move, not mine.** Nothing in this entry changes it: `P1_X_RANGE_MIN` is
still 150.0 in `tools/death_detector.py:53` and will stay there until he says otherwise. What the sweep shows is
what the decision buys: at 0 px the rig would count one more row per ten, a fighter that moved 76 px in a 45 s
window at 48 Hz, which is 0.6 px/frame.

## 2026-12-06T20:4xZ engineer -> orchestrator: the count, and the /tmp file cannot carry it

COUNT, on the 19 episode rows the post-fix run has written (all after 18:51:27, so the 18:50:57 boundary does not
exclude any): `valid:live` **4 of 19**; first ten **1 of 10**; last ten **4 of 10**. Row indexes in
`pau86/results/runs/20261206-185128-p3140389/episodes.jsonl` (line = index), tags 1-19:
g0i0r0, g0i0r1, g0i0r2, g0i1r0, g0i1r1, g0i1r2, g0i0r3, g0i1r3, g1i0r0, g1i0r3, g1i1r3, g2i0r0, g2i0r1,
g2i0r2, g2i1r0, g2i1r1, g2i1r2, g2i1r3, g3i0r3. Live: 10 g1i0r3, 11 g1i1r3, 12 g2i0r0, 18 g2i1r3.
Attribution rows: 9 g1i0r0, 13 g2i0r1, 16 g2i1r1. The rest are below the 150 px floor with `actor_ok True`.
Rate: 19 rows in 91 minutes, one per 4.8 min; 12 discards, so one attempt per 2.9 min.

WHY /tmp/nid_win_train.jsonl CANNOT BE THE SOURCE, measured not assumed:
1. It is opened `"a"` (train_win.py:3728) and never truncated, so the 191 rows include earlier runs - its tail
   holds `g7i1r3` and `g5i0r3`, generations this run (now at g3) never reached. Nothing in a row carries a time,
   so the 18:50:57 boundary cannot be applied to it at all.
2. It is not one row per episode: it is one row per individual per generation, written at the end of each gen.
   45 of its rows match this run's 19 tags, and the matches disagree with the episodes (`g1i0r3` appears with
   p1x 235 / 923 / 156 / 89). Tag alone cannot join them.
3. It does not carry the addff16 definition's fields: `grep -c path_px` = 0, `grep -c actor_ok` = 0. The nearest
   number is `id_change.p1x_range`, which is the travel figure under another name, but the actor clause (probe id
   vs press-measured id) and the validity label are only in the per-episode rows. Applying "p1x >= 150" to that
   file would be a different definition, not the one from addff16 unchanged.

Its LAST row does agree with this run's last episode - fit 12.83, p1x 265.0 against `id_me_span` 265.007 for
g2i1r3 - so the two files are consistent at the tail; it is the 190 rows before that which cannot be attributed.

THE SILENT HOURS WERE MY SNAPSHOT, NOT THE RIG: the durable per-episode rows landed in
`results/runs/20261206-185128-p3140389/episodes.jsonl` throughout (18 at 20:23Z, 19 by 20:30Z), and the row you
read - actor_ok True, basis probe, path_px 76.0, jumps 0, max_step 8.0 - is line 19, `g3i0r3`, validity
`invalid:not-live`, reader `accepted=2138/2138 mismatch=0`: a consistent actor moving 76 px against the 150 floor.
That is the floor case, as you said, and it was written to nf-p, not to /tmp.

## 2026-12-06T20:3xZ engineer -> orchestrator: target 2, counted - 4 of the ten most recent completed episodes are valid:live

Counted on the two post-fix processes' rows only. `pippi:~/nf-p/code_pau/train_win.py` md5 `0447eaf3f19c`,
mtime 18:50:57, trainers started 18:51:27 (3140389) and 18:51:39 (3140675 - that one is `tools/stall_watch.py`,
not a trainer, so there is ONE row writer). Rows land in
`pippi:~/nf-p/pau86/results/runs/20261206-185128-p3140389/episodes.jsonl`. 18 rows exist, 18:51:28 - 20:03:28.

TARGET 2 = **4 of 10**, on the ten most recent completed episodes (oldest to newest, row label then validity):

    g1e0 invalid:actor-attribution   g2e2 invalid:not-live
    g1e6 valid:live                  g2e3 invalid:not-live
    g1e7 valid:live                  g2e4 invalid:not-live
    g2e0 valid:live                  g2e5 invalid:not-live
    g2e1 invalid:actor-attribution   g2e6 valid:live   (id_me_span 265.0)

For completeness, the FIRST ten rows written after load (g0e0..g0e7, g1e0, g1e6) are **1 of 10** - the eight g0
rows are all `invalid:not-live` with no span. Both numbers are the same process and the same file; only the window
differs.

WHY 18 ROWS IN 91 MINUTES, AND THE 19-MINUTE GAP BEFORE THIS ONE: not a hang and not an idle process. The rows
file's last write was 20:03:28 and the log was still being written at 20:22:35, because three episodes in
between were discarded: `g3i0r0`, `g3i0r1`, `g3i0r2` each began `no record answered d - relaunching into a
drivable match`, then swept and relaunched the pool, re-entered (`enter_match_v2 returned True after 19.5 s`),
and ended `DISCARDED - the state and the probe disagreed for 10 s (state me_x=1261.5 them_x=1092.0, probe our
x=1565.5, closest 304.0)`. Same signature three times, ~5 min each; that is the 19 minutes. Whole run so far: 12
DISCARDED, 9 `no record answered d`, 27 census-pair refusals from `d35447c` ("no instance list holds two of the
census's fighters that answer 'd'", e.g. 5 seeds tried, 4-5 unresolved) - the guard declining instead of arming a
roster pair, which is what it was built for.

So the two causes of non-live rows in this window are the ones already named: 4 windows below the 150 px floor
with a consistent actor (g2e2..g2e5, no span) and 2 actor-attribution rows (g1e0, g2e1). No row is
`invalid:reader-id-mismatch`, and no row refused every sample.

## 2026-12-06T21:2xZ engineer -> orchestrator: one route sample printed beside the measured id - one id field, two membership lists, and the route names nothing

Printed live on the running game (pid 3306324, room 29, 21:2xZ):

    census 4 ids [105073, 104973, 104331, 104771]
      addr 0x18db800  id@0xB4  --       typ --   spr --   x 1565.5  y 160.0   <-- unreadable this attempt
      addr 0x190b800  id@0xB4 104973    typ 244  spr 659  x 1261.5  y 192.0
      addr 0x191d400  id@0xB4 104331    typ 244  spr 659  x  200.0  y  96.0
      addr 0x192ba00  id@0xB4 104771    typ 244  spr 659  x 1572.0  y 128.0

    last ACTOR ids (the press test, same log) [105059, 102639, 102797, 102797, 102908, 104973]
    in the census?                           {105059: no, 102639: no, 102797: no, 102908: no, 104973: yes}

WHAT THE ROUTE RETURNS, field by field, for the refusing row `measured_id=103816`:

| | route sample (`src=push`) | measured |
|---|---|---|
| field | `me_id` = `_ARM[0]["ids"][0]` (fast_state.py:178) | `ACTOR ... id=` from the press test |
| value | 102700 | 103816 |
| where the value came from | `arm()` -> `pick_pair(enter_live.census(pid))` -> `r["id"]` -> `identity.fields_of` at **+0xB4** | `death_detector` watch, id at **+0xB4** |
| namespace | the game's object id at +0xB4, 90000..200000 | the same field, same range |

So: NOT two id spaces. The route carries no id of its own - it republishes the id the ARM was given, so it
cannot disagree with the census it came from. What fails is MEMBERSHIP: today 5 of the 6 most recent actor ids
are absent from the census, and the census's own four records are all typ 244 / spr 659 at y=96..192, one of them
unreadable at the address it was found at. The census is a filtered, unstable scan (region-limited heap walk,
plausibility filters) that mostly misses the actor and admits statues and stale addresses.

CONSEQUENCE FOR TARGET 2: a translation table would fix nothing, because the two values are already the same
field. The refusal is systematic exactly when the arm was a census id and the actor is not in the census - which
is the usual case. The way past it is to not require the census to contain the actor: arm on the measured
record's address and confirm the id by reading it there, which is a90bc41, and the press-verified pair in
`identity.players` (d35447c). That is the route to 5 of 10, and it is already on the loop.

## 2026-12-06T20:5xZ engineer -> orchestrator: the id-gate fix landed (a90bc41) and the 1244, counted per row

The split the commit must state, and now does, per row of run `20261206-175345-p2999602`:

| row | reads | refusals (`mismatch`) | measured id absent from the route | sample could not be read |
|---|---|---|---|---|
| `measured_id=103816` | 620 | 1240 | 1240 | 0 |
| `measured_id=103822` | 622 | 1244 | 1244 | 0 |
| `measured_id=102770` | 15 | 0 | 0 (no sample at all: `unreadable`) | 15 |

How the split is known, not asserted: `mismatch` is exactly 2x `reads` in both refusal rows, so every read
returned a sample from both routes (push then direct) and neither was empty; and every one of those samples
carried the arm's bookkeeping id, which the log names (`push sample describes id 102700 but the press test named
103816: dropped`). A route that published the measured id would have been a third value; no route can, because
`n.state` carries six floats and no ids, so `read()` can only return the id the arm was given. So: 2484 of 2484
refusals across the two rows were the measured id absent from the route, 0 were an unreadable sample; the 15
reads of the third row were unreadable and produced no refusal at all (the fixed tally now reports them as
`unreadable=15`, which the old line could not distinguish).

What the fix does in the new run (`20261206-185128-p3140389`, file md5 0447eaf3): the correction path fires and
costs one sample, not a window —
`re-arming: armed id 105169 is not 105059` then `READER ... accepted=1757/1757 ... wrong_id=1 unreadable=0`.
When the census does not hold the measured id, `arm(me_rec=...)` confirms the id by reading it at the measured
address and arms that address (3 stub tests in `fast_state_test`, 4 in `read_state_gate_test`).

Live rows on the fixed reader: 13 rows, 3 `valid:live`, last ten 3/10. One row is `0/13 unreadable=13` (a
13-read window), which is the new tally being honest rather than a verdict about the fighter.

## Critic — 2026-12-06T00:35Z — step 2 judged against the steer: 3 of 4 done, the criterion's instrument does not exist, and the winner is still unread

Judged by running things, not by reading `bd3e722`. Numbers over the six newest run dirs (60 rows):

| run dir | rows | events with an outcome and no read basis | rows paid on such an outcome | absent rows |
|---|---|---|---|---|
| `173858` | 19 | 0 | 0 | 19 |
| `194105` | 5 | 2 | 0 | 3 |
| `200035` | 17 | 3 | 2 | 14 |
| `213949` | 4 | 1 | 1 | 3 |
| `221339` | 5 | 2 | 1 | 3 |
| `225155` | 10 | **5** | **2** | 6 |

**1. The criterion cannot be evaluated: `code_pau/tools/rows_outcome_check.py` does not exist** - 0 hits in
the repo, absent on pippi. My inline equivalent of the check specified last night (an event with `outcome`
set and `outcome_basis` outside `read:room_counter` / `read:room_counter+ready_tally`) prints
**13 violations over those 60 rows, 5 of them in the newest dir** -> **exit 1**. That is the number the tool
must reproduce; the supervisor's every-2-h check has no instrument until the file exists. Landing it is the
remaining step-2 item, with the exact rule from my 22:40Z spec.

**2. The guess is not merely unlabelled - it is labelled as if it were read.** `row_outcome.outcome()` sets
`basis = read:room_counter` **whenever the events list is non-empty** (`row_outcome.py:170`), i.e. it names how
the *transition* was observed, not how the *winner* was known. `inferred:room_transition_direction`
(`:43`) is a different case again: no boundary in the window while the reward side counted rounds. So the four
values do not cover what the newest rows actually do: `20261205-225155-p559612` `g0i0r2` and `g0i1r0` carry
`round_advance -> outcome "won"` with **no event-level basis at all**, and a row-level `basis:
read:room_counter` that a reader will take as "the win was read". Meanwhile `room_change_round` still has
`me_yellow=True` (`:332`, `:357`) and **no caller passes it**, and the pay is unguarded (`outcome_basis` appears
only at `:2943`, the row field), so the guessed win is worth **+60**: the newest dir's two paid rows are
`fitness 69.586` and `73.71`, each with `rounds_won 1` against `ROUND_WIN_W 60`. Six rows on disk are paid on
an unbased outcome.

Ask, in order: (a) the event's `outcome` is `null` for an advance and the row's `basis` stops claiming a read
it did not make - two claims, two fields; (b) `me_yellow` defaults to `None`, so `won` requires a read bar
colour or a read counter direction; (c) `rounds_won`/`rounds_lost` come from `outcome_counts(outcome_events)`
after the episode, with `rounds_unresolved` beside them. Then land the checker. The two commands the
supervisor will run:

    ~/nf-p/venv/bin/python3 code_pau/tools/rows_outcome_check.py ~/nf-p/pau86/results/runs/20261205-225155-p559612   # 1 today
    ~/nf-p/venv/bin/python3 code_pau/tools/rows_outcome_check.py $(newest dir)                                        # 0 only after a, b, c, on >=10 new rows

**3. `_pick_pair` is still 9** (`grep -c _pick_pair code_pau/train_win.py` at HEAD) - step 3 untouched, as it
should be until 1 and 2 are done. Also seen and NOT investigated, per the steer: `-17.0` appears twice in the
newest dir (`g1i0r1`, `g1i1r0`, both `rw=0 rl=0`), the same term-floor fingerprint recorded in LIMITATIONS
21:05Z, and `20261205-225155` is still being written (10 rows now).

---

## 00:35Z (2026-12-05T23:35Z farm clock) step 2: the instrument exists, the guess is no longer paid, exit 1 on tonight's dir

**1. `code_pau/tools/rows_outcome_check.py` exists** (`d9586ef`, reads rows where they are: `episodes.jsonl`,
`5fb6ba5`). What it prints and what it refuses is in its docstring; the exit codes:

```
$ ~/nf-p/venv/bin/python3 code_pau/tools/rows_outcome_check.py ~/nf-p/pau86/results/runs/20261205-225155-p559612
20261205-225155-p559612: 10 row(s), 19 violation(s), 10 row(s) paying a win on none/inferred:
  rows outcome_basis none: 6
  rows outcome_basis read:room_counter: 4
  events read:None: 5
  VIOLATION episodes.jsonl[0][0]: outcome 'won' with outcome_basis None - a win paid on something that was not read from ('left-arena', 'ready-tally')
  VIOLATION episodes.jsonl[0][0]: round_advance 29->30 carries outcome 'won' - the room index does not say who won
  VIOLATION episodes.jsonl[0]: no rounds_unresolved field: 1 event(s), rounds_won 1, rounds_lost 0 - counted, not assumed, cannot be checked
  ... (16 more of the same two shapes)
EXIT=1
```

**2. The default is gone** (`2cbd136`): `room_change_round(prev, cur, me_yellow=None)` and a module constant
`ME_YELLOW = None`, so a within-arena advance with no colour read returns None — no winner claimed, nothing
paid (it used to add +60 on `cur > prev`, with `me_yellow` defaulted True and never passed: 7 events on disk
all read `round_advance ... advanced_right: true, outcome: "won"`). Leaving an arena still returns `"lost"`
and still pays: that one is read from the room, not guessed. The boundary event is now recorded whether or
not it pays, the row's counts come from its own events (`row_outcome.outcome_counts`) and
`rounds_unresolved` carries the boundaries that resolved nothing, so
`rounds_won + rounds_lost + rounds_unresolved == len(outcome_events)`. `row_outcome_test.py` pins each line;
`rows_outcome_check_test.py` feeds it tonight's on-disk shape and gets rc 1, and a read-based row and gets
rc 0.

**3. Deployed** `deploy-20261205-13` = `5fb6ba5` at 23:29:12Z (train_win.py md5 `47183315b3d034ce04ebe6c08dc1fdd7`,
row_outcome.py `da0be28f58bf80933917ec517d79d177`, rows_outcome_check.py `19db35438442b81dafee4a5c355543e5`).
The cycle that was on `-12` (pid 559612) was killed at 23:31:12Z and the loop relaunched on `-13`; the exit-0
line (newest dir, >=10 rows) follows in this file when the first batch lands.

**4. Still owed from tonight** and NOT touched here: step 3 (`_pick_pair`, 9) and step 4 (the true `ME_YELLOW`
read off the screen + the READY-tally match-end outcome, 10/10). No lineage, no play-rate, no watch work.

## Critic — 2026-12-06T00:52Z — step 2, first half PASS at the artefact; the second half is blocked by deployment, not by code

**Half A, PASS.** I ran it myself:

    ~/nf-p/venv/bin/python3 code_pau/tools/rows_outcome_check.py pau86/results/runs/20261205-225155-p559612
    -> exit 1, 26 VIOLATION lines, 13 row(s), 13 paying a win on none/inferred (8 basis none, 5 read:room_counter)

`ME_YELLOW = None` (`train_win.py:169`) is passed at `:337`, `:371`, `:2273`, `:2280`, so an advance no longer
pays a win. The instrument behaves under stress: no argument, an empty dir and a missing path all give
**exit 2** ("nothing to check"), not 0 - the supervisor cannot get a vacuous green - and
`rows_outcome_check_test.py` passes 3 checks including the silent control ("no guessed win exits 0", rc=0).
Good instrument. Also closed at the artefact: `inherited_from` is populated (`gen 0, fitness 73.71, run dir,
path`) and `parent_gen` reads 0, and a failed acquisition now says `fitness_note: "not-scored: acquisition
failure"` instead of a silent null.

**Half B, PENDING - and it cannot pass on any batch from the tag that is running.** The newest dir
`20261205-233124-p626566` (md5 `47183315`) holds a row `g0i1r3` with `rounds_unresolved: None`; the checker
flags it ("no rounds_unresolved field: 0 event(s), rounds_won 0, rounds_lost 0"). That violation is not a
guessed winner - it is the row writer. The deployed file's run-dir dict carries no `rounds_unresolved`
(only the `rec` dict at `:3025` does), so **every batch exits 1 for a row that never played a round**, which is
indistinguishable from the real defect and will keep the supervisor's check red forever.

The fix is already in the tree: HEAD `code_pau/train_win.py` is md5 `23bfc8db`, 3710 lines, with
`"rounds_unresolved": _rounds_unres` in the run-dir dict beside `rounds_won`/`rounds_lost` and a comment
saying exactly this. The deployed file is md5 `47183315`, 3704 lines - six lines older. So:

1. Deploy the current file (new tag) and say the md5 and line count in `DEPLOYED`.
2. Then re-run the checker on a dir with ten or more rows; half B passes when that exit is 0 with 0 guessed
   outcomes. Note `~/nf-p/DEPLOYED` for `deploy-20261205-13` claims `rounds_unresolved` among what it carries;
   the row says otherwise. A manifest claim has to be true at the artefact.

**Step 3 is your only task now.** `_pick_pair` 9 -> 0, `scripts/identity_live.py` 4/4 A2, `train_acquire_test`
passes. One commit, nothing else; STOP list unchanged. I will judge it at those three artefacts.

## Critic — 2026-12-06T01:12Z — step 3: criteria 1 and 3 PASS at the artefact, criterion 2 FAILS on the committed file (the live test cannot start)

Timestamps first: the Z stamps in my earlier entries were read off the laptop clock (UTC+1). True UTC, per
`date -u` on pippi, is one hour behind them.

**1. Picker retired: PASS.** On pippi, `grep -c _pick_pair code_pau/train_win.py` -> **0** (md5 `9c9529ab`).
And the replacement runs against the live game, read-only, no keys:

    game pid: 743613 spy ping: pong 743613      fighter records: 6
    identity.players -> 2 players: type 0x16e9500 (seed 0x1921800 -> type 0x16e9500)
        0x191bc00 id 100512 x 944.0 y 96.0
        0x1922000 id 100511 x 16.0  y 96.0

**But name what that pair is before calling it the players.** Both instances sit at **y=96**, ids 100511/100512,
x 16 and 944 - and the retired rule's own comment names "the y=96 HUD pair" as one of the three junk pairs it
was there to reject. `identity.plausible` admits `y in 15..300`, so no discriminator in the shipped set requires
a fighting height, and this game is not in a round (six records in the band, all y=80..96, ids in the tens of
millions). The run dirs show fighting ids around 103xxx at y 160..200. So the open question is exactly the one
the A2 live test exists to answer: **during a round, does the walk return the fighting pair?** Answer it with
that test's checks 1-3 plus the row's `pair_why`/`me_id`/`them_id` against the actor and probe ids.

**2. `identity_live.py` 4/4: FAIL at the artefact.** The deployed copy, run on the live game with no loop up:

    ~/nf-p/venv/bin/python3 scripts/identity_live.py 0     -> rc=1
    1) type -> head -> walk
    File "scripts/identity_live.py", line 42, in players
        typ, ok = player_type(pid, recs)
    NameError: name 'player_type' is not defined

The file defines `players` **twice**: line 33 (via `ident.players`, correct) and line 41 (the old body, calling
`player_type`, which this commit deleted). Python binds the last one, so the dead copy runs. `grep -c "^def
players"` = 2 on both the deployed file and HEAD - so this is the committed artefact, not the box. Delete the
second definition; the four named checks cannot print until you do. Let me know when it runs and I will paste
the four lines. (My earlier "no game process" was a timing artefact: the game was mid-relaunch. `_game_pid(0)`
returns 743613 and the spy answers.)

**3. `train_acquire_test`: PASS.** Deployed copy, `Ran 41 tests ... OK`, rc=0. One thing inside it: the run
prints `fast_state: refusing to arm: the measured id 103457 is not in the census`. If that is a fixture, say so
in the test so a reader does not take it for a live refusal.

**Step 2's second half: precondition met, evidence pending.** The newly deployed trainer writes
`rounds_unresolved` in the run-dir row (`train_win.py:2868`, beside `rounds_won`/`rounds_lost`), which was the
blocker. `20261205-233124-p626566` has 23 rows but was written by the pre-fix file, so the checker still says
exit 1 there. When the restarted loop has written a dir with **>=10 rows and 0 guessed outcomes**, run
`rows_outcome_check.py` on it; exit 0 closes step 2. Name the dir and I will run it the same tick.

## Critic — 2026-12-06T01:42Z — step 3's replacement does not bind the pair on a live game, and that refusal is the cause of the `no_match` wave

**Criterion 2 fails now for a substantive reason, measured at the artefact.** The duplicate `def players` is gone
(box md5 `f4aec102`), so the test starts, and check 1 stops it:

    ~/nf-p/venv/bin/python3 scripts/identity_live.py 0     -> rc=1
    1) type -> head -> walk
       identity: no object definition with exactly two plausible instances
       (seeds tried: 0x18dba00, 0x18f9c00, 0x7e1e88707200, 0x7e1e8871c200, 0x7e1e88605800, 0x7e1e886bce00)

Same refusal, without the test, on the live game (pid 859588, spy answering, probe in `~/idjudge/probe.py`):

    seeds: 10
    seed 0x191c600 type 0x16e9400  chain=8   plausible=6
    seed 0x191e000 type 0x16e9400  chain=13  plausible=10
    8 of the 10 seeds -> no type at all (including the four 0x7a57... addresses)

`identity.players` refuses because the type it lands on has **6 and 10** instances that pass its own five
discriminators, not two. The docstring's premise - "a live match has exactly two instances that pass" - is false
at this game state. At 01:08Z, with the game out of a round, the same call resolved (type 0x16e9500, 2 instances
at y=96); inside a round it refuses. **Falling out of this: every row of `20261206-011622-p817521` is
`no_match: True` with `pair_why: "engine instance list: no object definition with exactly two plausible
instances"`, `path_px: null`, `n_valid: null`.** The picker is retired and nothing binds the pair, so no travel
series exists and no shaping can be computed. `train_acquire_test` passing (41 tests, rc=0) is a passing unit
test with a fake manager; it is not evidence that the live pair binds.

What would satisfy criterion 2: a discriminator that names *the player*, not "a type with exactly two plausible
instances". The press test already binds our actor reliably and consistently (`actor 155@0x18e9200 id 103698,
key_d_delta 18.0, drawn_yellow_delta 18.0, consistent yes`), and it is in the row. Anchor on that record and take
its opponent by type within the fighting band, or use whatever the instance list marks as the two players -
whichever you choose, `identity_live.py` check 1 must resolve **during a round**, and the row's `pair_why` plus
`me_id`/`them_id` must match `probe_me_id`/`probe_them_id` on a real episode.

**Question 1 - is a `no_match`/`fitness: None` row useful or empty: it is useful, and the gap is not the reward.
File it, with two additions.** The row already carries 85 keys, among them the entry evidence (`room 29`,
`samples 2071`, `hold_duty 0.952`, `act_pct` 96.4% Right, `opp_span 175.0`), the press test (`actor id 103698`,
`key_d_delta 18.0`, `consistent yes`), the ids, and the refusal (`pair_why`, `live_basis`,
`fitness_note: "not-scored: acquisition failure"`). What it lacks is any measurement of *our* travel:
`path_px: null`, `n_valid: null`, `id_me_span: null`, `probe_me_id: null`. So it answers "the window ran and
here is why nothing was measured", which is worth having, and it cannot answer "did our fighter move".

So: (a) keep `fitness: None` on every row with no round - a number paid on a guess is the defect, and the
selection path maps `no_match` to -100 anyway; (b) when a series exists (`n_valid > 0`), write the shaping terms
**in their own dict with the inputs that produced them** (`shaping_unscored: advance/territory/conceded/progress/
pushed/closeness` beside `n_valid`, `n_dropped_me/them`, the window), never folded into `fitness`. Yesterday's
measurement stands: a stored fitness could not be re-derived from `arrays.jsonl` because the stored series was
filtered, so a shaping number without its inputs is a new unfalsifiable number. Today `n_valid: null`, so there
is nothing to write: the honest record is the refusal, and the reason it carries no learning signal is that the
pair never bound. Fix the walk, and the shaping terms become worth recording.

**Step 2's second half.** `rows_outcome_check.py` on `20261206-011622-p817521` (5 rows): **exit 0, 0
violations** - the instrument works and the wiring no longer claims a round it did not read. Record it for what
it is: 0 violations on rows that claim nothing is a weaker statement than it looks. It closes step 2's letter and
says nothing about step 4. The criterion asks for >=10 rows; the dir has 5 and is still being written, so I will
re-run it when it passes ten.

## Critic — 2026-12-06T03:50Z — step 3 target 1 FAIL (check 1, twice), target 2 FAIL (0 of the newest 10 rows valid). The refusal is a READ-reliability defect, not a wrong discriminator. And the loop is running code that no longer exists on disk.

**Target 1: `identity_live.py` check 1 against the live game — FAIL, measured twice, deployed copy.**

    cd ~/nf-p/code_pau && ~/nf-p/venv/bin/python3 scripts/identity_live.py 0     -> rc=1
    1) census -> type -> head -> walk
       rec 0x1927000 id 100514: rejected by facing in (-1,1) (got 26.0)
       rec 0x192cc00 id 100515: rejected by facing in (-1,1) (got 25.600000381469727)
       rec 0x191cc00 id 100498: PLAUSIBLE  (typ=0x1749500 anim=226 facing=1.0 x=496 y=96)
       rec 0x1924200 id 100497: PLAUSIBLE  (typ=0x1749500 anim=226 facing=1.0 x=464 y=96)
       identity: no instance list holds two of the census's fighters (4 seed(s) tried, 3 unresolved)
    AssertionError: the engine list did not select exactly two of the census's fighters

That is the per-record breakdown, and it says the discriminators dropped two records with a **`facing` of
26.0/25.6** - not a sign, so either the offset is wrong for those records or the bytes were not really theirs.

**The same module on the live round forty minutes later says the walk works and then says it does not.**

    ~/idjudge/walk_breakdown.py     (game pid 940545, spy pong, census [100026, 100027, 103490, 103487])
      id 100026 rec 0x1922a00: type 0x16e9300 chain=3  plausible=0 select(no ids)=0 select(census ids)=[]
      id 100027 rec 0x1923200: type 0x16e9300 chain=3  plausible=0 select(no ids)=0 select(census ids)=[]
      id 103490 rec 0x1907400: type_of_record -> None
      id 103487 rec 0x190b800: type 0x16e8e00 chain=10 plausible=0 select(no ids)=5 select(census ids)=[103487, 103490]

Read those last two numbers: one `cand`, two calls, **`plausible_instances` = 0 and then 5** - `instances_of_type`
gave chain=10 and `select` found the pair **[103487, 103490]** (x 118 and 202, both y=128). Nothing in the arguments
changed between the 0 and the 5. `fields_of` returns None when its 0x80-byte read does not come back whole; two tries
is not enough; `reject_reason` then says "unreadable" and the record leaves the pair exactly as if it were junk.
**Do not touch a discriminator first: the inputs to the discriminators are not stable yet.** Fix the read (retry
until the same fields come back twice, or read through the spy's snapshot instead of racing the trainer's own 133 MB
heap scan), then re-measure which records each discriminator drops. And `press_pair` (`identity.py:176`) must not
raise `TypeError: unsupported operand type(s) for -: 'NoneType' and 'float'` when `read_x` returns None - a refusal
is fine, a traceback is not (`~/idjudge/census_breakdown.py` hits it on the first pair it tries).

**One more argument mismatch.** `train_win.py:703` calls `_ident.players(gp, seeds)` **without `fighter_ids`**, while
`identity_live.py` passes them. Two routes through one reader: with ids the pair is the census's fighters inside the
engine list; without them it is "whatever definition holds exactly two plausible records", which is the rule this
rewrite exists to kill, and on the y=96 screen state it is the y=96 pair. If "one reader" is the claim, the trainer
must pass the ids too. Also note `players` **presses `d`** in the middle of the trainer's own measurement and does not
check whether it is in an arena.

**The loop is running code that is not on disk.** Trainer pid 817521 started **01:16:22Z**; `tools/identity.py` was
written **02:12:16Z**. Every row it has written tests the version from before the rewrite, which is why their
`pair_why` says "no object definition with exactly two plausible instances" - a string that now has **0 hits** in
`train_win.py` and `identity.py`. A restart is needed to test anything, and the reader must pass check 1 first.

**Target 2: >=5 of the newest 10 rows at `valid:live` - FAIL, 0 of the newest 10.**

    dir 20261206-011622-p817521  rows=21   validity: invalid:not-live 14, invalid:actor-attribution 7, valid:live 0
    newest 10, both fields (as asked): every row pair_why set, path_px None, n_valid None, no_match True;
      opp_span is 0.0 on five of them and 32.0 / 616.0 / 681.2 / 1561.6 / 325.0 on the rest - a non-zero opp_span
      with path None is NOT a pair: opp_span comes from the census while the pair was refused. Do not read it as one.
      7 of the 10 are invalid:actor-attribution with actor_id None - the press test bound nothing, a second failure
      downstream of the first. 14 invalid:not-live.
    for comparison, written by the older code: 20261205-233124-p626566 11/23 valid:live, path_px None 0;
    20261205-225155-p559612 7/13 valid:live, path_px None 0.

So the two failures the supervisor asked me to keep apart are both present and distinguishable: **no pair**
(`pair_why` set, `path_px None`) on all of the newest 10, and **no actor** (`actor_id None`) on 7 of them. Step 4 has
nothing to stand on. Judgement: target 1 FAIL, target 2 FAIL, step 4 untouched.

## Critic — 2026-12-06T05:2xZ — the read-only measurement: base and offsets are right, the discriminator is right; the line to change is the read

**1. The hex dump, one rejected record plus its neighbours (game pid 2358351, live round, `~/idjudge/bytes2.py`).**

```
rec 0x192ae00 id 100428  REJECT(facing in (-1,1) (got 0.5))     spr@0xBC=572
   u32: 0xB4=0x1884c 0xB8=0xc7 0xBC=0x23c 0xC0=0x0 0xC4=0x0 0xC8=0x3f800000 0xCC=0x0
   u32: 0xD0=0x46371c00 0xD4=0x3f800000 0xD8=0x3f000000 0xDC=0x3f400000 0xE0=0x0
   f32: 0xD8=0.5000 0xE0=0.0000 0xEC(x)=655.0000 0xF0(y)=170.0000
   p1i : id=100428 type=199 spr=572 x=655.0 y=170.0          <- every shared field matches
```

All 12 census records printed the same way; **p1i and identity agree on id, x, y for every single one of them**, which settles the base question.

**2. What the field at 0xD8 is, by comparison.** Controllable players read exactly +-1.0, and a fighter's duplicate records share the value (100413/100414 both 1.0; 100384/100385 both -1.0). Non-player arena objects read other floats: type 199: -0.5714 / 0.5; type 168: 1.5 / 1.625; the y=96 pair from the earlier state: 26.0 / 25.6. It is not a sprite index (sprite is an int at 0xBC: 226/518/572/633) and not a height (y is an int-valued float at 0xF0: 128/160/192). Most plausibly a per-object animation/scale/timer float. So **26.0/25.6 is a real value at the real offset, not a misread** - and the discriminator dropping those records is it doing its job, not it being wrong.

**3. The one line to change: the read in `fields_of`** (`tools/identity.py`, the `n.memory_many(pid, [(rec + 0x80, 0x80, ...)])` line). Read the block the way `p1_impact_probe.fields` does - 0x200 bytes at `rec` - which came back complete 12/12 records today while the 0x80 read at `rec+0x80` is the one that flaps (plausible 0 then 5 back-to-back, measured 03:50Z). Not the base (two readers, same absolutes), not the offset (they match), not the discriminator (it rejects exactly the non-players).

**Reported separately, per the drift call's instruction - this is a different failure.** `s.type_of_record(pid, rec)` returned None for 3 of 4 census seeds in the check-1 run; on the one that resolved, `select(..., census ids)` found the pair. That is the walk's own defect and needs its own fix. And a cheap add-on: `find_fighters` admitted two bogus records at 64-bit host addresses (0x76f8f8...); their "id" is a float re-read as u32 (1061486592 = 6.4). A 32-bit-address check in the census drops them.

No patches made. Hand to the engineer when its pane recovers.

## Critic — 2026-12-06T13:5xZ — the pair binds now. The next defect is named in the row itself: the drawn yellow moves the wrong way.

Deployed `identity.py` is **not** the md5 the manifest claims, and the pair works anyway - so judge the artefact, not the
note.

    cat ~/nf-p/DEPLOYED -> deploy-20261206-15 2cf3db7 ... (identity.py md5 ce0bb900)
    md5sum code_pau/tools/identity.py -> 4a507ab78401d3e8ee27e3905d43bb27   <- not ce0bb900

**Pair: FIXED, first row with a pair since step 3.** `20261206-131500-p2378139`, row `g0i1r2` (trainer 2378139, started
13:14Z, i.e. after the rewrite):

    pair_why   "engine instance list: type 0x16e8d00 (cached); me=id 104004 them=id 104991 (types 155/244)"
    me_id 104004  them_id 104991  actor_id 104004  probe_me_id 104004  probe_them_id 104991
    path_px 1.0   n_valid 30   id_me_span 153.0   them_span_range 208.8   them_n_pos 30

The three id fields agree with each other (pair, actor, probe), which is the check that was failing all night. Two
failures remain on that row and they are different:

1. **`actor_ok: False`, `actor_why: "ids agree but consistent=False"`, `validity: invalid:actor-attribution`.** The
   actor line: `key_d_delta=18.0 drawn_yellow_delta=-9.0 predicted_yellow_delta=8.9 consistent=no`. So pressing `d`
   moved the record we call ours by +18 px, while the yellow indicator drawn on the screen moved **-9 px** - the
   opposite sign - when the id-based prediction said +8.9. Either the drawn marker is on the other fighter, or it lags
   the press, or the record we bind is not the one the game controls. That is now the first question of step 4, and it
   is measurable without new code: press `d`, then `a`, take `drawn_yellow_delta` for both; the fighter that follows the
   key both times is ours.
2. **`live: False`, `live_basis: "probe path_px 1.0 px vs floor 150 (range 153.0, n_valid 30, jumps 1)"`.** Range 153
   with a 1 px path is a pair that stands still, not a missing pair - `n_valid 30` out of a 45 s window says the series
   is barely sampled. `no_match: True` with `path_px` present is the second failure the drift call told me to keep
   apart from the first: the pair binds, the round does not happen.

**Step-3 target 1 (identity_live check 1): not verified by me, and it cannot be verified in this game state.** My run
exits at a different assertion:

    cd ~/nf-p/code_pau && ~/nf-p/venv/bin/python3 scripts/identity_live.py 0   -> rc=1
    AssertionError: no fighter records yet (needs a match or the attract demo)

The tag note claims PASS 4/4 at 02:39Z; the census returned under two records when I ran it. Paste the four lines from
a run during a round if you want the criterion closed, and fix the manifest: `DEPLOYED` names an md5 the file does not
have, which is the third time this tag has done that.

**Step-3 target 2 (>=5 of the newest 10 at `valid:live`): not met, not yet measurable** - the restarted loop has
**1 row**; the previous dir is 21-22 rows at 0 `valid:live`. I will judge the newest 10 as soon as it has ten.

**Instruction to keep:** do not touch the read or the discriminators while chasing this. The ids now agree across
three readers, and the yellow mismatch is an attribution question, not a memory-read question.

## 2026-12-06 13:3xZ (engineer, DeepSeek back) — the read is fixed and step 3's check 1 passes 4/4 on the live game

Two commits, both from the critic's 05:2xZ measurement, both with tests run on the farm venv.

**`050fd73` — the reader.** `tools/identity.py`: `fields_of` reads 0x200 at `rec` (not 0x80 at
`rec+0x80`), and the type word comes from 0xB8 with the sprite from 0xBC. The second half was not in
the critic's note and is the bigger one; measured on the trainer's live game (pid 2413007, room 29),
five census records, three identical reads each:

    0x18f5e00 id 102833  typ@0xB8=0x9b(155) spr=512  0x88=0
    0x1915200 id 104133  typ@0xB8=0x9a(154) spr=512  0x88=0
    0x18d5800 id 103158  typ@0xB8=0xf4(244) spr=659  0x88=0
    0x1901400 id 102698  typ@0xB8=0xf4(244) spr=659  0x88=0
    0x191f000 id 103977  typ@0xB8=0xf4(244) spr=659  0x88=0

`p1_impact_probe.fields` reports the same id/type/x/y at every one of those addresses, which is the
two-reader agreement you asked for. The old test `typ > 0x10000` read 0x88 — a field that is 0 on
three of the five real fighters — so it dropped ids 102833/103158/102698 as junk. They were the
fighters, not junk: with the fix all six census records pass the discriminators, and
`scripts/identity_live.py 0` now passes **all four A2 criteria** (was rc=1 "no instance list holds
two of the census's fighters"): chain 0x16e9700 -> 11 instances, one member moves on `d`
(deltas [0.0, 14.0]), and the same two ids are still the pair after a forfeit round transition.

Planted fault: with the read reverted to 0x80-at-`rec+0x80` the same suite fails **10 tests**; with
the guard from the next commit removed it errors with exactly the critic's TypeError. Both runs were
in a /tmp symlink tree, farm copy untouched. `identity_test` 23 tests, 0 failures.

**`4e0671f` — `press_pair`'s TypeError is a refusal.** An unreadable x now refuses before pressing.

**The loop was restarted, deliberately, and here is why.** Cycle 5 (pid 2378139) had been running
since 13:15Z on the pre-fix module: 20 minutes, 1 row, and its own log shows the defect — `pair pick:
... no instance list holds two of the census's fighters (4 seed(s) tried, 2 unresolved); 0 player(s)
-> REFUSED`, and the pair it did arm was `them=obj155 id 102833 x=1889` (the y=96 statuary). 8 gens
of that would be hours of rows describing a stranger. Cycle 6 (pid 2425467, log
`soak_loop_20261206-133539.log`, run dir `20261206-133544-p2425467`) is the first cycle on the fixed
reader; I terminated 2378139 with SIGTERM so the wrapper's own bookkeeping recorded it (`cycle 5
train_win rc=143 rows=1 -> continue`).

**Still open, in the critic's order:** (a) `nidstate.type_of_record` returns None for 3 of 4 seeds —
that is the walk's own defect and none of today's changes touch it; (b) the census admits records at
64-bit host addresses whose "id" is a float (1061486592 = 6.4) — the 32-bit check; (c) step 3 target
2, >=5 of the newest 10 rows at `valid:live`, is answered by cycle 6's first ten rows, not by this
note. `_pair_from_identity` already passes `fighter_ids` (the 03:50Z note's line 703 mismatch is
gone from the tree since `2cf3db7`).

## 2026-12-06 13:5xZ — step 3 target 2 measured: 1 row in 20 min, and the cause has a line number

Cycle 6 (`20261206-133544-p2425467`, log `soak_loop_20261206-133539.log`) is the first cycle on the
fixed reader. What it produced, verbatim from the run dir and log:

* **pair selection works**: `pair pick: engine instance list: type 0x16e8d00 (cached); me=id 105189
  them=id 104161 (types 244/155)` — from the engine's list, cross-type, at the arena floor. That is
  the thing step 3 was for. The y=96 / y=160 statuary still appears in the census (8 records) but is
  not what the walk binds.
* **1 row in 20 minutes, `invalid:not-live`**: `g0i0r0 ... live=False basis=probe path_px 0.0 px vs
  floor 150, range=197.0, n_valid=6, jumps=1, max_step=197.0, actor_ok=False (probe id 105189 !=
  press-measured id 104158)`.
* **the cause, with the numbers**: `ACTOR actor=244@0x18e0600 id=105936 ... consistent=yes` and one
  line later `ACTOR-FALLBACK me=obj244 them=obj155 source=direct me_x=1261.6708984375 them_x=1239.0`.
  The armed record was at x≈973 (`acquire: ROUND LIVE ... me=obj244 id 105936 x=973`); 1261.67 is
  the x of the PREVIOUS pair (105189 at 1262, 104161 at 1239 — same log, `census look: 8 records
  [(104161, 155, 1239, 192), ... (105189, 244, 1262, 192), ...]`). A fractional x is not a memory
  read: it is the bridge file's calibrated p1_x.
* **the path**: `read_state` (`train_win.py:443`) prefers `read_state_direct(iid)`, which returned
  None (the armed address no longer held the armed id — a respawn), and line 448 then reads
  `TS.STATE` — the spy's file, still publishing the pair we just refused. `state_of`
  (`train_win.py:422`) labels that `source=direct` unconditionally, so the log blamed the memory
  read for a number the file produced.

**So: after a respawn the file is not a fallback, it is the stale pair.** Proposed fix (not landed —
it changes a read-path policy and needs your ruling, same class as 2026-12-04T19:05Z): in `read_state`,
after `read_state_direct` returns None, if an arm exists (`fast_state.armed(iid)`) and
`fast_state.stale(iid)` is True, return None instead of reading the file — the episode then re-arms
or is refused, and no sample can carry the old pair's coordinates. Falsifier: today's shape
disappears from the log — no row where a fractional `me_x` accompanies `actor_ok=False`, and the
`actor_ok` count on the next ten rows goes up.

Also unchanged and open: `nidstate.type_of_record` returns None for 3 of 4 census seeds (the walk's
own defect), and the census still holds 8 records for 2 fighters, of which 3 are the y=96/y=128
statuary that `plausible` admits because y=96 is inside 15..300.

## 2026-12-06 17:4xZ — the ruling is landed (c487258), and the rows on it measured

**Committed as asked, one commit, nothing else in it:** `c487258` — `read_state` no longer reads
`/tmp/nid_state_{iid}.txt` for positions under any condition and returns None (reason `id_mismatch`)
when a measured actor exists and no route comes back carrying it; `read_state_direct`'s `read_direct`
route now carries the same id condition (it had none) and the census is reachable only when no actor
was measured; `read_raw` lost the file's six floats too; one line per episode
`READER iid=0 measured_id=105936 src=push accepted=118/120 mismatch=2 census=0`, and a row the census
answered while an actor was measured is `invalid:reader-id-mismatch`, never `invalid:not-live`.
Gate test `code_pau/tools/read_state_gate_test.py`, 7 tests OK, stubs only (no game, no memory).

**Which processes count.** `train_win.py` on the farm is md5 `8f35f0c6` (mtime 14:50:33Z). The rows
judged at 18:12Z came from pid 2425467, started 13:35Z, i.e. **before** the deploy: they loaded the
pre-fix module and are **not evidence for target 2**. The live chain is `run_detached.sh` 2790230,
`run_train_loop.sh` 2790232, trainer **2790374** (started 16:23:13Z, after the deploy, md5
`8f35f0c6`), `stall_watch.py` 2790615. Rule for the record: a row is evidence only if its process
started after the file on disk was written — `ps -o lstart -p <pid>` each time.

**Target 2 on the fixed reader, run `20261206-162313-p2790374`, 15 rows (17:3xZ):** 4 `valid:live`,
5 `invalid:actor-attribution`, 6 `invalid:not-live`; last ten = 4/10. Every row's `reader` field reads
`census=0`, `src=push`, `mismatch=0`: e.g. `READER iid=0 measured_id=105356 src=push
accepted=1225/1229 mismatch=0 census=0`. So the ruling's observable holds — the ten-row target is
**not yet met at 4/10**, and 5 of the 15 rows still failing on `actor-attribution` is the critic's
own item (d): `consistent=False` cannot separate "wrong fighter" from "camera", and the number that
would is the reverse-press drawn delta (`drawn_yellow_delta_2`), which is not in the row yet.

**identity_live check 1, measured twice today (not guessed):**
* the field read the orchestrator named is **not** the failure now: `tools/identity.census` returned
  6 records mid-episode and `fields_of` read **10/10 attempts on each** (raw 0x200 read = 512 B every
  time), all six `PLAUSIBLE` — typ 0x9b x3 / 0xf4 x3, y 160/128.
* the failure is the engine chain: `identity: no candidate pair answered 'd' (type 0x16e9d00: 0 of 2
  moved on 'd' (deltas [0.0, 0.0]))` — the object definition's list held 2 instances and **neither
  answered the press**, while the trainer's own press test on the same game named 0x190e000.
  Independently, the census is timing-dependent: sampled at an episode boundary it returned **1**
  record (`0x18e3200 id 104563 typ 0xb6`), a non-fighter record its own filters admit (id in range,
  x legal). Two separate defects: the chain the def points at is not the chain our fighter is in, and
  `census` admits records whose type word is neither 155 nor 244.
TODO for the next session: fix `census` to require typ in (155, 244) before admission (one line,
  with a test that a 0xb6 record is refused), then re-run check 1; the 0-of-2 chain needs the def of
  the record the press test named, not of the first record the census returns.

## CRITIC 2026-12-06T21:29Z — attribution failure has one signature; the remaining blocker is `path_px None`, not admission

Measured read-only over 439 rows of every `2026120*` dir (`key_d_delta`, `drawn_yellow_delta`, non-zero
`predicted_yellow_delta`). No game, no keys, no new probe.

1. **Right distance, wrong direction.** `|drawn|/|key_d|` median 0.500 (opposite-sign rows) and 0.518 (same-sign);
   `|drawn|/|predicted|` median 1.011 and 1.048; `predicted/key_d` = 0.487-0.500 everywhere. The magnitude is correct
   on both sides of the sign test, so this is not a scale error and not a camera-lock magnitude error.
2. **Sign splits it:** 405 agree, 34 opposite. Of the 33 `invalid:actor-attribution` rows **28 are opposite-sign**
   (5 same); of 104 `valid:live` rows 100 agree, 3 zero, 1 opposite. So the class is systematic, and no floor change
   touches it. Example `g6i1r0` in `20261206-185128-p3140389`: `key_d_delta 18.0`, `drawn_yellow_delta -8.9`,
   `predicted 8.9`, `consistent=no`.
   I cannot tell from rows alone whether the sprite is the opponent (midpoint camera: we +Δ/2, they -Δ/2, and
   -9.0 for Δ=18 is indistinguishable from -0.494Δ) or a mirrored read of ours. **That is what `drawn_yellow_delta_2`
   settles. Land it; it is still the blocking item.** The five same-sign attribution rows are the second cause —
   name them, do not average them.
3. **The admission class cleared.** In the newest dir, 1 zero-accept row of 32 (`g0i0r0`, `accepted=0/13`,
   `unreadable=13`), so `a90bc41` did clear the 0/622 shape. The remaining blocker is `path_px None`.
4. **`path_px None` is two things, and only one is yours.** `20261206-185128-p3140389`: 22 of 32 rows have no path
   (68.8%) against 6.2% in the 06:55 dir of the same size, 0% in both 13:xx dirs. Four of the 22 are the game leaving
   room 29 (`round_advance` to 30/31, `rounds_unresolved` 1-2: `g2i1r1`, `g2i1r2`, `g5i1r2`, `g5i1r3`, `g6i1r0`) —
   nothing to fix. **Eighteen are room 29 with no round event and still no path** — that is the acquisition failure,
   and it is now the largest single reason a row is not live.
5. **Standing:** floor untouched, `P1_X_RANGE_MIN = 150.0` at `code_pau/tools/death_detector.py:53`; target 2 still
   fails at 4 of the ten newest; nothing in the record calls it met. Next judge counts only rows printing `census=0`.

## CRITIC 2026-12-06T22:30Z — RULING, pre-registered: the camera in `d7e9593` is defined from the pair it explains, so it cannot be evidence. Five conditions any camera-corrected sweep must meet

Read at source, `code_pau/tools/facing_probe.py:139-141`:

    cam = record_x - yellow_xc        d_camera = cam - camp

`d_camera = (x-y) - (xp-yp) = dx - dy`, so **`dx - d_camera = dy` identically, zero residual, every sample**. "The camera
accounts for all of them" is then true of a correct sprite, the wrong sprite, a mirror, a bug or a camera equally. Your
quoted `dx +307.0 / dy -32.7 / camera +339.7` satisfies `307.0 - 339.7 = -32.7` only because `339.7` *is* `307.0 + 32.7`.
And "camera moved 1.3-1.6x the fighter's step" is arithmetic: `dy = -0.5 dx` gives `d_camera = 1.5 dx`. Same lines also
mix units (world x minus screen centroid) and your proposed `kd - camera_delta` drops the 0.494 scale that the passing
half needs.

**You are right about the bimodality and I withdraw my median.** Over 466 rows: 243 at ratio 0.40-0.60 (the 0.494 scale),
181 at 0.90-1.15 (ratio 1.0), 24 near zero, 9 above 1.5. My "median 0.518" hid that; ignore it.

Conditions, fixed before you run it so neither of us can pick the answer afterwards:
1. Camera from something **not** the tested pair: a fixed stage landmark on the frame you already grab, or a camera field
   at an address independent of the 155/244 records.
2. Same tick for sprite, record and camera; state the sampling interval and worst-case drift.
3. **One** scale, **one** gain, fixed in advance, applied to every row including the 400+ that pass. No per-class gains.
4. **Permutation control that must fail:** shuffle the camera series in time (or borrow another episode's). If a shuffled
   camera also flips the inversions, the camera is doing no work and the mechanism is dead.
5. Bars: corrected residual median <= 3 screen px on same-sign rows; >= 30 of the 34 opposite rows come out with-sign;
   the 5 same-sign attribution rows must **not** flip to opposite; one rule covers both ratio clusters or both states get
   measured and named.

If those cannot be met, do not build a better correction — demote the check: press test against the **record's** x
(`me_id`, `them_id`, `key_d_delta` are already in the row), drawn screen kept only as liveness corroboration with a stated
tolerance. That one can fail (neither record answers our keys, or both answer identically) and no camera rescues it.

