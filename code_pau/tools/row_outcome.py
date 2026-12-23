"""The round outcome a row carries, and the evidence it rests on.

MEASURED 2026-12-05T19:0xZ: a run wrote rows with `outcome_term: "absent"` - a module constant - while
its own log printed `ROOM_CHANGE 29->... -> round won` and the same row carried `rounds_won: 1`. The
term is now the row's own observation:

    one or more ROUND boundaries   -> "round_boundary"        (the transition IS the outcome)
    plus a READY-screen tally read -> "round_boundary+tally"  (the displayed WINS bars are the number)
    no boundary seen               -> "absent"                (the row says what it did NOT see)

So `absent` is impossible on a row whose episode saw a round boundary, and a row that saw nothing says
`absent` instead of borrowing the run's default.

A BOUNDARY IS NOT "THE ROOM CHANGED". `outcome_events.round_boundary` (already in the tree, with its own
fixture test) is the classifier: arena -> a different arena is `round_advance`, arena -> `rMatchStats`
(20) is `round_match_end`, and anything touching a menu/lobby room is re-entry navigation, not a round.
This module does not re-decide that; it records which boundaries the episode saw, in order, with their
times, and it never asserts a winner (the room index does not say who won).

The tally is read ONLY when a MATCH-END boundary was seen (`needs_tally`), because that is the only
boundary that puts a READY screen up: it grabs the window and shells out to ffmpeg, and the
common path must not pay for it (the same trade as the spy ping in `enter_live.spy_alive`).
"""
from __future__ import annotations

import importlib.util
import os
import tempfile
from pathlib import Path

# WHAT THE OUTCOME RESTS ON (supervisor 2026-12-05T22:33Z: "an outcome computed from the episode's own
# reward terms is a different claim from one read from the game's round transition"). A row may carry
# either, but never an unlabelled mixture, so every row says which one it is:
#
#   read:room_counter                   a classified round boundary in the row's own events
#   read:room_counter+ready_tally       the same, plus the READY screen's WINS bars read off a grab
#   inferred:room_transition_direction  no boundary in the window: the reward side counted a round from
#                                       `train_win.room_change_round`'s reading of which way the room
#                                       index moved (a read of the counter, an INFERRED winner)
#   none                                no boundary and no round on the reward side either
BASIS_READ_ROOM = "read:room_counter"
BASIS_READ_TALLY = "read:room_counter+ready_tally"
BASIS_INFERRED = "inferred:room_transition_direction"
BASIS_NONE = "none"
BASES = (BASIS_READ_ROOM, BASIS_READ_TALLY, BASIS_INFERRED, BASIS_NONE)

TERM_ABSENT = "absent"
TERM_ROUND = "round_boundary"
TERM_ROUND_TALLY = "round_boundary+tally"

_TALLY_PY = Path(__file__).resolve().parent.parent / "scripts" / "tally.py"


def _room_name(room):
    try:
        from tools.outcome_events import room_name
        return room_name(room)
    except Exception:
        return "?"


def boundary(prev_room, cur_room):
    """The round boundary between two room reads, or None when it is not a round."""
    try:
        from tools.outcome_events import round_boundary
        return round_boundary(prev_room, cur_room)
    except Exception:
        return None


def event(prev_room, cur_room, at_s, outcome=None, source="train_win.play:room_change",
          outcome_basis=None):
    """One observed ROUND boundary as the row records it, or None if this was not a round.

    `outcome` is `None`, `"won"` or `"lost"` and `outcome_basis` says WHICH READ produced it: `None`
    (no read produced one), `"left-arena"` (we are no longer in an arena - a game fact) or
    `"ready-tally"` (the READY screen's WINS bars). The caller's reward-term verdict is NOT an
    outcome: measured 2026-12-05T23:4xZ, `room_change_round` decided the winner from the room index's
    direction with `me_yellow` defaulted True and never passed, so 7 of 7 events on disk read
    `round_advance 29->30 advanced_right, outcome: "won"` - including on rows the same file labelled
    `invalid:not-live`. A room index that moved right does not say who won (the classifier's own
    docstring forbids exactly that). An unresolved boundary is a boundary, and the row carries it as
    one moment (`kind`) with no winner claimed beside it.
    """
    b = boundary(prev_room, cur_room)
    if not b:
        return None
    b = dict(b)
    b["at_s"] = round(float(at_s), 2)
    b["outcome"] = outcome
    b["outcome_basis"] = outcome_basis
    b["source"] = source
    return b


def outcome_counts(events):
    """How many rounds the row's events resolve, and how many are boundaries with no observed result.

    `rounds_unresolved` is the number a reader needs: `rounds_won + rounds_lost + rounds_unresolved`
    must equal `len(outcome_events)`, and a row may only pay for the first two.
    """
    ev = list(events or [])
    return {"won": sum(1 for e in ev if e.get("outcome") == "won"),
            "lost": sum(1 for e in ev if e.get("outcome") == "lost"),
            "unresolved": sum(1 for e in ev if e.get("outcome") is None)}


def close_event(prev_room, cur_room, stats_room=20):
    """A match end observed AT WINDOW CLOSE, when the window ended on the stats/READY screen.

    READ, NOT INFERRED: `cur_room` is the room counter read at the close and `prev_room` the last room
    the window saw, so the event names both. Labelled `at_window_close` because the transition itself
    fell between two reads rather than inside one, and a reader is entitled to know which kind of
    observation this is. A window that closes on the arena gets None - an episode that ran out of time
    inside a round has not seen a round end, whatever its fitness says.
    """
    b = boundary(prev_room, cur_room)
    if b is not None and b.get("kind") == "round_match_end":
        b = dict(b)
        b["at_window_close"] = True
        return b
    if cur_room == stats_room:
        return {"kind": "match_end_at_close", "from": prev_room, "to": cur_room,
                "from_name": _room_name(prev_room), "to_name": _room_name(cur_room),
                "at_window_close": True}
    return None


def outcome_note(events, fitness):
    """Why a row with a fitness may still say `absent` - in the row, not in a reader's memory."""
    if events or fitness is None:
        return None
    return ("no round boundary observed in this episode's window: any fitness on this row is "
            "shaping only, not a game result")


def needs_tally(events):
    """Is a READY-screen tally worth a grab? Only a MATCH END puts one on the screen.

    Same rule as everywhere else here: do not pay for a measurement that cannot be there. An
    arena -> arena advance leaves the arena on screen (no tally drawn, no READY screen), and the
    first deployed run proved it: two advance boundaries each paid a grab and an ffmpeg decode to
    read `ready: False, yellow: 0, orange: 0`, which is a fact about the screen, not the score.
    """
    return any(e.get("kind") in ("round_match_end", "match_end_at_close")
               for e in (events or []))


def _load_tally():
    spec = importlib.util.spec_from_file_location("_ro_tally", _TALLY_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tally_read(iid=0):
    """The wins the READY screen displays, through `scripts/tally.py`'s own reader.

    A failure is recorded as `ready: None` with its reason rather than raising: a missing tally must
    not cost the row (the boundary is the stronger evidence anyway).
    """
    try:
        import nidlinux as _n
        p = os.path.join(tempfile.mkdtemp(prefix="tally_"), "shot.png")
        if not _n.grab(iid, p):
            return {"ready": None, "why": "grab failed"}
        mod = _load_tally()
        img = mod.load(p)
        if img is None:
            return {"ready": None, "why": "decode failed"}
        out = dict(mod.read(img))
        # WHICH DECODER READ IT. ffmpeg is absent on the farm and the pillow path answers instead; a
        # number read off a screenshot must say what read it (2026-12-05T22:4xZ).
        out["decoder"] = getattr(mod, "DECODER", None)
        out["source"] = f"scripts/tally.py:read(decoder={out['decoder']})"
        return out
    except Exception as e:                       # a missing tally must not cost the row
        return {"ready": None, "why": f"tally unavailable: {type(e).__name__}: {e}"}


def outcome(events, tally=None, inferred_rounds=0):
    """The row's outcome: its term, the boundaries it rests on, the tally when one was read, and the
    BASIS - which of the two claims above this row is making.

    `inferred_rounds` is what the reward side counted (`rounds_won + rounds_lost`), which the caller
    knows and this module cannot: it only decides whether a boundary was observed.
    """
    ev = list(events or [])
    out = {"term": TERM_ABSENT if not ev else TERM_ROUND,
           "events": ev, "tally": tally,
           "basis": (BASIS_READ_ROOM if ev else
                     (BASIS_INFERRED if inferred_rounds else BASIS_NONE)),
           "source": ("train_win.play: room counter read every tick (read_room_now), classified by "
                      "tools.outcome_events.round_boundary"
                      if ev else "no round boundary observed in the episode window")}
    if ev and tally and tally.get("ready"):
        out["term"] = TERM_ROUND_TALLY
        out["basis"] = BASIS_READ_TALLY
        out["source"] += "; " + str(tally.get("source"))
    if not ev and inferred_rounds:
        out["source"] += (f"; the reward side counted {inferred_rounds} round(s) from the room "
                          f"counter's direction (train_win.room_change_round) - an INFERRED winner, "
                          f"not a read round result")
    return out
