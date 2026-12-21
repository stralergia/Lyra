import hashlib
import json
import sys
import time
import os
from pathlib import Path

from PySide6.QtCore import QUrl, QTimer
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

APP_DIR = Path(__file__).parent
AUTH_PATH = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "lyra" / "browser.json"


class LoginWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lyra — Sign in to YouTube Music")
        self.resize(900, 680)

        self._cookies = {}

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.info = QLabel("  Sign in to your Google account — window will close automatically.")
        self.info.setStyleSheet("padding: 10px; background: #1e221d; color: #e2e8de; font-size: 13px;")
        layout.addWidget(self.info)

        import os, shutil
        from pathlib import Path
        prof_dir = os.path.expanduser("~/.local/share/lyra/webprofile")
        auth_path = Path.home() / ".config/lyra/session.json"
        if not auth_path.exists() and os.path.exists(prof_dir):
            shutil.rmtree(prof_dir, ignore_errors=True)
        os.makedirs(prof_dir, exist_ok=True)
        profile = QWebEngineProfile("lyra_profile", self)
        profile.setPersistentStoragePath(prof_dir)
        profile.setCachePath(prof_dir)
        profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
        self.view = QWebEngineView()
        self.view.setPage(QWebEnginePage(profile, self.view))
        store = profile.cookieStore()
        store.cookieAdded.connect(self._on_cookie_added)
        store.loadAllCookies()

        self.view.load(QUrl("https://music.youtube.com"))
        layout.addWidget(self.view, 1)

        self.save_btn = QPushButton("Waiting for sign in...")
        self.save_btn.setEnabled(False)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background: #2e342d;
                color: #7d867a;
                border: 1px solid #3c433a;
                border-radius: 10px;
                padding: 10px 18px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:enabled {
                background: #a6d189;
                color: #181c17;
                border: none;
            }
            QPushButton:enabled:hover {
                background: #b7dca0;
            }
        """)
        self.save_btn.setStyleSheet("padding: 10px; background: #4d6734; color: #eeffd7; font-weight: bold; font-size: 14px; border: none;")
        self.save_btn.clicked.connect(self._save_and_close)
        layout.addWidget(self.save_btn)

        self.setCentralWidget(central)

    def _on_cookie_added(self, cookie):
        name = bytes(cookie.name()).decode("utf-8", errors="ignore")
        if name in ("SAPISID", "__Secure-3PAPISID") and not getattr(self, "_auto_saved", False):
            self._auto_saved = True
            self.save_btn.setText("Confirm")
            self.save_btn.setEnabled(True)
            self.info.setText("  Signed in! Finishing setup...")
            self.info.setStyleSheet("padding: 10px; background: #1e2a1d; color: #a6d189; font-size: 13px; font-weight: 600;")
            QTimer.singleShot(900, self.save_btn.click)
        domain = cookie.domain()
        if "youtube.com" in domain or "google.com" in domain:
            name = cookie.name().data().decode("utf-8", errors="ignore")
            val = cookie.value().data().decode("utf-8", errors="ignore")
            self._cookies[name] = val

    def _save_and_close(self):
        sapisid = self._cookies.get("SAPISID") or self._cookies.get("__Secure-3PAPISID")
        if not sapisid:
            self.info.setText("  Not signed in yet. Please finish signing in to Google first.")
            return

        ts = str(int(time.time()))
        origin = "https://music.youtube.com"
        digest = hashlib.sha1(f"{ts} {sapisid} {origin}".encode("utf-8")).hexdigest()
        auth_header = f"SAPISIDHASH {ts}_{digest}"

        cookie_str = "; ".join(f"{k}={v}" for k, v in self._cookies.items())
        data = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Content-Type": "application/json",
            "X-Goog-AuthUser": "0",
            "x-origin": origin,
            "Origin": origin,
            "Referer": origin + "/",
            "Authorization": auth_header,
            "Cookie": cookie_str,
        }
        AUTH_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(AUTH_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        self.close()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = LoginWindow()
    win.show()
    sys.exit(app.exec())
