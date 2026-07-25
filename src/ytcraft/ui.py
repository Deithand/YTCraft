from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .database import Database
from .i18n import Translator
from .models import AppSettings, Browser, HistoryEntry, Video
from .paths import AppPaths
from .playback import PlaybackError, PlaybackService
from .settings import SettingsStore
from .tasks import BackgroundTask
from .updater import UpdateInfo, UpdateService
from .youtube import MediaInfo, YouTubeService


def format_time(milliseconds: int) -> str:
    seconds = max(0, milliseconds // 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


class VideoList(QListWidget):
    video_activated = Signal(object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.itemDoubleClicked.connect(self._activate)

    def set_videos(self, videos: list[Video]) -> None:
        self.clear()
        for video in videos:
            duration = f" · {format_time(video.duration * 1000)}" if video.duration else ""
            channel = f"\n{video.channel}" if video.channel else ""
            item = QListWidgetItem(f"{video.title}{duration}{channel}")
            item.setData(Qt.ItemDataRole.UserRole, video)
            item.setSizeHint(item.sizeHint().expandedTo(QSize(0, 58)))
            self.addItem(item)

    def current_video(self) -> Video | None:
        item = self.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _activate(self, item: QListWidgetItem) -> None:
        self.video_activated.emit(item.data(Qt.ItemDataRole.UserRole))


class Page(QWidget):
    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("title")
        self.layout.addWidget(heading)


class HomePage(Page):
    def __init__(self, tr: Translator, database: Database):
        super().__init__(tr("welcome"))
        self.tr = tr
        self.database = database
        self.videos = VideoList()
        self.layout.addWidget(QLabel(tr("recent")))
        self.layout.addWidget(self.videos)
        self.refresh()

    def refresh(self) -> None:
        self.videos.set_videos([entry.video for entry in self.database.history(15)])


class SearchPage(Page):
    search_requested = Signal(str)

    def __init__(self, tr: Translator):
        super().__init__(tr("search"))
        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText(tr("search_placeholder"))
        self.button = QPushButton(tr("search_action"))
        self.button.setObjectName("accent")
        row.addWidget(self.query, 1)
        row.addWidget(self.button)
        self.layout.addLayout(row)
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.results = VideoList()
        self.layout.addWidget(self.status)
        self.layout.addWidget(self.results, 1)
        self.button.clicked.connect(self.submit)
        self.query.returnPressed.connect(self.submit)

    def submit(self) -> None:
        query = self.query.text().strip()
        if query:
            self.set_busy(True)
            self.search_requested.emit(query)

    def set_busy(self, busy: bool) -> None:
        self.button.setEnabled(not busy)
        self.status.setText("Загрузка…" if busy else "")


class LibraryPage(Page):
    delete_requested = Signal(object)
    clear_requested = Signal()

    def __init__(self, title: str, tr: Translator, allow_clear: bool = False):
        super().__init__(title)
        self.list = VideoList()
        self.layout.addWidget(self.list, 1)
        controls = QHBoxLayout()
        self.delete_button = QPushButton(tr("remove"))
        controls.addWidget(self.delete_button)
        if allow_clear:
            self.clear_button = QPushButton(tr("clear"))
            controls.addWidget(self.clear_button)
            self.clear_button.clicked.connect(self.clear_requested)
        controls.addStretch()
        self.layout.addLayout(controls)
        self.delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self.list.current_video())
        )


class PlaylistsPage(Page):
    playlist_selected = Signal(int)
    import_requested = Signal(str)

    def __init__(self, tr: Translator, database: Database):
        super().__init__(tr("playlists"))
        self.tr = tr
        self.database = database
        body = QHBoxLayout()
        self.playlists = QListWidget()
        self.items = VideoList()
        body.addWidget(self.playlists, 1)
        body.addWidget(self.items, 2)
        self.layout.addLayout(body, 1)
        row = QHBoxLayout()
        new_button = QPushButton(tr("new_playlist"))
        rename_button = QPushButton("Переименовать")
        delete_button = QPushButton(tr("remove"))
        import_button = QPushButton(tr("import_playlist"))
        remove_item_button = QPushButton("Убрать видео")
        up_button = QPushButton("↑")
        down_button = QPushButton("↓")
        for button in (
            new_button,
            rename_button,
            delete_button,
            import_button,
            remove_item_button,
            up_button,
            down_button,
        ):
            row.addWidget(button)
        row.addStretch()
        self.layout.addLayout(row)
        new_button.clicked.connect(self.create)
        rename_button.clicked.connect(self.rename)
        delete_button.clicked.connect(self.delete)
        import_button.clicked.connect(self.import_playlist)
        remove_item_button.clicked.connect(self.remove_item)
        up_button.clicked.connect(lambda: self.move_item(-1))
        down_button.clicked.connect(lambda: self.move_item(1))
        self.playlists.currentItemChanged.connect(self.show_items)
        self.refresh()

    def refresh(self) -> None:
        selected = self.current_id()
        self.playlists.clear()
        for playlist in self.database.playlists():
            item = QListWidgetItem(playlist.name)
            item.setData(Qt.ItemDataRole.UserRole, playlist.id)
            self.playlists.addItem(item)
            if playlist.id == selected:
                self.playlists.setCurrentItem(item)

    def current_id(self) -> int | None:
        item = self.playlists.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def create(self) -> None:
        name, ok = QInputDialog.getText(self, "YTCraft", "Название плейлиста")
        if ok and name.strip():
            self.database.create_playlist(name)
            self.refresh()

    def rename(self) -> None:
        playlist_id = self.current_id()
        item = self.playlists.currentItem()
        if playlist_id is None or item is None:
            return
        name, ok = QInputDialog.getText(self, "YTCraft", "Новое название", text=item.text())
        if ok and name.strip():
            self.database.rename_playlist(playlist_id, name)
            self.refresh()

    def delete(self) -> None:
        playlist_id = self.current_id()
        if playlist_id is not None:
            self.database.delete_playlist(playlist_id)
            self.items.clear()
            self.refresh()

    def import_playlist(self) -> None:
        url, ok = QInputDialog.getText(self, "YTCraft", "Ссылка на YouTube-плейлист")
        if ok and url.strip():
            self.import_requested.emit(url.strip())

    def show_items(self) -> None:
        playlist_id = self.current_id()
        self.items.set_videos(
            [item.video for item in self.database.playlist_items(playlist_id)]
            if playlist_id is not None
            else []
        )

    def remove_item(self) -> None:
        playlist_id = self.current_id()
        video = self.items.current_video()
        if playlist_id is not None and video:
            self.database.remove_playlist_item(playlist_id, video.id)
            self.show_items()

    def move_item(self, offset: int) -> None:
        playlist_id = self.current_id()
        video = self.items.current_video()
        if playlist_id is not None and video:
            self.database.move_playlist_item(playlist_id, video.id, offset)
            self.show_items()


class SettingsDialog(QDialog):
    def __init__(
        self,
        settings: AppSettings,
        store: SettingsStore,
        paths: AppPaths,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.settings = settings
        self.store = store
        self.paths = paths
        self.setWindowTitle("YTCraft Settings")
        self.resize(460, 330)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.language = QComboBox()
        self.language.addItem("Русский", "ru")
        self.language.addItem("English", "en")
        self.language.setCurrentIndex(max(0, self.language.findData(settings.language)))
        self.history = QCheckBox()
        self.history.setChecked(settings.history_enabled)
        self.cookies = QCheckBox()
        self.cookies.setChecked(settings.cookies_enabled)
        self.browser = QComboBox()
        for browser in (Browser.CHROME, Browser.EDGE, Browser.FIREFOX):
            self.browser.addItem(browser.value.title(), browser)
        self.browser.setCurrentIndex(max(0, self.browser.findData(settings.cookie_browser)))
        self.updates = QCheckBox()
        self.updates.setChecked(settings.update_checks)
        self.quality = QComboBox()
        self.quality.addItems(["Auto", "1080p", "720p", "480p", "360p"])
        self.quality.setCurrentText(settings.default_quality)
        form.addRow("Язык / Language", self.language)
        form.addRow("Качество по умолчанию", self.quality)
        form.addRow("Сохранять историю", self.history)
        form.addRow("Использовать cookies браузера", self.cookies)
        form.addRow("Браузер", self.browser)
        form.addRow("Проверять обновления", self.updates)
        layout.addLayout(form)
        logs = QPushButton("Открыть папку логов")
        logs.clicked.connect(lambda: os.startfile(self.paths.log_dir))
        layout.addWidget(logs)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self) -> None:
        self.settings.language = self.language.currentData()
        self.settings.default_quality = self.quality.currentText()
        self.settings.history_enabled = self.history.isChecked()
        self.settings.cookies_enabled = self.cookies.isChecked()
        self.settings.cookie_browser = self.browser.currentData()
        self.settings.update_checks = self.updates.isChecked()
        self.store.save(self.settings)
        self.accept()


class PlayerPage(Page):
    favorite_requested = Signal()
    playlist_requested = Signal()

    def __init__(self, tr: Translator):
        super().__init__("YTCraft")
        self.video_host = QFrame()
        self.video_host.setStyleSheet("background:#000;")
        self.video_host.setMinimumHeight(320)
        self.layout.addWidget(self.video_host, 1)
        self.now_playing = QLabel("")
        self.layout.addWidget(self.now_playing)
        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setRange(0, 0)
        self.layout.addWidget(self.progress)
        controls = QHBoxLayout()
        self.play = QPushButton("▶")
        self.stop = QPushButton("■")
        self.time = QLabel("0:00 / 0:00")
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.setMaximumWidth(120)
        self.speed = QComboBox()
        self.speed.addItems(["0.5x", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x"])
        self.speed.setCurrentText("1.0x")
        self.quality = QComboBox()
        self.quality.addItem("Auto")
        self.subtitles = QComboBox()
        self.subtitles.addItem("Off", None)
        self.favorite = QPushButton("♡")
        self.add_playlist = QPushButton("+ Playlist")
        self.fullscreen = QPushButton("⛶")
        for widget in (
            self.play,
            self.stop,
            self.time,
            self.volume,
            self.speed,
            self.quality,
            self.subtitles,
            self.favorite,
            self.add_playlist,
            self.fullscreen,
        ):
            controls.addWidget(widget)
        self.layout.addLayout(controls)
        self.favorite.clicked.connect(self.favorite_requested)
        self.add_playlist.clicked.connect(self.playlist_requested)

    def populate(self, info: MediaInfo, favorite: bool) -> None:
        self.now_playing.setText(f"{info.video.title} — {info.video.channel}")
        self.quality.clear()
        self.quality.addItem("Auto")
        for stream in info.streams:
            if stream.quality != "Auto":
                self.quality.addItem(stream.quality)
        self.subtitles.clear()
        self.subtitles.addItem("Off", None)
        for subtitle in info.subtitles:
            self.subtitles.addItem(subtitle.name, subtitle)
        self.favorite.setText("♥" if favorite else "♡")


class MainWindow(QMainWindow):
    def __init__(
        self,
        paths: AppPaths,
        settings: AppSettings,
        store: SettingsStore,
        database: Database,
    ):
        super().__init__()
        self.paths = paths
        self.settings = settings
        self.store = store
        self.database = database
        self.tr = Translator(settings.language)
        self.youtube = YouTubeService(settings)
        self.thread_pool = QThreadPool.globalInstance()
        self.current_video: Video | None = None
        self.current_info: MediaInfo | None = None
        self._last_history_save = 0
        self.setWindowTitle(f"YTCraft {__version__}")
        self.resize(1180, 760)
        self._build_ui()
        self._build_shortcuts()
        try:
            self.playback = PlaybackService(self)
        except PlaybackError:
            QMessageBox.critical(self, self.tr("error"), self.tr("no_vlc"))
            raise
        self.playback.state_changed.connect(self._playback_state)
        self.playback.ended.connect(self._save_history)
        self.playback.error.connect(self._show_error)
        QTimer.singleShot(0, lambda: self.playback.bind_window(int(self.player.video_host.winId())))
        if settings.update_checks:
            QTimer.singleShot(2500, self._check_updates_if_due)

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        side_layout = QVBoxLayout(sidebar)
        brand = QLabel("YTCRAFT")
        brand.setObjectName("title")
        side_layout.addWidget(brand)
        self.stack = QStackedWidget()
        self.home = HomePage(self.tr, self.database)
        self.search = SearchPage(self.tr)
        self.player = PlayerPage(self.tr)
        self.history = LibraryPage(self.tr("history"), self.tr, allow_clear=True)
        self.favorites = LibraryPage(self.tr("favorites"), self.tr)
        self.playlists = PlaylistsPage(self.tr, self.database)
        self.pages = [
            ("⌂", self.tr("home"), self.home),
            ("⌕", self.tr("search"), self.search),
            ("▶", "Player", self.player),
            ("◷", self.tr("history"), self.history),
            ("♥", self.tr("favorites"), self.favorites),
            ("☷", self.tr("playlists"), self.playlists),
        ]
        for icon, title, page in self.pages:
            button = QPushButton(f"{icon}  {title}")
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, p=page: self.show_page(p))
            side_layout.addWidget(button)
            self.stack.addWidget(page)
        side_layout.addStretch()
        settings_button = QPushButton(f"⚙  {self.tr('settings')}")
        settings_button.clicked.connect(self.open_settings)
        side_layout.addWidget(settings_button)
        sidebar.setFixedWidth(210)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.search.search_requested.connect(self._search)
        for listing in (
            self.home.videos,
            self.search.results,
            self.history.list,
            self.favorites.list,
            self.playlists.items,
        ):
            listing.video_activated.connect(self.open_video)
        self.history.delete_requested.connect(self._delete_history)
        self.history.clear_requested.connect(self._clear_history)
        self.favorites.delete_requested.connect(self._remove_favorite)
        self.playlists.import_requested.connect(self._import_playlist)
        self.player.play.clicked.connect(lambda: self.playback.toggle())
        self.player.stop.clicked.connect(lambda: self.playback.stop())
        self.player.progress.sliderMoved.connect(lambda value: self.playback.seek(value))
        self.player.volume.valueChanged.connect(lambda value: self.playback.set_volume(value))
        self.player.speed.currentTextChanged.connect(
            lambda text: self.playback.set_rate(float(text.rstrip("x")))
        )
        self.player.quality.currentTextChanged.connect(self._change_quality)
        self.player.subtitles.currentIndexChanged.connect(
            lambda index: self.playback.set_subtitle(self.player.subtitles.itemData(index))
        )
        self.player.favorite_requested.connect(self._toggle_favorite)
        self.player.playlist_requested.connect(self._add_current_to_playlist)
        self.player.fullscreen.clicked.connect(self._toggle_fullscreen)
        self._refresh_library()

    def _build_shortcuts(self) -> None:
        bindings = [
            ("Space", lambda: self.playback.toggle()),
            ("F", self._toggle_fullscreen),
            ("Ctrl+L", lambda: (self.show_page(self.search), self.search.query.setFocus())),
            ("Left", lambda: self.playback.seek(self.playback.state.position_ms - 5000)),
            ("Right", lambda: self.playback.seek(self.playback.state.position_ms + 5000)),
        ]
        for sequence, callback in bindings:
            action = QAction(self)
            action.setShortcut(QKeySequence(sequence))
            action.triggered.connect(callback)
            self.addAction(action)

    def show_page(self, page: QWidget) -> None:
        self.stack.setCurrentWidget(page)
        if page is self.home:
            self.home.refresh()
        elif page in (self.history, self.favorites):
            self._refresh_library()

    def run_task(self, operation, success, *args) -> None:
        task = BackgroundTask(operation, *args)
        task.signals.succeeded.connect(success)
        task.signals.failed.connect(self._show_error)
        self.thread_pool.start(task)

    def _search(self, query: str) -> None:
        self.run_task(self.youtube.search, self._search_done, query)

    def _search_done(self, videos: list[Video]) -> None:
        self.search.set_busy(False)
        self.search.results.set_videos(videos)
        if not videos:
            self.search.status.setText(self.tr("empty"))

    def open_video(self, video: Video) -> None:
        self.current_video = video
        self.show_page(self.player)
        self.player.now_playing.setText(self.tr("loading"))
        self.run_task(self.youtube.media_info, self._media_ready, video.url)

    def _media_ready(self, info: MediaInfo) -> None:
        self.current_info = info
        self.current_video = info.video
        self.player.populate(info, self.database.is_favorite(info.video.id))
        resume = self.database.resume_position(info.video.id)
        self.playback.bind_window(int(self.player.video_host.winId()))
        self.playback.set_volume(self.settings.default_volume)
        self.playback.load(info, resume, self.settings.default_quality)

    def _change_quality(self, quality: str) -> None:
        if self.current_info and quality:
            self.playback.set_quality(quality)

    def _playback_state(self, state) -> None:
        self.player.play.setText("⏸" if state.playing else "▶")
        self.player.progress.blockSignals(True)
        self.player.progress.setRange(0, max(0, state.duration_ms))
        self.player.progress.setValue(max(0, state.position_ms))
        self.player.progress.blockSignals(False)
        self.player.time.setText(
            f"{format_time(state.position_ms)} / {format_time(state.duration_ms)}"
        )
        if (
            self.settings.history_enabled
            and state.position_ms - self._last_history_save >= 15_000
        ):
            self._save_history()
            self._last_history_save = state.position_ms

    def _save_history(self) -> None:
        if not self.current_video or not self.settings.history_enabled:
            return
        state = self.playback.state
        self.database.save_history(
            HistoryEntry(
                self.current_video,
                state.position_ms,
                state.duration_ms,
                datetime.now(UTC).isoformat(),
            )
        )

    def _refresh_library(self) -> None:
        self.history.list.set_videos([entry.video for entry in self.database.history()])
        self.favorites.list.set_videos([entry.video for entry in self.database.favorites()])
        self.home.refresh()
        self.playlists.refresh()

    def _delete_history(self, video: Video | None) -> None:
        if video:
            self.database.delete_history(video.id)
            self._refresh_library()

    def _clear_history(self) -> None:
        if QMessageBox.question(self, "YTCraft", "Очистить всю историю?") == QMessageBox.Yes:
            self.database.clear_history()
            self._refresh_library()

    def _toggle_favorite(self) -> None:
        if not self.current_video:
            return
        enabled = not self.database.is_favorite(self.current_video.id)
        self.database.set_favorite(self.current_video, enabled)
        self.player.favorite.setText("♥" if enabled else "♡")
        self._refresh_library()

    def _remove_favorite(self, video: Video | None) -> None:
        if video:
            self.database.set_favorite(video, False)
            self._refresh_library()

    def _import_playlist(self, url: str) -> None:
        def complete(result: tuple[str, list[Video]]) -> None:
            name, videos = result
            playlist = self.database.create_playlist(name)
            self.database.replace_playlist_items(playlist.id, videos)
            self.playlists.refresh()
            QMessageBox.information(self, "YTCraft", f"Импортировано видео: {len(videos)}")

        self.run_task(self.youtube.import_playlist, complete, url)

    def _add_current_to_playlist(self) -> None:
        if not self.current_video:
            return
        playlists = self.database.playlists()
        if not playlists:
            name, ok = QInputDialog.getText(self, "YTCraft", "Название нового плейлиста")
            if not ok or not name.strip():
                return
            playlist = self.database.create_playlist(name)
        else:
            names = [playlist.name for playlist in playlists]
            selected, ok = QInputDialog.getItem(
                self, "YTCraft", "Добавить в плейлист", names, editable=False
            )
            if not ok:
                return
            playlist = playlists[names.index(selected)]
        self.database.add_playlist_item(playlist.id, self.current_video)
        self.playlists.refresh()

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def open_settings(self) -> None:
        previous_language = self.settings.language
        dialog = SettingsDialog(self.settings, self.store, self.paths, self)
        if dialog.exec() and previous_language != self.settings.language:
            QMessageBox.information(
                self, "YTCraft", "Язык будет полностью применён после перезапуска."
            )

    def _check_updates_if_due(self) -> None:
        if self.settings.last_update_check:
            try:
                previous = datetime.fromisoformat(self.settings.last_update_check)
                elapsed = datetime.now(UTC) - previous
                if elapsed.total_seconds() < self.settings.update_interval_hours * 3600:
                    return
            except ValueError:
                pass
        service = UpdateService(__version__, self.paths.updates_dir)
        self.run_task(service.check, lambda info: self._update_check_done(service, info))

    def _update_check_done(
        self, service: UpdateService, info: UpdateInfo | None
    ) -> None:
        self.settings.last_update_check = datetime.now(UTC).isoformat()
        self.store.save(self.settings)
        self._offer_update(service, info)

    def _offer_update(self, service: UpdateService, info: UpdateInfo | None) -> None:
        if not info:
            return
        answer = QMessageBox.question(
            self,
            "YTCraft Update",
            f"Доступна версия {info.version}. Скачать проверенный установщик?",
        )
        if answer == QMessageBox.Yes:
            self.run_task(service.download, self._launch_update, info)

    def _launch_update(self, installer: Path) -> None:
        if QMessageBox.question(
            self, "YTCraft Update", "Запустить установщик обновления?"
        ) == QMessageBox.Yes:
            subprocess.Popen([str(installer)])

    def _show_error(self, message: str) -> None:
        self.search.set_busy(False)
        QMessageBox.warning(self, self.tr("error"), message)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_history()
        self.thread_pool.waitForDone(3000)
        self.playback.close()
        event.accept()
