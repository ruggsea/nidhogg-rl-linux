#!/usr/bin/env python3
"""Minimal plan ledger CLI + deterministic PLAN.md renderer over state/plan.json."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
PLAN_JSON = ROOT / "state" / "plan.json"
PLAN_MD = ROOT / "PLAN.md"


def _load(path: Path = PLAN_JSON) -> dict:
    return json.loads(path.read_text())


def _is_done(step: dict) -> bool:
    return step.get("status") == "done" and step.get("done") is not False


def render_markdown(data: dict) -> str:
    steps = data.get("steps", [])
    done_n = sum(1 for s in steps if _is_done(s))
    lines = [
        "# PLAN",
        "",
        f"{done_n}/{len(steps)} steps done.",
        "",
        "> Legacy pre-league milestone ledger (`state/plan.json`, updated "
        f"`{data.get('updated', 'unknown')}`). Active `nid-league` stage gates live in "
        "[`PLAN_SELFPLAY.md`](PLAN_SELFPLAY.md) and [`docs/STATE.md`](docs/STATE.md).",
        "",
        "Rendered from `state/plan.json` by `tools/plan.py render`. Do not edit by hand.",
        "",
    ]
    for s in steps:
        st = s.get("status", "open")
        mark = "x" if _is_done(s) else ("!" if st == "blocked" else " ")
        lines.append(f"- [{mark}] **{s['id']}** {s['title']}")
        for key in ("accept", "evidence", "reason", "reopened"):
            val = s.get(key)
            if val:
                lines.append(f"      {key}: `{val}`" if key == "evidence" else f"      {key}: {val}")
    return "\n".join(lines) + "\n"


def _save(data: dict, json_path: Path = PLAN_JSON, md_path: Path = PLAN_MD) -> None:
    data["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    json_path.write_text(json.dumps(data, indent=2) + "\n")
    md_path.write_text(render_markdown(data))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Inspect or render state/plan.json -> PLAN.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    sub.add_parser("next")
    sub.add_parser("render")
    p_done = sub.add_parser("done")
    p_done.add_argument("id")
    p_done.add_argument("--evidence", required=True)
    p_blk = sub.add_parser("block")
    p_blk.add_argument("id")
    p_blk.add_argument("--reason", required=True)
    args = ap.parse_args(argv)

    data = _load()
    if args.cmd == "show":
        done_n = sum(1 for s in data["steps"] if _is_done(s))
        print(f"{done_n}/{len(data['steps'])} done (updated {data.get('updated')})")
        for s in data["steps"]:
            tag = "done" if _is_done(s) else s.get("status", "open")
            print(f"  {s['id']} [{tag:7s}] {s['title']}")
        return 0
    if args.cmd == "next":
        for s in data["steps"]:
            if not _is_done(s) and s.get("status") != "blocked":
                print(f"{s['id']} [{s.get('status', 'open')}] {s['title']}")
                return 0
        print("all steps done or blocked")
        return 0
    if args.cmd == "render":
        PLAN_MD.write_text(render_markdown(data))
        print(f"rendered {PLAN_MD.name} from {PLAN_JSON.relative_to(ROOT)}")
        return 0

    matches = [s for s in data["steps"] if s["id"] == args.id]
    if not matches:
        print(f"unknown step id: {args.id}", file=sys.stderr)
        return 2
    step = matches[0]
    if args.cmd == "done":
        if not args.evidence.strip():
            print("done requires non-empty --evidence", file=sys.stderr)
            return 2
        step["status"], step["done"], step["evidence"] = "done", True, args.evidence.strip()
        step["closed"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    else:
        step["status"], step["done"], step["reason"] = "blocked", False, args.reason.strip()
    _save(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
