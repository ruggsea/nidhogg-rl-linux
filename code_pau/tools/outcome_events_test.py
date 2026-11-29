#!/usr/bin/env python3
"""Fixture test for event-tied outcome fields (no game needed).

Feeds ``outcome_events.OutcomeTracker`` a fixed sample stream and prints the result as
one JSON line, so a claim and its falsifier read the same deterministic behaviour.

Stream (room, p1_alive, p2_alive):
  arena 29 both alive            -> no event
  1 sample with P1=0             -> a flicker, must NOT become a death
  P2=0 for 4 samples             -> a death: P2 died, P1 wins the round
  room -> 20 (rMatchStats)       -> a room event that leaves the arena

  python3 code_pau/tools/outcome_events_test.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from outcome_events import (InstanceDeathTracker, OutcomeTracker,  # noqa: E402
                            summarize_fixture, summarize_instance_fixture)

SAMPLES = ([(29, 1, 1)] * 3 + [(29, 0, 1)] + [(29, 1, 1)] * 2
           + [(29, 1, 0)] * 4 + [(29, 1, 1)] * 2 + [(20, 1, 1)] * 3)

# Critic 2026-11-29T09:40Z defect 3 fixtures. Instance ids: orange = P2, yellow = P1.
# (a) a death: orange drops to 0 then recreates 3 ticks later -> 1 death.
INST_DEATH = ([(100, 200)] * 5 + [(0, 200)] * 3 + [(101, 200)] * 5)
# (b) the idle-control leak: yellow drops to 0 and STAYS 0 -> no death, one stale read.
INST_STALE = ([(100, 200)] * 5 + [(100, 0)] * 40)


def _instance(samples):
    s, ev = summarize_instance_fixture(samples)
    return {"deaths": s["deaths"], "stale": s["stale"],
            "events": [e for e in ev if e["kind"] == "death"]}


def main():
    summary, events = summarize_fixture(SAMPLES)
    deaths = [e for e in events if e["kind"] == "death"]
    rooms = [e for e in events if e["kind"] == "room"]
    print(json.dumps({
        "summary": summary,
        "deaths": deaths,
        "rooms": rooms,
        "deaths_n": len(deaths),
        "rounds_left_arena": sum(1 for e in rooms if e["left_arena"]),
        "instance_death": _instance(INST_DEATH),
        "instance_stale": _instance(INST_STALE),
    }))


if __name__ == "__main__":
    main()