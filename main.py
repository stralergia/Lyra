import ctypes
import sys

if sys.platform.startswith("linux"):
    try:
        ctypes.CDLL("libc.so.6").prctl(15, b"lyra\x00", 0, 0, 0)
    except Exception:
        pass

from PySide6.QtGui import QSurfaceFormat
_fmt = QSurfaceFormat()
_fmt.setAlphaBufferSize(8)
QSurfaceFormat.setDefaultFormat(_fmt)


from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtCore import QMetaObject, Qt, QUrl
from player_qt import QtAudioPlayer
import time
import json
import os
import random
import socket
import subprocess
import sys
import tempfile
import signal
signal.signal(signal.SIGINT, signal.SIG_DFL)
import threading
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, Property, Signal, Slot, QTimer
from PySide6.QtGui import QGuiApplication, QIcon, QAction
from PySide6.QtQml import QQmlApplicationEngine
from ytmusicapi import YTMusic

try:
    import fcntl as _fcntl
except ImportError:
    _fcntl = None
_LYRA_LOCK_FD = None

def _acquire_lyra_lock() -> bool:
    global _LYRA_LOCK_FD
    fd = open(os.path.join(tempfile.gettempdir(), "lyra-instance.lock"), "a+", encoding="utf-8")
    if sys.platform == "win32":
        _LYRA_LOCK_FD = fd
        return True
    try:
        _fcntl.flock(fd.fileno(), _fcntl.LOCK_EX | _fcntl.LOCK_NB)
    except BlockingIOError:
        fd.close()
        return False
    fd.seek(0)
    fd.truncate()
    fd.write(str(os.getpid()))
    fd.flush()
    _LYRA_LOCK_FD = fd
    return True

VAULT_DIR = Path.home() / ".cache/lyra/vault"
VAULT_DIR.mkdir(parents=True, exist_ok=True)


APP_DIR = Path(__file__).parent
SCHEME_PATH = Path.home() / ".local/state/caelestia/scheme.json"
DATA_DIR = Path.home() / ".local/share/lyra"
CACHE_DIR = Path.home() / ".cache/lyra"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)
AUTH_PATH = DATA_DIR / "browser.json"
CACHE_PATH = CACHE_DIR / "cache.json"

CACHE_DIR.mkdir(parents=True, exist_ok=True)


STOCK_THEMES = {
    "caelestia": None,
    "dark": {
        "background": "#0e0e11",
        "surface": "#16161a",
        "surfaceContainer": "#202026",
        "primary": "#8ab4f8",
        "onPrimary": "#0e0e11",
        "primaryContainer": "#2a2a33",
        "onPrimaryContainer": "#f4f4f7",
        "onSurface": "#f2f2f5",
        "onSurfaceVariant": "#a8a8b3",
        "outline": "#383842",
    },
    "light": {
        "background": "#f2f2f0",
        "surface": "#fafaf8",
        "surfaceContainer": "#e9e9e5",
        "primary": "#2563eb",
        "onPrimary": "#ffffff",
        "primaryContainer": "#dfdfda",
        "onPrimaryContainer": "#1d1d1f",
        "onSurface": "#1d1d1f",
        "onSurfaceVariant": "#68686e",
        "outline": "#d4d4cf",
    },
}
class ThemeBridge(QObject):
    themeChanged = Signal()

    changed = Signal()

    def __init__(self):
        super().__init__()
        self._data = {}
        self._load()

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(120)
        self._debounce.timeout.connect(self._load)

        self._watcher = QFileSystemWatcher(self)
        if SCHEME_PATH.exists():
            self._watcher.addPath(str(SCHEME_PATH))
        self._watcher.addPath(str(SCHEME_PATH.parent))
        self._watcher.fileChanged.connect(lambda _: self._debounce.start())
        self._watcher.directoryChanged.connect(lambda _: self._debounce.start())

    def _load(self):
        try:
            with open(SCHEME_PATH, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except Exception:
            pass
        if hasattr(self, "_watcher") and SCHEME_PATH.exists() and str(SCHEME_PATH) not in self._watcher.files():
            self._watcher.addPath(str(SCHEME_PATH))
        self.changed.emit()

    @Property(str, notify=changed)
    def mode(self):
        return self._data.get("mode", "dark")

    def _theme_settings_path(self):
        p = Path.home() / ".config/lyra/settings.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _load_theme_prefs(self):
        try:
            import json
            sp = self._theme_settings_path()
            if sp.exists():
                d = json.loads(sp.read_text(encoding="utf-8"))
                return str(d.get("theme_preset", "caelestia")), bool(d.get("transparency", False)), bool(d.get("light_mode", False))
        except Exception:
            pass
        return "caelestia", False, False

    def _save_theme_prefs(self, preset: str, transparent: bool, light_mode: bool = False):
        try:
            import json
            sp = self._theme_settings_path()
            d = {}
            if sp.exists():
                try:
                    d = json.loads(sp.read_text(encoding="utf-8"))
                except Exception:
                    d = {}
            d["theme_preset"] = preset
            d["transparency"] = bool(transparent)
            d["light_mode"] = bool(light_mode)
            sp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    @Property(str, notify=themeChanged)
    def preset(self):
        if not hasattr(self, "_preset"):
            self._preset, self._transparent, self._light_mode = self._load_theme_prefs()
        return self._preset

    @Property(bool, notify=themeChanged)
    def transparency(self):
        if not hasattr(self, "_transparent"):
            self._preset, self._transparent, self._light_mode = self._load_theme_prefs()
        return self._transparent

    @Slot(str)
    def set_preset(self, name):
        name = str(name or "caelestia").lower()
        if name != "custom" and name not in STOCK_THEMES:
            name = "caelestia"
        self._preset = name
        if name == "custom" and not hasattr(self, "_custom_colors"):
            self._custom_colors = self._load_custom_colors()
        if not hasattr(self, "_transparent"):
            _, self._transparent, self._light_mode = self._load_theme_prefs()
        self._save_theme_prefs(self._preset, self._transparent, getattr(self, "_light_mode", False))
        self.themeChanged.emit()

    @Slot(bool)
    def set_transparency(self, enabled):
        if not hasattr(self, "_preset"):
            self._preset, _, self._light_mode = self._load_theme_prefs()
        self._transparent = bool(enabled)
        self._save_theme_prefs(self._preset, self._transparent, getattr(self, "_light_mode", False))
        self.themeChanged.emit()

    @Property(bool, notify=themeChanged)
    def lightMode(self):
        if not hasattr(self, "_light_mode"):
            self._preset, self._transparent, self._light_mode = self._load_theme_prefs()
        return self._light_mode

    @Slot(bool)
    def set_light_mode(self, enabled):
        if not hasattr(self, "_preset"):
            self._preset, self._transparent, _ = self._load_theme_prefs()
        self._light_mode = bool(enabled)
        self._save_theme_prefs(self._preset, self._transparent, self._light_mode)
        self.themeChanged.emit()

    @Slot(str, result=str)
    def dynamic_col(self, name):
        val = self._data.get("colours", {}).get(name)
        if not val:
            return ""
        return val if str(val).startswith("#") else f"#{val}"

    def _load_custom_colors(self):
        try:
            import json
            sp = self._theme_settings_path()
            if sp.exists():
                d = json.loads(sp.read_text(encoding="utf-8"))
                c = d.get("custom_colors")
                if isinstance(c, dict):
                    return c
        except Exception:
            pass
        return dict(STOCK_THEMES.get("custom", STOCK_THEMES.get("dark", {})))

    @Slot(str, result=str)
    def custom_col(self, key):
        if not hasattr(self, "_custom_colors"):
            self._custom_colors = self._load_custom_colors()
        return str(self._custom_colors.get(key, STOCK_THEMES.get("custom", STOCK_THEMES.get("dark", {})).get(key, "#888888")))

    @Slot(str, str)
    def set_custom_col(self, key, hex_val):
        if not hasattr(self, "_custom_colors"):
            self._custom_colors = self._load_custom_colors()
        val = str(hex_val).strip()
        if not val.startswith("#"):
            val = "#" + val
        if not __import__("re").fullmatch(r"#[0-9a-fA-F]{6}", val):
            return
        self._custom_colors[key] = val
        try:
            import json
            sp = self._theme_settings_path()
            d = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
            d["custom_colors"] = self._custom_colors
            sp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        self.themeChanged.emit()

    def _load_custom_bg_params(self):
        try:
            import json
            sp = self._theme_settings_path()
            if sp.exists():
                d = json.loads(sp.read_text(encoding="utf-8"))
                return float(d.get("custom_bg_hue", 220.0)), float(d.get("custom_bg_tone", 12.0))
        except Exception:
            pass
        return 220.0, 12.0

    @Slot(result=float)
    def custom_bg_hue(self):
        if not hasattr(self, "_custom_bg_hue"):
            self._custom_bg_hue, self._custom_bg_tone = self._load_custom_bg_params()
        return self._custom_bg_hue

    @Slot(result=float)
    def custom_bg_tone(self):
        if not hasattr(self, "_custom_bg_tone"):
            self._custom_bg_hue, self._custom_bg_tone = self._load_custom_bg_params()
        return self._custom_bg_tone

    @Slot(float, float)
    def set_custom_bg(self, hue, tone):
        import colorsys, json
        h = (float(hue) % 360.0) / 360.0
        t = max(4.0, min(96.0, float(tone)))  # 0..100
        self._custom_bg_hue = float(hue) % 360.0
        self._custom_bg_tone = t

        def _hex(lightness, sat):
            l = max(0.0, min(1.0, lightness / 100.0))
            s = max(0.0, min(1.0, sat))
            r, g, b = colorsys.hls_to_rgb(h, l, s)
            return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"

        is_light = t >= 58.0
        # Caelestia-style muted/balanced saturation and subtle layer contrast
        sat_bg = 0.16 if is_light else 0.20
        sat_surf = 0.14 if is_light else 0.18
        step = -3.8 if is_light else 4.2

        pal = {
            "background": _hex(t, sat_bg),
            "surface": _hex(t + step * 0.8, sat_surf),
            "surfaceContainerLow": _hex(t + step * 1.1, sat_surf),
            "surfaceContainer": _hex(t + step * 1.9, sat_surf),
            "surfaceContainerHigh": _hex(t + step * 2.9, sat_surf),
            "surfaceContainerHighest": _hex(t + step * 3.9, sat_surf),
            "onSurface": _hex(12.0, 0.10) if is_light else _hex(92.0, 0.08),
            "onSurfaceVariant": _hex(34.0, 0.10) if is_light else _hex(68.0, 0.10),
            "outline": _hex(t - 14.0 if is_light else t + 16.0, 0.12),
            "outlineVariant": _hex(t - 9.0 if is_light else t + 11.0, 0.10),
        }
        self._custom_colors = pal
        try:
            sp = self._theme_settings_path()
            d = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
            d["custom_bg_hue"] = self._custom_bg_hue
            d["custom_bg_tone"] = self._custom_bg_tone
            d["custom_colors"] = pal
            sp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        self.themeChanged.emit()

    @Slot(result=str)
    def accent_color(self):
        try:
            import json
            sp = self._theme_settings_path()
            if sp.exists():
                d = json.loads(sp.read_text(encoding="utf-8"))
                val = str(d.get("accent_color", "#8ab4f8"))
                if val.startswith("#") and len(val) == 7:
                    return val
        except Exception:
            pass
        return "#8ab4f8"

    @Slot(str)
    def set_accent_color(self, hex_val):
        val = str(hex_val).strip()
        if not val.startswith("#"):
            val = "#" + val
        if not __import__("re").fullmatch(r"#[0-9a-fA-F]{6}", val):
            return
        try:
            import json
            sp = self._theme_settings_path()
            d = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
            d["accent_color"] = val
            sp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        self.themeChanged.emit()

    @Slot(str, str, result=str)
    def col(self, name, fallback="#888888"):
        preset = self.preset
        is_light = self.lightMode
        if preset == "custom":
            if not hasattr(self, "_custom_colors"):
                self._custom_colors = self._load_custom_colors()
            pal = self._custom_colors
        elif preset == "light":
            import colorsys
            ah = self.accent_color().lstrip("#")
            try:
                r, g, b = int(ah[0:2], 16) / 255.0, int(ah[2:4], 16) / 255.0, int(ah[4:6], 16) / 255.0
                h, _, _ = colorsys.rgb_to_hls(r, g, b)
            except Exception:
                h = 0.0
            def _lt(lightness, sat):
                rr, gg, bb = colorsys.hls_to_rgb(h, lightness, sat)
                return f"#{int(rr*255):02x}{int(gg*255):02x}{int(bb*255):02x}"
            pal = {
                "background": _lt(0.955, 0.28),
                "surface": _lt(0.935, 0.26),
                "surfaceContainerLow": _lt(0.925, 0.24),
                "surfaceContainer": _lt(0.910, 0.24),
                "surfaceContainerHigh": _lt(0.890, 0.22),
                "surfaceContainerHighest": _lt(0.865, 0.22),
                "onSurface": _lt(0.14, 0.14),
                "onSurfaceVariant": _lt(0.36, 0.12),
                "outline": _lt(0.80, 0.16),
                "outlineVariant": _lt(0.86, 0.14),
            }
        else:
            pal = STOCK_THEMES.get(preset)
        if pal and name == "primary":
            return self.accent_color()
        if pal:
            if name in pal:
                return pal[name]
            # Map all Material keys missing from the stock theme to the palette's own colors
            # (never fall back to the system's light/dark Caelestia color)
            aliases = {
                "onBackground": "onSurface",
                "surfaceDim": "background",
                "surfaceBright": "surfaceContainer",
                "surfaceContainerLowest": "background",
                "surfaceContainerLow": "surface",
                "surfaceContainerHigh": "surfaceContainer",
                "surfaceContainerHighest": "surfaceContainer",
                "surfaceVariant": "surfaceContainer",
                "inverseSurface": "onSurface",
                "inverseOnSurface": "surface",
                "outlineVariant": "outline",
                "secondary": "primary",
                "onSecondary": "onPrimary",
                "secondaryContainer": "primaryContainer",
                "onSecondaryContainer": "onPrimaryContainer",
                "tertiary": "primary",
                "onTertiary": "onPrimary",
                "tertiaryContainer": "primaryContainer",
                "onTertiaryContainer": "onPrimaryContainer",
            }
            mapped = aliases.get(name)
            if mapped and mapped in pal:
                return pal[mapped]
            if name.startswith("on"):
                return pal.get("onSurface", fallback)
            if "surface" in name.lower() or "background" in name.lower():
                return pal.get("surface", fallback)
            return pal.get("primary", fallback)
        val = self._data.get("colours", {}).get(name)
        if not val:
            return fallback
        return val if str(val).startswith("#") else f"#{val}"


# --- BoundedCache start ---
import hashlib, time, json as _json
from collections import OrderedDict

LYRA_CACHE_DIR = Path.home() / ".cache/lyra"
LYRA_JSON_DIR = LYRA_CACHE_DIR / "json"
LYRA_THUMB_DIR = LYRA_CACHE_DIR / "thumbs"
LYRA_CACHE_MAX_BYTES = 200 * 1024 * 1024  # 200 MB
LYRA_JSON_MAX_FILES = 250
LYRA_JSON_TTL_SEC = 900  # 15 min

class BoundedCache:
    def __init__(self):
        LYRA_JSON_DIR.mkdir(parents=True, exist_ok=True)
        LYRA_THUMB_DIR.mkdir(parents=True, exist_ok=True)
        self._mem = OrderedDict()
        self._mem_max = 128

    def _key_path(self, namespace: str, key: str, ext: str = ".json") -> Path:
        h = hashlib.sha256(f"{namespace}:{key}".encode("utf-8")).hexdigest()
        base = LYRA_JSON_DIR if ext == ".json" else LYRA_THUMB_DIR
        return base / f"{h}{ext}"

    def get_json(self, namespace: str, key: str, ttl: int = LYRA_JSON_TTL_SEC):
        mkey = f"{namespace}:{key}"
        now = time.time()
        if mkey in self._mem:
            ts, val = self._mem[mkey]
            if now - ts <= ttl:
                self._mem.move_to_end(mkey)
                return val
            self._mem.pop(mkey, None)

        p = self._key_path(namespace, key, ".json")
        if not p.exists():
            return None
        try:
            st = p.stat()
            if now - st.st_mtime > ttl:
                p.unlink(missing_ok=True)
                return None
            data = _json.loads(p.read_text(encoding="utf-8"))
            self._put_mem(mkey, (st.st_mtime, data))
            return data
        except Exception:
            return None

    def set_json(self, namespace: str, key: str, value):
        mkey = f"{namespace}:{key}"
        now = time.time()
        self._put_mem(mkey, (now, value))
        p = self._key_path(namespace, key, ".json")
        try:
            p.write_text(_json.dumps(value, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _put_mem(self, mkey: str, item):
        self._mem[mkey] = item
        self._mem.move_to_end(mkey)
        while len(self._mem) > self._mem_max:
            self._mem.popitem(last=False)

    def prune(self, max_bytes: int = LYRA_CACHE_MAX_BYTES, max_json_files: int = LYRA_JSON_MAX_FILES):
        now = time.time()
        jfiles = []
        for p in LYRA_JSON_DIR.glob("*.json"):
            try:
                st = p.stat()
                if now - st.st_mtime > LYRA_JSON_TTL_SEC * 4:
                    p.unlink(missing_ok=True)
                else:
                    jfiles.append((st.st_mtime, p))
            except Exception:
                pass
        jfiles.sort(key=lambda x: x[0])
        if len(jfiles) > max_json_files:
            for _, p in jfiles[:-max_json_files]:
                p.unlink(missing_ok=True)

        entries = []
        total = 0
        for folder in (LYRA_JSON_DIR, LYRA_THUMB_DIR):
            for p in folder.iterdir():
                if not p.is_file():
                    continue
                try:
                    st = p.stat()
                    age = getattr(st, "st_atime", st.st_mtime)
                    entries.append((age, st.st_size, p))
                    total += st.st_size
                except Exception:
                    pass
        entries.sort(key=lambda x: x[0])
        for _, sz, p in entries:
            if total <= max_bytes:
                break
            try:
                p.unlink(missing_ok=True)
                total -= sz
            except Exception:
                pass

    def clear_all(self):
        self._mem.clear()
        for folder in (LYRA_JSON_DIR, LYRA_THUMB_DIR):
            if folder.exists():
                for p in folder.iterdir():
                    if p.is_file():
                        p.unlink(missing_ok=True)
# --- BoundedCache end ---

# --- Lyra Mpris & Discord RPC start ---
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

def try_start_mpris(backend):
    try:
        import dbus, dbus.service
        from dbus.mainloop.glib import DBusGMainLoop
        DBusGMainLoop(set_as_default=True)
        bus = dbus.SessionBus()
        name = dbus.service.BusName("org.mpris.MediaPlayer2.lyra", bus=bus)

        from PySide6.QtCore import QTimer

        def _run_ui(fn):
            QTimer.singleShot(0, fn)

        def _call_any(names):
            def _cb():
                for n in names:
                    fn = getattr(backend, n, None)
                    if callable(fn):
                        fn()
                        return
            _run_ui(_cb)

        def _read_num(attrs, default=0.0):
            for a in attrs:
                v = getattr(backend, a, None)
                if callable(v):
                    try:
                        v = v()
                    except Exception:
                        continue
                if isinstance(v, (int, float)) and v >= 0:
                    return float(v)
            return float(default)

        from PySide6.QtCore import QTimer

        def _run_ui(fn):
            QTimer.singleShot(0, fn)

        def _call_any(names):
            def _cb():
                for n in names:
                    fn = getattr(backend, n, None)
                    if callable(fn):
                        fn()
                        return
            _run_ui(_cb)

        def _read_num(attrs, default=0.0):
            for a in attrs:
                v = getattr(backend, a, None)
                if callable(v):
                    try:
                        v = v()
                    except Exception:
                        continue
                if isinstance(v, (int, float)) and v >= 0:
                    return float(v)
            return float(default)

        class LyraMpris(dbus.service.Object):
            PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
            ROOT_IFACE = "org.mpris.MediaPlayer2"
            PROP_IFACE = "org.freedesktop.DBus.Properties"

            def __init__(self):
                super().__init__(name, "/org/mpris/MediaPlayer2")

            @dbus.service.method(PLAYER_IFACE)
            def Play(self):
                _call_any(["play", "resume", "toggle_play", "play_pause"])

            @dbus.service.method(PLAYER_IFACE)
            def Pause(self):
                _call_any(["pause", "toggle_play", "play_pause"])

            @dbus.service.method(PLAYER_IFACE)
            def PlayPause(self):
                _call_any(["toggle_play", "play_pause", "togglePlayPause"])

            @dbus.service.method(PLAYER_IFACE)
            def Next(self):
                _call_any(["next_track", "next", "play_next", "skip_next"])

            @dbus.service.method(PLAYER_IFACE)
            def Previous(self):
                _call_any(["prev_track", "previous_track", "prev", "play_prev", "skip_prev"])

            @dbus.service.method(PLAYER_IFACE, in_signature="x")
            def Seek(self, offset_us):
                sec = float(offset_us) / 1_000_000.0
                def _cb():
                    for fn_name in ("seek_relative", "seek_by"):
                        fn = getattr(backend, fn_name, None)
                        if callable(fn):
                            fn(sec)
                            return
                    if hasattr(backend, "_qt_player"):
                        backend._qt_player.seek_relative(sec)
                _run_ui(_cb)

            @dbus.service.method(PLAYER_IFACE, in_signature="ox")
            def SetPosition(self, track_id, pos_us):
                sec = float(pos_us) / 1_000_000.0
                def _cb():
                    for fn_name in ("seek_to", "set_position", "seek"):
                        fn = getattr(backend, fn_name, None)
                        if callable(fn):
                            fn(sec)
                            return
                    if hasattr(backend, "_qt_player"):
                        backend._qt_player.seek_absolute(sec)
                _run_ui(_cb)

            @dbus.service.signal(PLAYER_IFACE, signature="x")
            def Seeked(self, position_us):
                pass

            @dbus.service.method(PROP_IFACE, in_signature="ss", out_signature="v")
            def Get(self, iface, prop):
                return self.GetAll(iface).get(prop, "")

            @dbus.service.method(PROP_IFACE, in_signature="s", out_signature="a{sv}")
            def GetAll(self, iface):
                if iface == self.ROOT_IFACE:
                    return {
                        "Identity": dbus.String("Lyra"),
                        "DesktopEntry": dbus.String("lyra"),
                        "CanQuit": dbus.Boolean(False),
                        "CanRaise": dbus.Boolean(False),
                        "HasTrackList": dbus.Boolean(False),
                        "SupportedUriSchemes": dbus.Array([], signature="s"),
                        "SupportedMimeTypes": dbus.Array([], signature="s"),
                    }
                if iface == self.PLAYER_IFACE:
                    cur = getattr(backend, "_current", {}) or {}
                    title = dbus.String(cur.get("title") or "Lyra")
                    artist = cur.get("artist") or "Lyra"
                    thumb = cur.get("thumb") or ""
                    dur_sec = _read_num(["_duration", "duration", "trackDuration"], 0.0)
                    pos_sec = _read_num(["_position", "position", "trackPosition"], 0.0)
                    meta = {
                        "mpris:trackid": dbus.ObjectPath("/org/mpris/MediaPlayer2/Track/0"),
                        "xesam:title": title,
                        "xesam:artist": dbus.Array([artist], signature="s"),
                    }
                    if dur_sec > 0:
                        meta["mpris:length"] = dbus.Int64(int(dur_sec * 1_000_000))
                    if thumb.startswith("http"):
                        meta["mpris:artUrl"] = dbus.String(thumb)
                    playing = bool(getattr(backend, "_is_playing", False))
                    return {
                        "PlaybackStatus": dbus.String("Playing" if playing else "Paused"),
                        "Metadata": dbus.Dictionary(meta, signature="sv"),
                        "Position": dbus.Int64(int(max(0.0, float(pos_sec)) * 1_000_000)),
                        "CanSeek": dbus.Boolean(True),
                        "CanGoNext": dbus.Boolean(True),
                        "CanGoPrevious": dbus.Boolean(True),
                        "CanPlay": dbus.Boolean(True),
                        "CanPause": dbus.Boolean(True),
                        "CanControl": dbus.Boolean(True),
                    }
                return {}

            @dbus.service.signal(PROP_IFACE, signature="sa{sv}as")
            def PropertiesChanged(self, iface, changed, invalidated):
                pass

        obj = LyraMpris()
        def _emit_meta():
            try:
                backend._mpris_last_len = -1
                props = obj.GetAll(LyraMpris.PLAYER_IFACE)
                obj.PropertiesChanged(LyraMpris.PLAYER_IFACE, props, [])
            except Exception:
                pass
        backend.nowPlayingChanged.connect(_emit_meta)
        def _sync_rpc(*_args):
            try:
                cur = getattr(backend, "_current", {}) or {}
                t = (cur.get("title") or "").strip()
                a = (cur.get("artist") or "").strip()
                thumb = (cur.get("thumb") or "").strip()
                playing = bool(getattr(backend, "_is_playing", False))
                if not t or t.lower() == "no track selected" or not playing:
                    backend._discord_rpc.clear()
                    return
                def _parse_dur(val):
                    if isinstance(val, (int, float)) and val > 0:
                        return float(val)
                    if isinstance(val, str):
                        s = val.strip()
                        if ":" in s:
                            parts = s.split(":")
                            try:
                                nums = [int(p) for p in parts]
                                if len(nums) == 2:
                                    return float(nums[0] * 60 + nums[1])
                                if len(nums) == 3:
                                    return float(nums[0] * 3600 + nums[1] * 60 + nums[2])
                            except Exception:
                                pass
                    return 0.0
                def _num(attrs):
                    for name in attrs:
                        val = getattr(backend, name, None)
                        v = _parse_dur(val)
                        if v > 0:
                            return v
                        v2 = _parse_dur(cur.get(name))
                        if v2 > 0:
                            return v2
                    return 0.0
                pos_s = _num(("_position", "position", "trackPosition"))
                dur_s = _num(("_duration", "duration", "trackDuration"))
                backend._discord_rpc.set_activity(t, a, thumb, True, pos_s, dur_s)
                if dur_s <= 0:
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(1500, lambda: _sync_rpc())
            except Exception as e:
                print(f"[LYRA RPC] hook error: {e}", flush=True)
        backend.nowPlayingChanged.connect(_sync_rpc)
        _rpc_seek_state = {"ts": 0.0, "pos": 0.0, "last_push": 0.0}
        def _on_position_changed(*_args):
            try:
                if not bool(getattr(backend, "_is_playing", False)):
                    if _rpc_seek_state.get("was_playing"):
                        _rpc_seek_state["was_playing"] = False
                        _sync_rpc()
                    return
                _rpc_seek_state["was_playing"] = True
                now_m = time.monotonic()
                pos_now = float(getattr(backend, "_position", 0.0) or 0.0)
                prev_t = _rpc_seek_state["ts"]
                prev_p = _rpc_seek_state["pos"]
                _rpc_seek_state["ts"] = now_m
                _rpc_seek_state["pos"] = pos_now
                if prev_t <= 0.0:
                    return
                expected = prev_p + (now_m - prev_t)
                if abs(pos_now - expected) > 2.0 and (now_m - _rpc_seek_state["last_push"]) > 0.6:
                    _rpc_seek_state["last_push"] = now_m
                    _sync_rpc()
            except Exception:
                pass
        if hasattr(backend, "positionChanged"):
            backend.positionChanged.connect(_on_position_changed)
        _sync_rpc()
        if hasattr(backend, "playingChanged"): backend.playingChanged.connect(_emit_meta)
        return obj
    except Exception as e:
        print("MPRIS skip:", e)
        return None
# --- Lyra Mpris & Discord RPC end ---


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

# --- AudioSpectrumCapture (PipeWire/PulseAudio low-CPU FFT) ---
class AudioSpectrumCapture:
    SAMPLE_RATE = 16000
    N = 512
    BANDS = 32

    def __init__(self, on_update):
        self._on_update = on_update
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._proc = None
        self._thread = None
        self._running = False

        import math
        self._math = math
        try:
            import numpy as np
            self._np = np
            self._window = np.hanning(self.N).astype(np.float32)
        except Exception:
            self._np = None
            self._window = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / (self.N - 1))) for i in range(self.N)]
            # Precompute bit-reversal & twiddle factors for pure-Python radix-2 FFT fallback
            bits = int(math.log2(self.N))
            self._bitrev = [int(f"{i:0{bits}b}"[::-1], 2) for i in range(self.N)]

        # Precompute 32 logarithmic frequency bands (31 Hz .. 7800 Hz)
        max_bin = self.N // 2 - 1
        edges = []
        f_min, f_max = 1.0, float(max_bin)
        for i in range(self.BANDS + 1):
            e = int(round(f_min * ((f_max / f_min) ** (i / self.BANDS))))
            edges.append(max(1, min(max_bin, e)))
        self._band_ranges = []
        self._band_tilt = []
        for i in range(self.BANDS):
            lo = edges[i]
            hi = max(lo + 1, edges[i + 1])
            self._band_ranges.append((lo, min(max_bin + 1, hi)))
            self._band_tilt.append(1.0 + 0.85 * (i / max(1, self.BANDS - 1)))

    def _fft_mags_py(self, samples):
        import cmath
        n = self.N
        a = [complex(samples[self._bitrev[i]], 0.0) for i in range(n)]
        length = 2
        while length <= n:
            ang = -2.0 * self._math.pi / length
            wlen = complex(self._math.cos(ang), self._math.sin(ang))
            half = length // 2
            for i in range(0, n, length):
                w = 1.0 + 0.0j
                for j in range(half):
                    u = a[i + j]
                    v = a[i + j + half] * w
                    a[i + j] = u + v
                    a[i + j + half] = u - v
                    w *= wlen
            length <<= 1
        return [abs(a[k]) for k in range(n // 2 + 1)]

    def compute_bands(self, raw_pcm: bytes, smooth_state: list, peak_box: list, avg_state: list = None) -> list:
        if self._np is not None:
            np = self._np
            arr = np.frombuffer(raw_pcm, dtype=np.int16).astype(np.float32) * (1.0 / 32768.0)
            mags = np.abs(np.fft.rfft(arr * self._window))
        else:
            import struct
            vals = struct.unpack(f"<{self.N}h", raw_pcm)
            win = self._window
            mags = self._fft_mags_py([(vals[i] / 32768.0) * win[i] for i in range(self.N)])

        if avg_state is None:
            avg_state = [0.0] * self.BANDS

        raw_bands = []
        frame_max = 0.0
        for i, (lo, hi) in enumerate(self._band_ranges):
            if self._np is not None:
                v = float(mags[lo:hi].max()) if hi > lo else float(mags[lo])
            else:
                v = max(mags[lo:hi]) if hi > lo else mags[lo]
            # Log compression + perceptual treble tilt
            v = self._math.log1p(v * 3.5) * self._band_tilt[i]
            raw_bands.append(v)
            if v > frame_max:
                frame_max = v

        # Fast-adapting AGC with low floor so beats pop even at 15-25% volume
        peak = max(frame_max, peak_box[0] * 0.94, 0.025)
        peak_box[0] = peak
        inv_peak = 1.0 / peak

        out = []
        for i, v in enumerate(raw_bands):
            norm = min(1.0, max(0.0, v * inv_peak))
            # Running baseline per band to accentuate sudden beat/vocal jumps
            avg = avg_state[i] * 0.82 + norm * 0.18
            avg_state[i] = avg
            spike = max(0.0, norm - avg) * 1.45
            shaped = min(1.0, (norm ** 1.35) + spike)
            prev = smooth_state[i]
            alpha = 0.85 if shaped > prev else 0.30
            val = prev + alpha * (shaped - prev)
            smooth_state[i] = val
            out.append(round(val, 3))
        return out

    def start(self):
        with self._lock:
            if self._running:
                return
            import shutil
            parec = shutil.which("parec")
            if not parec:
                return
            self._stop_evt.clear()
            self._running = True
            self._thread = threading.Thread(target=self._run, args=(parec,), daemon=True, name="lyra-spectrum")
            self._thread.start()

    def stop(self):
        with self._lock:
            if not self._running and self._proc is None:
                return
            self._running = False
            self._stop_evt.set()
            proc = self._proc
            self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=0.4)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        try:
            self._on_update([0.0] * self.BANDS, False)
        except Exception:
            pass

    def _run(self, parec_bin: str):
        frame_bytes = self.N * 2  # s16le mono
        smooth = [0.0] * self.BANDS
        avg_state = [0.0] * self.BANDS
        peak_box = [0.15]
        proc = None
        try:
            proc = subprocess.Popen(
                [
                    parec_bin,
                    "--format=s16le",
                    f"--rate={self.SAMPLE_RATE}",
                    "--channels=1",
                    "--device=@DEFAULT_MONITOR@",
                    "--latency-msec=40",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            with self._lock:
                if not self._running or self._stop_evt.is_set():
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    return
                self._proc = proc

            last_emit = 0.0
            stdout = proc.stdout
            while not self._stop_evt.is_set():
                buf = bytearray()
                while len(buf) < frame_bytes:
                    chunk = stdout.read(frame_bytes - len(buf))
                    if not chunk:
                        break
                    buf.extend(chunk)
                if len(buf) < frame_bytes or self._stop_evt.is_set():
                    break
                now = time.monotonic()
                if now - last_emit < 0.036:  # cap ~27 FPS
                    continue
                last_emit = now
                bands = self.compute_bands(bytes(buf), smooth, peak_box, avg_state)
                if not self._stop_evt.is_set():
                    self._on_update(bands, True)
        except Exception:
            pass
        finally:
            with self._lock:
                if self._proc is proc:
                    self._proc = None
                self._running = False
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=0.3)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            try:
                self._on_update([0.0] * self.BANDS, False)
            except Exception:
                pass
# --- End AudioSpectrumCapture ---

CURRENT_VERSION = "1.7.1"
GITHUB_RELEASES_API = "https://api.github.com/repos/stralergia/Lyra/releases/latest"

def _parse_ver(v: str):
    import re
    cleaned = v.strip().lstrip("vV")
    core, _, pre = cleaned.partition("-")
    parts = []
    for p in core.split("."):
        m = re.match(r"(\d+)", p.strip())
        parts.append(int(m.group(1)) if m else 0)
    # Final releases sort higher than pre-releases with the same core version
    if pre:
        pre_nums = tuple(int(x) for x in re.findall(r"\d+", pre))
        return (tuple(parts), 0, pre_nums)
    return (tuple(parts), 1, ())

class MusicBackend(QObject):
    sectionsChanged = Signal()
    tracksChanged = Signal()
    playlistsChanged = Signal()
    updateCheckFinished = Signal(str, str, str)
    searchSuggestionsChanged = Signal()
    searchFilterChanged = Signal()
    queueChanged = Signal()
    statusChanged = Signal()
    nowPlayingChanged = Signal()
    _playUrlSig = Signal(str)
    audioDevicesChanged = Signal()
    lyricsChanged = Signal()
    positionChanged = Signal()
    authChanged = Signal()
    _authStateReady = Signal(bool, str)
    playlistOpened = Signal(str, str)
    currentPlaylistChanged = Signal()
    viewModeChanged = Signal()
    spectrumChanged = Signal()
    _spectrumReady = Signal(list, bool)
    discordRpcChanged = Signal()
    detailChanged = Signal()
    artistOpened = Signal(str)
    albumOpened = Signal(str)


    @Slot()
    def checkForUpdates(self):
        def _worker():
            import json
            import urllib.request
            try:
                req = urllib.request.Request(
                    GITHUB_RELEASES_API,
                    headers={"User-Agent": f"Lyra/{CURRENT_VERSION}"},
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                tag = data.get("tag_name", "").strip()
                html_url = data.get("html_url", "https://github.com/stralergia/Lyra/releases")
                if not tag:
                    self.updateCheckFinished.emit("error", "", html_url)
                    return
                if _parse_ver(tag) > _parse_ver(CURRENT_VERSION):
                    self.updateCheckFinished.emit("update_available", tag, html_url)
                else:
                    self.updateCheckFinished.emit("up_to_date", tag, html_url)
            except Exception as e:
                print(f"[LYRA] Update check failed: {e}", flush=True)
                self.updateCheckFinished.emit("error", "", "https://github.com/stralergia/Lyra/releases")

        threading.Thread(target=_worker, daemon=True).start()

    def __init__(self):
        super().__init__()
        self._yt = None
        self._liked_ids = set()
        self._recent_renames = {}
        self._cache = BoundedCache()
        self._discord_rpc = DiscordIPC()
        self._mpris = try_start_mpris(self)
        self._cache.prune()
        self._search_suggestions = []
        self._recent_searches = []
        self._search_filter = "all"
        self._yt = None
        self._liked_ids = set()
        self._current_pid = ""
        self._current_ptitle = ""
        self._saved_pids = set()
        import os
        if hasattr(self, "_cache") and self._cache:
            try:
                if hasattr(self._cache, "clear"):
                    self._cache.clear()
                elif hasattr(self._cache, "_mem"):
                    self._cache._mem.clear()
            except Exception:
                pass
        self._url_cache = {}
        self._play_seq = 0
        self._ydl_opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "extract_flat": False,
            "source_address": "0.0.0.0",
            "cachedir": False,
        }
        self._downloading = set()
        self._logged_in = False
        self._sections = []
        self._tracks = []
        self._playlists = []
        self._artist_detail = {}
        self._album_detail = {}
        self._queue = []
        self._queue_index = -1
        self._status = "Ready"
        self._is_playing = False
        self._current = {"title": "No track selected", "artist": "Lyra", "videoId": "", "thumb": "", "liked": False}
        self._qt_player = QtAudioPlayer(self, volume=85)
        self._playUrlSig.connect(self._qt_player.play_url)
        self._qt_player.playbackEnded.connect(self._on_track_end)
        self._qt_player.audioOutputsChanged.connect(self.audioDevicesChanged.emit)
        self._qt_retry_count = 0
        self._qt_retry_vid = ""
        self._qt_retry_inflight = False
        self._pending_seek = 0.0
        self._qt_failed_vids = {}
        self._qt_last_good_ts = 0.0
        self._qt_ytdlp_tried_vids = set()
        self._qt_player.playbackError.connect(self._on_qt_playback_error)
        self._qt_player.playbackReady.connect(self._on_qt_playback_ready)
        self._ytdl_proc = None
        self._settings_file = Path.home() / ".config/lyra/settings.json"
        self._volume = 85
        self._zoom = 1.0
        self._playlists_view_mode = "grid"
        self._tracks_view_mode = "list"
        self._progress_style = "wave"
        self._live_spectrum_enabled = True
        self._window_visible = True
        self._spectrum_bands = [0.0] * AudioSpectrumCapture.BANDS
        self._spectrum_active = False
        self._spectrumReady.connect(self._on_spectrum_ready)
        self._spectrum = AudioSpectrumCapture(self._spectrumReady.emit)
        self.nowPlayingChanged.connect(self._sync_spectrum_state)
        self._discord_rpc_enabled = True
        self._discord_app_id = ""
        self._lyrics = ""
        self._lyrics_lines = []
        self._lyrics_video_id = ""
        try:
            if self._settings_file.exists():
                import json
                _cfg = json.loads(self._settings_file.read_text())
                self._volume = max(0, min(100, int(_cfg.get("volume", 85))))
                self._zoom = max(0.5, min(2.0, float(_cfg.get("zoom", 1.0))))
                _pvm = str(_cfg.get("playlists_view_mode", "grid")).lower()
                _tvm = str(_cfg.get("tracks_view_mode", "list")).lower()
                _pst = str(_cfg.get("progress_style", "wave")).lower()
                if _pvm in ("grid", "list"):
                    self._playlists_view_mode = _pvm
                if _tvm in ("grid", "list"):
                    self._tracks_view_mode = _tvm
                if _pst in ("wave", "line", "bars"):
                    self._progress_style = _pst
                if "live_spectrum" in _cfg:
                    self._live_spectrum_enabled = bool(_cfg["live_spectrum"])
                if "discord_rpc" in _cfg:
                    self._discord_rpc_enabled = bool(_cfg["discord_rpc"])
                self._discord_app_id = str(_cfg.get("discord_app_id") or "").strip()
        except Exception:
            pass
        self._position = 0.0
        self._duration = 0.0
        self._shuffle = False
        self._repeat = False
        self._repeat_mode = 0  # 0: off, 1: all (playlist), 2: one

        self._qt_player.set_volume(self._volume)
        self._load_cache()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(60)
        self._poll_timer.timeout.connect(self._poll_mpv)
        self._mpris_last_len = -1
        self._mpris_sync_timer = QTimer(self)
        self._mpris_sync_timer.setInterval(1200)
        def _sync_mpris_duration():
            mpris = getattr(self, "_mpris", None)
            if not mpris:
                return
            dur = 0.0
            for a in ("_duration", "duration", "trackDuration"):
                v = getattr(self, a, None)
                if callable(v):
                    try:
                        v = v()
                    except Exception:
                        continue
                if isinstance(v, (int, float)) and v > 0:
                    dur = float(v)
                    break
            dur_us = int(dur * 1_000_000)
            if dur_us > 0 and dur_us != self._mpris_last_len:
                self._mpris_last_len = dur_us
                try:
                    import dbus as _dbus
                    props = mpris.GetAll("org.mpris.MediaPlayer2.Player")
                    if "Metadata" in props:
                        props["Metadata"]["mpris:length"] = _dbus.Int64(dur_us)
                    mpris.PropertiesChanged("org.mpris.MediaPlayer2.Player", props, [])
                except Exception as _e:
                    print(f"[LYRA MPRIS] sync error: {_e}", flush=True)
        self._mpris_sync_timer.timeout.connect(_sync_mpris_duration)
        self._mpris_sync_timer.start()
        self._poll_timer.start()

        self._authStateReady.connect(self._apply_auth_state, Qt.QueuedConnection)
        self._init_yt()

    def _load_cache(self):
        if not AUTH_PATH.exists():
            return
        if not CACHE_PATH.exists():
            return
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._sections = data.get("sections", [])
            self._playlists = data.get("playlists", [])
            if self._sections:
                self.sectionsChanged.emit()
            if self._playlists:
                self.playlistsChanged.emit()
        except Exception:
            pass

    def _save_cache(self):
        try:
            with open(CACHE_PATH, "w", encoding="utf-8") as f:
                json.dump({"sections": self._sections, "playlists": self._playlists}, f)
        except Exception:
            pass

    @Slot(bool, str)
    def _apply_auth_state(self, logged_in: bool, status: str):
        self._logged_in = logged_in
        self.authChanged.emit()
        self._set_status(status)

    def _init_yt(self):
        def worker():
            try:
                if AUTH_PATH.exists():
                    yt = YTMusic(str(AUTH_PATH))
                    self._yt = yt
                    self._authStateReady.emit(True, "Connected")
                    self.sync_liked_ids()
                    self.load_home(force=True)
                    self.load_playlists()
                else:
                    self._yt = None
                    self._authStateReady.emit(False, "Signed out")
            except Exception as e:
                self._yt = None
                self._authStateReady.emit(False, f"Connection error: {e}")

        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def open_login(self):
        def worker():
            import shutil
            env = os.environ.copy()
            for k in ("VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH"):
                env.pop(k, None)
            self._set_status("Waiting for sign in...")
            login_url = "https://accounts.google.com/ServiceLogin?service=youtube&continue=https://music.youtube.com"
            res = subprocess.run(
                [
                    shutil.which("python3", path=":".join(x for x in os.environ.get("PATH", "").split(":") if ".venv" not in x)) or "/usr/bin/python3",
                    str(APP_DIR / "auth_webkit.py"),
                    login_url,
                    "music.youtube.com",
                    "SAPISID,__Secure-3PAPISID",
                    str(AUTH_PATH),
                ],
                env=env,
            )
            if res.returncode != 0:
                self._set_status(f"Login exited with code {res.returncode}")
            self._init_yt()
        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def logout(self):
        import shutil
        from pathlib import Path

        for fpath in (AUTH_PATH, CACHE_PATH, Path.home() / ".cache/lyra/cookies.txt"):
            if fpath.exists():
                try:
                    fpath.unlink()
                except Exception:
                    pass

        for dpath in (
            Path.home() / ".cache/lyra/json",
            Path.home() / ".cache/lyra/thumbs",
            Path.home() / ".cache/lyra/vault",
        ):
            if dpath.exists():
                shutil.rmtree(dpath, ignore_errors=True)

        self._current_pid = ""
        self._current_ptitle = ""
        self._saved_pids = set()

        prof_dir = Path.home() / ".local/share/lyra/webprofile"
        if prof_dir.exists():
            shutil.rmtree(prof_dir, ignore_errors=True)

        self._url_cache = {}
        self._downloading = set()
        self._logged_in = False
        self._yt = None
        self._playlists = []
        self._sections = []
        self._tracks = []
        self._queue = []
        self._queue_index = -1
        self._now_playing = {}
        self._current = {"title": "No track selected", "artist": "", "thumb": "", "videoId": ""}
        try:
            self._qt_player.stop()
        except Exception:
            pass
        try:
            if hasattr(self, "_rpc") and self._rpc:
                self._rpc.clear()
        except Exception:
            pass
        self._position = 0.0
        self._duration = 0.0
        self._is_playing = False
        self.playlistsChanged.emit()
        self.sectionsChanged.emit()
        self.tracksChanged.emit()
        self.queueChanged.emit()
        self.nowPlayingChanged.emit()
        self._save_cache()
        self.positionChanged.emit()
        self.currentPlaylistChanged.emit()
        self.authChanged.emit()
        self._tracks = []
        self.playlistsChanged.emit()
        self.tracksChanged.emit()
        self.authChanged.emit()
        self._set_status("Signed out")

    def _set_status(self, msg):
        self._status = msg
        self.statusChanged.emit()

    @Property(bool, notify=authChanged)
    def loggedIn(self):
        return self._logged_in

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property("QVariantList", notify=sectionsChanged)
    def sections(self):
        return self._sections

    @Property("QVariantList", notify=tracksChanged)
    def tracks(self):
        return self._tracks

    @Property("QVariantList", notify=playlistsChanged)
    def playlists(self):
        return self._playlists

    @Property("QVariantList", notify=queueChanged)
    def queue(self):
        return self._queue

    @Property(int, notify=queueChanged)
    def queueIndex(self):
        return self._queue_index

    @Property("QVariantMap", notify=nowPlayingChanged)
    def currentTrack(self):
        return self._current

    @Property(bool, notify=nowPlayingChanged)
    def isPlaying(self):
        return self._is_playing

    @Property(float, notify=positionChanged)
    def position(self):
        return self._position

    @Property(float, notify=positionChanged)
    def duration(self):
        return self._duration

    @Property(int, notify=positionChanged)
    def volume(self):
        return self._volume

    @Property(bool, notify=nowPlayingChanged)
    def shuffle(self):
        return self._shuffle

    @Property(bool, notify=nowPlayingChanged)
    def repeat(self):
        return self._repeat

    @Property(int, notify=nowPlayingChanged)
    def repeatMode(self):
        return self._repeat_mode

    def _fmt_item(self, item):
        vid = item.get("videoId")
        pid = item.get("playlistId")
        if not vid and not pid:
            return None
        title = item.get("title", "Unknown")
        artists = item.get("artists", [])
        artist_str = ", ".join(a.get("name", "") for a in artists if a.get("name"))
        if not artist_str:
            artist_str = item.get("description", "") or "YouTube Music"
        thumbs = item.get("thumbnails", [])
        thumb = thumbs[-1]["url"] if thumbs else ""
        dur = str(item.get("duration") or item.get("length") or "").strip()
        if not dur:
            dur_sec = item.get("duration_seconds")
            if isinstance(dur_sec, (int, float)) and dur_sec > 0:
                total_s = int(dur_sec)
                h, rem = divmod(total_s, 3600)
                m, s = divmod(rem, 60)
                dur = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
        raw_album = item.get("album")
        album_id = ""
        if isinstance(raw_album, dict):
            album_name = str(raw_album.get("name") or "").strip()
            album_id = str(raw_album.get("id") or "").strip()
        elif isinstance(raw_album, str):
            album_name = raw_album.strip()
        else:
            album_name = ""
        artist_id = ""
        for a in (artists or []):
            if isinstance(a, dict) and a.get("id"):
                artist_id = str(a["id"]).strip()
                break
        return {
            "title": title,
            "artist": artist_str,
            "artistId": artist_id,
            "album": album_name,
            "albumId": album_id,
            "videoId": vid or "",
            "playlistId": pid or "",
            "browseId": str(item.get("browseId") or ""),
            "resultType": str(item.get("resultType") or "").lower(),
            "setVideoId": item.get("setVideoId") or "",
            "thumb": thumb,
            "duration": dur,
        }

    @Slot()
    def load_home(self, force: bool = False):
        if not self._yt:
            return
        def worker():
            self._set_status("Refreshing...")
            try:
                parsed = []
                # Prepend actual "Quick picks" (recently played single tracks)
                try:
                    hist = self._yt.get_history()
                    seen = set()
                    quick_items = []
                    for h in hist:
                        f = self._fmt_item(h)
                        if f and f["videoId"] and f["videoId"] not in seen:
                            seen.add(f["videoId"])
                            quick_items.append(f)
                        if len(quick_items) >= 20:
                            break
                    if quick_items:
                        parsed.append({"title": "Quick picks", "items": quick_items})
                except Exception as he:
                    print("History error:", he)

                cached_home = None if force else self._cache.get_json("home", "sections_v1", ttl=900)
                if cached_home:
                    parsed = cached_home
                else:
                    raw_sections = self._yt.get_home(limit=10)
                    for sec in raw_sections:
                        sec_title = sec.get("title", "Recommended")
                        items = []
                        for c in sec.get("contents", []):
                            f = self._fmt_item(c)
                            if f:
                                items.append(f)
                        if items:
                            parsed.append({"title": sec_title, "items": items})
                    if parsed:
                        self._cache.set_json("home", "sections_v1", parsed)
                self._sections = parsed
                self.sectionsChanged.emit()
                self._save_cache()
                self._set_status("Connected")
            except Exception as e:
                self._set_status(f"Error: {e}")
        threading.Thread(target=worker, daemon=True).start()


    def sync_liked_ids(self):
        if not self._yt:
            return
        def worker():
            try:
                data = self._yt.get_liked_songs(limit=300)
                ids = {t.get("videoId") for t in data.get("tracks", []) if t.get("videoId")}
                if ids:
                    self._liked_ids = ids
                    # Immediately update the heart icon if the current track is liked
                    cur_vid = self._current.get("videoId")
                    if cur_vid and cur_vid in self._liked_ids and not self._current.get("liked"):
                        self._current["liked"] = True
                        self.nowPlayingChanged.emit()
            except Exception as e:
                print("Liked sync error:", e)
        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def load_liked(self):
        if not self._yt or not self._logged_in:
            self._set_status("Sign in required (Settings)")
            return
        def worker():
            self._set_status("Loading liked music...")
            try:
                try:
                    data = self._yt.get_liked_songs(limit=60)
                    items = [f for t in data.get("tracks", []) if (f := self._fmt_item(t))]
                except Exception:
                    data = self._yt.get_watch_playlist(playlistId="LM", limit=60)
                    items = [f for t in data.get("tracks", []) if (f := self._fmt_item(t))]
                self._tracks = items
                self.tracksChanged.emit()
                self._set_status("Connected")
            except Exception:
                self._set_status("Sign in required (Settings)")
        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def load_playlists(self):
        if not self._yt or not self._logged_in:
            return
        def worker():
            try:
                pls = self._yt.get_library_playlists(limit=40)
                out = []
                for p in pls:
                    pid = p.get("playlistId")
                    if not pid:
                        continue
                    thumbs = p.get("thumbnails", [])
                    clean_pid = str(pid).removeprefix("VL")
                    title_val = p.get("title", "Playlist")
                    import time as _time
                    override = getattr(self, "_recent_renames", {}).get(clean_pid)
                    if override:
                        ov_title, exp = override
                        if _time.monotonic() < exp:
                            title_val = ov_title
                        else:
                            self._recent_renames.pop(clean_pid, None)
                    out.append({
                        "title": title_val,
                        "playlistId": pid,
                        "count": str(p.get("count", "")),
                        "thumb": thumbs[-1]["url"] if thumbs else ""
                    })
                if out:
                    self._playlists = out
                    self._saved_pids = {p["playlistId"].removeprefix("VL") for p in out}
                    self.currentPlaylistChanged.emit()
                    self.playlistsChanged.emit()
                    self._save_cache()
            except Exception as e:
                print("Playlist error:", e)
        threading.Thread(target=worker, daemon=True).start()

    @Property(str, notify=currentPlaylistChanged)
    def currentPlaylistId(self):
        return self._current_pid

    @Property(bool, notify=currentPlaylistChanged)
    def isCurrentPlaylistSaved(self):
        return bool(self._current_pid and self._current_pid.removeprefix("VL") in self._saved_pids)

    @Slot()
    def toggle_save_playlist(self):
        if not self._yt or not self._current_pid:
            return
        clean_id = self._current_pid.removeprefix("VL")
        is_saved = clean_id in self._saved_pids
        if is_saved:
            self._saved_pids.discard(clean_id)
        else:
            self._saved_pids.add(clean_id)
        self.currentPlaylistChanged.emit()
        def worker():
            try:
                self._yt.rate_playlist(clean_id, "INDIFFERENT" if is_saved else "LIKE")
                self.load_playlists()
            except Exception as e:
                print("Save playlist error:", e)
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    @Slot(str, str)
    def create_playlist(self, title, description=""):
        name = (title or "").strip()
        if not self._yt or not name:
            return
        def worker():
            self._set_status("Creating playlist...")
            try:
                pid = self._yt.create_playlist(name, description or "")
                if isinstance(pid, dict):
                    pid = pid.get("playlistId") or pid.get("id") or ""
                self.load_playlists()
                self._set_status(f"Created playlist: {name}")
                if pid:
                    self.open_playlist(str(pid), name)
            except Exception as e:
                print("Create playlist error:", e)
                self._set_status("Could not create playlist")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str, str)
    def rename_playlist(self, playlist_id, new_title):
        pid = (playlist_id or "").strip().removeprefix("VL")
        title = (new_title or "").strip()
        if not self._yt or not pid or not title:
            return
        def worker():
            self._set_status("Renaming playlist...")
            try:
                res = self._yt.edit_playlist(pid, title=title)
                if isinstance(res, dict) and res.get("error"):
                    raise RuntimeError(str(res.get("error")))
                import time as _time
                self._recent_renames[pid] = (title, _time.monotonic() + 15.0)
                updated = False
                for item in self._playlists:
                    ipid = str(item.get("playlistId", "")).removeprefix("VL")
                    if ipid == pid:
                        item["title"] = title
                        updated = True
                if updated:
                    self.playlistsChanged.emit()
                    self._save_cache()
                self._current_ptitle = title
                self.currentPlaylistChanged.emit()
                self.load_playlists()
                self._set_status(f"Renamed to: {title}")
            except Exception as e:
                print("Rename playlist error:", repr(e))
                self._set_status(f"Rename failed: {str(e)[:48]}")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def delete_playlist(self, playlist_id):
        pid = (playlist_id or "").strip().removeprefix("VL")
        if not self._yt or not pid:
            return
        def worker():
            self._set_status("Deleting playlist...")
            try:
                self._yt.delete_playlist(pid)
                self._playlists = [
                    p for p in self._playlists
                    if str(p.get("playlistId", "")).removeprefix("VL") != pid
                ]
                self._saved_pids.discard(pid)
                self.playlistsChanged.emit()
                self._save_cache()
                self.load_playlists()
                if self._current_pid == pid:
                    self._current_pid = ""
                    self._current_ptitle = ""
                    self.currentPlaylistChanged.emit()
                self._set_status("Playlist deleted")
            except Exception as e:
                print("Delete playlist error:", e)
                self._set_status("Could not delete playlist")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def add_current_to_playlist(self, playlist_id):
        pid = (playlist_id or "").strip().removeprefix("VL")
        vid = (self._current.get("videoId") or "").strip()
        if not self._yt or not pid or not vid:
            self._set_status("Play a track first")
            return
        def worker():
            self._set_status("Adding track to playlist...")
            try:
                res = self._yt.add_playlist_items(pid, [vid], duplicates=False)
                if isinstance(res, dict) and res.get("error"):
                    raise RuntimeError(str(res.get("error")))
                self._set_status("Added to playlist")
                if (self._current_pid or "").removeprefix("VL") == pid:
                    self.open_playlist(pid, self._current_ptitle or "Playlist")
            except Exception as e:
                print("Add to playlist error:", repr(e))
                self._set_status(f"Add failed: {str(e)[:48]}")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str, str, str)
    def remove_from_playlist(self, playlist_id, video_id, set_video_id):
        pid = (playlist_id or self._current_pid or "").strip().removeprefix("VL")
        vid = (video_id or "").strip()
        svid = (set_video_id or "").strip()
        if not self._yt or not pid or not vid or not svid:
            self._set_status("Cannot remove track")
            return
        def worker():
            self._set_status("Removing track from playlist...")
            try:
                res = self._yt.remove_playlist_items(pid, [{"videoId": vid, "setVideoId": svid}])
                if isinstance(res, dict) and res.get("error"):
                    raise RuntimeError(str(res.get("error")))
                self._tracks = [
                    t for t in self._tracks
                    if not (t.get("videoId") == vid and t.get("setVideoId") == svid)
                ]
                self.tracksChanged.emit()
                self._set_status("Removed from playlist")
            except Exception as e:
                print("Remove from playlist error:", repr(e))
                self._set_status(f"Remove failed: {str(e)[:48]}")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    @Slot(str, str)
    def open_playlist(self, playlist_id, fallback_title="Playlist"):
        if not self._yt or not playlist_id:
            return
        def worker():
            self._tracks = []
            self.tracksChanged.emit()
            self._set_status("Opening playlist...")
            clean_id = playlist_id.removeprefix("VL")
            self._current_pid = clean_id
            items = []
            real_title = fallback_title or "Playlist"
            try:
                data = self._yt.get_playlist(clean_id, limit=100)
                if data.get("title"):
                    real_title = data["title"]
                items = [f for t in data.get("tracks", []) if (f := self._fmt_item(t))]
            except Exception as e:
                print(f"[open_playlist #1 error] {e}")
            if not items:
                try:
                    data = self._yt.get_watch_playlist(playlistId=clean_id, limit=60)
                    items = [f for t in data.get("tracks", []) if (f := self._fmt_item(t))]
                except Exception as e:
                    print(f"[open_playlist #2 error] {e}")
            if not items:
                try:
                    data = self._yt.get_playlist(playlist_id, limit=100)
                    if data.get("title"):
                        real_title = data["title"]
                    items = [f for t in data.get("tracks", []) if (f := self._fmt_item(t))]
                except Exception as e:
                    print(f"[open_playlist #3 error] {e}")
            self._current_ptitle = real_title
            self._tracks = items
            self.tracksChanged.emit()
            self.currentPlaylistChanged.emit()
            self.playlistOpened.emit(clean_id, real_title)
            self._set_status("Connected" if items else "Empty playlist")
        threading.Thread(target=worker, daemon=True).start()

    @Property("QStringList", notify=searchSuggestionsChanged)
    def searchSuggestions(self):
        out = []
        for s in self._search_suggestions:
            s_clean = (s or "").strip()
            if len(s_clean) >= 2 and s_clean not in out:
                out.append(s_clean)
        if not out:
            for r in reversed(self._recent_searches):
                if r not in out:
                    out.append(r)
        return out[:6]

    @Property(str, notify=searchFilterChanged)
    def searchFilter(self):
        return self._search_filter

    @Slot(str)
    def fetch_search_suggestions(self, query):
        q = (query or "").strip()
        if not self._yt or len(q) < 2:
            self._search_suggestions = []
            self.searchSuggestionsChanged.emit()
            return
        def worker():
            try:
                raw = self._yt.get_search_suggestions(q)
                parsed = []
                if isinstance(raw, dict):
                    raw = raw.get("queries") or raw.get("suggestions") or []
                if isinstance(raw, list):
                    for item in raw:
                        if isinstance(item, str):
                            parsed.append(item)
                        elif isinstance(item, dict):
                            txt = item.get("query") or item.get("text") or ""
                            if txt:
                                parsed.append(str(txt))
                self._search_suggestions = [s.strip() for s in parsed if s and s.strip()][:6]
                print("SUGG:", q, len(parsed), parsed[:3])
                self.searchSuggestionsChanged.emit()
            except Exception as e:
                print("Suggestions error:", e)
        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _rank_search_results(items, query: str, filter_type: str = "all"):
        q = " ".join((query or "").casefold().split())
        if not q or not items:
            return items
        tokens = [tok for tok in q.split() if len(tok) >= 2] or [q]

        def _score(idx_item):
            idx, it = idx_item
            title = " ".join(str(it.get("title") or "").casefold().split())
            artist = " ".join(str(it.get("artist") or "").casefold().split())
            album = " ".join(str(it.get("album") or "").casefold().split())
            combined = f"{title} {artist} {album}"
            rtype = str(it.get("resultType") or "").casefold()
            cat = str(it.get("_category") or "").casefold()

            score = 0.0
            if title == q:
                score += 120.0
            elif title.startswith(q):
                score += 75.0
            elif q in title:
                score += 50.0

            if artist == q:
                score += 95.0
            elif artist.startswith(q):
                score += 60.0
            elif q in artist:
                score += 40.0

            matched_tokens = sum(1 for tok in tokens if tok in combined)
            token_ratio = matched_tokens / len(tokens)
            score += token_ratio * 55.0
            if matched_tokens == len(tokens) and len(tokens) > 1:
                score += 25.0

            if "top result" in cat and matched_tokens > 0:
                score += 25.0

            if filter_type == "all":
                if rtype in ("song", "artist", "album"):
                    score += 16.0
                elif rtype == "video":
                    score += 4.0
                elif rtype in ("playlist", "community playlist", "episode", "podcast"):
                    score -= 28.0
            elif filter_type == "songs" and rtype == "song":
                score += 10.0

            # Gentle tie-breaker preserving ytmusicapi order among equal relevance
            score -= idx * 0.4
            return -score

        ranked = [it for _, it in sorted(enumerate(items), key=_score)]
        for it in ranked:
            it.pop("_category", None)
        return ranked

    @Slot(str, str)
    def search_with_filter(self, query, filter_type="all"):
        q = (query or "").strip()
        ft = (filter_type or "all").strip().lower()
        if ft not in ("all", "songs", "videos", "albums", "artists", "playlists"):
            ft = "all"
        self._search_filter = ft
        self.searchFilterChanged.emit()
        if not q:
            return
        if q in self._recent_searches:
            self._recent_searches.remove(q)
        self._recent_searches.append(q)
        self._recent_searches = self._recent_searches[-12:]
        self.searchSuggestionsChanged.emit()
        if not self._yt:
            return
        def worker():
            self._tracks = []
            self.tracksChanged.emit()
            self._set_status(f"Searching {ft}: {q}...")
            try:
                ckey = f"{q.lower()}:{ft}:v2"
                cached_items = self._cache.get_json("search", ckey, ttl=900)
                if cached_items is not None:
                    items = cached_items
                else:
                    if ft == "all":
                        res = self._yt.search(q, limit=30)
                    else:
                        res = self._yt.search(q, filter=ft, limit=30)
                    items = []
                    for t in (res or []):
                        cat = str(t.get("category") or "")
                        rtype = (t.get("resultType") or ft or "").lower()
                        if rtype in ("artist", "album"):
                            title = t.get("title") or t.get("artist") or ""
                            bid = str(t.get("browseId") or "")
                            pid = str(t.get("playlistId") or "")
                            thumbs = t.get("thumbnails") or []
                            thumb = thumbs[-1]["url"] if thumbs else ""
                            artists_list = t.get("artists") or []
                            artist_str = ", ".join(a.get("name", "") for a in artists_list if isinstance(a, dict) and a.get("name"))
                            artist_id = next((str(a.get("id")) for a in artists_list if isinstance(a, dict) and a.get("id")), "")
                            if not artist_str:
                                artist_str = t.get("author") or t.get("subscribers") or rtype.capitalize()
                            if title and (bid or pid):
                                items.append({
                                    "title": title,
                                    "artist": artist_str,
                                    "artistId": bid if rtype == "artist" else artist_id,
                                    "album": title if rtype == "album" else "",
                                    "albumId": bid if rtype == "album" else "",
                                    "videoId": "",
                                    "playlistId": pid if rtype == "album" else "",
                                    "browseId": bid,
                                    "resultType": rtype,
                                    "thumb": thumb,
                                    "duration": str(t.get("year") or ""),
                                    "_category": cat,
                                })
                            continue
                        f = self._fmt_item(t)
                        if f:
                            f["_category"] = cat
                            items.append(f)
                            continue
                        title = t.get("title") or t.get("artist") or ""
                        pid = t.get("playlistId") or t.get("browseId") or ""
                        thumbs = t.get("thumbnails") or []
                        thumb = thumbs[-1]["url"] if thumbs else ""
                        if title and pid:
                            items.append({
                                "title": title,
                                "artist": t.get("author") or t.get("subscribers") or rtype.capitalize(),
                                "artistId": "",
                                "album": "",
                                "albumId": "",
                                "videoId": "",
                                "playlistId": pid if rtype != "artist" else "",
                                "browseId": pid if rtype == "artist" else "",
                                "resultType": rtype,
                                "thumb": thumb,
                                "duration": "",
                                "_category": cat,
                            })
                    items = self._rank_search_results(items, q, ft)
                    self._cache.set_json("search", ckey, items)
                self._tracks = items
                self.tracksChanged.emit()
                self._set_status(f"Found {len(items)} results")
            except Exception as e:
                print("Filtered search error:", e)
                self._set_status("Search failed")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def search(self, query):
        self.search_with_filter(query, self._search_filter or "all")

    @Property("QVariantMap", notify=detailChanged)
    def artistDetail(self):
        return self._artist_detail

    @Property("QVariantMap", notify=detailChanged)
    def albumDetail(self):
        return self._album_detail

    @Slot(str, str)
    def open_artist(self, channel_id, fallback_name=""):
        cid = str(channel_id or "").strip()
        if not self._yt or not cid:
            return
        def worker():
            self._set_status("Loading artist...")
            try:
                cached = self._cache.get_json("artist", cid, ttl=900)
                if cached is not None:
                    detail = cached
                else:
                    raw = self._yt.get_artist(cid) or {}
                    thumbs = raw.get("thumbnails") or []
                    thumb = thumbs[-1]["url"] if thumbs else ""
                    name = str(raw.get("name") or fallback_name or "Artist")
                    songs_raw = (raw.get("songs") or {}).get("results") or []
                    top_songs = []
                    for s in songs_raw[:15]:
                        f = self._fmt_item(s)
                        if f and f.get("videoId"):
                            if not f.get("artistId"):
                                f["artistId"] = cid
                            top_songs.append(f)
                    albums = []
                    for sec_key in ("albums", "singles"):
                        for al in ((raw.get(sec_key) or {}).get("results") or []):
                            bid = str(al.get("browseId") or "").strip()
                            atitle = str(al.get("title") or "").strip()
                            athumbs = al.get("thumbnails") or []
                            if bid and atitle:
                                albums.append({
                                    "title": atitle,
                                    "browseId": bid,
                                    "year": str(al.get("year") or ""),
                                    "type": "Single" if sec_key == "singles" else "Album",
                                    "thumb": athumbs[-1]["url"] if athumbs else "",
                                })
                    detail = {
                        "browseId": cid,
                        "name": name,
                        "description": str(raw.get("description") or "").strip(),
                        "subscribers": str(raw.get("subscribers") or "").strip(),
                        "thumb": thumb,
                        "topSongs": top_songs,
                        "albums": albums,
                    }
                    self._cache.set_json("artist", cid, detail)
                self._artist_detail = detail
                self.detailChanged.emit()
                self.artistOpened.emit(detail.get("name", fallback_name or "Artist"))
                self._set_status("Connected")
            except Exception as e:
                print(f"[LYRA] open_artist error ({cid}): {e}", flush=True)
                self._set_status("Could not load artist")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def open_artist_by_name(self, artist_name):
        name = str(artist_name or "").split(",")[0].strip()
        if not self._yt or not name or name.lower() in ("lyra", "youtube music"):
            return
        def worker():
            self._set_status("Loading artist...")
            try:
                res = self._yt.search(name, filter="artists", limit=5) or []
                for r in res:
                    bid = str(r.get("browseId") or "").strip()
                    if bid:
                        self.open_artist(bid, str(r.get("artist") or name))
                        return
                self._set_status("Artist not found")
            except Exception as e:
                print(f"[LYRA] open_artist_by_name error ({name}): {e}", flush=True)
                self._set_status("Could not load artist")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str, str)
    def open_album(self, browse_id, fallback_title=""):
        bid = str(browse_id or "").strip()
        if not self._yt or not bid:
            return
        def worker():
            self._set_status("Loading album...")
            try:
                cached = self._cache.get_json("album", bid, ttl=900)
                if cached is not None:
                    detail = cached
                else:
                    raw = self._yt.get_album(bid) or {}
                    thumbs = raw.get("thumbnails") or []
                    thumb = thumbs[-1]["url"] if thumbs else ""
                    title = str(raw.get("title") or fallback_title or "Album")
                    artists_raw = raw.get("artists") or []
                    artist_name = ", ".join(a.get("name", "") for a in artists_raw if isinstance(a, dict) and a.get("name")) or "YouTube Music"
                    artist_id = next((str(a.get("id")) for a in artists_raw if isinstance(a, dict) and a.get("id")), "")
                    tracks = []
                    for t in (raw.get("tracks") or []):
                        f = self._fmt_item(t)
                        if f and f.get("videoId"):
                            if not f.get("thumb"):
                                f["thumb"] = thumb
                            if not f.get("album"):
                                f["album"] = title
                            if not f.get("albumId"):
                                f["albumId"] = bid
                            if not f.get("artistId") and artist_id:
                                f["artistId"] = artist_id
                            tracks.append(f)
                    detail = {
                        "browseId": bid,
                        "title": title,
                        "artist": artist_name,
                        "artistId": artist_id,
                        "year": str(raw.get("year") or ""),
                        "trackCount": str(raw.get("trackCount") or len(tracks)),
                        "duration": str(raw.get("duration") or ""),
                        "thumb": thumb,
                        "tracks": tracks,
                    }
                    self._cache.set_json("album", bid, detail)
                self._album_detail = detail
                self.detailChanged.emit()
                self.albumOpened.emit(detail.get("title", fallback_title or "Album"))
                self._set_status("Connected")
            except Exception as e:
                print(f"[LYRA] open_album error ({bid}): {e}", flush=True)
                self._set_status("Could not load album")
        threading.Thread(target=worker, daemon=True).start()

    @Slot(str, str)
    def open_album_by_name(self, album_name, artist_name=""):
        aname = str(album_name or "").strip()
        if not self._yt or not aname:
            return
        q = f"{aname} {str(artist_name or '').split(',')[0].strip()}".strip()
        def worker():
            self._set_status("Loading album...")
            try:
                res = self._yt.search(q, filter="albums", limit=5) or []
                for r in res:
                    bid = str(r.get("browseId") or "").strip()
                    if bid:
                        self.open_album(bid, str(r.get("title") or aname))
                        return
                self._set_status("Album not found")
            except Exception as e:
                print(f"[LYRA] open_album_by_name error ({aname}): {e}", flush=True)
                self._set_status("Could not load album")
        threading.Thread(target=worker, daemon=True).start()

    @Slot("QVariantList")
    def play_list_shuffled(self, items):
        if hasattr(items, "toVariant"):
            items = items.toVariant()
        valid = [i for i in (items or []) if isinstance(i, dict) and i.get("videoId")]
        if not valid:
            return
        shuffled = list(valid)
        random.shuffle(shuffled)
        self._queue = shuffled
        self._queue_index = 0
        self.queueChanged.emit()
        self._play_track(self._queue[0])

    @Slot("QVariantList", int)
    def play_list_item(self, items, idx):
        if not items or idx < 0 or idx >= len(items):
            return
        valid = [i for i in items if i.get("videoId")]
        target = items[idx]
        if not target.get("videoId") and target.get("playlistId"):
            self.open_playlist(target["playlistId"], target.get("title", "Playlist"))
            return
        self._queue = valid
        try:
            self._queue_index = next(i for i, x in enumerate(valid) if x["videoId"] == target["videoId"])
        except StopIteration:
            self._queue_index = 0
        self.queueChanged.emit()
        self._play_track(self._queue[self._queue_index])

    @Slot(int)
    def play_index(self, idx):
        self.play_list_item(self._tracks, idx)

    @Slot(int)
    def play_queue_index(self, idx):
        if 0 <= idx < len(self._queue):
            self._queue_index = idx
            self.queueChanged.emit()
            self._play_track(self._queue[idx])

    def _coerce_track_dict(self, track):
        if hasattr(track, "toVariant"):
            track = track.toVariant()
        if not isinstance(track, dict):
            return None
        vid = str(track.get("videoId") or "").strip()
        if not vid:
            return None
        return {
            "title": str(track.get("title") or "Unknown"),
            "artist": str(track.get("artist") or "YouTube Music"),
            "album": str(track.get("album") or ""),
            "videoId": vid,
            "playlistId": str(track.get("playlistId") or ""),
            "setVideoId": str(track.get("setVideoId") or ""),
            "thumb": str(track.get("thumb") or ""),
            "duration": str(track.get("duration") or ""),
        }

    @Slot("QVariant")
    def play_next(self, track):
        item = self._coerce_track_dict(track)
        if not item:
            return
        if not self._queue:
            self._queue = [item]
            self._queue_index = 0
            self.queueChanged.emit()
            self._play_track(item)
            return
        insert_at = min(len(self._queue), max(0, self._queue_index + 1))
        self._queue.insert(insert_at, item)
        self.queueChanged.emit()
        self._set_status(f"Playing next: {item['title']}")

    @Slot("QVariant")
    def add_to_queue(self, track):
        item = self._coerce_track_dict(track)
        if not item:
            return
        if not self._queue:
            self._queue = [item]
            self._queue_index = 0
            self.queueChanged.emit()
            self._play_track(item)
            return
        self._queue.append(item)
        self.queueChanged.emit()
        self._set_status(f"Added to queue: {item['title']}")

    @Slot(int)
    def remove_from_queue(self, idx):
        if not (0 <= idx < len(self._queue)):
            return
        was_current = (idx == self._queue_index)
        self._queue.pop(idx)
        if not self._queue:
            self._queue_index = -1
            self.queueChanged.emit()
            return
        if idx < self._queue_index:
            self._queue_index -= 1
        elif was_current:
            self._queue_index = min(self._queue_index, len(self._queue) - 1)
        self.queueChanged.emit()

    @Slot(int, int)
    def move_queue_item(self, from_idx, to_idx):
        n = len(self._queue)
        if not (0 <= from_idx < n) or not (0 <= to_idx < n) or from_idx == to_idx:
            return
        item = self._queue.pop(from_idx)
        self._queue.insert(to_idx, item)
        if self._queue_index == from_idx:
            self._queue_index = to_idx
        elif from_idx < self._queue_index <= to_idx:
            self._queue_index -= 1
        elif to_idx <= self._queue_index < from_idx:
            self._queue_index += 1
        self.queueChanged.emit()

    @Slot()
    def clear_queue(self):
        if not self._queue:
            return
        if 0 <= self._queue_index < len(self._queue):
            self._queue = [self._queue[self._queue_index]]
            self._queue_index = 0
        else:
            self._queue = []
            self._queue_index = -1
        self.queueChanged.emit()
        self._set_status("Queue cleared")

    @Slot(str)
    def copy_track_link(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            return
        url = f"https://music.youtube.com/watch?v={vid}"
        try:
            cb = QGuiApplication.clipboard()
            if cb is not None:
                cb.setText(url)
                self._set_status("Link copied")
        except Exception as e:
            print(f"[LYRA] Clipboard error: {e}", flush=True)

    def _on_web_time(self, res):
        if res in (None, '', '[0,0,true]'):
            return
        try:
            data = json.loads(res) if isinstance(res, str) else res
            if not isinstance(data, list) or len(data) < 3:
                return
            cur, dur, paused = float(data[0] or 0), float(data[1] or 0), bool(data[2])
            self._position = cur
            if dur > 0:
                self._duration = dur
            self._is_playing = not paused
            self.positionChanged.emit()
            self.nowPlayingChanged.emit()
        except Exception as err:
            print(f"[LYRA-WEB-ERR] {err} | raw={res!r}", flush=True)

    def _poll_mpv(self):
        if not self._qt_player.is_active:
            return
        import time as _t
        guard_until = getattr(self, "_seek_guard_until", 0.0)
        q_pos = self._qt_player.position_sec
        if _t.monotonic() < guard_until:
            g_target = getattr(self, "_seek_guard_target", q_pos)
            if abs(q_pos - g_target) > 3.0:
                return
            self._seek_guard_until = 0.0
        self._position = q_pos
        self._duration = self._qt_player.duration_sec
        pending_r = getattr(self, "_pending_seek_ratio", None)
        if pending_r is not None and self._duration > 0:
            self._pending_seek_ratio = None
            target = pending_r * self._duration
            self._seek_guard_until = _t.monotonic() + 1.2
            self._seek_guard_target = target
            self._qt_player.seek_absolute(target)
            self._position = target
        playing = not self._qt_player.is_paused
        if playing != self._is_playing:
            self._is_playing = playing
            self.nowPlayingChanged.emit()
        self.positionChanged.emit()

    def _on_qt_playback_ready(self):
        import time as _t
        self._qt_last_good_ts = _t.monotonic()
        vid = self._current.get("videoId", "")
        if getattr(self, "_pending_seek", 0.0) > 2.0:
            target = self._pending_seek
            self._pending_seek = 0.0
            try:
                self._qt_player.seek_absolute(target)
                print(f"[LYRA] Seeked to {target:.1f}s after dropped stream ({vid})", flush=True)
            except Exception as _se:
                print(f"[LYRA] Pending seek error: {_se}", flush=True)
        if vid and self._qt_retry_vid == vid and self._qt_retry_count > 0:
            # Only reset once playback has actually stabilized
            pos = getattr(self._qt_player, "position_sec", 0.0) or 0.0
            if pos >= 15.0:
                self._qt_retry_count = 0
                self._qt_retry_inflight = False
                print(f"[LYRA] Playback stabilized, retry counter reset ({vid})", flush=True)

    @Property(list, notify=audioDevicesChanged)
    def audioDevices(self):
        return self._qt_player.list_audio_outputs()

    @Property(str, notify=audioDevicesChanged)
    def currentAudioDeviceId(self):
        return self._qt_player.get_audio_output_id()

    @Slot(str)
    def setAudioDevice(self, device_id: str):
        self._qt_player.set_audio_output(device_id)

    def _on_qt_playback_error(self, msg: str):
        import time as _t, subprocess
        vid = self._current.get("videoId", "")
        print(f"[LYRA] QtAudioPlayer error ({vid}): {msg}", flush=True)
        if not vid:
            return

        pos = float(getattr(self._qt_player, "position_sec", 0.0) or 0.0)
        dur = float(getattr(self._qt_player, "duration_sec", 0.0) or 0.0)
        # 1) If very close to track end, transition naturally instead of retrying (reduces stutter)
        if dur > 5.0 and (dur - pos) <= 3.5:
            print(f"[LYRA] Error near track end ({pos:.1f}/{dur:.1f}s), skipping to next track", flush=True)
            self._qt_retry_inflight = False
            self._on_track_end()
            return

        now = _t.monotonic()
        if now < self._qt_failed_vids.get(vid, 0.0):
            return

        if self._qt_retry_vid != vid:
            self._qt_retry_vid = vid
            self._qt_retry_count = 0
            self._qt_retry_inflight = False

        if hasattr(self, "_url_cache") and isinstance(self._url_cache, dict):
            self._url_cache.pop(vid, None)
        if hasattr(self, "_url_cache_ts") and isinstance(self._url_cache_ts, dict):
            self._url_cache_ts.pop(vid, None)

        if len(self._qt_ytdlp_tried_vids) > 200:
            self._qt_ytdlp_tried_vids.clear()
        self._qt_failed_vids = {k: v for k, v in self._qt_failed_vids.items() if v >= now}

        # 2) On 403 / demuxing error, try a one-shot yt-dlp URL instead of repeating the pytubefix loop
        if vid not in self._qt_ytdlp_tried_vids and ("403" in msg or "Demuxing" in msg or "InvalidMedia" in msg):
            self._qt_ytdlp_tried_vids.add(vid)
            try:
                out = subprocess.check_output(
                    ["/usr/bin/yt-dlp", "-f", "bestaudio[ext=m4a]/bestaudio", "-g", f"https://www.youtube.com/watch?v={vid}"],
                    stderr=subprocess.DEVNULL,
                    timeout=8,
                ).decode("utf-8", errors="ignore").strip().splitlines()
                if out:
                    print(f"[LYRA] One-shot yt-dlp URL fallback: {vid}", flush=True)
                    self._playUrlSig.emit(out[0])
                    return
            except Exception as _e:
                print(f"[LYRA] yt-dlp fallback failed ({vid}): {_e}", flush=True)

        if self._qt_retry_count >= 2:
            print(f"[LYRA] Retry limit reached, skipping to next track instead of restarting from 0: {vid}", flush=True)
            self._qt_retry_inflight = False
            self._qt_failed_vids[vid] = now + 60.0
            try:
                self._qt_player.stop()
            except Exception:
                pass
            self._on_track_end()
            return

        if self._qt_retry_inflight:
            return

        self._qt_retry_inflight = True
        self._qt_retry_count += 1
        attempt = self._qt_retry_count
        cur = dict(self._current)

        resume_pos = max(pos, float(getattr(self, "_position", 0.0) or 0.0))
        if resume_pos > 2.0:
            self._pending_seek = resume_pos

        def _run_retry(c=cur, v=vid):
            self._qt_retry_inflight = False
            if self._current.get("videoId") == v and self._qt_retry_vid == v:
                self._play_track(c)

        QTimer.singleShot(400 * attempt, _run_retry)
    def _on_track_end(self):
        vid = (self._current or {}).get("videoId", "")
        pos = float(getattr(self._qt_player, "position_sec", 0.0) or getattr(self, "_position", 0.0) or 0.0)
        dur = float(getattr(self._qt_player, "duration_sec", 0.0) or getattr(self, "_duration", 0.0) or 0.0)
        # Early drop / premature EndOfMedia: if cut off >= 8s before track end, resume from current position
        if vid and dur > 20.0 and (dur - pos) > 8.0 and getattr(self, "_early_eof_vid", "") != vid:
            self._early_eof_vid = vid
            self._early_eof_count = 0
        if vid and dur > 20.0 and (dur - pos) > 8.0 and getattr(self, "_early_eof_count", 0) < 3:
            self._early_eof_count = getattr(self, "_early_eof_count", 0) + 1
            self._pending_seek = max(0.0, pos - 1.0)
            print(f"[LYRA] Early EOF ({pos:.1f}/{dur:.1f}s), resume attempt {self._early_eof_count}/3: {vid}", flush=True)
            self._play_track(dict(self._current))
            return
        self._early_eof_count = 0
        self._early_eof_vid = ""
        if self._repeat_mode == 2 and self._current.get("videoId"):
            self._play_track(self._current)
        elif self._shuffle and len(self._queue) > 1:
            self._queue_index = random.randint(0, len(self._queue) - 1)
            self.queueChanged.emit()
            self._play_track(self._queue[self._queue_index])
        else:
            self.next_track()


    def _resolve_audio_url(self, vid):
        now = time.time()
        ts_map = getattr(self, "_url_cache_ts", None)
        if ts_map is None:
            ts_map = {}
            self._url_cache_ts = ts_map
        if vid in self._url_cache:
            if now - ts_map.get(vid, 0.0) <= _PROXY_CACHE_TTL:
                return self._url_cache[vid]
            self._url_cache.pop(vid, None)
            ts_map.pop(vid, None)
        t0 = time.time()
        url = _resolve_yt_audio_url(vid) or _resolve_ytdlp_url(vid)
        if not url:
            raise RuntimeError(f"Failed to resolve audio URL for {vid}")
        val = (url, {})
        self._url_cache[vid] = val
        ts_map[vid] = now
        if len(self._url_cache) > _PROXY_CACHE_MAX:
            expired = [k for k, ts in ts_map.items() if now - ts > _PROXY_CACHE_TTL]
            for k in expired:
                self._url_cache.pop(k, None)
                ts_map.pop(k, None)
            while len(self._url_cache) > _PROXY_CACHE_MAX:
                oldest = min(self._url_cache, key=lambda k: ts_map.get(k, 0.0))
                self._url_cache.pop(oldest, None)
                ts_map.pop(oldest, None)
        print(f"[LYRA] URL ready ({time.time()-t0:.2f}s): {vid}", flush=True)
        return val

    def _prefetch_next(self):
        if self._queue and self._queue_index + 1 < len(self._queue):
            next_vid = self._queue[self._queue_index + 1].get("videoId")
            if next_vid and next_vid not in self._url_cache:
                def worker():
                    try:
                        self._resolve_audio_url(next_vid)
                    except Exception:
                        pass
                threading.Thread(target=worker, daemon=True).start()


    def _get_cached_file(self, vid):
        for p in VAULT_DIR.glob(f"{vid}*"):
            if p.suffix != ".part" and p.stat().st_size > 10000:
                return str(p)
        return None

    def _download_to_cache(self, vid):
        existing = self._get_cached_file(vid)
        if existing:
            return existing
        if vid in self._downloading:
            while vid in self._downloading:
                time.sleep(0.15)
            return self._get_cached_file(vid)
        self._downloading.add(vid)
        try:
            out_tmpl = str(VAULT_DIR / f"{vid}.%(ext)s")
            t0 = time.time()
            return  # Vault background download disabled (pytubefix already takes ~0.5s)
            res = subprocess.run(
                [
                    "yt-dlp",
                    "-f", "bestaudio[ext=m4a]/bestaudio/best",
                    "--http-chunk-size", "10M",
                    "--no-playlist",
                    "--force-ipv4",
                    "--no-check-certificates",
                    "--concurrent-fragments", "8",
                    "-N", "8",
                    "-o", out_tmpl,
                    f"https://www.youtube.com/watch?v={vid}",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            dt = time.time() - t0
            if res.returncode != 0:
                print(f"[LYRA] ERROR ({dt:.1f}s): {res.stderr.strip()[-300:]}", flush=True)
            else:
                print(f"[LYRA] Done ({dt:.1f}s): {vid}", flush=True)
            return self._get_cached_file(vid)
        except Exception:
            return None
        finally:
            self._downloading.discard(vid)

    def _prefetch_next_cache(self):
        if self._queue and self._queue_index + 1 < len(self._queue):
            next_vid = self._queue[self._queue_index + 1].get("videoId")
            if next_vid and not _proxy_cache_get(next_vid) and next_vid not in self._downloading:
                def _prefetch():
                    self._downloading.add(next_vid)
                    try:
                        url = _resolve_yt_audio_url(next_vid)
                        if url:
                            _proxy_cache_set(next_vid, url)
                    except Exception:
                        pass
                    finally:
                        self._downloading.discard(next_vid)
                threading.Thread(target=_prefetch, daemon=True).start()

    def _play_track(self, track):
        self._current = dict(track)
        self._current["liked"] = bool(track.get("videoId") in self._liked_ids)
        self._is_playing = True
        self._position = 0.0
        self._duration = 0.0
        self.nowPlayingChanged.emit()
        self.positionChanged.emit()
        self._save_cache()
        vid = track["videoId"]
        self.stop_process()
        self._position = 0.0
        self._duration = 0.0
        self._is_playing = True
        self.nowPlayingChanged.emit()
        self._play_seq = getattr(self, "_play_seq", 0) + 1
        seq = self._play_seq

        for attr in ("_ytdl_proc", "_vault_proc"):
            proc = getattr(self, attr, None)
            if proc and proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass

        def _start_stream():
            cached_url = _proxy_cache_get(vid)
            if cached_url:
                print(f"[LYRA] Stream URL cache hit (0.00s): {vid}", flush=True)
                _port = _ensure_local_proxy()
                self._playUrlSig.emit(f"http://127.0.0.1:{_port}/stream?vid={vid}")
                return
            print(f"[LYRA] Resolving stream URL: {vid}", flush=True)
            t_fast = time.time()
            try:
                from pytubefix import YouTube
                attempt = 0
                while seq == self._play_seq and self._current.get("videoId") == vid and attempt < 5:
                    attempt += 1
                    try:
                        yt = YouTube(f"https://www.youtube.com/watch?v={vid}")
                        a = (
                            yt.streams.filter(only_audio=True, mime_type="audio/mp4").order_by("abr").desc().first()
                            or yt.streams.filter(only_audio=True).order_by("abr").desc().first()
                        )
                        stream_url = a.url if a else ""
                        if not stream_url:
                            print(f"[LYRA] pytubefix empty URL (attempt {attempt}), retrying...", flush=True)
                            time.sleep(0.3)
                            continue
                        print(f"[LYRA] pytubefix ({time.time()-t_fast:.2f}s, attempt {attempt}): {vid}", flush=True)
                        _proxy_cache_set(vid, stream_url)
                        _port = _ensure_local_proxy()
                        self._playUrlSig.emit(f"http://127.0.0.1:{_port}/stream?vid={vid}")
                        return
                    except Exception as _e:
                        print(f"[LYRA] pytubefix error (attempt {attempt}): {_e}", flush=True)
                        time.sleep(0.3)
            except Exception as e:
                print(f"[LYRA] pytubefix error: {e}", flush=True)
            if seq == self._play_seq and self._current.get("videoId") == vid:
                # Fall back to the local proxy, which handles yt-dlp progressive streaming safely
                print(f"[LYRA] Falling back to local proxy yt-dlp stream: {vid}", flush=True)
                _port = _ensure_local_proxy()
                self._playUrlSig.emit(f"http://127.0.0.1:{_port}/stream?vid={vid}")

        self._prefetch_next_cache()

        def _worker():
            try:
                _start_stream()
            except Exception as exc:
                if seq == self._play_seq and self._current.get("videoId") == vid:
                    print(f"[LYRA] Resolver error ({exc}), falling back to local proxy", flush=True)
                    _port = _ensure_local_proxy()
                    self._playUrlSig.emit(f"http://127.0.0.1:{_port}/stream?vid={vid}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(float)
    def seek_seconds(self, seconds):
        try:
            sec = max(0.0, float(seconds))
        except (TypeError, ValueError):
            return
        if self._duration > 0:
            sec = min(sec, float(self._duration))
            self._qt_player.seek_absolute(sec)
            self._position = sec
            self.positionChanged.emit()
            mpris = getattr(self, "_mpris", None)
            if mpris and hasattr(mpris, "Seeked"):
                try:
                    mpris.Seeked(int(sec * 1_000_000))
                except Exception:
                    pass

    @Slot(float)
    def seek_ratio(self, ratio):
        r = max(0.0, min(1.0, float(ratio)))
        if self._duration > 0:
            import time as _t
            target = r * self._duration
            self._pending_seek_ratio = None
            self._seek_guard_until = _t.monotonic() + 1.2
            self._seek_guard_target = target
            self._qt_player.seek_absolute(target)
            self._position = target
            self._is_playing = True
            self.nowPlayingChanged.emit()
            mpris = getattr(self, "_mpris", None)
            if mpris and hasattr(mpris, "Seeked"):
                try:
                    mpris.Seeked(int(target * 1_000_000))
                except Exception:
                    pass
        else:
            self._pending_seek_ratio = r
            self.positionChanged.emit()

    @Property(float, notify=positionChanged)
    def zoom(self):
        return self._zoom

    @Property(str, notify=lyricsChanged)
    def lyrics(self):
        return self._lyrics

    @Property("QVariantList", notify=lyricsChanged)
    def lyricsLines(self):
        return self._lyrics_lines

    @Slot(str)
    def load_lyrics(self, video_id=""):
        vid = (video_id or "").strip() or (self._current.get("videoId") or "").strip()
        if not vid:
            self._lyrics = "No track playing."
            self._lyrics_lines = []
            self._lyrics_video_id = ""
            self.lyricsChanged.emit()
            return
        if vid == self._lyrics_video_id and (self._lyrics or self._lyrics_lines):
            return
        self._lyrics_video_id = vid
        self._lyrics = "Loading lyrics..."
        self._lyrics_lines = []
        self.lyricsChanged.emit()

        title = (self._current.get("title") or "").strip()
        artist = (self._current.get("artist") or "").strip()

        def _parse_lrc(lrc_text):
            import re
            lines = []
            for raw in lrc_text.splitlines():
                m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", raw.strip())
                if m:
                    t = int(m.group(1)) * 60 + float(m.group(2))
                    txt = m.group(3).strip()
                    if txt:
                        lines.append({"time": t, "text": txt})
            return lines

        def _fetch():
            import json, urllib.request, urllib.parse
            synced = []
            plain = ""
            if title and artist:
                try:
                    q = urllib.parse.urlencode({"artist_name": artist, "track_name": title})
                    req = urllib.request.Request(
                        f"https://lrclib.net/api/get?{q}",
                        headers={"User-Agent": "LyraMusicPlayer/1.0"}
                    )
                    with urllib.request.urlopen(req, timeout=4) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        if data.get("syncedLyrics"):
                            synced = _parse_lrc(data["syncedLyrics"])
                        if data.get("plainLyrics"):
                            plain = str(data["plainLyrics"]).strip()
                except Exception:
                    pass
            if not synced and not plain:
                try:
                    if getattr(self, "_yt", None) is not None:
                        wp = self._yt.get_watch_playlist(videoId=vid)
                        lid = wp.get("lyrics")
                        if lid:
                            data = self._yt.get_lyrics(lid)
                            if data and data.get("lyrics"):
                                plain = str(data["lyrics"]).strip()
                except Exception as e:
                    print(f"[LYRA] Lyrics fetch error: {e}")
            if self._lyrics_video_id == vid:
                self._lyrics_lines = synced
                self._lyrics = plain if plain else (chr(10).join(x["text"] for x in synced) if synced else "Lyrics not found for this track.")
                self.lyricsChanged.emit()

        threading.Thread(target=_fetch, daemon=True).start()

    @Slot(float)
    def set_zoom(self, val):
        self._zoom = max(0.5, min(2.0, round(float(val), 2)))
        try:
            import json
            self._settings_file.parent.mkdir(parents=True, exist_ok=True)
            data = json.loads(self._settings_file.read_text()) if self._settings_file.exists() else {}
            data["zoom"] = self._zoom
            self._settings_file.write_text(json.dumps(data))
        except Exception:
            pass

    @Slot(int)
    def set_volume(self, vol):
        self._volume = max(0, min(100, int(vol)))
        try:
            import json
            self._settings_file.parent.mkdir(parents=True, exist_ok=True)
            data = json.loads(self._settings_file.read_text()) if self._settings_file.exists() else {}
            data["volume"] = self._volume
            self._settings_file.write_text(json.dumps(data))
        except Exception:
            pass
        self._qt_player.set_volume(self._volume)
        self.positionChanged.emit()

    @Slot()
    def toggle_shuffle(self):
        self._shuffle = not self._shuffle
        self.nowPlayingChanged.emit()

    @Slot()
    def toggle_repeat(self):
        self._repeat_mode = (self._repeat_mode + 1) % 3
        self._repeat = (self._repeat_mode == 2)
        self._qt_player.set_repeat(self._repeat)
        self.nowPlayingChanged.emit()

    @Slot()
    def toggle_like(self):
        vid = self._current.get("videoId")
        if not self._yt or not vid:
            return
        prev_state = bool(self._current.get("liked", False))
        new_state = not prev_state
        self._current["liked"] = new_state
        if new_state:
            self._liked_ids.add(vid)
        else:
            self._liked_ids.discard(vid)
        self.nowPlayingChanged.emit()

        def worker():
            try:
                self._yt.rate_song(vid, "LIKE" if new_state else "INDIFFERENT")
            except Exception as e:
                print("Like error (rollback):", e)
                if prev_state:
                    self._liked_ids.add(vid)
                else:
                    self._liked_ids.discard(vid)
                if self._current.get("videoId") == vid:
                    self._current["liked"] = prev_state
                    self.nowPlayingChanged.emit()
                self._set_status("Could not update like status")

        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def next_track(self):
        if not self._queue:
            return
        if self._repeat_mode == 2 and self._current.get("videoId"):
            if self._qt_player._player.playbackState() == self._qt_player._player.PlaybackState.StoppedState:
                self._play_track(self._current)
            else:
                self.seek_ratio(0.0)
            return
        if self._shuffle and len(self._queue) > 1:
            choices = [i for i in range(len(self._queue)) if i != self._queue_index]
            self._queue_index = random.choice(choices)
            self.queueChanged.emit()
            self._play_track(self._queue[self._queue_index])
            return
        if self._queue_index + 1 < len(self._queue):
            self._queue_index += 1
            self.queueChanged.emit()
            self._play_track(self._queue[self._queue_index])
        elif self._repeat_mode == 1 and len(self._queue) > 0:
            self._queue_index = 0
            self.queueChanged.emit()
            self._play_track(self._queue[0])

    @Slot()
    def prev_track(self):
        if self._position > 4:
            self.seek_ratio(0.0)
            return
        if self._queue and self._queue_index - 1 >= 0:
            self._queue_index -= 1
            self.queueChanged.emit()
            self._play_track(self._queue[self._queue_index])

    @Property(str, notify=viewModeChanged)
    def playlistsViewMode(self):
        return self._playlists_view_mode

    @Property(str, notify=viewModeChanged)
    def tracksViewMode(self):
        return self._tracks_view_mode

    @Property(str, notify=viewModeChanged)
    def progressStyle(self):
        return self._progress_style

    @Property(bool, notify=viewModeChanged)
    def liveSpectrumEnabled(self):
        return self._live_spectrum_enabled

    @Property("QVariantList", notify=spectrumChanged)
    def spectrumBands(self):
        return self._spectrum_bands

    @Property(bool, notify=spectrumChanged)
    def spectrumActive(self):
        return self._spectrum_active

    @Slot(list, bool)
    def _on_spectrum_ready(self, bands, active):
        self._spectrum_bands = bands
        self._spectrum_active = bool(active)
        self.spectrumChanged.emit()

    def _sync_spectrum_state(self):
        want = bool(
            getattr(self, "_live_spectrum_enabled", True)
            and getattr(self, "_progress_style", "wave") == "bars"
            and getattr(self, "_is_playing", False)
            and getattr(self, "_window_visible", True)
        )
        spec = getattr(self, "_spectrum", None)
        if spec is None:
            return
        if want:
            spec.start()
        else:
            spec.stop()
            if self._spectrum_active:
                self._spectrum_bands = [0.0] * AudioSpectrumCapture.BANDS
                self._spectrum_active = False
                self.spectrumChanged.emit()

    @Slot(bool)
    def set_live_spectrum_enabled(self, enabled):
        val = bool(enabled)
        if val == self._live_spectrum_enabled:
            return
        self._live_spectrum_enabled = val
        self._save_view_mode("live_spectrum", val)
        self.viewModeChanged.emit()
        self._sync_spectrum_state()

    @Slot(bool)
    def set_window_visible(self, visible):
        val = bool(visible)
        if val == self._window_visible:
            return
        self._window_visible = val
        self._sync_spectrum_state()

    @Property(bool, notify=discordRpcChanged)
    def discordRpcEnabled(self):
        return self._discord_rpc_enabled

    @Property(str, notify=discordRpcChanged)
    def discordAppId(self):
        return self._discord_app_id

    @Slot(bool)
    def set_discord_rpc_enabled(self, enabled):
        val = bool(enabled)
        if val == self._discord_rpc_enabled:
            return
        self._discord_rpc_enabled = val
        self._save_view_mode("discord_rpc", val)
        self.discordRpcChanged.emit()
        if not val:
            self._discord_rpc.clear()
            self._set_status("Discord RPC disabled")
        else:
            self._set_status("Discord RPC enabled")
            if self._is_playing:
                self.nowPlayingChanged.emit()

    @Slot(str)
    def set_discord_app_id(self, app_id):
        cleaned = str(app_id or "").strip()
        if cleaned and not cleaned.isdigit():
            self._set_status("App ID must be numeric")
            return
        self._discord_app_id = cleaned
        self._save_view_mode("discord_app_id", cleaned)
        env_id = os.environ.get("LYRA_DISCORD_APP_ID", "").strip()
        new_cid = env_id or cleaned or DiscordIPC.DEFAULT_CLIENT_ID
        try:
            self._discord_rpc._close_sock()
            self._discord_rpc.client_id = new_cid
            self._discord_rpc._warned = False
        except Exception:
            pass
        self.discordRpcChanged.emit()
        self._set_status("Discord App ID saved" if cleaned else "Discord App ID reset to default")
        if self._discord_rpc_enabled and self._is_playing:
            self.nowPlayingChanged.emit()

    def _save_view_mode(self, key: str, mode: str):
        try:
            import json
            self._settings_file.parent.mkdir(parents=True, exist_ok=True)
            data = json.loads(self._settings_file.read_text(encoding="utf-8")) if self._settings_file.exists() else {}
            data[key] = mode
            self._settings_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    @Slot(str)
    def set_playlists_view_mode(self, mode):
        m = str(mode or "grid").lower()
        if m not in ("grid", "list") or m == self._playlists_view_mode:
            return
        self._playlists_view_mode = m
        self._save_view_mode("playlists_view_mode", m)
        self.viewModeChanged.emit()

    @Slot(str)
    def set_tracks_view_mode(self, mode):
        m = str(mode or "list").lower()
        if m not in ("grid", "list") or m == self._tracks_view_mode:
            return
        self._tracks_view_mode = m
        self._save_view_mode("tracks_view_mode", m)
        self.viewModeChanged.emit()

    @Slot(str)
    def set_progress_style(self, style):
        s = str(style or "wave").lower()
        if s not in ("wave", "line", "bars") or s == self._progress_style:
            return
        self._progress_style = s
        self._save_view_mode("progress_style", s)
        self.viewModeChanged.emit()
        self._sync_spectrum_state()

    @Slot()
    def stop_process(self):
        if hasattr(self, "_qt_player"):
            self._qt_player.stop()
        self._ytdl_proc = None

    @Slot()
    def _session_path(self):
        p = Path.home() / ".config/lyra/session.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def _save_lyra_session(self):
        try:
            import json
            cur = getattr(self, "_current", None) or {}
            if not cur:
                return
            queue = getattr(self, "_queue", None)
            q_list = list(queue) if isinstance(queue, (list, tuple)) else []
            payload = {
                "current": cur,
                "queue": q_list[:200],
                "queue_index": int(getattr(self, "_queue_index", 0) or 0),
                "position": float(getattr(self, "_position", 0.0) or 0.0),
                "duration": float(getattr(self, "_duration", 0.0) or 0.0),
            }
            self._session_path().write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def _restore_lyra_session(self, auto_play: bool = True):
        try:
            import json
            sp = self._session_path()
            if not sp.exists():
                return
            data = json.loads(sp.read_text(encoding="utf-8"))
            cur = data.get("current") or {}
            if not isinstance(cur, dict) or not cur:
                return
            if isinstance(data.get("queue"), list) and hasattr(self, "_queue"):
                self._queue = data["queue"]
            if hasattr(self, "_queue_index"):
                self._queue_index = int(data.get("queue_index", 0) or 0)
            self._current = cur
            self._position = 0.0
            dur = float(data.get("duration", 0.0) or 0.0)
            if dur > 0:
                self._duration = dur
            if hasattr(self, "nowPlayingChanged"):
                self.nowPlayingChanged.emit()
            if hasattr(self, "positionChanged"):
                self.positionChanged.emit()
            if auto_play and hasattr(self, "play_current"):
                self.play_current()
        except Exception:
            pass

    @Slot()
    def toggle_play(self):
        if not self._qt_player.is_active:
            if self._current.get("videoId"):
                self._play_track(self._current)
            return
        self._qt_player.toggle_pause()
        self._is_playing = not self._is_playing
        self.nowPlayingChanged.emit()


def main():
    app = QApplication(sys.argv)
    if not _acquire_lyra_lock():
        return
    app.setQuitOnLastWindowClosed(False)
    _assets = Path(__file__).resolve().parent / "assets"
    _app_icon = QIcon(str(_assets / "lyra.png"))
    _tray_icon = QIcon(str(_assets / "lyra-tray.svg"))
    app.setWindowIcon(_app_icon)
    app.setApplicationName("Lyra")
    app.setDesktopFileName("lyra")

    theme = ThemeBridge()
    music = MusicBackend()
    app.aboutToQuit.connect(music.stop_process)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("theme", theme)
    engine.rootContext().setContextProperty("music", music)

    qml_file = APP_DIR / "ui" / "Main.qml"
    engine.load(str(qml_file))

    if not engine.rootObjects():
        sys.exit(-1)
    # System Tray setup
    tray = QSystemTrayIcon(_tray_icon, app)
    tray.setToolTip("Lyra")
    tray_menu = QMenu()

    def _toggle_window():
        wins = engine.rootObjects()
        if not wins:
            return
        w = wins[0]
        if w.isVisible():
            w.hide()
        else:
            w.show()
            w.raise_()
            w.requestActivate()

    def _call_music(names):
        for n in names:
            fn = getattr(music, n, None)
            if callable(fn):
                fn()
                return

    act_now = QAction("Now Playing: -", tray_menu)
    act_now.setEnabled(False)
    tray_menu.addAction(act_now)

    act_play = QAction("Play / Pause", tray_menu)
    act_play.triggered.connect(lambda: _call_music(["toggle_play", "play_pause", "togglePlayPause", "toggle_playback"]))
    tray_menu.addAction(act_play)

    act_next = QAction("Next Track", tray_menu)
    act_next.triggered.connect(lambda: _call_music(["next_track", "next", "play_next", "skip_next"]))
    tray_menu.addAction(act_next)

    act_prev = QAction("Previous Track", tray_menu)
    act_prev.triggered.connect(lambda: _call_music(["prev_track", "previous_track", "prev", "play_prev", "skip_prev"]))
    tray_menu.addAction(act_prev)

    tray_menu.addSeparator()

    act_show = QAction("Show / Hide", tray_menu)
    act_show.triggered.connect(_toggle_window)
    tray_menu.addAction(act_show)
    tray_menu.addSeparator()

    act_quit = QAction("Quit", tray_menu)
    act_quit.triggered.connect(app.quit)
    tray_menu.addAction(act_quit)

    def _sync_tray_menu():
        title = ""
        artist = ""
        cur = getattr(music, "_current", None)
        if callable(cur):
            try:
                cur = cur()
            except Exception:
                cur = None
        if isinstance(cur, dict):
            t_val = (cur.get("title") or "").strip()
            a_val = (cur.get("artist") or "").strip()
            if t_val and t_val.lower() != "no track selected":
                title = t_val
            if a_val and a_val.lower() != "lyra":
                artist = a_val

        if not title:
            for attr in ("nowPlaying", "currentTitle", "current_title", "trackTitle"):
                val = getattr(music, attr, None)
                if callable(val):
                    try:
                        val = val()
                    except Exception:
                        val = None
                if isinstance(val, dict):
                    t_val = (val.get("title") or "").strip()
                    a_val = (val.get("artist") or "").strip()
                    if t_val and t_val.lower() != "no track selected":
                        title = t_val
                        artist = artist or a_val
                        break
                elif isinstance(val, str) and val.strip() and val.strip().lower() != "no track selected":
                    title = val.strip()
                    break

        label = f"{artist} - {title}" if (artist and title) else title
        _marquee_state["full"] = label
        _render_marquee()

        playing = None
        for attr in ("isPlaying", "is_playing", "playing"):
            val = getattr(music, attr, None)
            if callable(val):
                try:
                    val = val()
                except Exception:
                    val = None
            if isinstance(val, bool):
                playing = val
                break
        if playing is True:
            act_play.setText("Pause")
        elif playing is False:
            act_play.setText("Play")
        else:
            act_play.setText("Play / Pause")
        tray.setToolTip(f"Lyra — {title}" if title else "Lyra")

    tray_menu.aboutToShow.connect(_sync_tray_menu)
    from PySide6.QtCore import QTimer
    _marquee_timer = QTimer(app)
    _marquee_timer.setInterval(190)
    _marquee_state = {"full": "", "offset": 0}

    def _render_marquee():
        full = _marquee_state["full"]
        if not full:
            act_now.setText("Now Playing: -")
            return
        width = 30
        if len(full) <= width:
            act_now.setText(f"Now Playing: {full}")
            return
        pad = f"{full}   •   "
        off = _marquee_state["offset"] % len(pad)
        window = (pad + pad)[off:off + width]
        act_now.setText(f"Now Playing: {window}")
        _marquee_state["offset"] = (off + 1) % len(pad)

    def _on_tray_show():
        _sync_tray_menu()
        _marquee_state["offset"] = 0
        _render_marquee()
        if len(_marquee_state["full"]) > 30:
            _marquee_timer.start()

    def _on_tray_hide():
        _marquee_timer.stop()

    _marquee_timer.timeout.connect(_render_marquee)
    tray_menu.aboutToShow.disconnect(_sync_tray_menu)
    tray_menu.aboutToShow.connect(_on_tray_show)
    tray_menu.aboutToHide.connect(_on_tray_hide)

    tray.setContextMenu(tray_menu)
    tray.activated.connect(lambda reason: _toggle_window() if reason == QSystemTrayIcon.Trigger else None)
    tray.show()

    def _on_lyra_quit():
        try:
            music._save_lyra_session()
        except Exception:
            pass
        try:
            music._discord_rpc.clear(sync=True)
        except Exception:
            pass
        try:
            music._spectrum.stop()
        except Exception:
            pass
        try:
            _shutdown_local_proxy()
        except Exception:
            pass

    app.aboutToQuit.connect(_on_lyra_quit)
    try:
        import json
        from PySide6.QtCore import QTimer
        def _lyra_boot_restore():
            music._restore_lyra_session(auto_play=False)
            sp = music._session_path()
            if sp.exists():
                pos = float(json.loads(sp.read_text(encoding="utf-8")).get("position", 0.0) or 0.0)
                pass
        QTimer.singleShot(500, _lyra_boot_restore)
    except Exception:
        pass
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
