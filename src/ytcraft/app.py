from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .database import Database
from .logging_setup import configure_logging
from .paths import AppPaths
from .settings import SettingsStore
from .theme import DARK_STYLESHEET
from .ui import MainWindow


def create_application() -> tuple[QApplication, MainWindow]:
    paths = AppPaths.discover()
    paths.ensure()
    configure_logging(paths.log_dir)
    store = SettingsStore(paths.settings)
    settings = store.load()
    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName("YTCraft")
    application.setOrganizationName("YTCraft")
    application.setStyleSheet(DARK_STYLESHEET)
    window = MainWindow(paths, settings, store, Database(paths.database))
    return application, window


def main() -> int:
    application, window = create_application()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())

