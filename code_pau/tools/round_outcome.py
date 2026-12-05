"""The round outcome a row carries, and the evidence it rests on.

MEASURED 2026-12-05T19:0xZ: a run wrote rows with `outcome_term: "absent"` - a module constant - while
its own log printed `ROOM_CHANGE 29->... -> round won` and the same row carried `rounds_won: 1`. The
term is now the row's own observation, so a reader of the row needs no log:

    one or more room transitions   -> "room_change"        (the transition IS the outcome)
    plus a READY-screen tally read -> "room_change+tally"   (the displayed WINS bars are the number)
    no transition seen             -> "absent"              (the row says what it did NOT see)

So `absent` is impossible on a row whose episode saw a round boundary, and a row that saw nothing
still says `absent` instead of borrowing the run's default. The transitions come from the same room
counter `game_linux.rounds` logs (room_change with from/to/name); the tally is read through
`scripts/tally.py`'s own reader, which reads the documented digit rectangles in the documented text
colours.

The tally is read ONLY when a transition was seen: it grabs the window and shells out to ffmpeg, and
the common path must not pay for it (the same trade as the spy ping in `enter_live.spy_alive`).
"""
from __future__ import annotations

import importlib.util
import os
import tempfile
from pathlib import Path

TERM_ABSENT = "absent"
TERM_ROOM = "room_change"
TERM_ROOM_TALLY = "room_change+tally"

_TALLY_PY = Path(__file__).resolve().parent.parent / "scripts" / "tally.py"


def _room_name(idx):
    """The room's own name, from the same table `game_linux.rounds` writes into its events."""
    if idx is None:
        return "?"
    try:
        import nidmem_room as _mr
        return _mr.room_name(idx)
    except Exception:
        return "?"


def event(prev_room, cur_room, at_s, outcome, source="train_win.play:room_change"):
    """One observed room transition, as the row records it."""
    return {"from": prev_room, "to": cur_room, "at_s": round(float(at_s), 2),
            "outcome": outcome, "source": source,
            "from_name": _room_name(prev_room), "to_name": _room_name(cur_room)}


def _load_tally():
    spec = importlib.util.spec_from_file_location("_ro_tally", _TALLY_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tally_read(iid=0):
    """The wins the READY screen displays, through `scripts/tally.py`'s own reader.

    A failure is recorded as `ready: None` with its reason rather than raising: a missing tally must
    not cost the row (the outcome keeps the transition, which is the stronger evidence anyway).
    """
    try:
        import nidlinux as _n
        p = os.path.join(tempfile.mkdtemp(prefix="tally_"), "shot.png")
        if not _n.grab(iid, p):
            return {"ready": None, "why": "grab failed"}
        img = _load_tally().load(p)
        if img is None:
            return {"ready": None, "why": "decode failed"}
        out = dict(_load_tally().read(img))
        out["source"] = "scripts/tally.py:read"
        return out
    except Exception as e:                       # a missing tally must not cost the row
        return {"ready": None, "why": f"tally unavailable: {type(e).__name__}: {e}"}


def outcome(events, tally=None):
    """The row's outcome: its term, the transitions it rests on, and the tally when one was read."""
    ev = list(events or [])
    out = {"term": TERM_ABSENT if not ev else TERM_ROOM,
           "events": ev, "tally": tally,
           "source": ("train_win.play: room counter read every tick (read_room_now)"
                      if ev else "no room transition observed in the episode window")}
    if ev and tally and tally.get("ready"):
        out["term"] = TERM_ROOM_TALLY
        out["source"] += "; scripts/tally.py:read on the READY screen"
    return out
