from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import yt_dlp

from .models import AppSettings, Video

LOGGER = logging.getLogger(__name__)


class YouTubeError(RuntimeError):
    pass


@dataclass(slots=True)
class Stream:
    url: str
    quality: str
    height: int


@dataclass(slots=True)
class Subtitle:
    language: str
    name: str
    url: str
    automatic: bool = False


@dataclass(slots=True)
class MediaInfo:
    video: Video
    streams: list[Stream]
    subtitles: list[Subtitle]


class YouTubeService:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def _options(self, *, flat: bool = False) -> dict[str, Any]:
        options: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": flat,
            "noplaylist": False,
            "socket_timeout": 20,
        }
        if self.settings.cookies_enabled and self.settings.cookie_browser.value != "none":
            options["cookiesfrombrowser"] = (self.settings.cookie_browser.value,)
        return options

    def _extract(self, target: str, *, flat: bool = False) -> dict[str, Any]:
        try:
            with yt_dlp.YoutubeDL(self._options(flat=flat)) as downloader:
                return downloader.extract_info(target, download=False)
        except Exception as exc:
            LOGGER.warning("YouTube operation failed: %s", type(exc).__name__)
            raise YouTubeError(self._friendly_error(str(exc))) from exc

    @staticmethod
    def _friendly_error(message: str) -> str:
        lowered = message.lower()
        if "sign in" in lowered or "cookies" in lowered or "age" in lowered:
            return "Видео требует входа. Включите cookies браузера в настройках."
        if "private" in lowered:
            return "Это приватное видео."
        if "not available" in lowered or "unavailable" in lowered:
            return "Видео недоступно или заблокировано в вашем регионе."
        if "removed" in lowered:
            return "Видео было удалено."
        return "Не удалось получить данные YouTube. Проверьте сеть и обновите YTCraft."

    def search(self, query: str, limit: int = 20) -> list[Video]:
        query = query.strip()
        if not query:
            return []
        if query.startswith(("http://", "https://")):
            info = self._extract(query, flat=True)
            if info.get("_type") in {"playlist", "multi_video"}:
                return [Video.from_ydl(item) for item in info.get("entries") or [] if item]
            return [Video.from_ydl(info)]
        info = self._extract(f"ytsearch{limit}:{query}", flat=True)
        return [Video.from_ydl(item) for item in info.get("entries") or [] if item]

    def media_info(self, url: str) -> MediaInfo:
        info = self._extract(url)
        video = Video.from_ydl(info)
        streams_by_height: dict[int, Stream] = {}
        for item in info.get("formats") or []:
            stream_url = item.get("url")
            height = int(item.get("height") or 0)
            if not stream_url or item.get("vcodec") == "none" or item.get("acodec") == "none":
                continue
            current = streams_by_height.get(height)
            if current is None or (item.get("tbr") or 0) > 0:
                streams_by_height[height] = Stream(
                    str(stream_url), "Auto" if not height else f"{height}p", height
                )
        streams = sorted(streams_by_height.values(), key=lambda value: value.height, reverse=True)
        if not streams and info.get("url"):
            streams = [Stream(str(info["url"]), "Auto", int(info.get("height") or 0))]
        subtitles: list[Subtitle] = []
        for automatic, collection in (
            (False, info.get("subtitles") or {}),
            (True, info.get("automatic_captions") or {}),
        ):
            for language, tracks in collection.items():
                preferred = next(
                    (track for track in tracks if track.get("ext") in {"vtt", "srt"}),
                    tracks[0] if tracks else None,
                )
                if preferred and preferred.get("url"):
                    name = f"{language}{' (auto)' if automatic else ''}"
                    subtitles.append(Subtitle(language, name, str(preferred["url"]), automatic))
        if not streams:
            raise YouTubeError("Для видео не найден совместимый поток.")
        return MediaInfo(video, streams, subtitles)

    def import_playlist(self, url: str) -> tuple[str, list[Video]]:
        info = self._extract(url, flat=True)
        entries = [Video.from_ydl(item) for item in info.get("entries") or [] if item]
        if not entries:
            raise YouTubeError("По ссылке не найден публичный плейлист.")
        return str(info.get("title") or "YouTube playlist"), entries

