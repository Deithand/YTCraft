from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .models import Favorite, HistoryEntry, Playlist, PlaylistItem, Video

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT '',
    duration INTEGER NOT NULL DEFAULT 0,
    thumbnail TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS history (
    video_id TEXT PRIMARY KEY REFERENCES videos(id) ON DELETE CASCADE,
    position_ms INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    watched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS favorites (
    video_id TEXT PRIMARY KEY REFERENCES videos(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playlist_items (
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    video_id TEXT NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    PRIMARY KEY (playlist_id, video_id)
);
CREATE INDEX IF NOT EXISTS history_watched_idx ON history(watched_at DESC);
CREATE INDEX IF NOT EXISTS playlist_position_idx
    ON playlist_items(playlist_id, position);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        try:
            with self.connect() as connection:
                connection.executescript(SCHEMA)
        except sqlite3.DatabaseError:
            backup = self.path.with_suffix(".corrupt")
            if backup.exists():
                backup.unlink()
            self.path.replace(backup)
            with self.connect() as connection:
                connection.executescript(SCHEMA)

    @staticmethod
    def _video(row: sqlite3.Row) -> Video:
        return Video(
            id=row["id"],
            title=row["title"],
            url=row["url"],
            channel=row["channel"],
            duration=row["duration"],
            thumbnail=row["thumbnail"],
            description=row["description"],
        )

    def upsert_video(self, connection: sqlite3.Connection, video: Video) -> None:
        connection.execute(
            """
            INSERT INTO videos(id,title,url,channel,duration,thumbnail,description)
            VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
              title=excluded.title,url=excluded.url,channel=excluded.channel,
              duration=excluded.duration,thumbnail=excluded.thumbnail,
              description=excluded.description
            """,
            (
                video.id,
                video.title,
                video.url,
                video.channel,
                video.duration,
                video.thumbnail,
                video.description,
            ),
        )

    def save_history(self, entry: HistoryEntry) -> None:
        with self.connect() as connection:
            self.upsert_video(connection, entry.video)
            connection.execute(
                """
                INSERT INTO history(video_id,position_ms,duration_ms,watched_at)
                VALUES(?,?,?,?)
                ON CONFLICT(video_id) DO UPDATE SET
                  position_ms=excluded.position_ms,
                  duration_ms=excluded.duration_ms,
                  watched_at=excluded.watched_at
                """,
                (entry.video.id, entry.position_ms, entry.duration_ms, entry.watched_at),
            )

    def history(self, limit: int = 100) -> list[HistoryEntry]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT v.*,h.position_ms,h.duration_ms,h.watched_at
                FROM history h JOIN videos v ON v.id=h.video_id
                ORDER BY h.watched_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            HistoryEntry(
                self._video(row), row["position_ms"], row["duration_ms"], row["watched_at"]
            )
            for row in rows
        ]

    def resume_position(self, video_id: str) -> int:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT position_ms,duration_ms FROM history WHERE video_id=?", (video_id,)
            ).fetchone()
        if not row or row["duration_ms"] <= 0:
            return 0
        return 0 if row["position_ms"] / row["duration_ms"] >= 0.9 else row["position_ms"]

    def delete_history(self, video_id: str) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM history WHERE video_id=?", (video_id,))

    def clear_history(self) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM history")

    def set_favorite(self, video: Video, enabled: bool) -> None:
        with self.connect() as connection:
            self.upsert_video(connection, video)
            if enabled:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO favorites(video_id,created_at)
                    VALUES(?,datetime('now'))
                    """,
                    (video.id,),
                )
            else:
                connection.execute("DELETE FROM favorites WHERE video_id=?", (video.id,))

    def is_favorite(self, video_id: str) -> bool:
        with self.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM favorites WHERE video_id=?", (video_id,)
            ).fetchone() is not None

    def favorites(self) -> list[Favorite]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT v.*,f.created_at FROM favorites f
                JOIN videos v ON v.id=f.video_id ORDER BY f.created_at DESC
                """
            ).fetchall()
        return [Favorite(self._video(row), row["created_at"]) for row in rows]

    def create_playlist(self, name: str) -> Playlist:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Playlist name cannot be empty")
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO playlists(name,created_at) VALUES(?,datetime('now'))", (clean_name,)
            )
            row = connection.execute(
                "SELECT * FROM playlists WHERE id=?", (cursor.lastrowid,)
            ).fetchone()
        return Playlist(row["id"], row["name"], row["created_at"])

    def playlists(self) -> list[Playlist]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM playlists ORDER BY created_at DESC"
            ).fetchall()
        return [Playlist(row["id"], row["name"], row["created_at"]) for row in rows]

    def rename_playlist(self, playlist_id: int, name: str) -> None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Playlist name cannot be empty")
        with self.connect() as connection:
            connection.execute("UPDATE playlists SET name=? WHERE id=?", (clean_name, playlist_id))

    def delete_playlist(self, playlist_id: int) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))

    def replace_playlist_items(self, playlist_id: int, videos: list[Video]) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM playlist_items WHERE playlist_id=?", (playlist_id,))
            for position, video in enumerate(videos):
                self.upsert_video(connection, video)
                connection.execute(
                    "INSERT INTO playlist_items(playlist_id,video_id,position) VALUES(?,?,?)",
                    (playlist_id, video.id, position),
                )

    def add_playlist_item(self, playlist_id: int, video: Video) -> None:
        with self.connect() as connection:
            self.upsert_video(connection, video)
            position = connection.execute(
                "SELECT COALESCE(MAX(position),-1)+1 FROM playlist_items WHERE playlist_id=?",
                (playlist_id,),
            ).fetchone()[0]
            connection.execute(
                """
                INSERT OR IGNORE INTO playlist_items(playlist_id,video_id,position)
                VALUES(?,?,?)
                """,
                (playlist_id, video.id, position),
            )

    def playlist_items(self, playlist_id: int) -> list[PlaylistItem]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT v.*,i.playlist_id,i.position FROM playlist_items i
                JOIN videos v ON v.id=i.video_id
                WHERE i.playlist_id=? ORDER BY i.position
                """,
                (playlist_id,),
            ).fetchall()
        return [PlaylistItem(row["playlist_id"], self._video(row), row["position"]) for row in rows]

    def remove_playlist_item(self, playlist_id: int, video_id: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "DELETE FROM playlist_items WHERE playlist_id=? AND video_id=?",
                (playlist_id, video_id),
            )
            rows = connection.execute(
                """
                SELECT video_id FROM playlist_items
                WHERE playlist_id=? ORDER BY position
                """,
                (playlist_id,),
            ).fetchall()
            for position, row in enumerate(rows):
                connection.execute(
                    """
                    UPDATE playlist_items SET position=?
                    WHERE playlist_id=? AND video_id=?
                    """,
                    (position, playlist_id, row["video_id"]),
                )

    def move_playlist_item(self, playlist_id: int, video_id: str, offset: int) -> None:
        items = self.playlist_items(playlist_id)
        index = next(
            (index for index, item in enumerate(items) if item.video.id == video_id), None
        )
        if index is None:
            return
        target = max(0, min(len(items) - 1, index + offset))
        if target == index:
            return
        videos = [item.video for item in items]
        videos.insert(target, videos.pop(index))
        self.replace_playlist_items(playlist_id, videos)
