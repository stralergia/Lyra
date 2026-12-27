#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${HOME}/.local"
APP_DIR=""
INSTALL_DEPS=1
SKIP_BUILD=0
ACTION="install"

usage() {
    cat <<'USAGE'
Lyra native installer

Usage:
  ./install.sh [options]

Options:
  --prefix DIR     Install prefix (default: ~/.local)
  --system         Install system-wide into /usr/local (app in /opt/lyra)
  --skip-build     Reuse existing dist/lyra build without rebuilding
  --no-deps        Do not install/update pip dependencies
  --uninstall      Remove installed Lyra files
  -h, --help       Show this help message
USAGE
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix)
            [[ $# -ge 2 ]] || { echo "Error: --prefix requires a directory" >&2; exit 2; }
            PREFIX="$2"
            shift 2
            ;;
        --system)
            PREFIX="/usr/local"
            APP_DIR="/opt/lyra"
            shift
            ;;
        --skip-build)
            SKIP_BUILD=1
            shift
            ;;
        --no-deps)
            INSTALL_DEPS=0
            shift
            ;;
        --uninstall)
            ACTION="uninstall"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

[[ -n "$APP_DIR" ]] || APP_DIR="${PREFIX%/}/share/lyra-app"
BIN_PATH="${PREFIX%/}/bin/lyra"
DESKTOP_FILE="${PREFIX%/}/share/applications/lyra.desktop"
ICON_DIR="${PREFIX%/}/share/icons/hicolor/scalable/apps"

run_install_cmd() {
    local target_dir
    target_dir="$(dirname -- "$1")"
    if [[ -w "$PREFIX" || -w "$target_dir" || $EUID -eq 0 ]]; then
        shift
        "$@"
    else
        echo "==> Elevated permissions required; invoking sudo..."
        shift
        sudo "$@"
    fi
}

refresh_desktop_caches() {
    local appdir="${PREFIX%/}/share/applications"
    local icondir="${PREFIX%/}/share/icons/hicolor"
    if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "$appdir" ]]; then
        update-desktop-database "$appdir" >/dev/null 2>&1 || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1 && [[ -d "$icondir" ]]; then
        gtk-update-icon-cache -f -t "$icondir" >/dev/null 2>&1 || true
    fi
}

if [[ "$ACTION" == "uninstall" ]]; then
    echo "==> Uninstalling Lyra from ${PREFIX}..."
    run_install_cmd "$BIN_PATH" rm -f "$BIN_PATH" "$DESKTOP_FILE"
    run_install_cmd "$APP_DIR" rm -rf "$APP_DIR"
    run_install_cmd "$ICON_DIR" rm -f "${ICON_DIR}/lyra.svg" "${ICON_DIR}/lyra.png"
    refresh_desktop_caches
    echo "==> Uninstall complete."
    exit 0
fi

cd "$SCRIPT_DIR"

if [[ $SKIP_BUILD -eq 0 ]]; then
    if [[ ! -d ".venv" ]]; then
        echo "==> Creating virtual environment (.venv)..."
        python3 -m venv .venv
    fi

    if [[ $INSTALL_DEPS -eq 1 ]]; then
        echo "==> Installing dependencies & PyInstaller..."
        [[ -f "requirements.txt" ]] && .venv/bin/pip install -r requirements.txt
        .venv/bin/pip install PySide6-Addons pyinstaller
    fi

    echo "==> Building Lyra native binary (PyInstaller --onedir)..."
    .venv/bin/pyinstaller --noconfirm --onedir --windowed \
        --name lyra \
        --add-data "ui:ui" \
        --add-data "assets:assets" \
        --add-data "auth_webkit.py:." \
        --collect-all ytmusicapi \
        --collect-all pytubefix \
        --exclude-module numpy \
        --exclude-module scipy \
        --exclude-module pandas \
        --exclude-module matplotlib \
        --exclude-module tkinter \
        --exclude-module PySide6.Qt3DAnimation \
        --exclude-module PySide6.Qt3DCore \
        --exclude-module PySide6.Qt3DExtras \
        --exclude-module PySide6.Qt3DInput \
        --exclude-module PySide6.Qt3DLogic \
        --exclude-module PySide6.Qt3DRender \
        --exclude-module PySide6.QtBluetooth \
        --exclude-module PySide6.QtCharts \
        --exclude-module PySide6.QtDataVisualization \
        --exclude-module PySide6.QtDesigner \
        --exclude-module PySide6.QtGraphs \
        --exclude-module PySide6.QtLocation \
        --exclude-module PySide6.QtNfc \
        --exclude-module PySide6.QtPdf \
        --exclude-module PySide6.QtPdfWidgets \
        --exclude-module PySide6.QtPositioning \
        --exclude-module PySide6.QtQuick3D \
        --exclude-module PySide6.QtQuick3DAssetImport \
        --exclude-module PySide6.QtQuick3DAssetUtils \
        --exclude-module PySide6.QtQuick3DEffects \
        --exclude-module PySide6.QtQuick3DHelpers \
        --exclude-module PySide6.QtQuick3DParticles \
        --exclude-module PySide6.QtQuick3DPhysics \
        --exclude-module PySide6.QtQuick3DRuntimeRender \
        --exclude-module PySide6.QtQuick3DUtils \
        --exclude-module PySide6.QtRemoteObjects \
        --exclude-module PySide6.QtScxml \
        --exclude-module PySide6.QtSensors \
        --exclude-module PySide6.QtSerialPort \
        --exclude-module PySide6.QtSpatialAudio \
        --exclude-module PySide6.QtSql \
        --exclude-module PySide6.QtStateMachine \
        --exclude-module PySide6.QtTest \
        --exclude-module PySide6.QtTextToSpeech \
        --exclude-module PySide6.QtVirtualKeyboard \
        --exclude-module PySide6.QtWebChannel \
        --exclude-module PySide6.QtWebEngineCore \
        --exclude-module PySide6.QtWebEngineQuick \
        --exclude-module PySide6.QtWebEngineWidgets \
        --exclude-module PySide6.QtWebSockets \
        --exclude-module PySide6.QtWebView \
        main.py
fi

if [[ ! -x "${SCRIPT_DIR}/dist/lyra/lyra" ]]; then
    echo "Error: ${SCRIPT_DIR}/dist/lyra/lyra not found. Run without --skip-build." >&2
    exit 1
fi

echo "==> Installing Lyra into ${APP_DIR}..."
run_install_cmd "$APP_DIR" mkdir -p "$APP_DIR" "${PREFIX%/}/bin" "${PREFIX%/}/share/applications" "$ICON_DIR"
run_install_cmd "$APP_DIR" rm -rf "${APP_DIR:?}/"*
run_install_cmd "$APP_DIR" cp -a "${SCRIPT_DIR}/dist/lyra/." "$APP_DIR/"
run_install_cmd "$BIN_PATH" ln -sfn "${APP_DIR}/lyra" "$BIN_PATH"

# Icon installation (svg or png, whichever exists)
ICON_NAME="lyra"
if [[ -f "${SCRIPT_DIR}/assets/lyra.svg" ]]; then
    run_install_cmd "$ICON_DIR" cp -f "${SCRIPT_DIR}/assets/lyra.svg" "${ICON_DIR}/lyra.svg"
elif [[ -f "${SCRIPT_DIR}/assets/lyra.png" ]]; then
    run_install_cmd "$ICON_DIR" cp -f "${SCRIPT_DIR}/assets/lyra.png" "${ICON_DIR}/lyra.png"
fi

echo "==> Creating desktop entry at ${DESKTOP_FILE}..."
TMP_DESKTOP="$(mktemp)"
cat <<DESKTOP > "$TMP_DESKTOP"
[Desktop Entry]
Name=Lyra
Comment=Lightweight YouTube Music desktop client
Exec=${BIN_PATH}
Icon=${ICON_NAME}
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Music;Player;
StartupWMClass=lyra
DESKTOP
run_install_cmd "$DESKTOP_FILE" cp -f "$TMP_DESKTOP" "$DESKTOP_FILE"
rm -f "$TMP_DESKTOP"

refresh_desktop_caches

echo ""
echo "Lyra installed successfully!"
echo "  Binary:  ${BIN_PATH} -> ${APP_DIR}/lyra"
echo "  Desktop: ${DESKTOP_FILE}"
if [[ ":${PATH}:" != *":${PREFIX%/}/bin:"* ]]; then
    echo "Note: add ${PREFIX%/}/bin to your PATH to launch 'lyra' directly from any shell."
fi
