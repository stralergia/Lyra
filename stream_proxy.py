import http.server
import socketserver
import threading
import urllib.request
import urllib.error
import time
from typing import Callable, Dict, Optional


class _StreamBuffer:
    """Tek bir parçanın Range destekli, 403'te otomatik URL yenileyen arka plan tamponu."""

    def __init__(
        self,
        vid: str,
        url: str,
        url_refresher: Optional[Callable[[str], Optional[str]]] = None,
        chunk_size: int = 512 * 1024,
    ):
        self.vid = vid
        self.url = url
        self.url_refresher = url_refresher
        self.chunk_size = chunk_size
        self.total_size: Optional[int] = None
        self.content_type: str = "audio/mp4"
        self.data = bytearray()
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.done = False
        self.failed = False
        self.cancelled = False
        self._thread = threading.Thread(target=self._download_loop, daemon=True)
        self._thread.start()

    def cancel(self):
        with self.cond:
            self.cancelled = True
            self.cond.notify_all()

    def _download_loop(self):
        offset = 0
        retries = 0
        refreshes = 0
        max_retries = 8
        max_refreshes = 5

        while True:
            with self.cond:
                if self.cancelled:
                    return
                if self.total_size is not None and offset >= self.total_size:
                    self.done = True
                    self.cond.notify_all()
                    return
                current_url = self.url

            end = offset + self.chunk_size - 1
            if self.total_size is not None:
                end = min(end, self.total_size - 1)

            req = urllib.request.Request(
                current_url,
                headers={
                    "Range": f"bytes={offset}-{end}",
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/130.0.0.0 Safari/537.36"
                    ),
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if self.total_size is None:
                        cr = resp.headers.get("Content-Range", "")
                        if "/" in cr:
                            try:
                                self.total_size = int(cr.split("/")[-1])
                            except ValueError:
                                pass
                        elif resp.headers.get("Content-Length"):
                            try:
                                self.total_size = int(resp.headers.get("Content-Length"))
                            except ValueError:
                                pass
                        ct = resp.headers.get("Content-Type")
                        if ct:
                            self.content_type = ct

                    chunk = resp.read()
                    if not chunk:
                        with self.cond:
                            self.done = True
                            self.cond.notify_all()
                        return

                    with self.cond:
                        if self.cancelled:
                            return
                        if offset == len(self.data):
                            self.data.extend(chunk)
                        offset += len(chunk)
                        self.cond.notify_all()
                    retries = 0
            except urllib.error.HTTPError as e:
                if e.code == 416:
                    with self.cond:
                        self.done = True
                        self.cond.notify_all()
                    return
                if e.code == 403 and self.url_refresher and refreshes < max_refreshes:
                    refreshes += 1
                    print(
                        f"[LYRA PROXY] 403 alindi (offset={offset}), "
                        f"URL yenileniyor ({refreshes}/{max_refreshes}): {self.vid}",
                        flush=True,
                    )
                    new_url = self.url_refresher(self.vid)
                    if new_url:
                        with self.cond:
                            self.url = new_url
                        retries = 0
                        continue
                retries += 1
                if retries > max_retries:
                    print(f"[LYRA PROXY] HTTP {e.code} max retry ({self.vid})", flush=True)
                    with self.cond:
                        self.failed = True
                        self.cond.notify_all()
                    return
                time.sleep(0.35 * min(retries, 4))
            except Exception as e:
                retries += 1
                if retries > max_retries:
                    print(f"[LYRA PROXY] Baglanti koptu, max retry ({self.vid}): {e}", flush=True)
                    with self.cond:
                        self.failed = True
                        self.cond.notify_all()
                    return
                time.sleep(0.25 * min(retries, 4))


class LocalStreamProxy:
    """QMediaPlayer için localhost HTTP Range proxy sunucusu."""

    def __init__(self, url_refresher: Optional[Callable[[str], Optional[str]]] = None):
        self._url_refresher = url_refresher
        self._buffers: Dict[str, _StreamBuffer] = {}
        self._lock = threading.Lock()
        self._server = self._create_server()
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def register(self, vid: str, remote_url: str) -> str:
        with self._lock:
            old = self._buffers.get(vid)
            if old and old.url == remote_url and not old.failed:
                return f"http://127.0.0.1:{self.port}/stream/{vid}"
            if old:
                old.cancel()
            if len(self._buffers) >= 3:
                for k in list(self._buffers.keys())[:-2]:
                    buf = self._buffers.pop(k, None)
                    if buf:
                        buf.cancel()
            self._buffers[vid] = _StreamBuffer(
                vid,
                remote_url,
                url_refresher=self._url_refresher,
            )
        return f"http://127.0.0.1:{self.port}/stream/{vid}"

    def _get_buffer(self, vid: str) -> Optional[_StreamBuffer]:
        with self._lock:
            return self._buffers.get(vid)

    def _create_server(self):
        proxy = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format, *args):
                return

            def do_GET(self):
                if not self.path.startswith("/stream/"):
                    self.send_error(404)
                    return
                vid = self.path[len("/stream/"):].split("?", 1)[0]
                buf = proxy._get_buffer(vid)
                if not buf:
                    self.send_error(404)
                    return

                with buf.cond:
                    deadline = time.monotonic() + 8.0
                    while len(buf.data) == 0 and not buf.failed and not buf.done:
                        rem = deadline - time.monotonic()
                        if rem <= 0:
                            break
                        buf.cond.wait(timeout=rem)

                    if len(buf.data) == 0 and buf.failed:
                        self.send_error(502)
                        return

                    total = buf.total_size
                    ctype = buf.content_type

                range_hdr = self.headers.get("Range")
                start = 0
                end = (total - 1) if total is not None else None

                if range_hdr and range_hdr.startswith("bytes="):
                    spec = range_hdr[6:].split(",")[0].strip()
                    p_start, p_end = spec.split("-", 1)
                    if p_start:
                        start = int(p_start)
                    if p_end and total is not None:
                        end = min(int(p_end), total - 1)
                    elif p_end:
                        end = int(p_end)

                if total is not None and end is not None:
                    content_len = max(0, end - start + 1)
                    self.send_response(206 if range_hdr else 200)
                    if range_hdr:
                        self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                    self.send_header("Content-Length", str(content_len))
                else:
                    self.send_response(200)
                    self.send_header("Connection", "close")

                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()

                pos = start
                while True:
                    if end is not None and pos > end:
                        break
                    with buf.cond:
                        while pos >= len(buf.data) and not buf.done and not buf.failed and not buf.cancelled:
                            buf.cond.wait(timeout=0.5)
                        if pos >= len(buf.data):
                            break
                        avail_end = len(buf.data) if end is None else min(len(buf.data), end + 1)
                        chunk = bytes(buf.data[pos:avail_end])
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        break
                    pos += len(chunk)

        class ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True
            allow_reuse_address = True

        return ThreadedServer(("127.0.0.1", 0), Handler)
