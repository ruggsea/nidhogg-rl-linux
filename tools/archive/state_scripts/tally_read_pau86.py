#!/usr/bin/env python3
"""READY-screen win tally (Pau defs): observed bars, not a memory field.

Reward uses ΔORANGE − ΔYELLOW per round (PLAN_SWARM lane F; TMP_CURRENT_STATE §2.4g:
stop hunting the int — read the display). Same rects/colours as scripts/tally.py
(docs/TMP_CURRENT_STATE.md §2.6 HUD oracle), scaled if the frame is not 320-wide.

    read(img) -> {ready, yellow, orange}
    poll(i)   -> same from nidlinux.frame, or None on grab fail
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

# Documented for 320-wide captures (scripts/tally.py).
_BASE_W = 320
RECTS = {"yellow": (56, 14, 80, 30), "orange": (214, 14, 238, 30)}
COLOURS = {"yellow": (166, 166, 0), "orange": (166, 104, 42)}
TOL = 40
BAR_MIN = 8

OUT = Path(__file__).resolve().parent


def _letterbox_y_off(img: np.ndarray) -> int:
    """Rows of near-black padding above the game content (Xvfb 640x480 letterbox)."""
    row_mean = img.mean(axis=(1, 2))
    nz = np.where(row_mean > 8)[0]
    return int(nz[0]) if len(nz) else 0


def _scale_rect(rect, w: int, h: int, y_off: int = 0):
    x0, y0, x1, y1 = rect
    if w == _BASE_W and y_off == 0:
        return x0, y0, x1, y1
    sx = w / _BASE_W
    # Width scale only; letterboxed grabs (e.g. 640x480 with 40px bars) keep the
    # 2x mapping from the 320-wide oracle and shift by y_off onto the content.
    return (
        int(x0 * sx),
        int(y0 * sx) + y_off,
        int(x1 * sx),
        int(y1 * sx) + y_off,
    )


def read(img: np.ndarray) -> dict:
    """Count tally bars. ready=True only when both digit rects show their text colour."""
    h, w, _ = img.shape
    y_off = _letterbox_y_off(img)
    out = {"ready": False, "yellow": 0, "orange": 0}
    drawn = 0
    for who, rect in RECTS.items():
        x0, y0, x1, y1 = _scale_rect(rect, w, h, y_off=y_off)
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w, x1), min(h, y1)
        if x1 <= x0 or y1 <= y0:
            continue
        reg = img[y0:y1, x0:x1].astype(int)
        col = COLOURS[who]
        mask = (np.abs(reg - np.array(col)).max(axis=2) <= TOL)
        if mask.any():
            drawn += 1
        runs, prev = 0, False
        for c in range(mask.shape[1]):
            on = mask[:, c].sum() >= BAR_MIN
            if on and not prev:
                runs += 1
            prev = on
        out[who] = runs
    out["ready"] = drawn == 2
    return out


def poll(i: int = 0, path: str | Path | None = None) -> dict | None:
    """Grab one frame; return tally dict or None if grab fails."""
    import nidlinux as n

    path = Path(path) if path else OUT / "tally_poll.png"
    arr = n.frame(i, str(path))
    if arr is None:
        return None
    return read(arr)


def poll_from_path(path: str | Path) -> dict:
    import winner_check as w

    return read(w.load_png(Path(path)))


def delta(before: dict | None, after: dict | None) -> dict | None:
    """Δ per colour when both snapshots are ready; else None."""
    if not before or not after or not before.get("ready") or not after.get("ready"):
        return None
    return {
        "yellow": int(after["yellow"]) - int(before["yellow"]),
        "orange": int(after["orange"]) - int(before["orange"]),
        "before": {"yellow": before["yellow"], "orange": before["orange"]},
        "after": {"yellow": after["yellow"], "orange": after["orange"]},
    }


def rewards_from_delta(d: dict, motion=None, still_pen=0.0, walk_steps=5) -> dict:
    """Pau lane F: signed = ΔORANGE − ΔYELLOW; P2=orange gets signed, P1=yellow gets −signed.

    Walking penalty is not part of Pau's definition; kept as 0 by default for B5 rounds.
    """
    signed = float(d["orange"]) - float(d["yellow"])
    out = {}
    for w, sign in (("P1", -1.0), ("P2", 1.0)):
        moved = ((motion or {}).get(w) or {}).get("moved_steps", 0)
        walked = moved >= walk_steps
        r = sign * signed - (0.0 if walked else still_pen)
        out[w] = {
            "reward": round(r, 4),
            "kill": 0,
            "death": 0,
            "moved_steps": moved,
            "walked": walked,
            "delta_orange": d["orange"],
            "delta_yellow": d["yellow"],
            "signed_orange_minus_yellow": signed,
        }
    return out


def implied_delta(winner: str | None) -> dict | None:
    """When READY baseline is missing: one win for the wordmark colour."""
    if winner == "yellow":
        return {"yellow": 1, "orange": 0, "before": None, "after": None, "source": "wordmark"}
    if winner == "orange":
        return {"yellow": 0, "orange": 1, "before": None, "after": None, "source": "wordmark"}
    return None
