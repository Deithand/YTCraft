from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class Browser(StrEnum):
    NONE = "none"
    CHROME = "chrome"
    EDGE = "edge"
    FIREFOX = "firefox"


@dataclass(slots=True)
class Video:
    id: str
    title: str
    url: str
    channel: str = ""
    duration: int = 0
    thumbnail: str = ""
    description: str = ""

    @classmethod
    def from_ydl(cls, item: dict[str, Any]) -> Video:
        video_id = str(item.get("id") or "")
        url = str(item.get("webpage_url") or item.get("url") or "")
        if video_id and not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={video_id}"
        return cls(
            id=video_id,
            title=str(item.get("title") or "Untitled"),
            url=url,
            channel=str(item.get("channel") or item.get("uploader") or ""),
            duration=int(item.get("duration") or 0),
            thumbnail=str(item.get("thumbnail") or ""),
            description=str(item.get("description") or ""),
        )


@dataclass(slots=True)
class PlaybackState:
    video_id: str = ""
    position_ms: int = 0
    duration_ms: int = 0
    playing: bool = False
    volume: int = 80
    rate: float = 1.0


@dataclass(slots=True)
class HistoryEntry:
    video: Video
    position_ms: int
    duration_ms: int
    watched_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass(slots=True)
class Favorite:
    video: Video
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass(slots=True)
class Playlist:
    id: int | None
    name: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass(slots=True)
class PlaylistItem:
    playlist_id: int
    video: Video
    position: int


@dataclass(slots=True)
class AppSettings:
    language: str = "ru"
    theme: str = "dark"
    default_quality: str = "Auto"
    default_volume: int = 80
    history_enabled: bool = True
    cookies_enabled: bool = False
    cookie_browser: Browser = Browser.NONE
    update_checks: bool = True
    update_interval_hours: int = 24
    last_update_check: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["cookie_browser"] = self.cookie_browser.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        allowed = cls.__dataclass_fields__.keys()
        values = {key: value for key, value in data.items() if key in allowed}
        try:
            values["cookie_browser"] = Browser(values.get("cookie_browser", Browser.NONE))
        except ValueError:
            values["cookie_browser"] = Browser.NONE
        return cls(**values)
