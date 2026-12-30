import os
import socket
import threading
import time
from pathlib import Path

import struct, json as _rpc_json

class DiscordIPC:
    DEFAULT_CLIENT_ID = "1584222975895273552"
    MAX_FRAME_BYTES = 1 << 20

    def __init__(self, client_id=None):
        cfg_id = ""
        try:
            sf = Path.home() / ".config/lyra/settings.json"
            if sf.exists():
                import json as _j
                cfg_id = str((_j.loads(sf.read_text(encoding="utf-8")) or {}).get("discord_app_id") or "").strip()
        except Exception:
            cfg_id = ""
        env_id = os.environ.get("LYRA_DISCORD_APP_ID", "").strip()
        self.client_id = str(client_id or env_id or cfg_id or self.DEFAULT_CLIENT_ID or "").strip()
        self.sock = None
        self._connected = False
        self._warned = False
        self._last_refused = None
        self._last_payload_key = None
        self._last_timestamps = None
        self._last_track_key = None
        self._next_connect_at = 0.0
        self._connect_backoff = 10.0
        self._rpc_lock = threading.Lock()
        self._rpc_cond = threading.Condition(self._rpc_lock)
        self._pending_rpc = None
        self._rpc_worker_started = False

    def _ensure_rpc_worker(self):
        if self._rpc_worker_started:
            return
        self._rpc_worker_started = True
        def _loop():
            while True:
                with self._rpc_cond:
                    while self._pending_rpc is None:
                        self._rpc_cond.wait()
                    task = self._pending_rpc
                    self._pending_rpc = None
                try:
                    kind, args = task
                    if kind == "set":
                        self._set_activity_sync(*args)
                    elif kind == "clear":
                        self._clear_sync()
                except Exception as e:
                    print(f"[LYRA RPC] worker error: {e}", flush=True)
        threading.Thread(target=_loop, daemon=True, name="lyra-discord-rpc").start()

    def _enqueue_rpc(self, kind: str, args=()):
        with self._rpc_cond:
            self._pending_rpc = (kind, args)
            self._ensure_rpc_worker()
            self._rpc_cond.notify()

    def _candidates(self):
        roots = []
        for var in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"):
            val = os.environ.get(var, "").strip()
            if val:
                roots.append(Path(val))
        if not roots:
            roots.append(Path("/tmp"))

        subdirs = (
            "",
            "app/com.discordapp.Discord",
            "app/com.discordapp.DiscordCanary",
            "app/dev.vencord.Vesktop",
            ".flatpak/com.discordapp.Discord/xdg-run",
            ".flatpak/com.discordapp.DiscordCanary/xdg-run",
            ".flatpak/dev.vencord.Vesktop/xdg-run",
            "snap.discord",
            "snap.discord-canary",
        )
        seen = set()
        out = []
        for root in roots:
            for sub in subdirs:
                base = root / sub if sub else root
                for slot in range(10):
                    p = base / f"discord-ipc-{slot}"
                    if p not in seen and p.exists():
                        seen.add(p)
                        out.append(p)
        return out

    def _is_ours(self, sock) -> bool:
        if os.name != "posix" or not hasattr(os, "geteuid"):
            return True
        try:
            import ctypes
            class UCred(ctypes.Structure):
                _fields_ = [("pid", ctypes.c_int32), ("uid", ctypes.c_uint32), ("gid", ctypes.c_uint32)]
            SOL_SOCKET = 1
            SO_PEERCRED = 17
            cred = UCred()
            length = ctypes.c_uint32(ctypes.sizeof(UCred))
            libc = ctypes.CDLL(None, use_errno=True)
            rc = libc.getsockopt(sock.fileno(), SOL_SOCKET, SO_PEERCRED, ctypes.byref(cred), ctypes.byref(length))
            if rc != 0:
                return True
            return cred.uid == os.geteuid()
        except Exception:
            return True

    def _recv_exact(self, sock, n: int):
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    def _recv_frame(self, sock):
        hdr = self._recv_exact(sock, 8)
        if not hdr:
            return None, None
        op, ln = struct.unpack("<II", hdr)
        if ln > self.MAX_FRAME_BYTES:
            raise ValueError(f"IPC frame too large: {ln}")
        raw = self._recv_exact(sock, ln) if ln else b""
        if raw is None:
            return None, None
        try:
            parsed = _rpc_json.loads(raw.decode("utf-8", errors="ignore"))
        except Exception:
            parsed = None
        return op, parsed

    def _close_sock(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self._connected = False

    def _connect(self) -> bool:
        if self._connected and self.sock:
            return True
        if time.monotonic() < self._next_connect_at:
            return False
        if not self.client_id or not self.client_id.isdigit():
            if not self._warned:
                print("[LYRA RPC] No valid Discord App ID.", flush=True)
                self._warned = True
            return False

        for p in self._candidates():
            s = None
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.settimeout(1.5)
                s.connect(str(p))
                if not self._is_ours(s):
                    s.close()
                    continue
                payload = _rpc_json.dumps({"v": 1, "client_id": self.client_id}).encode("utf-8")
                s.sendall(struct.pack("<II", 0, len(payload)) + payload)
                op, body = self._recv_frame(s)
                evt = body.get("evt") if isinstance(body, dict) else None
                if op is not None and evt == "READY":
                    s.settimeout(0.5)
                    self.sock = s
                    self._connected = True
                    self._next_connect_at = 0.0
                    print(f"[LYRA RPC] Connected: {p}", flush=True)
                    return True
                s.close()
            except Exception as e:
                if s:
                    try:
                        s.close()
                    except Exception:
                        pass
                print(f"[LYRA RPC] {p} error: {e}", flush=True)
        self._next_connect_at = time.monotonic() + self._connect_backoff
        return False

    def _send_once(self, op: int, data: dict):
        payload = _rpc_json.dumps(data).encode("utf-8")
        self.sock.sendall(struct.pack("<II", op, len(payload)) + payload)
        resp_op, body = self._recv_frame(self.sock)
        if resp_op is None:
            raise ConnectionError("IPC EOF")
        if isinstance(body, dict) and body.get("evt") == "ERROR":
            msg = ((body.get("data") or {}).get("message") if isinstance(body.get("data"), dict) else None) or "ERROR"
            return False, str(msg)
        return True, ""

    def _send(self, op: int, data: dict, payload_key=None):
        if not self._connect():
            return
        for attempt in range(2):
            try:
                ok, err = self._send_once(op, data)
                if ok:
                    self._last_refused = None
                    return
                if payload_key != self._last_payload_key or err != self._last_refused:
                    print(f"[LYRA RPC] Discord rejected: {err}", flush=True)
                    self._last_refused = err
                    self._last_payload_key = payload_key
                return
            except Exception as e:
                self._close_sock()
                if attempt == 0:
                    if not self._connect():
                        return
                else:
                    print(f"[LYRA RPC] Send error: {e}", flush=True)

    def _fit_text(self, value: str):
        s = " ".join((value or "").split()).strip()
        if not s:
            return None
        if len(s) == 1:
            return s + " "
        return s[:128]

    def _rpc_enabled(self) -> bool:
        try:
            sf = Path.home() / ".config/lyra/settings.json"
            if sf.exists():
                import json as _j
                data = _j.loads(sf.read_text(encoding="utf-8")) or {}
                if "discord_rpc" in data:
                    return bool(data["discord_rpc"])
        except Exception:
            pass
        return True

    def set_activity(self, title: str, artist: str, thumb: str = "", playing: bool = True, position_sec: float = 0.0, duration_sec: float = 0.0):
        self._enqueue_rpc("set", (title, artist, thumb, playing, position_sec, duration_sec))

    def _set_activity_sync(self, title: str, artist: str, thumb: str = "", playing: bool = True, position_sec: float = 0.0, duration_sec: float = 0.0):
        if not self._rpc_enabled():
            self._clear_sync()
            return
        title_fit = self._fit_text(title)
        if not playing or not title_fit:
            self._clear_sync()
            return
        artist_fit = self._fit_text(artist) or "Lyra"
        now_ts = int(time.time())
        pos_i = max(0, int(position_sec or 0))
        dur_i = max(0, int(duration_sec or 0))
        computed_start = max(0, now_ts - pos_i)

        prev_ts = getattr(self, "_last_timestamps", None) or {}
        prev_track = getattr(self, "_last_track_key", None)
        track_key = (title_fit, artist_fit)
        if (
            prev_track == track_key
            and isinstance(prev_ts.get("start"), int)
            and abs(prev_ts["start"] - computed_start) <= 2
        ):
            start_ts = prev_ts["start"]
            end_ts = (start_ts + dur_i) if dur_i > 0 else None
        else:
            start_ts = computed_start
            end_ts = (start_ts + dur_i) if dur_i > 0 else None

        timestamps = {"start": start_ts}
        if end_ts and end_ts > start_ts:
            timestamps["end"] = end_ts
        self._last_timestamps = dict(timestamps)
        self._last_track_key = track_key

        act = {
            "type": 2,
            "status_display_type": 2,
            "name": "Lyra",
            "details": title_fit,
            "state": artist_fit,
            "timestamps": timestamps,
        }
        thumb_clean = (thumb or "").strip()
        if thumb_clean.startswith("http://"):
            thumb_clean = "https://" + thumb_clean[7:]
        if thumb_clean.startswith("https://") and len(thumb_clean) <= 300:
            act["assets"] = {
                "large_image": thumb_clean,
            }
        key = (title_fit, artist_fit, act.get("assets", {}).get("large_image", ""))
        print(f"[LYRA RPC] SET_ACTIVITY: {act}", flush=True)
        self._send(1, {
            "cmd": "SET_ACTIVITY",
            "args": {"pid": os.getpid(), "activity": act},
            "nonce": str(time.monotonic_ns()),
        }, payload_key=key)

    def clear(self, sync: bool = False):
        if sync:
            self._clear_sync()
        else:
            self._enqueue_rpc("clear")

    def _clear_sync(self):
        self._last_payload_key = None
        if not self._connected or not self.sock:
            return
        self._send(1, {
            "cmd": "SET_ACTIVITY",
            "args": {"pid": os.getpid(), "activity": None},
            "nonce": str(time.monotonic_ns()),
        }, payload_key=("clear",))

