from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir, user_log_dir


@dataclass(frozen=True, slots=True)
class AppPaths:
    data_dir: Path
    log_dir: Path
    database: Path
    settings: Path
    updates_dir: Path

    @classmethod
    def discover(cls) -> AppPaths:
        data = Path(user_data_dir("YTCraft", appauthor=False, roaming=False))
        logs = Path(user_log_dir("YTCraft", appauthor=False))
        return cls(data, logs, data / "ytcraft.sqlite3", data / "settings.json", data / "updates")

    def ensure(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.updates_dir.mkdir(parents=True, exist_ok=True)

