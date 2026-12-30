## v1.8.0
- Modularized `main.py` (4,032 → 2,538 lines) by extracting 5 self-contained subsystems with zero behavior changes: `theme.py` (`ThemeBridge`), `discord_rpc.py` (`DiscordIPC`), `mpris.py` (`try_start_mpris`), `proxy.py` (2 MB chunked keep-alive `_LyraProxyHandler`), and `spectrum.py` (`AudioSpectrumCapture`).
- Updated `PKGBUILD` to package all Python modules (including `player_qt.py` and the 5 extracted modules).

## v1.7.2
- Removed unused legacy files (`ui/TintedIcon.qml`, `stream_proxy.py`, and `lyra-stream/`) that were unreferenced by the application, `install.sh`, and `PKGBUILD`, keeping the repository lean and clean.

## v1.7.1
- Consolidated all 10 duplicated `Image + Rectangle + MultiEffect` rounded-cover blocks in `ui/Main.qml` into a single `RoundedCover` component backed by 2 shared root mask textures (`sharedMaskRounded`, `sharedMaskCircle`), eliminating per-card mask FBOs (~50% GPU FBO reduction on scrolling grids/lists) and removing ~178 lines of duplicate QML.
- Gated `RoundedCover` FBO layers on `Image.Ready`, bounded `layer.textureSize` to display dimensions, and capped `Now Playing` cover decode size at `512×512` to reduce GPU VRAM usage at high UI zoom levels.

## v1.7.0
- Added real-time **PipeWire / PulseAudio Live Audio Spectrum** (`AudioSpectrumCapture`) for the **Equalizer** progress bar: low-CPU 16 kHz mono 512-point Hann FFT (`~0.16%` CPU with `numpy`, zero-dependency pure-Python radix-2 FFT fallback) across 32 logarithmic bands with fast AGC, transient beat-spike boost, and active-span band mapping.
- Automatic zero-idle lifecycle: capture (`parec --device=@DEFAULT_MONITOR@`) runs only when **Equalizer** is selected, playback is active, and the window is visible — cleanly terminating with 0% CPU when paused, minimized to tray, switched to Wave/Line, or on exit.
- Added **Settings → Playback → Live Audio Spectrum** toggle persisted in `~/.config/lyra/settings.json` (`live_spectrum`).

## v1.6.3
- Bypassed YouTube CDN open-ended HTTP Range throttling (~31 KB/s → ~6 MB/s) in `_LyraProxyHandler` by streaming bounded 2 MB upstream slices over a pooled keep-alive `requests.Session`, reducing long-track (8-hour) random seek latency from 15–20s to ~0.3–0.6s while preserving seamless mid-stream 403/expiry recovery and flat RAM usage.
- Fixed bounded `Range` requests in `_LyraProxyHandler` so completed probes no longer trigger unnecessary `mid-stream resume` fetches.
- Made `_play_track` / `_start_stream` check `_PROXY_CACHE` first for instant `0.00s` replay/switching and enabled background URL prefetching for the next track in queue.
- Added a 10-second reconnect backoff to `DiscordIPC._connect` to prevent timeout log spam when Discord is temporarily unresponsive.

## v1.6.2
- Added native QML `FastWheel` (`WheelHandler` with `target: null` and `Flickable` `parent.parent` resolution) across all vertical scrollable views so mouse wheel and Wayland/Hyprland touchpad scrolling feel fast, smooth, and responsive without clicking first.
- Added `cacheBuffer: 900` to the Home vertical `ListView` to eliminate delegate incubation warnings during fast scrolling.

## v1.6.1
- Fixed `<` / `>` Back/Forward navigation so returning to previous Search, Playlist, Artist, Album, Liked Music, or Home views restores both the search input text and actual page content (leveraging `BoundedCache` for instant reloads).
- Fixed 3 `Unable to assign [undefined] to bool` QML visibility warnings in the Artist detail view.

## v1.6.0
- Added Material 3 / Caelestia **Artist** and **Album** detail views (`open_artist`, `open_album`, `open_artist_by_name`, `open_album_by_name`, `play_list_shuffled`) with hero cards, Top Songs, horizontal Albums & Singles shelf, and full `<` / `>` navigation history support.
- Added 4 natural entry points: Search (`Artists` / `Albums`), right-click `trackContextMenu` (`Go to Artist` / `Go to Album`), clickable artist/album links in List view, and clickable artist name in Now Playing.
- Added search relevance ranking (`_rank_search_results`) so exact title/artist matches appear at the top instead of unrelated playlists or recommendations.

## v1.5.0
- Added in-list instant **Filter** (`Filter in list...` across title, artist, and album) and **Sort** controls (`Default` / `Title` / `Artist`) for **Liked Music** and opened **Playlists**.
- Added **Settings → Integrations → Discord Rich Presence** toggle and optional custom `App ID` configuration backed by `~/.config/lyra/settings.json`.

## v1.4.0
- Added full **Queue management**: `Play Next`, `Add to Queue`, remove individual queue items, `Clear` queue button, and drag-and-drop reordering in **Up Next** (`move_queue_item` with automatic current-track index tracking).
- Added Material 3 right-click **Track Context Menu** (`trackContextMenu`) across **Home**, **Liked Music**, **Playlists**, and **Search** (`Play Next`, `Add to Queue`, `Copy YouTube Music Link`, and `Remove from Playlist`).
- Unified **Audio Output** (`audioDeviceDialog`) and **New / Rename Playlist** (`playlistDialog`) popups into the Material 3 / Caelestia design language; anchored **Audio Output** cleanly above the trigger button with deterministic toggle behavior (`onAboutToHide`) and scrollable `ListView`.

## v1.3.3
- Expanded keyboard shortcuts: `M` (Mute/Unmute), `Ctrl+Left`/`Ctrl+Right` or `Shift+P`/`Shift+N` (Previous/Next track), `L` (Like/Unlike current track), and `Ctrl+K` or `/` (Focus search).
- Unified mute toggle (`win.toggleMute()`) across keyboard shortcut and bottom bar volume icon without breaking the slider binding.
- Updated Settings keyboard shortcuts list and `README.md`.

## v1.3.2
- Added a Material 3 / Caelestia-styled confirmation dialog (`deletePlaylistDialog`) before permanently deleting a playlist (`radius: 28`, modal scrim, animated open/close, theme `error` / `errorContainer` palette, pill buttons).
- Added a transient theme-aware status toast notification (`statusToast`) for user actions and errors.

## v1.3.1
- Fixed play/pause and seek UI lag by moving `DiscordIPC` socket I/O to a non-blocking coalescing background worker thread (with synchronous `clear(sync=True)` on quit) and reducing progress polling interval from `150 ms` to `60 ms`.
- Redesigned the `bars` progress style into bottom-aligned GPU **Equalizer** bars with smooth `OutQuad` height transitions and cleaner Settings labels (**Wave**, **Line**, **Equalizer**).
- Persisted `progress_style` in `~/.config/lyra/settings.json`.

## v1.3.0
- Added a theme-aware **List / Grid** segmented view switcher to the header for **Playlists**, **Liked Music**, opened **Playlists**, and **Search**.
- Persisted `playlists_view_mode` and `tracks_view_mode` in `~/.config/lyra/settings.json`.
- Added track **duration** (`duration` / `length` / `duration_seconds` fallback) and **album** columns in track List view, plus **track count** in Playlists List view.

## v1.2.0
- Added **Line** and **Bars** progress bar styles alongside the **Wave** style, and migrated **Bars** from CPU `Canvas` to GPU-accelerated `Repeater`/`Rectangle` items.
- Added 3-state repeat mode (`Off` / `All` / `One`).
- Rounded transport controls, replaced remaining back/forward `Canvas` arrows with sharp inline SVG `Image` icons, and fixed playlist list sync.
- Stopped playback and cleared Discord RPC on logout, added early EOF resume, and fixed pending seek handling.
- Fixed duplicate `ThemeBridge` custom background methods (keeping the Caelestia-style palette with `surfaceContainerLow`/`outlineVariant`), fixed `_parse_ver` pre-release ordering, removed wrong `@Slot` on `_theme_settings_path`, fixed `CACHE_DIR` override, resolved missing `self._ydl` in `_resolve_audio_url`, prevented spurious `audioOutputsChanged` emissions, and fixed MPRIS `Seeked` indentation in `seek_ratio`.
- Bounded `_PROXY_CACHE`, `_url_cache`, `_qt_failed_vids`, and `_qt_ytdlp_tried_vids` with TTL/size limits; removed broken `Pipe+Vault` fallback and dead `mpv`/`if False` code; added clean local HTTP proxy shutdown on app exit.
- Added PyInstaller excludes for unused heavy modules (`numpy`, `Qt3D*`, `QtQuick3D*`, `QtWebEngine*`, etc.) in `install.sh` and `lyra.spec`.
- Translated all Turkish comments, logs, and `auth_webkit.py` strings to English.

## v1.0.7
- Added ability to remove tracks directly from playlists via `remove_from_playlist` backend slot (`setVideoId`) and hover `✕` button in track cards.
- Set Linux process name to `lyra` via `prctl` for cleaner identification in system monitors.

## v1.0.6
- Added dynamic audio output device switching via `QMediaDevices` (signal + polling fallback) in `player_qt.py` so playback follows system default output changes (PipeWire/PulseAudio/Windows/macOS).

## v1.0.5
- Sharpened the Now Playing album artwork using `sourceSize`, `mipmap`, `smooth`, and high-resolution thumbnail URL mapping.
- Added flow animation and a `Shape.CurveRenderer`-based wave transition to the bottom progress bar (`waveBar`).
- Verified the appearance and scaling of playlist covers.
