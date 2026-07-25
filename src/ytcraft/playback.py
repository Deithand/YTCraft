from __future__ import annotations

import os

from PySide6.QtCore import QObject, QTimer, Signal

from .models import PlaybackState
from .youtube import MediaInfo, Stream, Subtitle


class PlaybackError(RuntimeError):
    pass


class PlaybackService(QObject):
    state_changed = Signal(object)
    ended = Signal()
    error = Signal(str)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        try:
            import vlc

            self.vlc = vlc
            self.instance = vlc.Instance("--no-video-title-show", "--quiet")
            self.player = self.instance.media_player_new()
        except Exception as exc:
            raise PlaybackError("libVLC initialization failed") from exc
        self.info: MediaInfo | None = None
        self.current_stream: Stream | None = None
        self.state = PlaybackState()
        self._resume_at = 0
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._poll)
        self.timer.start()

    def bind_window(self, window_id: int) -> None:
        if os.name == "nt":
            self.player.set_hwnd(window_id)
        else:
            self.player.set_xwindow(window_id)

    def load(self, info: MediaInfo, resume_at: int = 0, quality: str = "Auto") -> None:
        self.info = info
        self._resume_at = max(0, resume_at)
        stream = self._select_stream(quality)
        self._play_stream(stream, self._resume_at)

    def _select_stream(self, quality: str) -> Stream:
        if not self.info:
            raise PlaybackError("No media loaded")
        if quality == "Auto":
            return self.info.streams[0]
        return next(
            (stream for stream in self.info.streams if stream.quality == quality),
            self.info.streams[0],
        )

    def _play_stream(self, stream: Stream, position_ms: int) -> None:
        self.current_stream = stream
        media = self.instance.media_new(stream.url)
        self.player.set_media(media)
        self.player.play()
        self.state.video_id = self.info.video.id if self.info else ""
        self.state.playing = True
        if position_ms:
            QTimer.singleShot(700, lambda: self.player.set_time(position_ms))

    def set_quality(self, quality: str) -> None:
        if not self.info:
            return
        position = max(0, self.player.get_time())
        self._play_stream(self._select_stream(quality), position)

    def set_subtitle(self, subtitle: Subtitle | None) -> None:
        if subtitle is None:
            self.player.video_set_spu(-1)
        else:
            self.player.add_slave(self.vlc.MediaSlaveType.subtitle, subtitle.url, True)

    def toggle(self) -> None:
        if not self.info:
            return
        if self.player.is_playing():
            self.player.pause()
            self.state.playing = False
        else:
            self.player.play()
            self.state.playing = True
        self.state_changed.emit(self.state)

    def stop(self) -> None:
        self.player.stop()
        self.state.playing = False
        self.state.position_ms = 0
        self.state_changed.emit(self.state)

    def seek(self, position_ms: int) -> None:
        self.player.set_time(max(0, position_ms))

    def set_volume(self, volume: int) -> None:
        self.state.volume = max(0, min(100, volume))
        self.player.audio_set_volume(self.state.volume)

    def set_muted(self, muted: bool) -> None:
        self.player.audio_set_mute(muted)

    def set_rate(self, rate: float) -> None:
        self.state.rate = rate
        self.player.set_rate(rate)

    def _poll(self) -> None:
        if not self.info:
            return
        self.state.position_ms = max(0, self.player.get_time())
        self.state.duration_ms = max(0, self.player.get_length())
        self.state.playing = bool(self.player.is_playing())
        self.state_changed.emit(self.state)
        current_state = self.player.get_state()
        if current_state == self.vlc.State.Ended:
            self.ended.emit()
        elif current_state == self.vlc.State.Error:
            self.error.emit("VLC playback error")

    def close(self) -> None:
        self.timer.stop()
        self.player.stop()
        self.player.release()
        self.instance.release()
