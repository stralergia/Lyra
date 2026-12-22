from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QMediaDevices


class QtAudioPlayer(QObject):
    """mpv yerine yerleşik QtMultimedia (QMediaPlayer) oynatıcısı."""

    positionChanged = Signal(float)   # saniye
    durationChanged = Signal(float)   # saniye
    playbackEnded = Signal()
    playbackError = Signal(str)
    playbackReady = Signal()

    def __init__(self, parent=None, volume: int = 80):
        super().__init__(parent)
        self._audio = QAudioOutput(self)
        self._media_devices = QMediaDevices(self)
        self._media_devices.audioOutputsChanged.connect(self._sync_audio_output)
        if hasattr(self._media_devices, "defaultAudioOutputChanged"):
            self._media_devices.defaultAudioOutputChanged.connect(self._sync_audio_output)
        from PySide6.QtCore import QTimer as _QTimer
        self._audio_sync_timer = _QTimer(self)
        self._audio_sync_timer.setInterval(1000)
        self._audio_sync_timer.timeout.connect(self._sync_audio_output)
        self._audio_sync_timer.start()
        self._sync_audio_output()
        self._audio.setVolume(max(0.0, min(1.0, volume / 100.0)))

        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)

        self._repeat = False
        self._player.positionChanged.connect(lambda ms: self.positionChanged.emit(ms / 1000.0))
        self._player.durationChanged.connect(lambda ms: self.durationChanged.emit(ms / 1000.0))
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_error)

    def _on_media_status(self, status):
        if status == QMediaPlayer.MediaStatus.BufferedMedia:
            self.playbackReady.emit()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.playbackError.emit("InvalidMedia (stream expired or 403)")
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            if not self._repeat:
                self.playbackEnded.emit()

    def _on_error(self, error, error_string: str):
        if error != QMediaPlayer.Error.NoError:
            self.playbackError.emit(error_string or str(error))

    def play_url(self, url: str):
        if not url:
            self.playbackError.emit("Empty stream URL")
            return
        self._player.stop()
        self._player.setSource(QUrl(url))
        self._player.setLoops(QMediaPlayer.Loops.Infinite if self._repeat else 1)
        self._player.play()

    def stop(self):
        self._player.stop()

    def toggle_pause(self):
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def set_volume(self, volume_0_100: int):
        self._audio.setVolume(max(0.0, min(1.0, volume_0_100 / 100.0)))

    def set_repeat(self, repeat: bool):
        self._repeat = bool(repeat)
        self._player.setLoops(QMediaPlayer.Loops.Infinite if self._repeat else 1)

    def seek_absolute(self, seconds: float):
        self._player.setPosition(int(max(0.0, seconds) * 1000))

    def seek_relative(self, delta_seconds: float):
        target = self._player.position() + int(delta_seconds * 1000)
        self._player.setPosition(max(0, target))

    @property
    def position_sec(self) -> float:
        return self._player.position() / 1000.0

    @property
    def duration_sec(self) -> float:
        return self._player.duration() / 1000.0

    @property
    def is_paused(self) -> bool:
        return self._player.playbackState() != QMediaPlayer.PlaybackState.PlayingState

    @property
    def is_active(self) -> bool:
        return self._player.playbackState() in (
            QMediaPlayer.PlaybackState.PlayingState,
            QMediaPlayer.PlaybackState.PausedState,
        )


    def _sync_audio_output(self):
        default_dev = QMediaDevices.defaultAudioOutput()
        if self._audio.device() != default_dev:
            self._audio.setDevice(default_dev)
