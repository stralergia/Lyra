# Maintainer: stralergia
pkgname=lyra-git
pkgver=1.0.2.r2.g1137b04
pkgrel=1
pkgdesc="A lightweight, native YouTube Music desktop client built with Python, Qt 6 / QML, and QtMultimedia"
arch=('any')
url="https://github.com/stralergia/Lyra"
license=('GPL-3.0-or-later')
depends=(
    'python'
    'pyside6'
    'python-dbus'
    'python-requests'
    'python-ytmusicapi'
    'python-pytubefix'
    'python-gobject'
    'webkit2gtk-4.1'
    'nodejs'
)
makedepends=('git')
provides=('lyra')
conflicts=('lyra')
source=("$pkgname::git+https://github.com/stralergia/Lyra.git")
sha256sums=('SKIP')

pkgver() {
    cd "$srcdir/$pkgname"
    git describe --long --tags --abbrev=7 2>/dev/null | sed 's/^v//;s/\([^-]*-g\)/r\1/;s/-/./g' || \
    printf "r%s.%s" "$(git rev-list --count HEAD)" "$(git rev-parse --short=7 HEAD)"
}

package() {
    cd "$srcdir/$pkgname"

    install -dm755 "$pkgdir/usr/lib/lyra"
    cp -r main.py player_qt.py auth_webkit.py theme.py discord_rpc.py mpris.py proxy.py spectrum.py ui assets "$pkgdir/usr/lib/lyra/"

    # /usr/bin/lyra launcher
    install -Dm755 /dev/stdin "$pkgdir/usr/bin/lyra" << 'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/lyra/main.py "$@"
EOF

    # Desktop entry
    install -Dm644 /dev/stdin "$pkgdir/usr/share/applications/lyra.desktop" << 'EOF'
[Desktop Entry]
Name=Lyra
Comment=Lightweight YouTube Music desktop client
Exec=/usr/bin/lyra
Icon=lyra
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Music;Player;
StartupWMClass=lyra
EOF

    install -Dm644 assets/lyra.png "$pkgdir/usr/share/icons/hicolor/256x256/apps/lyra.png"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
