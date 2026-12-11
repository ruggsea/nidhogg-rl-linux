#!/usr/bin/env python3
"""R2 instrument figure: samples per attempt against the 60-sample floor and the 100 ms gap bar.

Reads a `runs.jsonl` (nothing else, no game) and writes results/figures/r2_instrument_<stamp>.png.
Left: samples collected in each attempt's window, floor 60 (PREREG-OPTION2-ADVANCE §2).
Right: the largest gap between samples, bar 100 ms. A row with one sample has no gap and no bar
to clear: `r2_attempt3_duel` is drawn there so the instrument failure is visible, not the round.

  ~/nf-p/venv/bin/python tools/r2_instrument_figure.py <runs.jsonl> [--out PNG]
"""
import argparse
import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FLOOR_N, BAR_MS = 60, 100.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="?", default="/home/ruggsea/nf-p/pau86/results/runs/"
                                             "r2_produced_win/runs.jsonl")
    ap.add_argument("--out", default=None)
    ap.add_argument("--rows", type=int, default=10)
    a = ap.parse_args()
    rows = [json.loads(x) for x in Path(a.runs).read_text().splitlines() if x.strip()][-a.rows:]
    labels = [f"{r.get('attempt') or '-'} {r.get('tag', '')[:22]}" for r in rows]
    bad = [r.get("measured") is not True for r in rows]      # red = the row is not measured
    ns = [r.get("n_samples") or 1 for r in rows]
    gaps = [r.get("max_gap_ms") for r in rows]
    out = Path(a.out or f"results/figures/r2_instrument_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.png")
    out.parent.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    ax1.barh(range(len(rows)), ns, color=["#b04a3f" if b else "#3f6b8a" for b in bad])
    ax1.axvline(FLOOR_N, color="k", ls="--", lw=1)
    ax1.text(FLOOR_N, len(rows) - 0.4, f" floor {FLOOR_N} samples", fontsize=8)
    ax1.set_xlabel("samples collected in the window (log scale, 1 = no samples)")
    ax1.set_yticks(range(len(rows)))
    ax1.set_yticklabels(labels, fontsize=7)
    ax1.set_xscale("log")
    ax1.invert_yaxis()

    gvals = [g if g is not None else 0.0 for g in gaps]
    ax2.barh(range(len(rows)), gvals, color=["#b04a3f" if b else "#3f6b8a" for b in bad])
    ax2.axvline(BAR_MS, color="k", ls="--", lw=1)
    ax2.text(BAR_MS, len(rows) - 0.4, f" bar {BAR_MS:.0f} ms", fontsize=8)
    for i, g in enumerate(gaps):
        if g is None:
            ax2.text(1.0, i, "no gap measurable", fontsize=7, va="center")
    ax2.set_xlabel("largest gap between samples (ms, log scale)")
    ax2.set_yticks(range(len(rows)))
    ax2.set_yticklabels([])
    ax2.set_xscale("log")
    ax2.invert_yaxis()
    fig.suptitle("R2 instrument: can the row see a room change? (red = row is not measured)")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
