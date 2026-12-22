#!/usr/bin/env python3
"""Standalone read-only X11 clip recorder sidecar for real Nidhogg footage (Trackmania-style montage).

Tails <run_dir>/matches.jsonl without touching league/*.py, nidlinux, or config_hash.
Grabs native 320x200 RGB frames from the X11 Nidhogg window on :88 at ~15 fps into a bounded
rotating memory ring (no live ffmpeg process during play). When a match finishes, saves
<out_dir>/<episode_id:06d>.mp4 + .json ONLY if outcome == "win" or episode_id % every_n == 0.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import queue
import signal
import subprocess
import threading
import time
from typing import Callable, Optional

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"

import numpy as np

DEFAULT_FFMPEG = os.path.expanduser("~/nf-p/nidroot/wrap-bin/ffmpeg")
DEFAULT_DISPLAY = ":88"
DEFAULT_FPS = 15.0
DEFAULT_EVERY_N = 10
DEFAULT_BUF_SECONDS = 150.0
DEFAULT_CRF = 16
DEFAULT_PRESET = "veryfast"


def find_game_window(disp, prefix: str = "Nidhogg"):
    """Find viewable X11 window whose WM name starts with `prefix`; returns (x, y, w, h, name)."""
    from Xlib import X

    root = disp.screen().root
    found = []

    def walk(win, ox=0, oy=0):
        try:
            g = win.get_geometry()
            a = win.get_attributes()
        except Exception:
            return
        if a.map_state != X.IsViewable:
            return
        wx, wy = ox + int(g.x), oy + int(g.y)
        try:
            nm = win.get_wm_name() or ""
        except Exception:
            nm = ""
        if nm.startswith(prefix) and g.width >= 200 and g.height >= 150:
            found.append((wx, wy, int(g.width), int(g.height), nm))
            return
        try:
            for ch in win.query_tree().children:
                walk(ch, wx, wy)
        except Exception:
            return

    walk(root)
    if found:
        return found[0]
    rg = root.get_geometry()
    return (0, 0, int(rg.width), int(rg.height), "root")


class X11Grabber:
    """Read-only Xlib root-image crop grabber (zero input events, zero spy/mem reads)."""

    def __init__(self, display_name: str = DEFAULT_DISPLAY, window_prefix: str = "Nidhogg"):
        from Xlib import X, display

        self._X = X
        self.display_name = display_name
        self.window_prefix = window_prefix
        self.disp = display.Display(display_name)
        self.root = self.disp.screen().root
        self.refresh_geometry()

    def refresh_geometry(self):
        self.x, self.y, self.w, self.h, self.window_name = find_game_window(self.disp, self.window_prefix)
        return self.x, self.y, self.w, self.h, self.window_name

    def grab_rgb(self) -> bytes:
        try:
            im = self.root.get_image(self.x, self.y, self.w, self.h, self._X.ZPixmap, 0xFFFFFFFF)
        except Exception:
            self.refresh_geometry()
            im = self.root.get_image(self.x, self.y, self.w, self.h, self._X.ZPixmap, 0xFFFFFFFF)
        # X11 ZPixmap 24/32-bit on little-endian is BGRX -> packed RGB24 bytes.
        return np.frombuffer(im.data, dtype=np.uint8).reshape(self.h, self.w, 4)[:, :, 2::-1].tobytes()

    def close(self):
        try:
            self.disp.close()
        except Exception:
            pass


def save_reason(rec: dict, every_n: int = DEFAULT_EVERY_N) -> Optional[str]:
    """Return save reason string if match should be archived, else None."""
    if rec.get("outcome") == "aborted":
        return None
    ep = int(rec.get("episode_id", rec.get("global_match", 0)) or 0)
    is_win = rec.get("outcome") == "win"
    is_nth = every_n > 0 and ep > 0 and (ep % every_n == 0)
    if is_win and is_nth:
        return "win+every_10th" if every_n == 10 else f"win+every_{every_n}th"
    if is_win:
        return "win"
    if is_nth:
        return "every_10th" if every_n == 10 else f"every_{every_n}th"
    return None


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class JsonlTailer:
    """Byte-offset JSONL tailer that never returns partial lines."""

    def __init__(self, path: str, start_at_end: bool = True):
        self.path = path
        self.offset = 0
        if start_at_end and os.path.exists(path):
            self.offset = os.path.getsize(path)

    def poll(self) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        size = os.path.getsize(self.path)
        if size < self.offset:
            self.offset = 0
        if size == self.offset:
            return []
        out = []
        with open(self.path, "rb") as fh:
            fh.seek(self.offset)
            data = fh.read()
        nl = data.rfind(b"\n")
        if nl < 0:
            return []
        chunk = data[: nl + 1]
        self.offset += len(chunk)
        for line in chunk.decode("utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                out.append(json.loads(s))
            except json.JSONDecodeError:
                continue
        return out


def encode_mp4(
    frames: list[bytes],
    width: int,
    height: int,
    fps: float,
    out_mp4: str,
    ffmpeg_bin: str = DEFAULT_FFMPEG,
    preset: str = DEFAULT_PRESET,
    crf: int = DEFAULT_CRF,
    threads: int = 1,
) -> float:
    """Encode packed rgb24 frames into an atomic H.264 yuv420p MP4; return encode seconds."""
    if not frames:
        raise ValueError("cannot encode empty frame list")
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    tmp_mp4 = f"{out_mp4}.tmp.{os.getpid()}.mp4"
    t0 = time.perf_counter()
    cmd = [
        ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", f"{fps:.6f}",
        "-i", "pipe:0",
        "-c:v", "libx264", "-preset", preset, "-crf", str(int(crf)),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-threads", str(int(threads)),
        tmp_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for fr in frames:
            proc.stdin.write(fr)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed rc={rc}: {stderr.strip()}")
        os.replace(tmp_mp4, out_mp4)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        if os.path.exists(tmp_mp4):
            os.unlink(tmp_mp4)
        raise
    return round(time.perf_counter() - t0, 3)


def write_clip_pair(
    out_dir: str,
    rec: dict,
    reason: str,
    timestamps: list[float],
    frames: list[bytes],
    width: int,
    height: int,
    fps_target: float,
    t_start: float,
    t_end: float,
    display_name: str,
    window_name: str,
    crop_box: tuple[int, int, int, int],
    ffmpeg_bin: str = DEFAULT_FFMPEG,
    preset: str = DEFAULT_PRESET,
    crf: int = DEFAULT_CRF,
    threads: int = 1,
    encode_fn: Callable = encode_mp4,
) -> dict:
    """Write <episode_id:06d>.mp4 and .json atomically; return metadata dict."""
    ep = int(rec.get("episode_id", rec.get("global_match", 0)))
    stem = f"{ep:06d}"
    mp4_name = f"{stem}.mp4"
    mp4_path = os.path.join(out_dir, mp4_name)
    json_path = os.path.join(out_dir, f"{stem}.json")
    os.makedirs(out_dir, exist_ok=True)
    enc_s = encode_fn(frames, width, height, fps_target, mp4_path, ffmpeg_bin=ffmpeg_bin, preset=preset, crf=crf, threads=threads)
    span = max(1e-6, (timestamps[-1] - timestamps[0]) if len(timestamps) >= 2 else (t_end - t_start))
    fps_actual = round((len(timestamps) - 1) / span, 3) if len(timestamps) >= 2 else round(float(fps_target), 3)
    meta = {
        "schema_version": 1,
        "episode_id": ep,
        "global_match": int(rec.get("global_match", ep)),
        "saved_reason": reason,
        "outcome": rec.get("outcome"),
        "opp_id": rec.get("opp_id"),
        "is_anchor": rec.get("is_anchor"),
        "learner_slot": rec.get("learner_slot"),
        "dir_of": rec.get("dir_of"),
        "room_seq": rec.get("room_seq"),
        "room_events": rec.get("room_events"),
        "deaths_by_slot": rec.get("deaths_by_slot"),
        "kills_ours": rec.get("kills_ours"),
        "kills_theirs": rec.get("kills_theirs"),
        "net_rooms": rec.get("net_rooms"),
        "duration_s": rec.get("duration_s"),
        "config_hash": rec.get("config_hash"),
        "display": display_name,
        "window_name": window_name,
        "crop_box": list(crop_box),
        "width": int(width),
        "height": int(height),
        "fps_target": float(fps_target),
        "fps_actual": fps_actual,
        "frame_count": len(frames),
        "match_start_mono_s": round(float(t_start), 4),
        "match_end_mono_s": round(float(t_end), 4),
        "match_end_wall_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "frame_rel_t_s": [round(float(ts - t_start), 4) for ts in timestamps],
        "codec": "libx264",
        "preset": preset,
        "crf": int(crf),
        "pix_fmt": "yuv420p",
        "video_file": mp4_name,
        "video_bytes": os.path.getsize(mp4_path),
        "video_sha256": file_sha256(mp4_path),
        "encode_s": enc_s,
    }
    tmp_json = f"{json_path}.tmp.{os.getpid()}.json"
    with open(tmp_json, "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_json, json_path)
    return meta


class ClipRecorder:
    """Bounded rotating capture ring + background single-thread MP4 writer."""

    def __init__(
        self,
        grabber,
        matches_jsonl: str,
        out_dir: str,
        fps: float = DEFAULT_FPS,
        every_n: int = DEFAULT_EVERY_N,
        buf_seconds: float = DEFAULT_BUF_SECONDS,
        ffmpeg_bin: str = DEFAULT_FFMPEG,
        preset: str = DEFAULT_PRESET,
        crf: int = DEFAULT_CRF,
        threads: int = 1,
        start_at_end: bool = True,
        encode_fn: Callable = encode_mp4,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self.grabber = grabber
        self.out_dir = out_dir
        self.fps = float(fps)
        self.every_n = int(every_n)
        self.ffmpeg_bin = ffmpeg_bin
        self.preset = preset
        self.crf = int(crf)
        self.threads = int(threads)
        self.encode_fn = encode_fn
        self.clock = clock
        self.sleep_fn = sleep_fn
        self.tailer = JsonlTailer(matches_jsonl, start_at_end=start_at_end)
        max_frames = max(2, int(round(float(buf_seconds) * self.fps)))
        self.ring: collections.deque[tuple[float, bytes]] = collections.deque(maxlen=max_frames)
        self.jobs: "queue.Queue[Optional[tuple]]" = queue.Queue(maxsize=4)
        self.saved_clips: list[dict] = []
        self.dropped_jobs = 0
        self.grab_count = 0
        self.grab_ms_sum = 0.0
        self._stop = False
        self._writer = threading.Thread(target=self._writer_loop, daemon=True)

    def start_writer(self):
        if not self._writer.is_alive():
            self._writer.start()

    def stop_writer(self):
        self.jobs.put(None)
        if self._writer.is_alive():
            self._writer.join(timeout=30.0)

    def _writer_loop(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            try:
                meta = write_clip_pair(*job, ffmpeg_bin=self.ffmpeg_bin, preset=self.preset, crf=self.crf, threads=self.threads, encode_fn=self.encode_fn)
                self.saved_clips.append(meta)
                print(f"CLIP_SAVED ep={meta['episode_id']} reason={meta['saved_reason']} frames={meta['frame_count']} bytes={meta['video_bytes']} enc_s={meta['encode_s']}", flush=True)
            except Exception as exc:
                print(f"CLIP_ERROR {type(exc).__name__}: {exc}", flush=True)

    def slice_match(self, t_end: float, duration_s: float, pad_s: float = 0.15) -> tuple[list[float], list[bytes], float]:
        t_start = float(t_end) - max(0.0, float(duration_s)) - float(pad_s)
        ts, frs = [], []
        for t_fr, raw in self.ring:
            if t_start <= t_fr <= t_end:
                ts.append(t_fr)
                frs.append(raw)
        # Drop frames older than the finished match boundary (keep brief overlap).
        cutoff = t_end - 0.5
        while self.ring and self.ring[0][0] < cutoff:
            self.ring.popleft()
        return ts, frs, t_start

    def step_once(self) -> float:
        t0 = self.clock()
        raw = self.grabber.grab_rgb()
        dt_ms = (self.clock() - t0) * 1000.0
        self.ring.append((t0, raw))
        self.grab_count += 1
        self.grab_ms_sum += dt_ms
        t_now = self.clock()
        for rec in self.tailer.poll():
            reason = save_reason(rec, self.every_n)
            dur = float(rec.get("duration_s") or 0.0)
            ts, frs, t_start = self.slice_match(t_now, dur)
            if reason is None or not frs:
                continue
            crop = (self.grabber.x, self.grabber.y, self.grabber.w, self.grabber.h)
            job = (self.out_dir, rec, reason, ts, frs, self.grabber.w, self.grabber.h, self.fps, t_start, t_now,
                   getattr(self.grabber, "display_name", DEFAULT_DISPLAY), getattr(self.grabber, "window_name", "unknown"), crop)
            try:
                self.jobs.put_nowait(job)
            except queue.Full:
                self.dropped_jobs += 1
        return dt_ms

    def run(self, max_seconds: Optional[float] = None):
        self.start_writer()
        t_run0 = self.clock()
        t_begin = t_run0
        step_dt = 1.0 / self.fps
        idx = 0
        try:
            while not self._stop:
                if max_seconds is not None and (self.clock() - t_run0) >= max_seconds:
                    break
                self.step_once()
                idx += 1
                now = self.clock()
                rem = (t_begin + idx * step_dt) - now
                if rem > 0:
                    self.sleep_fn(rem)
                elif rem < -step_dt:
                    t_begin = now
                    idx = 0
        finally:
            self.stop_writer()


def main():
    ap = argparse.ArgumentParser(description="Read-only X11 clip recorder sidecar for real Nidhogg matches.")
    ap.add_argument("--display", default=DEFAULT_DISPLAY)
    ap.add_argument("--window-prefix", default="Nidhogg")
    ap.add_argument("--run-dir", required=True, help="Training output dir containing matches.jsonl")
    ap.add_argument("--out-dir", default=None, help="Defaults to <run_dir>_clips")
    ap.add_argument("--fps", type=float, default=DEFAULT_FPS)
    ap.add_argument("--every-n", type=int, default=DEFAULT_EVERY_N)
    ap.add_argument("--buf-seconds", type=float, default=DEFAULT_BUF_SECONDS)
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    ap.add_argument("--preset", default=DEFAULT_PRESET)
    ap.add_argument("--crf", type=int, default=DEFAULT_CRF)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--nice", type=int, default=10)
    ap.add_argument("--max-seconds", type=float, default=None)
    args = ap.parse_args()

    if args.nice > 0:
        try:
            os.nice(args.nice)
        except OSError:
            pass
    run_dir = os.path.abspath(args.run_dir)
    out_dir = os.path.abspath(args.out_dir or f"{run_dir}_clips")
    matches_jsonl = os.path.join(run_dir, "matches.jsonl")
    grabber = X11Grabber(display_name=args.display, window_prefix=args.window_prefix)
    rec = ClipRecorder(
        grabber, matches_jsonl, out_dir,
        fps=args.fps, every_n=args.every_n, buf_seconds=args.buf_seconds,
        ffmpeg_bin=args.ffmpeg, preset=args.preset, crf=args.crf, threads=args.threads,
    )

    def _handle_sig(_signum, _frame):
        rec._stop = True

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)
    print(f"CLIP_START display={args.display} geom=({grabber.x},{grabber.y},{grabber.w},{grabber.h}) win={grabber.window_name!r} fps={args.fps} every_n={args.every_n} out={out_dir}", flush=True)
    try:
        rec.run(max_seconds=args.max_seconds)
    finally:
        grabber.close()
    mean_grab = rec.grab_ms_sum / max(1, rec.grab_count)
    print(f"CLIP_STOP grabs={rec.grab_count} mean_grab_ms={mean_grab:.3f} saved={len(rec.saved_clips)} dropped_jobs={rec.dropped_jobs}", flush=True)


if __name__ == "__main__":
    main()
