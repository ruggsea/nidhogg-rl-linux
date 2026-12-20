"""Offline unit tests for code_pau/tools/clip_recorder.py (zero X11 / live game required)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from tools import clip_recorder as cr


class _FakeGrabber:
    def __init__(self, w=320, h=200):
        self.x, self.y, self.w, self.h = 160, 149, w, h
        self.display_name = ":88"
        self.window_name = "Nidhogg (test)"
        self.n = 0

    def grab_rgb(self) -> bytes:
        v = self.n % 256
        self.n += 1
        return bytes([v]) * (self.w * self.h * 3)


def _fake_encode(frames, width, height, fps, out_mp4, **kw):
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    with open(out_mp4, "wb") as fh:
        fh.write(f"FAKE_MP4:{width}x{height}:{len(frames)}:{fps}".encode())
    return 0.012


class ClipRecorderTest(unittest.TestCase):
    def test_save_reason_selects_only_wins_and_every_10th(self):
        self.assertIsNone(cr.save_reason({"episode_id": 1, "outcome": "timeout"}, 10))
        self.assertIsNone(cr.save_reason({"episode_id": 7, "outcome": "loss"}, 10))
        self.assertIsNone(cr.save_reason({"episode_id": 10, "outcome": "aborted"}, 10))
        self.assertEqual(cr.save_reason({"episode_id": 3, "outcome": "win"}, 10), "win")
        self.assertEqual(cr.save_reason({"episode_id": 10, "outcome": "timeout"}, 10), "every_10th")
        self.assertEqual(cr.save_reason({"episode_id": 20, "outcome": "win"}, 10), "win+every_10th")

    def test_jsonl_tailer_skips_existing_and_buffers_partial_lines(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "matches.jsonl")
            with open(p, "w") as fh:
                fh.write(json.dumps({"episode_id": 1, "outcome": "win"}) + "\n")
            tail = cr.JsonlTailer(p, start_at_end=True)
            self.assertEqual(tail.poll(), [])
            with open(p, "a") as fh:
                fh.write('{"episode_id": 2, "out')
            self.assertEqual(tail.poll(), [])
            with open(p, "a") as fh:
                fh.write('come": "timeout"}\n')
            self.assertEqual(tail.poll(), [{"episode_id": 2, "outcome": "timeout"}])

    def test_recorder_saves_win_and_10th_and_drops_others_with_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            run_dir = os.path.join(td, "s3_v10")
            out_dir = os.path.join(td, "s3_v10_clips")
            os.makedirs(run_dir)
            mp = os.path.join(run_dir, "matches.jsonl")
            with open(mp, "w") as fh:
                fh.write(json.dumps({"episode_id": 1, "outcome": "win"}) + "\n")  # pre-existing, must be ignored
            now = [100.0]
            rec = cr.ClipRecorder(
                _FakeGrabber(), mp, out_dir, fps=15.0, every_n=10,
                encode_fn=_fake_encode, clock=lambda: now[0], sleep_fn=lambda _s: None,
            )
            rec.start_writer()
            try:
                # Match 2 (timeout, NOT saved)
                for _ in range(15):
                    rec.step_once(); now[0] += 1.0 / 15.0
                with open(mp, "a") as fh:
                    fh.write(json.dumps({"episode_id": 2, "global_match": 2, "outcome": "timeout", "duration_s": 1.0}) + "\n")
                rec.step_once(); now[0] += 1.0 / 15.0

                # Match 3 (win -> SAVED)
                for _ in range(15):
                    rec.step_once(); now[0] += 1.0 / 15.0
                with open(mp, "a") as fh:
                    fh.write(json.dumps({"episode_id": 3, "global_match": 3, "outcome": "win", "duration_s": 1.0, "opp_id": "s2_anchor", "room_seq": [29, 30, 31, 32], "config_hash": "abc"}) + "\n")
                rec.step_once(); now[0] += 1.0 / 15.0

                # Match 10 (timeout, every 10th -> SAVED)
                for _ in range(15):
                    rec.step_once(); now[0] += 1.0 / 15.0
                with open(mp, "a") as fh:
                    fh.write(json.dumps({"episode_id": 10, "global_match": 10, "outcome": "timeout", "duration_s": 1.0, "opp_id": "scripted_anchor", "room_seq": [29]}) + "\n")
                rec.step_once(); now[0] += 1.0 / 15.0
            finally:
                rec.stop_writer()

            files = sorted(os.listdir(out_dir))
            self.assertEqual(files, ["000003.json", "000003.mp4", "000010.json", "000010.mp4"])
            with open(os.path.join(out_dir, "000003.json")) as fh:
                m3 = json.load(fh)
            self.assertEqual(m3["episode_id"], 3)
            self.assertEqual(m3["saved_reason"], "win")
            self.assertEqual(m3["crop_box"], [160, 149, 320, 200])
            self.assertGreaterEqual(m3["frame_count"], 15)
            self.assertEqual(m3["frame_count"], len(m3["frame_rel_t_s"]))
            self.assertEqual(m3["config_hash"], "abc")
            with open(os.path.join(out_dir, "000010.json")) as fh:
                m10 = json.load(fh)
            self.assertEqual(m10["saved_reason"], "every_10th")

    def test_run_resets_pacing_after_stall_instead_of_bursting(self):
        with tempfile.TemporaryDirectory() as td:
            mp = os.path.join(td, "matches.jsonl")
            out_dir = os.path.join(td, "clips")
            now = [100.0]
            sleeps: list[float] = []
            step_calls = [0]

            class _StallingGrabber(_FakeGrabber):
                def grab_rgb(self) -> bytes:
                    step_calls[0] += 1
                    if step_calls[0] == 2:
                        now[0] += 5.0  # Simulate 5 s host preemption stall
                    return super().grab_rgb()

            def _fake_sleep(dt: float):
                sleeps.append(dt)
                now[0] += dt

            rec = cr.ClipRecorder(
                _StallingGrabber(), mp, out_dir, fps=15.0,
                encode_fn=_fake_encode, clock=lambda: now[0], sleep_fn=_fake_sleep,
            )
            # Stop after 5 grabs so we inspect sleep behavior immediately after the stall.
            orig_step = rec.step_once

            def _bounded_step():
                r = orig_step()
                if step_calls[0] >= 5:
                    rec._stop = True
                return r

            rec.step_once = _bounded_step
            rec.run()
            self.assertEqual(step_calls[0], 5)
            # After grab 2 stalls 5 s, grabs 3 and 4 must sleep ~1/15 s rather than zero-sleep bursting.
            self.assertGreaterEqual(len(sleeps), 3)
            for dt in sleeps[1:]:
                self.assertAlmostEqual(dt, 1.0 / 15.0, places=4)


if __name__ == "__main__":
    unittest.main()
