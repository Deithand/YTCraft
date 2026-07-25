from __future__ import annotations

STRINGS = {
    "ru": {
        "home": "Главная",
        "search": "Поиск",
        "history": "История",
        "favorites": "Избранное",
        "playlists": "Плейлисты",
        "settings": "Настройки",
        "search_placeholder": "Введите запрос или вставьте ссылку YouTube",
        "search_action": "Найти",
        "welcome": "Ваша медиатека",
        "continue": "Продолжить просмотр",
        "recent": "Недавние",
        "empty": "Здесь пока ничего нет",
        "play": "Воспроизвести",
        "pause": "Пауза",
        "stop": "Стоп",
        "quality": "Качество",
        "subtitles": "Субтитры",
        "speed": "Скорость",
        "add_favorite": "В избранное",
        "remove": "Удалить",
        "clear": "Очистить",
        "new_playlist": "Новый плейлист",
        "import_playlist": "Импорт по ссылке",
        "save": "Сохранить",
        "language": "Язык",
        "history_enabled": "Сохранять историю",
        "cookies_enabled": "Использовать cookies браузера",
        "browser": "Браузер",
        "updates": "Проверять обновления",
        "logs": "Открыть папку логов",
        "error": "Ошибка",
        "loading": "Загрузка…",
        "no_vlc": "Не удалось запустить libVLC. Переустановите YTCraft.",
    },
    "en": {
        "home": "Home",
        "search": "Search",
        "history": "History",
        "favorites": "Favorites",
        "playlists": "Playlists",
        "settings": "Settings",
        "search_placeholder": "Search or paste a YouTube URL",
        "search_action": "Search",
        "welcome": "Your library",
        "continue": "Continue watching",
        "recent": "Recent",
        "empty": "Nothing here yet",
        "play": "Play",
        "pause": "Pause",
        "stop": "Stop",
        "quality": "Quality",
        "subtitles": "Subtitles",
        "speed": "Speed",
        "add_favorite": "Add to favorites",
        "remove": "Remove",
        "clear": "Clear",
        "new_playlist": "New playlist",
        "import_playlist": "Import from URL",
        "save": "Save",
        "language": "Language",
        "history_enabled": "Save watch history",
        "cookies_enabled": "Use browser cookies",
        "browser": "Browser",
        "updates": "Check for updates",
        "logs": "Open logs folder",
        "error": "Error",
        "loading": "Loading…",
        "no_vlc": "Could not start libVLC. Reinstall YTCraft.",
    },
}


class Translator:
    def __init__(self, language: str = "ru"):
        self.language = language if language in STRINGS else "ru"

    def set_language(self, language: str) -> None:
        self.language = language if language in STRINGS else "ru"

    def __call__(self, key: str) -> str:
        return STRINGS[self.language].get(key, key)

