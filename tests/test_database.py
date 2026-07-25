from ytcraft.database import Database
from ytcraft.models import HistoryEntry, Video


def video(identifier="one"):
    return Video(identifier, f"Video {identifier}", f"https://youtu.be/{identifier}", duration=100)


def test_history_resume_and_completion(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    database.save_history(HistoryEntry(video(), 20_000, 100_000))
    assert database.resume_position("one") == 20_000
    database.save_history(HistoryEntry(video(), 95_000, 100_000))
    assert database.resume_position("one") == 0


def test_favorites(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    item = video()
    database.set_favorite(item, True)
    assert database.is_favorite(item.id)
    assert database.favorites()[0].video == item
    database.set_favorite(item, False)
    assert not database.favorites()


def test_playlist_crud_and_order(tmp_path):
    database = Database(tmp_path / "db.sqlite3")
    playlist = database.create_playlist("Mix")
    database.replace_playlist_items(playlist.id, [video("a"), video("b")])
    assert [item.video.id for item in database.playlist_items(playlist.id)] == ["a", "b"]
    database.move_playlist_item(playlist.id, "b", -1)
    assert [item.video.id for item in database.playlist_items(playlist.id)] == ["b", "a"]
    database.remove_playlist_item(playlist.id, "b")
    assert [item.video.id for item in database.playlist_items(playlist.id)] == ["a"]
    database.rename_playlist(playlist.id, "Renamed")
    assert database.playlists()[0].name == "Renamed"
    database.delete_playlist(playlist.id)
    assert database.playlists() == []


def test_corrupt_database_is_recovered(tmp_path):
    path = tmp_path / "db.sqlite3"
    path.write_bytes(b"not sqlite")
    database = Database(path)
    assert database.history() == []
    assert path.with_suffix(".corrupt").exists()
