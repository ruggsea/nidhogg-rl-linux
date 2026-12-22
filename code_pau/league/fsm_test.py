"""Offline unit tests for league/fsm.py (`3835740` + `2903709` §2)."""
import os, tempfile, unittest

from league import fsm
from league.testkit import make_rec


class FsmTest(unittest.TestCase):
    def test_rotation_12h_midnight_and_backward_jump(self):
        with tempfile.TemporaryDirectory() as d:
            inst = os.path.join(d, "inst", "0", "pfx", "drive_c", "users", "steamuser", "AppData", "Roaming", "Nidhogg")
            os.makedirs(inst)
            old_farm = os.environ.get("NIDFARM")
            os.environ["NIDFARM"] = d
            try:
                cur_p = os.path.join(inst, "online.log")
                prev_p = os.path.join(inst, "online_prev.log")
                # Cold launch: missing file returns empty cleanly
                rows, meta = fsm.online_log(0, include_prev=True)
                self.assertEqual(rows, [])
                self.assertTrue(meta["monotone"])

                # Launch 1 (becomes online_prev.log), crossing midnight 23:59:58 -> 0:00:02
                with open(prev_p, "w") as fh:
                    fh.write(
                        "Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/10/2026 11:59:58 PM\n"
                        "23:59:58 H1 [room] rOnlineLobby (flow 4, round ready-up, tournament -)\n"
                        "0:00:02 H1 [room] rCastleCenter (flow 4, round ready-up, tournament -)\n"
                    )
                # Launch 2 (PM header + 24h lines)
                with open(cur_p, "w") as fh:
                    fh.write(
                        "Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/10/2026 8:34:20 PM\n"
                        "20:34:20 H1 [room] rOnlineLobby (flow 4, round ready-up, tournament -)\n"
                    )
                tailer = fsm.LogTailer(0, path=cur_p)
                self.assertEqual(tailer.poll(), [])
                rows, meta = fsm.online_log(0, include_prev=True)
                self.assertEqual([r["room"] for r in rows], ["rOnlineLobby", "rCastleCenter", "rOnlineLobby"])
                self.assertTrue(meta["monotone"])
                self.assertEqual(rows[1]["t"] - rows[0]["t"], 4)

                # Transient partial/empty file is ignored cleanly
                with open(cur_p, "wb") as fh:
                    fh.write(b"")
                self.assertIsNone(fsm.parse_online_log(cur_p))
                self.assertEqual(tailer.poll(), [])

                # Rotation to a new launch + backward jump detection
                with open(cur_p, "w") as fh:
                    fh.write(
                        "Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/10/2026 1:57:01 AM\n"
                        "1:57:10 H1 [room] rCastleCenter (flow 4, round ready-up, tournament -)\n"
                        "1:51:45 H1 [room] rCastleRightA (flow 4, round ready-up, tournament -)\n"
                    )
                new_rows = tailer.poll()
                self.assertEqual(len(new_rows), 2)
                self.assertEqual(new_rows[0]["gen"], 1)
                self.assertFalse(tailer.monotone)
                self.assertEqual(len(tailer.backward_jumps), 1)
            finally:
                if old_farm is None:
                    os.environ.pop("NIDFARM", None)
                else:
                    os.environ["NIDFARM"] = old_farm

    def test_midnight_rollover_after_idle_gap_past_hour_one(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "online.log")
            with open(p, "w") as fh:
                fh.write("Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/15/2026 6:03:44 PM\n"
                         "23:10:19 H1 [room] rCastleRightA (flow 4, round ready-up, tournament -)\n"
                         "1:46:00 H1 [room] rCastleCenter (flow 4, round ready-up, tournament -)\n")
            parsed = fsm.parse_online_log(p)
            self.assertTrue(parsed["monotone"])
            self.assertEqual(parsed["rows"][1]["t"] - parsed["rows"][0]["t"], 2 * 3600 + 35 * 60 + 41)

    def test_record_sane_and_has_ended(self):
        rec = fsm.decode_record(make_rec(140000, 244, spr=659), 0x18e0000)
        self.assertTrue(fsm.sane(rec))

        # IDs up to ID_MAX (100_000_000) accepted (including >1_000_000 after long GameMaker uptime); float bit-patterns (~1.0e9) and NaN rejected
        self.assertTrue(fsm.sane(dict(rec, id=200996)))
        self.assertTrue(fsm.sane(dict(rec, id=1_000_282)))
        bad_id = dict(rec, id=1_061_486_592)
        bad_nan = dict(rec, x=float("nan"))
        self.assertFalse(fsm.sane(bad_id))
        self.assertFalse(fsm.sane(bad_nan))

        ft_hi = fsm.Fighters(pid=99)
        ft_hi.pin(1, 0x1d876c00, 1_000_282, 155)
        ft_hi.pin(2, 0x1d8a4200, 1_000_279, 244)
        r_hi = {0x1d876c00: make_rec(1_000_282, 155, 512, 1.0), 0x1d8a4200: make_rec(1_000_279, 244, 659, -1.0)}
        st_hi = ft_hi.read(mem_many_fn=lambda _p, reqs: [r_hi[a] for a, _sz, _t in reqs])
        self.assertTrue(st_hi[1]["ok"] and st_hi[1]["alive"] and st_hi[1]["id_ok"])
        self.assertTrue(st_hi[2]["ok"] and st_hi[2]["alive"] and st_hi[2]["id_ok"])

        # Dynamic end-room + 0-flicker + forfeit
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 0, 20], {32: 1, 26: 2}), 1)
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 0, 20], {26: 1, 32: 2}), 2)
        self.assertEqual(fsm.has_ended([29, 20], {32: 1, 26: 2}), "unknown")

    def test_type74_body_record_facing_overrides_frozen_controller(self):
        c1 = make_rec(140000, 155, 100, 1.0)
        c2 = make_rec(140050, 244, 200, 1.0)
        b1 = make_rec(140001, 74, 777, -1.0)
        b2 = make_rec(140051, 74, 888, 1.0)
        b2_bad_id = make_rec(140099, 74, 888, -1.0)

        regs = [(0x1000, 0x1040), (0x2000, 0x2000 + 2 * fsm.REC), (0x3000, 0x3000 + fsm.REC)]
        mem = {0x1000: b"\x00" * 0x40, 0x2000: bytearray(fsm.REC) + b1, 0x3000: b2}
        blobs = {0x18e0000: c1, 0x18f0000: c2, 0x2000 + fsm.REC: b1, 0x3000: b2}

        ft = fsm.Fighters(pid=99)
        ft.pin(1, 0x18e0000, 140000, 155)
        ft.pin(2, 0x18f0000, 140050, 244)
        bodies = ft.bind_bodies(regions_fn=lambda _p: regs, mem_fn=lambda _p, a, sz, _t: bytes(mem[a])[:sz])
        self.assertEqual(bodies, {1: 0x2000 + fsm.REC, 2: 0x3000})

        st = ft.read(mem_many_fn=lambda _p, reqs: [blobs[a] for a, _sz, _t in reqs])
        self.assertEqual(st[1]["rec"]["facing"], -1.0)
        self.assertEqual(st[1]["rec"]["body_spr"], 777)
        self.assertTrue(st[1]["rec"]["facing_ok"])
        self.assertEqual(st[2]["rec"]["facing"], 1.0)
        self.assertEqual(st[2]["rec"]["body_spr"], 888)
        self.assertTrue(st[2]["rec"]["facing_ok"])

        # Mismatched body id must not fall back to frozen controller +0xD8=1.0
        blobs[0x3000] = b2_bad_id
        st2 = ft.read(mem_many_fn=lambda _p, reqs: [blobs[a] for a, _sz, _t in reqs])
        self.assertEqual(st2[2]["rec"]["facing"], 0.0)
        self.assertFalse(st2[2]["rec"]["facing_ok"])

    def test_find_body_records_local_window_fast_path_and_slots_filter(self):
        b1 = make_rec(140001, 74, 777, -1.0)
        # Large (>4MB) region at 0x1000000..0x2000000; pinned addr at 0x1800000 -> fast window starts at 0x1600000
        seen_reads = []
        def mem_fn(_p, a, sz, _t):
            seen_reads.append((a, sz))
            if a == 0x1600000:
                buf = bytearray(sz)
                buf[0x10000:0x10000 + fsm.REC] = b1
                return bytes(buf)
            return b"\x00" * sz
        ft = fsm.Fighters(pid=99)
        ft.pin(1, 0x1800000, 140000, 155)
        ft.pin(2, 0x1810000, 140050, 244)
        bodies = ft.bind_bodies(slots=(1,), regions_fn=lambda _p: [(0x1000000, 0x2000000)], mem_fn=mem_fn)
        self.assertEqual(bodies, {1: 0x1610000})
        self.assertEqual(len(seen_reads), 1)
        self.assertEqual(seen_reads[0][0], 0x1600000)

    def test_is_live_requires_arena_both_alive_and_not_paused(self):
        alive = {1: {"alive": True}, 2: {"alive": True}}
        self.assertTrue(fsm.is_live(29, alive))
        self.assertTrue(fsm.is_live(30, alive))
        self.assertFalse(fsm.is_live(20, alive))
        self.assertFalse(fsm.is_live(4, alive))
        self.assertFalse(fsm.is_live(29, {1: {"alive": True}, 2: {"alive": False}}))
        self.assertFalse(fsm.is_live(29, {1: {"alive": True}}))
        self.assertFalse(fsm.is_live(29, alive, paused=True))


    def test_cached_census_ttl_and_refresh(self):
        from tools import identity as ident
        calls = []
        def fake(pid, **kw):
            calls.append(pid)
            return [{"type": 155, "y": 192.0, "x": 1.0, "id": 100001}]
        orig = ident.census
        try:
            ident.census = fake
            r1, ms1 = ident.cached_census(424242, ttl=10.0)
            r2, ms2 = ident.cached_census(424242, ttl=10.0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(r1, r2)
            self.assertGreaterEqual(ms1, 0.0)
            self.assertEqual(ms2, ms1)
            r3, _ms3 = ident.cached_census(424242, ttl=-1.0)
            self.assertEqual(len(calls), 2)
            self.assertEqual(r3, r1)
        finally:
            ident.census = orig
            ident.CENSUS_CACHE.clear()

    def test_room_pid_cache_avoids_per_call_proc_scan(self):
        orig, calls = fsm.s.pid_of, []
        def fake(i):
            calls.append(i)
            return 424242
        fsm.s.pid_of = fake
        fsm._PID_CACHE.clear()
        try:
            self.assertEqual(fsm._pid_cached(7), 424242)
            self.assertEqual(fsm._pid_cached(7), 424242)
            self.assertEqual(calls, [7])
        finally:
            fsm.s.pid_of = orig
            fsm._PID_CACHE.clear()

if __name__ == "__main__":
    unittest.main()
