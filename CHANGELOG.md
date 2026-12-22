## v1.0.6
- Added dynamic audio output device switching via `QMediaDevices` (signal + polling fallback) in `player_qt.py` so playback follows system default output changes (PipeWire/PulseAudio/Windows/macOS).

## v1.0.5
- Sharpened the Now Playing album artwork using `sourceSize`, `mipmap`, `smooth`, and high-resolution thumbnail URL mapping.
- Added flow animation and a `Shape.CurveRenderer`-based wave transition to the bottom progress bar (`waveBar`).
- Verified the appearance and scaling of playlist covers.
