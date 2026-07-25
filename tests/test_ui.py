import pytest

pytest.importorskip("PySide6")

from ytcraft.i18n import Translator
from ytcraft.ui import SearchPage, format_time


def test_format_time():
    assert format_time(65_000) == "1:05"


def test_search_page_emits_without_blocking(qtbot):
    page = SearchPage(Translator("en"))
    qtbot.addWidget(page)
    page.query.setText("OpenAI")
    with qtbot.waitSignal(page.search_requested, timeout=500) as emitted:
        page.submit()
    assert emitted.args == ["OpenAI"]
    assert not page.button.isEnabled()

