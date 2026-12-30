import json
from pathlib import Path
from PySide6.QtCore import QFileSystemWatcher, QObject, Property, Signal, Slot, QTimer

SCHEME_PATH = Path.home() / ".local/state/caelestia/scheme.json"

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

