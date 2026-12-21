# Lyra

A lightweight, native YouTube Music desktop client built with **Python**, **Qt 6 / QML**, and **mpv**. Designed to run cleanly across any Wayland compositor or X11 desktop environment with live **Caelestia Shell** theming and full MPRIS2 integration.

![Lyra preview](https://github.com/user-attachments/assets/1c5e2d06-13af-49a3-8ecb-315308fe7a45)

## Highlights

- **Live Dynamic Theming**: Adaptive **Caelestia**, **Dark**, and **Light** presets with real-time `scheme.json` wallpaper palette syncing and optional frosted glass transparency — no restart required.
- **YouTube Music Account Sync**: Connect your account via `ytmusicapi` to browse Home, Quick Picks, Playlists, and Liked Music. Includes a clean **Welcome to Lyra** empty state when signed out.
- **Fast Audio Streaming**: Uses `pytubefix` for fast audio stream resolution directly into `mpv` (PipeWire-ready) with automatic retry on transient HTTP 403 responses.
- **Desktop & MPRIS2 Integration**: Accurate track duration syncing across track changes and replays, `Seeked` D-Bus signals on scrubbing, system tray icon (`assets/lyra-tray.svg`), and Discord Rich Presence.
- **Keyboard-First & Single-Instance**: Built-in playback/seek/volume shortcuts, persistent fractional UI zoom (`Ctrl +` / `Ctrl -` / `Ctrl 0`), `fcntl.flock` single-instance lock, and clean `SIGINT` (`Ctrl+C`) shutdown.

## Installation

`install.sh` creates an isolated Python virtual environment (`.venv`), installs all required dependencies, adds the `lyra` launcher to `~/.local/bin/lyra`, and registers the desktop entry with the app icon (`assets/lyra.png`).

### System Dependencies

Lyra uses the system-native WebKit2 engine for sign-in (avoiding Chromium/WebEngine bloat) and optionally reuses system Node.js for `pytubefix`.

- **Arch / CachyOS:** `sudo pacman -S mpv python-gobject webkit2gtk-4.1 nodejs`
- **Debian / Ubuntu:** `sudo apt install mpv python3-gi gir1.2-webkit2-4.1 nodejs`
- **Fedora:** `sudo dnf install mpv python3-gobject webkit2gtk4.1 nodejs`

### Install (User, `~/.local` — Recommended)

```bash
git clone https://github.com/stralergia/Lyra.git
cd Lyra
./install.sh
```
- **Footprint:** ~34 MB total install on Arch/CachyOS with system `PySide6` and Node.js (~6 MB `.git` history; ~26 MB after pruning `pip` from `.venv`).

### Updating

```bash
cd Lyra
git pull
./install.sh
```

### Uninstall

```bash
cd Lyra
./install.sh --uninstall
```

### Run

```bash
lyra
```

## Keyboard Shortcuts

- `Space` — Play / Pause
- `Left` / `Right` — Seek -5s / +5s
- `Up` / `Down` — Volume +5% / -5%
- `Ctrl +` / `Ctrl -` / `Ctrl 0` — Zoom in / Zoom out / Reset zoom

---

## License & Third-Party Credits

`Lyra` is free software licensed under the **GNU General Public License v3.0 (GPL-3.0)** — see [LICENSE](LICENSE).

- **[Caelestia Shell](https://github.com/caelestia-dots/shell)** (`GPL-3.0`): Dynamic color scheme format (`scheme.json`) and desktop media/lyrics integration.
- **ytmusicapi & pytubefix**: Unofficial YouTube Music catalog API and fast audio stream extraction.
- **System & Python Libraries**: PySide6 / Qt 6 (`LGPL-3.0` / `GPL-3.0`), `mpv` (`GPL-2.0+` / `LGPL-2.1+`), `dbus-python` (`MIT`), and `requests` (`Apache-2.0`).

> **Disclaimer:** Lyra is an unofficial desktop client for YouTube Music and is not affiliated with, endorsed by, or connected to Google or YouTube.
