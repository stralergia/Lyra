import time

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
