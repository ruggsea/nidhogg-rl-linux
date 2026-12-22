import sys, time
sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n
from tools import round_tally_probe as rtp
from tools import identity_press_pixels as ipp
pid = rtp.pid_of(0); base = rtp.mr.exe_base(pid)
print("pid", pid, "room", rtp.read_room(pid, base), flush=True)
print("BEFORE recs", ipp.records(pid), flush=True)
n.grab(0, "/home/ruggsea/nf-p/pau86/results/runs/r1d_warmup_20261201T040302Z/before_left.png")
n.spy_keydown(pid, "Left")
time.sleep(2.0)
n.spy_keyup(pid, "Left")
time.sleep(0.6)
print("AFTER  recs", ipp.records(pid), flush=True)
n.grab(0, "/home/ruggsea/nf-p/pau86/results/runs/r1d_warmup_20261201T040302Z/after_left.png")
print("room", rtp.read_room(pid, base), flush=True)
