#!/bin/bash
# Play against the trained agent. Window stays visible (muted).
# Default: TRAINING match vs CPU with the neuro policy (P1).
# Optional human can watch / interrupt; outcome is recorded to results/runs/plan09_demo.json
#
#   ./play_vs_agent.sh [seconds] [weights.json]
set -e
cd "$(dirname "$0")"
pkill -f train_win.py 2>/dev/null || true
pkill -f train_state.py 2>/dev/null || true
sleep 1
SECONDS_ARG="${1:-120}"
WEIGHTS="${2:-/tmp/nid_handedit_win.json}"
if [ ! -f "$WEIGHTS" ]; then
  WEIGHTS="/tmp/nid_best_win.json"
fi
export NID_ORDERS=1
export NID_SKIP_DOCTOR=1
# Prefer repo venv if present, else system python3
if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
else
  PY=/usr/bin/python3
fi
exec "$PY" -u - <<PY
import json, os, time, sys
import numpy as np
import neuro as N
import train_state as TS
import train_win as W

seconds = float("${SECONDS_ARG}")
wpath = "${WEIGHTS}"
os.environ["NID_ORDERS"] = "1"
print("play_vs_agent: weights", wpath, "seconds", seconds, flush=True)
w = np.array(json.load(open(wpath))["weights"], dtype=float)

os.system('pkill -f "MacOS/Nidhogg" 2>/dev/null')
time.sleep(1.5)
try:
    os.chmod(TS.PREFS, 0o644)
except OSError:
    pass
with open(TS.PREFS, "w") as f:
    f.write(open(TS.MUTED_PREFS).read())

mgr = TS.InstanceManager(iid=0)
mgr.launch()
time.sleep(TS.BOOT_WAIT)
ok = mgr.run_entry()
print("entry", ok, "alive", mgr.alive(), flush=True)
try:
    mgr._raise_speed()
except Exception:
    pass
try:
    mgr.bind_by_response()
except Exception as e:
    print("bind", e, flush=True)

rng = np.random.default_rng(7)
won = lost = 0
events = []
prev = W.read_room_now(0)
t0 = time.time()
last_pay = 0.0
print("DEMO_START - agent drives P1/yellow; window is visible. Fight!", flush=True)
while time.time() - t0 < seconds:
    room = W.read_room_now(0)
    rc = W.room_change_round(prev, room, True)
    if rc is not None and time.time() - last_pay > 1.0:
        if rc == "won":
            won += 1
        else:
            lost += 1
        events.append({"t": round(time.time()-t0,1), "from": prev, "to": room, "outcome": rc})
        print(f"  round {rc} room {prev}->{room} ({won}-{lost})", flush=True)
        last_pay = time.time()
        mgr.press(13)
    if room is not None:
        prev = room
    st = W.state_of(mgr) if hasattr(W, "state_of") else W.read_state(0)
    if st is None:
        time.sleep(0.05)
        continue
    code = N.decide(w, st, rng)
    if code:
        mgr.press(code)
    time.sleep(0.03)

out = {
    "weights": wpath,
    "seconds": seconds,
    "rounds_won": won,
    "rounds_lost": lost,
    "events": events,
    "entry_ok": bool(ok),
    "script": "play_vs_agent.sh",
}
os.makedirs("results/runs", exist_ok=True)
json.dump(out, open("results/runs/plan09_demo.json", "w"), indent=2)
json.dump(out, open("/tmp/nid_plan09_demo.json", "w"), indent=2)
print("DEMO_DONE", out, flush=True)
try:
    mgr.close()
except Exception:
    pass
try:
    os.chmod(TS.PREFS, 0o644)
    open(TS.PREFS, "w").write(open(TS.PRISTINE_PREFS).read())
except OSError:
    pass
PY
