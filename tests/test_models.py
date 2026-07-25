from ytcraft.models import AppSettings, Browser, Video


def test_video_from_flat_ydl_result():
    video = Video.from_ydl(
        {"id": "abc", "title": "Demo", "uploader": "Channel", "duration": 42}
    )
    assert video.url == "https://www.youtube.com/watch?v=abc"
    assert video.channel == "Channel"
    assert video.duration == 42


def test_settings_round_trip():
    settings = AppSettings(language="en", cookies_enabled=True, cookie_browser=Browser.EDGE)
    restored = AppSettings.from_dict(settings.to_dict())
    assert restored == settings


def test_unknown_settings_are_ignored():
    settings = AppSettings.from_dict({"language": "en", "future": True})
    assert settings.language == "en"

