import os
import sys
import json
from pathlib import Path
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, WebKit2, GLib


def build_browser_json(cookie_dict: dict[str, str]) -> dict:
    import hashlib, time
    cookie_header = "; ".join(f"{k}={v}" for k, v in cookie_dict.items())
    sapisid = cookie_dict.get("SAPISID") or cookie_dict.get("__Secure-3PAPISID") or ""
    ts = str(int(time.time()))
    origin = "https://music.youtube.com"
    auth = f"SAPISIDHASH {ts}_{hashlib.sha1(f'{ts} {sapisid} {origin}'.encode()).hexdigest()}"
    return {
        "authorization": auth,
        "origin": origin,
        "user-agent": "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0",
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.5",
        "content-type": "application/json",
        "x-goog-authuser": "0",
        "x-origin": "https://music.youtube.com",
        "cookie": cookie_header,
    }


class WebKitAuthDialog:
    def __init__(self, login_url: str, target_domain: str, required_keys: list[str], out_path: str | None = None):
        self.login_url = login_url
        self.target_domain = target_domain.removeprefix("https://").removeprefix("http://").strip("/")
        self.required_keys = set(required_keys)
        self.out_path = Path(out_path) if out_path else None
        self.result_cookies: dict[str, str] = {}
        self._saved = False

        self.window = Gtk.Window(title="Lyra — Oturum Aç")
        self.window.set_default_size(460, 680)
        self.window.set_position(Gtk.WindowPosition.CENTER)

        self.context = WebKit2.WebContext.new_ephemeral()
        self.cookie_manager = self.context.get_cookie_manager()
        self.cookie_manager.connect("changed", self._on_cookie_changed)

        self.webview = WebKit2.WebView.new_with_context(self.context)
        self.window.add(self.webview)
        self.window.connect("destroy", lambda _: Gtk.main_quit())

    def _on_cookie_changed(self, cookie_manager):
        if self._saved:
            return
        uri = f"https://{self.target_domain}"
        cookie_manager.get_cookies(uri, None, self._on_cookies_ready)

    def _on_cookies_ready(self, cookie_manager, res):
        if self._saved:
            return
        try:
            cookies = cookie_manager.get_cookies_finish(res)
        except GLib.Error:
            return

        cookie_dict = {c.get_name(): c.get_value() for c in cookies}

        if self.required_keys and self.required_keys.issubset(cookie_dict.keys()):
            self._saved = True
            self.result_cookies = cookie_dict
            if self.out_path:
                self.out_path.parent.mkdir(parents=True, exist_ok=True)
                self.out_path.write_text(
                    json.dumps(build_browser_json(cookie_dict), indent=2),
                    encoding="utf-8",
                )
            self.window.close()

    def run(self):
        self.webview.load_uri(self.login_url)
        self.window.show_all()
        Gtk.main()
        if not self.out_path:
            print(json.dumps(self.result_cookies), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Kullanım: python auth_webkit.py <login_url> <target_domain> [cookie1,cookie2] [out_json_path]", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]
    domain = sys.argv[2]
    keys = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else []
    out_file = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else None

    dialog = WebKitAuthDialog(url, domain, keys, out_file)
    dialog.run()
