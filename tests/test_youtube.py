from ytcraft.models import AppSettings, Browser, Video
from ytcraft.youtube import YouTubeService


def test_cookie_options_are_opt_in():
    service = YouTubeService(AppSettings(cookies_enabled=False, cookie_browser=Browser.CHROME))
    assert "cookiesfrombrowser" not in service._options()
    service.settings.cookies_enabled = True
    assert service._options()["cookiesfrombrowser"] == ("chrome",)


def test_friendly_errors_do_not_leak_details():
    assert "cookies" in YouTubeService._friendly_error("Please sign in with cookies")
    assert "приватное" in YouTubeService._friendly_error("This video is private")


def test_video_mapping():
    result = Video.from_ydl(
        {
            "id": "x",
            "title": "Title",
            "webpage_url": "https://youtube.com/watch?v=x",
            "channel": "Creator",
            "thumbnail": "https://image",
        }
    )
    assert result.id == "x"
    assert result.channel == "Creator"

