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
MPV_SOCK = r"\\.\pipe\lyra-mpv" if sys.platform == "win32" else os.path.join(tempfile.gettempdir(), "lyra-mpv.sock")
CACHE_DIR = Path(tempfile.gettempdir()) / "lyra_cache"

# --- Lyra mpv dbus isolation start ---
import shutil as _shutil

def _kill_stale_mpv():
    import signal, subprocess as _sp
    try:
        out = _sp.check_output(["pgrep", "-f", "lyra-mpv.sock"], text=True).splitlines()
        my_pid = str(os.getpid())
        for line in out:
            pid = line.strip().split()[0]
            if pid and pid != my_pid:
                try:
                    os.kill(int(pid), signal.SIGTERM)
                except ProcessLookupError:
                    pass
    except Exception:
        pass
    try:
        if os.path.exists(MPV_SOCK):
            os.unlink(MPV_SOCK)
    except Exception:
        pass

def _stop_all_mpv(proc=None):
    import signal, subprocess as _sp, time as _t
    my_pid = os.getpid()
    pids = set()

    if proc is not None and getattr(proc, "poll", lambda: None)() is None:
        pids.add(proc.pid)
        try:
            pgid = os.getpgid(proc.pid)
            if pgid != os.getpgrp():
                os.killpg(pgid, signal.SIGTERM)
        except Exception:
            pass

    try:
        out = _sp.check_output(["pgrep", "-f", "lyra-mpv.sock"], text=True).splitlines()
        for line in out:
            tok = line.strip().split()
            if tok and tok[0].isdigit():
                pid = int(tok[0])
                if pid != my_pid:
                    pids.add(pid)
    except Exception:
        pass

    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    _t.sleep(0.12)
    for pid in pids:
        try:
            os.kill(pid, 0)
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass

    try:
        if os.path.exists(MPV_SOCK):
            os.unlink(MPV_SOCK)
    except Exception:
        pass


def _wrap_mpv_isolated(cmd):
    if not cmd or cmd[0] == "dbus-run-session":
        return cmd
    if _shutil.which("dbus-run-session"):
        return ["dbus-run-session", "--"] + list(cmd)
    return cmd
# --- Lyra mpv dbus isolation end ---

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

    @Slot(str, str, result=str)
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

        is_light = t >= 55.0
        sat_bg = 0.22 if is_light else 0.28
        sat_surf = 0.20 if is_light else 0.24
        step = -4.0 if is_light else 4.5

        pal = {
            "background": _hex(t, sat_bg),
            "surface": _hex(t + step, sat_surf),
            "surfaceContainer": _hex(t + step * 1.8, sat_surf),
            "surfaceContainerHigh": _hex(t + step * 2.8, sat_surf),
            "surfaceContainerHighest": _hex(t + step * 3.8, sat_surf),
            "onSurface": "#16161a" if is_light else "#f0f0f5",
            "onSurfaceVariant": "#4b4b57" if is_light else "#a0a0b0",
            "outline": _hex(t - 18.0 if is_light else t + 20.0, 0.14),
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
        if not self._rpc_enabled():
            self.clear()
            return
        title_fit = self._fit_text(title)
        if not playing or not title_fit:
            self.clear()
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

    def clear(self):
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
                    mpv_cmd = getattr(backend, "_mpv_cmd", None)
                    if callable(mpv_cmd):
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
                    mpv_cmd = getattr(backend, "_mpv_cmd", None)
                    if callable(mpv_cmd):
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
_PROXY_PORT = None
_PROXY_CACHE = {}  # vid -> (url, ts)

_PROXY_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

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
    tmp_path = cache_path + ".part"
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
        pos = _parse_range_start(req_range)
        total_len = None
        headers_sent = False

        target_url = _PROXY_CACHE.get(vid, ("", 0))[0]
        if not target_url:
            target_url = _resolve_yt_audio_url(vid)
            if target_url:
                _PROXY_CACHE[vid] = (target_url, time.time())

        if target_url:
            for attempt in range(1, 6):
                try:
                    hdrs = {"User-Agent": _PROXY_UA}
                    if headers_sent:
                        hdrs["Range"] = f"bytes={pos}-"
                    elif req_range:
                        hdrs["Range"] = req_range

                    req = urllib.request.Request(target_url, headers=hdrs)
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        if not headers_sent:
                            self.send_response(resp.status)
                            for h in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"):
                                v = resp.headers.get(h)
                                if v:
                                    self.send_header(h, v)
                            cr = resp.headers.get("Content-Range", "")
                            if "/" in cr:
                                tail = cr.rsplit("/", 1)[-1].strip()
                                if tail.isdigit():
                                    total_len = int(tail)
                            elif resp.headers.get("Content-Length", "").isdigit():
                                total_len = pos + int(resp.headers["Content-Length"])
                            self.end_headers()
                            headers_sent = True

                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            pos += len(chunk)

                        if total_len is None or pos >= total_len:
                            return
                        print(f"[LYRA-PROXY] mid-stream resume {vid} at {pos}/{total_len}", flush=True)
                        continue
                except (BrokenPipeError, ConnectionResetError):
                    return
                except Exception as e:
                    print(f"[LYRA-PROXY] retry {attempt} for {vid} (pos={pos}): {e}", flush=True)
                    if attempt < 15:
                        # Fetch a fresh URL with pytubefix before falling back to yt-dlp (0.4s)
                        fresh = _resolve_yt_audio_url(vid)
                        if fresh:
                            target_url = fresh
                            _PROXY_CACHE[vid] = (target_url, time.time())
                            time.sleep(0.15)
                            continue
                    break

        if not headers_sent:
            _stream_via_ytdlp(self, vid)

class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def _ensure_local_proxy() -> int:
    global _PROXY_PORT
    with _PROXY_LOCK:
        if _PROXY_PORT is not None:
            return _PROXY_PORT
        srv = _ThreadedHTTPServer(("127.0.0.1", 0), _LyraProxyHandler)
        _PROXY_PORT = srv.server_address[1]
        t = _proxy_threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        print(f"[LYRA-PROXY] Started on 127.0.0.1:{_PROXY_PORT}", flush=True)
        return _PROXY_PORT
# --- End LocalStreamProxy ---

CURRENT_VERSION = "1.1.0"
GITHUB_RELEASES_API = "https://api.github.com/repos/stralergia/Lyra/releases/latest"

def _parse_ver(v: str):
    cleaned = v.strip().lstrip("vV")
    parts = []
    for p in cleaned.split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)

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
        self._queue = []
        self._queue_index = -1
        self._status = "Ready"
        self._is_playing = False
        self._current = {"title": "No track selected", "artist": "Lyra", "videoId": "", "thumb": "", "liked": False}
        self._mpv_proc = None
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
        if False:
            pass
        self._ytdl_proc = None
        self._settings_file = Path.home() / ".config/lyra/settings.json"
        self._volume = 85
        self._zoom = 1.0
        self._lyrics = ""
        self._lyrics_lines = []
        self._lyrics_video_id = ""
        try:
            if self._settings_file.exists():
                import json
                _cfg = json.loads(self._settings_file.read_text())
                self._volume = max(0, min(100, int(_cfg.get("volume", 85))))
                self._zoom = max(0.5, min(2.0, float(_cfg.get("zoom", 1.0))))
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
        self._poll_timer.setInterval(150)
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

        if False:
            pass

        if False:
            pass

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
        try:
            cur = self._current or {}
            t = (cur.get("title") or "").strip()
            a = (cur.get("artist") or "").strip()
            if t and t.lower() != "no track selected":
                self._mpv_cmd(["set_property", "force-media-title", f"{a} - {t}" if a else t])

        except Exception:
            pass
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
        return {
            "title": title,
            "artist": artist_str,
            "videoId": vid or "",
            "playlistId": pid or "",
            "setVideoId": item.get("setVideoId") or "",
            "thumb": thumb,
            "duration": item.get("duration", ""),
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
                ckey = f"{q.lower()}:{ft}"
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
                        f = self._fmt_item(t)
                        if f:
                            items.append(f)
                            continue
                        rtype = (t.get("resultType") or ft or "").lower()
                        title = t.get("title") or t.get("artist") or ""
                        pid = t.get("playlistId") or t.get("browseId") or ""
                        thumbs = t.get("thumbnails") or []
                        thumb = thumbs[-1]["url"] if thumbs else ""
                        if title and pid:
                            items.append({
                                "title": title,
                                "artist": t.get("author") or t.get("subscribers") or rtype.capitalize(),
                                "videoId": "",
                                "playlistId": pid if rtype != "artist" else "",
                                "browseId": pid if rtype == "artist" else "",
                                "resultType": rtype,
                                "thumb": thumb,
                            })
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
        q = query.strip()
        if not self._yt or not q:
            return
        def worker():
            self._set_status(f"Searching: {q}")
            try:
                res = self._yt.search(q, filter="songs", limit=30)
                items = [f for t in res if (f := self._fmt_item(t))]
                self._tracks = items
                self.tracksChanged.emit()
                self._set_status("Connected")
            except Exception as e:
                self._set_status(f"Error: {e}")
        threading.Thread(target=worker, daemon=True).start()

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

    def _mpv_cmd(self, cmd):
        if not os.path.exists(MPV_SOCK):
            return None
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.15)
            s.connect(MPV_SOCK)
            s.sendall((json.dumps({"command": cmd}) + "\n").encode("utf-8"))
            resp = s.recv(4096).decode("utf-8", errors="ignore")
            s.close()
            for line in resp.splitlines():
                if line.strip():
                    return json.loads(line)
        except Exception:
            return None
        return None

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
        if False:
            if not host:
                return
            js = """
            (function(){
                const v = document.querySelector('video.html5-main-video') || document.querySelector('video');
                if (!v) return null;
                const ad = document.querySelector('#movie_player.ad-showing, .html5-video-player.ad-showing');
                if (ad) {
                    v.muted = true;
                    v.playbackRate = 16.0;
                    const skip = document.querySelector('.ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern, .ytp-ad-skip-button-container button');
                    if (skip) skip.click();
                    else if (isFinite(v.duration) && v.duration > 0 && v.duration < 65) v.currentTime = v.duration - 0.1;
                    return JSON.stringify([0, 0, false]);
                }
                if (v.playbackRate !== 1.0) v.playbackRate = 1.0;
                if (v.muted) v.muted = false;
                return JSON.stringify([Number(v.currentTime || 0), Number(isFinite(v.duration) ? v.duration : 0), Boolean(v.paused)]);
            })();
            """
            return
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
        if vid in self._url_cache:
            return self._url_cache[vid]
        t0 = time.time()
        info = self._ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
        url = info["url"]
        hdrs = info.get("http_headers", {})
        val = (url, hdrs)
        self._url_cache[vid] = val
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
            if next_vid and not self._get_cached_file(next_vid) and next_vid not in self._downloading:
                threading.Thread(target=self._download_to_cache, args=(next_vid,), daemon=True).start()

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
        self._play_seq += 1
        seq = self._play_seq

        self._play_seq = getattr(self, "_play_seq", 0) + 1
        seq = self._play_seq

        for attr in ("_ytdl_proc", "_mpv_proc", "_vault_proc"):
            proc = getattr(self, attr, None)
            if proc and proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass

        vault_file = VAULT_DIR / f"{vid}.m4a"
        vault_part = VAULT_DIR / f"{vid}.part"

        def _mpv_cmd(target, headers=None, is_pipe=False):
            cmd = [
                "mpv",
                "--no-video",
                "--audio-client-name=Lyra",
                "--no-ytdl",
                "--cache=yes",
                "--cache-secs=0.2",
                "--cache-pause=no",
                "--demuxer-readahead-secs=5",
                "--demuxer-max-bytes=20M",
                "--demuxer-lavf-probesize=65536",
                "--demuxer-lavf-analyzeduration=1.5",
                "--demuxer-lavf-o=fflags=+nobuffer",
                f"--volume={self._volume}",
                f"--input-ipc-server={MPV_SOCK}",
                "--loop-file=" + ("inf" if self._repeat else "no"),
            ]
            if isinstance(headers, dict):
                ua = headers.get("User-Agent", "")
                if ua:
                    cmd.append(f"--user-agent={ua}")
                fields = [
                    f"{k}: {v}"
                    for k, v in headers.items()
                    if k.lower() != "user-agent"
                ]
                if fields:
                    cmd.append(f"--http-header-fields={','.join(fields)}")
            cmd.append("-" if is_pipe else target)
            return cmd

        def _start_pipe_and_vault():
            print(f"[LYRA] Resolving stream URL: {vid}", flush=True)
            t_fast = time.time()
            stream_url = ""
            try:
                from pytubefix import YouTube
                attempt = 0
                while seq == self._play_seq and self._current.get("videoId") == vid:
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
                        _PROXY_CACHE[vid] = (stream_url, time.time())
                        _port = _ensure_local_proxy()
                        self._playUrlSig.emit(f"http://127.0.0.1:{_port}/stream?vid={vid}")
                        return
                    except Exception as _e:
                        print(f"[LYRA] pytubefix error (attempt {attempt}): {_e}", flush=True)
                        time.sleep(0.3)
                return
            except Exception as e:
                print(f"[LYRA] pytubefix error: {e}", flush=True)
            print(f"[LYRA] Pipe+Vault fallback: {vid}", flush=True)
            log_path = Path(tempfile.gettempdir()) / "lyra_pipe.log"
            log_f = open(log_path, "ab")
            _stop_all_mpv(locals().get("mpv"))
            yt = subprocess.Popen(
                [
                    "/usr/bin/yt-dlp",
                    "--cache-dir", str(Path.home() / ".cache/lyra/yt-dlp"),
                    
                    "--extractor-args", "youtube:player_client=default",
                    "-f", "bestaudio[ext=m4a]/bestaudio/best",
                    "--http-chunk-size", "10M",
                    "--no-playlist",
                    "--force-ipv4",
                    "--no-warnings",
                    "-o", "-",
                    f"https://www.youtube.com/watch?v={vid}",
                ],
                stdout=subprocess.PIPE,
                stderr=log_f,
            )
            self._ytdl_proc = yt
            self._vault_proc = None

            _stop_all_mpv(locals().get("mpv"))
            mpv = subprocess.Popen(
                _wrap_mpv_isolated(_mpv_cmd("-", is_pipe=True)),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._mpv_proc = mpv

            def _tee_pipe():
                ok_vault = True
                vf = None
                try:
                    vf = open(vault_part, "wb")
                except Exception:
                    ok_vault = False
                try:
                    while True:
                        chunk = yt.stdout.read(65536)
                        if not chunk:
                            break
                        if ok_vault and vf is not None:
                            try:
                                vf.write(chunk)
                            except Exception:
                                ok_vault = False
                        try:
                            mpv.stdin.write(chunk)
                            mpv.stdin.flush()
                        except BrokenPipeError:
                            break
                finally:
                    try:
                        if mpv.stdin:
                            mpv.stdin.close()
                    except Exception:
                        pass
                    if vf is not None:
                        try:
                            vf.close()
                        except Exception:
                            pass
                    try:
                        yt.stdout.close()
                    except Exception:
                        pass

            import threading
            tee_t = threading.Thread(target=_tee_pipe, daemon=True)
            tee_t.start()

            def _finalize():
                rc_mpv = mpv.wait()
                tee_t.join(timeout=10)
                if vault_part.exists() and vault_part.stat().st_size > 100_000:
                    try:
                        vault_part.replace(vault_file)
                    except Exception:
                        pass
                else:
                    vault_part.unlink(missing_ok=True)

            threading.Thread(target=_finalize, daemon=True).start()

        _vault_hit = next(
            (c for c in (vault_file, VAULT_DIR / f"{vid}.webm", VAULT_DIR / vid) if c.exists() and c.stat().st_size > 100_000),
            None,
        )
        self._prefetch_next_cache()
        if False and _vault_hit is not None:  # Vault hit disabled
            vault_file = _vault_hit
            print(f"[LYRA] Vault hit (0.0s): {vid}", flush=True)
            _stop_all_mpv(getattr(self, "_mpv_proc", None))
            self._mpv_proc = subprocess.Popen(
                _wrap_mpv_isolated(_mpv_cmd(str(vault_file))),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return

        def _worker():
            try:
                ydl_opts = {
                    "format": "bestaudio[ext=m4a]/bestaudio/best",
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "source_address": "0.0.0.0",
                    "cachedir": str(Path.home() / ".cache/lyra/yt-dlp"),
                    "_cookiefile_disabled": "/home/elen/.cache/lyra/cookies.txt",
                    "extractor_args": {
                        "youtube": {
                            "player_client": ["web_safari", "default"],
                        }
                    },
                }
                _start_pipe_and_vault()
                return
                return
                mpv = subprocess.Popen(
                    _wrap_mpv_isolated(_mpv_cmd(url, headers=hdrs)),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
                self._mpv_proc = mpv
                err = (mpv.stderr.read() or b"").decode("utf-8", errors="ignore")
                rc = mpv.wait()
                if seq != self._play_seq or self._current.get("videoId") != vid:
                    return
                if rc != 0 and ("403" in err or "Forbidden" in err or not err.strip()):
                    print(f"[LYRA] 403/error, pipe+vault fallback: {vid}", flush=True)
                    _start_pipe_and_vault()
            except Exception as exc:
                if seq == self._play_seq:
                    print(f"[LYRA] Resolver error ({exc}), pipe+vault fallback", flush=True)
                    _start_pipe_and_vault()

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
        if False:
            if not host:
                return
            r = max(0.0, min(1.0, float(ratio)))
            if self._duration > 0:
                pos = r * self._duration
                self._position = pos
            else:
                pass
            self.nowPlayingChanged.emit()
            return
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
        else:
            self._pending_seek_ratio = r
            self.positionChanged.emit()
            mpris = getattr(self, "_mpris", None)
            if mpris and hasattr(mpris, "Seeked"):
                try:
                    mpris.Seeked(int(target * 1_000_000))
                except Exception:
                    pass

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
        self._volume = int(vol)
        if False:
            if not host:
                return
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

    @Slot()
    def stop_process(self):
        if hasattr(self, "_qt_player"):
            self._qt_player.stop()
        self._mpv_proc = None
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
        if False:
            if not host:
                return
            self._is_playing = not self._is_playing
            self.nowPlayingChanged.emit()
            return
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
            music._discord_rpc.clear()
        except Exception:
            pass
        try:
            _stop_all_mpv(getattr(music, "_mpv_proc", None))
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
