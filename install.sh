#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
BIN_PATH="$BIN_DIR/lyra"
DESKTOP_PATH="$DESKTOP_DIR/lyra.desktop"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -f "$BIN_PATH" "$DESKTOP_PATH"
    echo "Lyra launcher and desktop entry removed."
    exit 0
fi

# Check for python3 and mpv
command -v python3 >/dev/null 2>&1 || { echo "Error: python3 is required."; exit 1; }
command -v mpv >/dev/null 2>&1 || echo "Warning: 'mpv' not found in PATH. Install it for audio playback."

# Create venv inheriting system site-packages (reuses system PySide6, gi, dbus if present)
if [[ ! -d "$APP_DIR/.venv" ]]; then
    echo "Creating virtual environment in $APP_DIR/.venv ..."
    python3 -m venv --system-site-packages "$APP_DIR/.venv"
fi

# Install dependencies if requirements.txt exists
if [[ -f "$APP_DIR/requirements.txt" ]]; then
    echo "Installing Python dependencies..."
    if [[ -x "$APP_DIR/.venv/bin/pip" ]]; then if [[ -x "$APP_DIR/.venv/bin/pip" ]]; then "$APP_DIR/.venv/bin/pip" install --upgrade pip -q; fi; fi
    if "$APP_DIR/.venv/bin/python" -c "import PySide6.QtCore, PySide6.QtQml, PySide6.QtQuick" >/dev/null 2>&1; then
        echo "System PySide6 found; skipping PySide6-Essentials download."
        grep -viE '^PySide6' "$APP_DIR/requirements.txt" | "$APP_DIR/.venv/bin/pip" install -r /dev/stdin
    else
        "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"
    fi
fi

# Use system Node.js instead of the 202 MB nodejs-wheel-binaries package if available
if command -v node >/dev/null 2>&1; then
    NODE_BIN="$(command -v node)"
    SITE_PKG="$("$APP_DIR/.venv/bin/python" -c 'import site; print(site.getsitepackages()[0])')"
    rm -rf "$SITE_PKG/nodejs_wheel"
    mkdir -p "$SITE_PKG/nodejs_wheel"
    touch "$SITE_PKG/nodejs_wheel/__init__.py"
    cat << SHIM > "$SITE_PKG/nodejs_wheel/executable.py"
ROOT_DIR = "/usr"
def node(*args, **kwargs):
    import subprocess
    return subprocess.run(["$NODE_BIN", *args], **kwargs)
SHIM
    echo "System Node.js found ($NODE_BIN); using lightweight nodejs_wheel shim."
fi

# Create launcher in ~/.local/bin/lyra
mkdir -p "$BIN_DIR"
cat << LAUNCHER > "$BIN_PATH"
#!/bin/sh
cd "$APP_DIR" || exit 1
exec "$APP_DIR/.venv/bin/python" "$APP_DIR/main.py" "\$@"
LAUNCHER
chmod +x "$BIN_PATH"

# Create desktop entry
mkdir -p "$DESKTOP_DIR"
cat << DESKTOP > "$DESKTOP_PATH"
[Desktop Entry]
Name=Lyra
Comment=Lightweight YouTube Music desktop client
Exec=$BIN_PATH
Icon=$APP_DIR/assets/lyra.png
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Music;Player;
StartupWMClass=lyra
DESKTOP

echo "Installed successfully! Run 'lyra' from your terminal or app launcher."
