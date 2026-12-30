import subprocess
import time

# --- LocalStreamProxy (auto-retry on reset/403) ---
import os
import http.server
import socketserver
import urllib.request
import urllib.parse
import threading as _proxy_threading

_PROXY_LOCK = _proxy_threading.Lock()
_PROXY_SERVER = None
_PROXY_PORT = None
_PROXY_CACHE = {}  # vid -> (url, ts)
_PROXY_CACHE_TTL = 1800  # 30 min
_PROXY_CACHE_MAX = 64

def _proxy_cache_get(vid: str) -> str:
    now = time.time()
    with _PROXY_LOCK:
        entry = _PROXY_CACHE.get(vid)
        if not entry:
            return ""
        url, ts = entry
        if now - ts > _PROXY_CACHE_TTL:
            _PROXY_CACHE.pop(vid, None)
            return ""
        return url

def _proxy_cache_set(vid: str, url: str):
    if not vid or not url:
        return
    now = time.time()
    with _PROXY_LOCK:
        _PROXY_CACHE[vid] = (url, now)
        if len(_PROXY_CACHE) > _PROXY_CACHE_MAX:
            expired = [k for k, (_, ts) in _PROXY_CACHE.items() if now - ts > _PROXY_CACHE_TTL]
            for k in expired:
                _PROXY_CACHE.pop(k, None)
            while len(_PROXY_CACHE) > _PROXY_CACHE_MAX:
                oldest = min(_PROXY_CACHE, key=lambda k: _PROXY_CACHE[k][1])
                _PROXY_CACHE.pop(oldest, None)

_PROXY_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
_PROXY_SESSION = None

def _get_proxy_session():
    global _PROXY_SESSION
    if _PROXY_SESSION is not None:
        return _PROXY_SESSION
    with _PROXY_LOCK:
        if _PROXY_SESSION is None:
            import requests
            from requests.adapters import HTTPAdapter
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=4, pool_maxsize=8)
            sess.mount("http://", adapter)
            sess.mount("https://", adapter)
            sess.headers.update({"User-Agent": _PROXY_UA})
            _PROXY_SESSION = sess
        return _PROXY_SESSION

def _resolve_yt_audio_url(vid: str) -> str:
    try:
        from pytubefix import YouTube
        yt = YouTube(f"https://www.youtube.com/watch?v={vid}")
        a = (
            yt.streams.filter(only_audio=True, mime_type="audio/mp4").order_by("abr").desc().first()
            or yt.streams.filter(only_audio=True).order_by("abr").desc().first()
        )
        if a and a.url:
            return a.url
    except Exception as e:
        print(f"[LYRA-PROXY] pytubefix resolve err {vid}: {e}", flush=True)
    return ""

def _resolve_ytdlp_url(vid: str) -> str:
    for client in ("android", "ios", "web"):
        try:
            out = subprocess.check_output(
                [
                    "/usr/bin/yt-dlp",
                    "--no-playlist",
                    "--force-ipv4",
                    "--no-warnings",
                    "--no-check-certificates",
                    "--extractor-args", f"youtube:player_client={client}",
                    "-f", "bestaudio[ext=m4a]/bestaudio/best",
                    "-g",
                    f"https://www.youtube.com/watch?v={vid}",
                ],
                stderr=subprocess.DEVNULL,
                timeout=8,
            ).decode("utf-8", "ignore").strip().splitlines()
            if out:
                return out[0].strip()
        except Exception as e:
            print(f"[LYRA-PROXY] yt-dlp -g ({client}) err {vid}: {e}", flush=True)
    return ""

def _parse_range_start(range_hdr: str) -> int:
    if not range_hdr or not range_hdr.startswith("bytes="):
        return 0
    part = range_hdr[6:].split(",", 1)[0].strip()
    start_s = part.split("-", 1)[0].strip()
    return int(start_s) if start_s.isdigit() else 0

def _parse_range_bounds(range_hdr: str):
    if not range_hdr or not range_hdr.startswith("bytes="):
        return 0, None
    part = range_hdr[6:].split(",", 1)[0].strip()
    start_s, _, end_s = part.partition("-")
    start = int(start_s.strip()) if start_s.strip().isdigit() else 0
    end = int(end_s.strip()) if end_s.strip().isdigit() else None
    return start, end

_PROXY_UPSTREAM_CHUNK = 2 * 1024 * 1024  # 2 MB bounded chunks bypass YouTube CDN open-ended Range throttling

def _serve_local_file(handler, cache_path: str):
    size = os.path.getsize(cache_path)
    req_range = handler.headers.get("Range")
    start = _parse_range_start(req_range)
    if start >= size:
        start = 0
    end = size - 1
    length = end - start + 1
    try:
        if req_range:
            handler.send_response(206)
            handler.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            handler.send_response(200)
        handler.send_header("Content-Type", "audio/mp4")
        handler.send_header("Accept-Ranges", "bytes")
        handler.send_header("Content-Length", str(length))
        handler.end_headers()
        with open(cache_path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                handler.wfile.write(chunk)
                remaining -= len(chunk)
    except (BrokenPipeError, ConnectionResetError):
        pass

def _stream_via_ytdlp(handler, vid: str):
    cache_path = f"/tmp/lyra_fallback_{vid}.m4a"
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
        _serve_local_file(handler, cache_path)
        return

    print(f"[LYRA-PROXY] yt-dlp progressive fallback: {vid}", flush=True)
    proc = subprocess.Popen(
        [
            "/usr/bin/yt-dlp",
            "--no-playlist",
            "--force-ipv4",
            "--no-warnings",
            "--concurrent-fragments", "4",
            "--http-chunk-size", "10M",
            "-f", "bestaudio[ext=m4a]/bestaudio/best",
            "-o", "-",
            f"https://www.youtube.com/watch?v={vid}",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    sent = 0
    try:
        first = proc.stdout.read(65536)
        if not first:
            handler.send_response(502)
            handler.end_headers()
            return
        handler.send_response(200)
        handler.send_header("Content-Type", "audio/mp4")
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("Connection", "close")
        handler.end_headers()
        handler.wfile.write(first)
        sent += len(first)
        while True:
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            handler.wfile.write(chunk)
            sent += len(chunk)
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=1)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

class _LyraProxyHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/stream":
            self.send_response(404)
            self.end_headers()
            return
        qs = urllib.parse.parse_qs(parsed.query)
        vid = (qs.get("vid") or [""])[0]
        if not vid:
            self.send_response(400)
            self.end_headers()
            return

        # 1) If already downloaded to /tmp, serve directly in 0ms (including seek)
        cache_path = f"/tmp/lyra_fallback_{vid}.m4a"
        if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
            _serve_local_file(self, cache_path)
            return

        req_range = self.headers.get("Range")
        req_start, req_end_opt = _parse_range_bounds(req_range)
        pos = req_start
        file_size = None
        target_end = (req_end_opt + 1) if req_end_opt is not None else None
        headers_sent = False

        target_url = _proxy_cache_get(vid)
        if not target_url:
            target_url = _resolve_yt_audio_url(vid)
            if target_url:
                _proxy_cache_set(vid, target_url)

        if target_url:
            sess = _get_proxy_session()
            retries = 0
            while retries < 5:
                try:
                    # Always request bounded <=2MB slices upstream so YouTube CDN serves at full speed
                    if target_end is not None:
                        chunk_end = min(pos + _PROXY_UPSTREAM_CHUNK - 1, target_end - 1)
                    elif file_size is not None:
                        chunk_end = min(pos + _PROXY_UPSTREAM_CHUNK - 1, file_size - 1)
                    else:
                        chunk_end = pos + _PROXY_UPSTREAM_CHUNK - 1
                    if chunk_end < pos:
                        return
                    hdrs = {"Range": f"bytes={pos}-{chunk_end}"}

                    with sess.get(target_url, headers=hdrs, stream=True, timeout=(6, 15)) as resp:
                        if resp.status_code >= 400:
                            raise RuntimeError(f"HTTP Error {resp.status_code}: {resp.reason}")

                        cr = resp.headers.get("Content-Range", "")
                        if file_size is None and "/" in cr:
                            tail = cr.rsplit("/", 1)[-1].strip()
                            if tail.isdigit():
                                file_size = int(tail)

                        if not headers_sent:
                            ctype = resp.headers.get("Content-Type") or "audio/mp4"
                            if resp.status_code == 206 and file_size is not None:
                                final_end = min(req_end_opt, file_size - 1) if req_end_opt is not None else (file_size - 1)
                                target_end = final_end + 1
                                client_len = max(0, target_end - req_start)
                                if req_range:
                                    self.send_response(206)
                                    self.send_header("Content-Range", f"bytes {req_start}-{final_end}/{file_size}")
                                else:
                                    self.send_response(200)
                                self.send_header("Content-Type", ctype)
                                self.send_header("Accept-Ranges", "bytes")
                                self.send_header("Content-Length", str(client_len))
                            else:
                                self.send_response(resp.status_code)
                                for h in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"):
                                    v = resp.headers.get(h)
                                    if v:
                                        self.send_header(h, v)
                                cl = (resp.headers.get("Content-Length") or "").strip()
                                if cl.isdigit():
                                    target_end = pos + int(cl)
                            self.end_headers()
                            headers_sent = True

                        got_bytes = 0
                        for chunk in resp.iter_content(chunk_size=65536):
                            if not chunk:
                                continue
                            if target_end is not None and pos + len(chunk) > target_end:
                                chunk = chunk[: max(0, target_end - pos)]
                                if not chunk:
                                    break
                            self.wfile.write(chunk)
                            pos += len(chunk)
                            got_bytes += len(chunk)
                            if target_end is not None and pos >= target_end:
                                return

                        if got_bytes > 0:
                            retries = 0
                        if target_end is None or pos >= target_end:
                            return
                        # Seamless next bounded chunk over keep-alive connection
                        continue
                except (BrokenPipeError, ConnectionResetError):
                    return
                except Exception as e:
                    retries += 1
                    print(f"[LYRA-PROXY] retry {retries} for {vid} (pos={pos}): {e}", flush=True)
                    if retries < 5:
                        fresh = _resolve_yt_audio_url(vid)
                        if fresh:
                            target_url = fresh
                            _proxy_cache_set(vid, target_url)
                            time.sleep(0.15)
                            continue
                    break

        if not headers_sent:
            _stream_via_ytdlp(self, vid)

class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def _ensure_local_proxy() -> int:
    global _PROXY_PORT, _PROXY_SERVER
    with _PROXY_LOCK:
        if _PROXY_PORT is not None and _PROXY_SERVER is not None:
            return _PROXY_PORT
        srv = _ThreadedHTTPServer(("127.0.0.1", 0), _LyraProxyHandler)
        _PROXY_SERVER = srv
        _PROXY_PORT = srv.server_address[1]
        t = _proxy_threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        print(f"[LYRA-PROXY] Started on 127.0.0.1:{_PROXY_PORT}", flush=True)
        return _PROXY_PORT

def _shutdown_local_proxy():
    global _PROXY_PORT, _PROXY_SERVER, _PROXY_SESSION
    with _PROXY_LOCK:
        srv = _PROXY_SERVER
        sess = _PROXY_SESSION
        _PROXY_SERVER = None
        _PROXY_PORT = None
        _PROXY_SESSION = None
        _PROXY_CACHE.clear()
    if sess is not None:
        try:
            sess.close()
        except Exception:
            pass
    if srv is not None:
        try:
            srv.shutdown()
        except Exception:
            pass
        try:
            srv.server_close()
        except Exception:
            pass
# --- End LocalStreamProxy ---
