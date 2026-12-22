"""Loopback-only training viewer. No training imports, control routes or capture loop."""
import argparse
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
import threading
import time

for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import runs
import view

ROOT = runs.ROOT
PUBLIC = Path(__file__).parent / 'assets'
if not PUBLIC.is_dir():
    PUBLIC = Path(__file__).parent / 'public'
ASSETS = {'b.css': 'text/css', 'view.css': 'text/css', 'view.js': 'text/javascript',
          'Silkscreen-Regular.ttf': 'font/ttf', 'publicsans-latin.woff2': 'font/woff2'}


def capture(game):
    from Xlib import X, display
    from PIL import Image
    if game not in range(8):
        raise ValueError('invalid game')
    d = display.Display(f':{88 + game}')
    try:
        for w in d.screen().root.query_tree().children:
            if not (w.get_wm_name() or '').startswith('Nidhogg') or w.get_wm_class() != ('steam_app_94400',) * 2:
                continue
            g = w.get_geometry()
            if (g.width, g.height, g.depth) != (320, 200, 24) or w.get_attributes().map_state != X.IsViewable:
                continue
            frame = w.get_image(0, 0, g.width, g.height, X.ZPixmap, 0xffffffff)
            out = BytesIO()
            Image.frombytes('RGB', (320, 200), frame.data, 'raw', 'BGRX').save(out, 'JPEG', quality=85)
            return out.getvalue()
        raise OSError('game window unavailable')
    finally:
        d.close()


@lru_cache(maxsize=32)
def poster(path, stamp):
    return subprocess.check_output([
        os.environ.get('NID_FFMPEG', str(Path.home() / 'nf-p/nidroot/wrap-bin/ffmpeg')), '-v', 'error', '-nostdin',
        '-threads', '1', '-filter_threads', '1', '-ss', '6', '-i', str(path),
        '-frames:v', '1', '-threads', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'], timeout=5)


def byte_range(header, size):
    m = re.fullmatch(r'bytes=([0-9]{0,16})-([0-9]{0,16})', header)
    if not m or not (m[1] or m[2]):
        raise ValueError
    if m[1]:
        start = int(m[1])
        end = min(size, int(m[2]) + 1) if m[2] else size
    else:
        start, end = max(0, size - int(m[2])), size
    if start >= end:
        raise ValueError
    return start, end


def live_number(folder, game):
    # The trainer opens a position log per match. Never predict the next number.
    directory = folder / f'game-{game}' / 'positions'
    latest = max(directory.glob('m*.jsonl'), key=lambda p:p.stat().st_mtime, default=None)
    if latest and time.time() - latest.stat().st_mtime < 4:
        found = re.fullmatch(r'm([0-9]+)(?:-[0-9]+)?[.]jsonl', latest.name)
        if found:
            return str(int(found[1]))
    return ''


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'Viewer'
    sys_version = ''
    timeout = 10

    def log_message(self, *args):
        pass

    def headers_for(self, code, size, kind, extra):
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(size))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        for name, value in extra.items():
            self.send_header(name, value)
        self.end_headers()

    def send(self, code, data=b'', kind='text/plain', **extra):
        self.headers_for(code, len(data), kind, extra)
        if self.command != 'HEAD':
            self.wfile.write(data)

    def movie(self, path):
        with path.open('rb') as f:
            size = os.fstat(f.fileno()).st_size
            start, end, code = 0, size, 200
            extra = {'Accept-Ranges': 'bytes'}
            if 'Range' in self.headers:
                try:
                    start, end = byte_range(self.headers['Range'], size)
                except ValueError:
                    return self.send(416, **{'Content-Range': f'bytes */{size}'})
                extra['Content-Range'] = f'bytes {start}-{end-1}/{size}'
                code = 206
            self.headers_for(code, end - start, 'video/mp4', extra)
            if self.command != 'HEAD':
                f.seek(start)
                while f.tell() < end:
                    block = f.read(min(65536, end - f.tell()))
                    if not block:
                        break
                    self.wfile.write(block)

    def frame(self):
        s = self.server
        camera = self.headers.get('X-Viewer')
        row = s.cameras.get(camera)
        if not s.live or self.command != 'GET' or not row or not row.running or not runs.approved(row.folder, row.config_hash):
            return self.send(404)
        if not s.camera.acquire(timeout=0.5):
            return self.send(429, **{'Retry-After': '1'})
        try:
            # Keep the global rate cap. Share a fresh JPEG only for the same game and run.
            key = (row.config_hash, camera)
            remaining = s.next_frame - time.monotonic()
            if remaining > 0 and key == s.last_camera:
                data, match = s.last_image
            else:
                if remaining > 0:
                    time.sleep(remaining)
                game = int(camera)
                data = capture(game)
                match = live_number(row.folder, game)
                s.last_camera, s.last_image = key, (data, match)
                s.next_frame = time.monotonic() + 0.125
        except Exception:  # Xlib also raises protocol errors on window changes.
            return self.send(503)
        finally:
            s.camera.release()
        self.send(200, data, 'image/jpeg', **{'X-Match': match})

    def do_GET(self):
        s = self.server
        host = self.headers.get('Host')
        if (host not in (f'127.0.0.1:{s.server_port}', f'localhost:{s.server_port}') or
                self.headers.get('Sec-Fetch-Site', 'none') not in ('none', 'same-origin') or
                self.headers.get('Origin', 'http://' + host) != 'http://' + host):
            return self.send(403)
        try:
            if self.path == '/frame':
                return self.frame()
            if self.path[1:] in ASSETS:
                name = self.path[1:]
                return self.send(200, (PUBLIC / name).read_bytes(), ASSETS[name])
            route, _, query = self.path.partition('?')
            if route in ('/', '/b'):
                with s.read_lock:
                    catalog = runs.read(s.root)
                    s.movies = {(str(r.version), str(gm)): (r, runs.clip_path(r.folder, gm)) for r in catalog for gm in r.clips}
                selected = query[4:] if query.startswith('run=') else ''
                rows = [r for r in catalog if str(r.version) == selected] if selected else catalog
                if not rows and re.fullmatch(r'base-death-(?:cost|free)-s[01]', selected):
                    rows = catalog
                    selected = ''
                elif query and (not selected or not rows):
                    return self.send(404)
                if not selected:
                    rows = [r for r in catalog if r.baseline]
                s.cameras = {str(game):r for r in catalog if r.running for game in r.games}
                active = None
                if route == '/b':
                    import monitor
                    html = monitor.page(s.root, rows, active, s.live, selected=selected, catalog=catalog)
                else:
                    html = view.page(rows, active, s.live, selected=selected, catalog=catalog)
                return self.send(200, html.encode(), 'text/html; charset=utf-8')
            m = re.fullmatch(r'/(clip|poster)/([a-z0-9_-]{1,60})/([0-9-]{1,16})', self.path)
            entry = s.movies.get((m[2], m[3])) if m else None
            if entry:
                row, path = entry
                if row.baseline and not runs.approved(row.folder, row.config_hash):
                    return self.send(404)
                if path.is_file() and not path.is_symlink() and not path.parent.is_symlink():
                    if m[1] == 'clip':
                        return self.movie(path)
                    with s.read_lock:
                        data = poster(path, runs.stamp(path))
                    return self.send(200, data, 'image/png')
            self.send(404)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            self.send(503, b'Results unavailable. Please reload.')

    do_HEAD = do_GET


def make(root, port, live=False):
    app = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    app.root, app.live = root, live
    app.read_lock, app.camera = threading.Lock(), threading.Lock()
    app.movies, app.cameras = {}, {}
    app.next_frame = 0
    app.last_camera = app.last_image = None
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--enable-live', action='store_true', help='Allow on-demand capture on loopback only')
    args = parser.parse_args()
    runs.read(ROOT)  # Warm immutable transition counts before accepting viewers.
    with make(ROOT, int(os.environ.get('NID_VIEW_PORT', 8791)), args.enable_live) as app:
        app.serve_forever()
