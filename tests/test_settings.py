from ytcraft.models import AppSettings, Browser
from ytcraft.settings import SettingsStore


def test_settings_store_uses_defaults_for_missing_file(tmp_path):
    assert SettingsStore(tmp_path / "settings.json").load() == AppSettings()


def test_settings_store_is_atomic(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    expected = AppSettings(language="en", cookie_browser=Browser.FIREFOX)
    store.save(expected)
    assert store.load() == expected
    assert not (tmp_path / "settings.tmp").exists()


def test_corrupt_settings_fall_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    assert SettingsStore(path).load() == AppSettings()

