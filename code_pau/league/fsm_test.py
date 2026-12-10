"""Offline unit tests for league/fsm.py (`3835740` + `2903709` §2)."""
import math, os, struct, tempfile, unittest

from league import fsm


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

    def test_record_sane_and_has_ended(self):
        buf = bytearray(fsm.REC)
        struct.pack_into("<I", buf, 0x04, fsm.LIVE_DW1)
        struct.pack_into("<III", buf, 0xB4, 140000, 244, 659)
        struct.pack_into("<fff", buf, 0xD8, 1.0, 0.0, 0.0)
        struct.pack_into("<ff", buf, 0xEC, 937.0, 192.0)
        rec = fsm.decode_record(bytes(buf), 0x18e0000)
        self.assertTrue(fsm.sane(rec))

        # ID > 200000 (reconciled with identity.py:152) and NaN are rejected
        bad_id = dict(rec, id=250000)
        bad_nan = dict(rec, x=float("nan"))
        self.assertFalse(fsm.sane(bad_id))
        self.assertFalse(fsm.sane(bad_nan))

        # Dynamic end-room + 0-flicker + forfeit
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 0, 20], {32: 1, 26: 2}), 1)
        self.assertEqual(fsm.has_ended([29, 30, 31, 32, 0, 20], {26: 1, 32: 2}), 2)
        self.assertEqual(fsm.has_ended([29, 20], {32: 1, 26: 2}), "unknown")


if __name__ == "__main__":
    unittest.main()
