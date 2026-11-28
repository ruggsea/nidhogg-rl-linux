#!/usr/bin/env python3
"""round_reward.py — step 03: wire the VERIFIED round signal into the reward.

The round signal verified in step 02 is the IN-MATCH DEATH TELEPORT: a bound fighter's x
jumps > JUMP px in one sample (walk is ~1-3 px/sample at the spy's 61.4 Hz). Whichever
fighter teleports is the one that DIED this round; the round goes to the other. This is
independent of lane C's still-unresolved per-process score field, so the reward can be
wired NOW.

    reward_step = -1 (P1/yellow died = we lost)  |  +1 (P2/orange died = we won)
    fitness     = 10*rounds_won - 6*rounds_lost + 30*match_won   (train_win.py's formula)

The round term fires ONLY on the observed transition (a > JUMP px single-sample jump), never
on normal movement or the round-over screen. `main()` proves it live: it enters a match,
drives P1 into P2 (so P1 dies), and prints the reward trace + the fitness delta.

    NIDFARM=~/.nidfarm-r NID_GAME_DIR=~/nidfarm/game NID_PROTON=.../proton \
    NID_DISPLAY_BASE=70 PATH=~/nidroot/wrap-bin:$PATH NIDART=/tmp/nidart-r-ruggsea \
    python3 tools/round_reward.py
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path("/home/ruggsea/pau-tree").resolve()))
import nidlinux as n      # noqa: E402
import nidstate as s      # noqa: E402

ART = Path(os.environ.get("NIDART", "/tmp/nidart-r-ruggsea"))
ART.mkdir(parents=True, exist_ok=True)
OUT = Path.home() / "nidhogg-pau" / "state" / "round_reward.jsonl"
JUMP = 60.0               # px in one 61 Hz sample: walk is <3 px, a death teleport is >1000
ROUND_WIN, ROUND_LOSS, MATCH_WIN = 10.0, 6.0, 30.0


class DeathRoundReward:
    """Pay a round term ONLY when a death teleport fires. side = the fighter we control."""

    def __init__(self, side="P1"):
        self.side = side
        self._prev1 = None
        self._prev2 = None
        self.rounds_won = 0
        self.rounds_lost = 0
        self.matches_won = 0
        self.fired = []          # (t, who_died, reward) for every transition

    def step(self, p1, p2, t=0.0):
        """One (p1, p2) xy pair -> reward increment (float)."""
        r = 0.0
        if self._prev1 is not None and self._prev2 is not None:
            died1 = self._teleported(self._prev1, p1)
            died2 = self._teleported(self._prev2, p2)
            if died1 and not died2:
                r = -1.0            # P1 (us) died -> round lost
                self.rounds_lost += 1
                self.fired.append((round(t, 2), "P1", r))
            elif died2 and not died1:
                r = +1.0            # P2 (opponent) died -> round won
                self.rounds_won += 1
                self.fired.append((round(t, 2), "P2", r))
        self._prev1, self._prev2 = p1, p2
        return r

    @staticmethod
    def _teleported(a, b):
        # a death teleport is a single-sample x jump far beyond walk speed
        return abs(b[0] - a[0]) > JUMP

    def fitness(self):
        return ROUND_WIN * self.rounds_won - ROUND_LOSS * self.rounds_lost \
            + MATCH_WIN * self.matches_won


def boot():
    try:
        n.stop_id(0)
    except Exception:
        pass
    n.start_ids([0])
    t0 = time.time()
    while time.time() - t0 < 300:
        try:
            if n._game_pid(0):
                break
        except KeyError:
            pass
        time.sleep(5)
    time.sleep(10)


def main():
    boot()
    s.ensure_menu(0)
    if not s.enter_match_v2(0, verbose=False):
        print("enter_match_v2 failed"); return 2
    time.sleep(1.0)
    drv = s.find_players_by_input(0, hold=0.4)
    if not (drv and drv.get("P1") and drv.get("P2")):
        print("could not bind both fighters"); return 2
    p1, p2 = drv["P1"], drv["P2"]
    pid = n._game_pid(0)
    print(f"P1={p1:#x} P2={p2:#x}", flush=True)

    def xy(rec):
        x = s.read_x(pid, rec)
        y = s.read_y(pid, rec)
        return (x, y) if (x is not None and y is not None) else None

    rt = DeathRoundReward(side="P1")
    total = 0.0
    fit0 = rt.fitness()
    p1xy = xy(p1); p2xy = xy(p2)
    print(f"start P1={p1xy} P2={p2xy}", flush=True)
    t0 = time.time()
    n.keydown(0, "d")             # drive P1 into P2 -> P1 dies (verified step 02)
    try:
        while time.time() - t0 < 120:
            time.sleep(0.1)
            c1 = xy(p1); c2 = xy(p2)
            if c1 is None and c2 is None:
                break
            if p1xy is not None and p2xy is not None:
                r = rt.step(c1, c2, time.time() - t0)
                total += r
                if r != 0.0:
                    print(f"ROUND TERM FIRED: {rt.fired[-1][1]} died, reward {r:+.1f}, "
                          f"cumulative {total:+.1f}, fitness {rt.fitness():+.1f}", flush=True)
                    break                 # one transition is enough to prove the wiring
            p1xy, p2xy = c1, c2
    finally:
        n.keyup(0, "d")

    fit1 = rt.fitness()
    res = {"pid": pid, "p1": f"{p1:#x}", "p2": f"{p2:#x}",
           "fitness_before": fit0, "fitness_after": fit1, "fitness_delta": fit1 - fit0,
           "rounds_won": rt.rounds_won, "rounds_lost": rt.rounds_lost,
           "transitions": rt.fired, "cumulative_reward": total}
    with OUT.open("a") as f:
        f.write(json.dumps(res) + "\n")
    print(json.dumps(res), flush=True)
    # success iff the round term actually changed the fitness
    return 0 if (fit1 - fit0) != 0 else 1


if __name__ == "__main__":
    sys.exit(main())
