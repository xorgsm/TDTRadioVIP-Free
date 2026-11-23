"""Inicio «Ahora y después»: la tarjeta del carrusel muestra programa actual,
siguiente y progreso; sin siguiente solo el actual; sin guía, estado vacío."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core.epg import Programme
from ui.carousel import Carousel, CarouselCard
from ui.home_controller import HomeController


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _entry(next_title="Luego", progress=0.5):
    nxt = Programme("c1", next_title, "20260101100000", "20260101110000") if next_title else None
    return {
        "type": "tv", "name": "Canal 1", "url": "u1", "logo": "", "tvg_id": "c1",
        "subtitle": "Ahora", "current": Programme("c1", "Ahora", "20260101090000", "20260101100000"),
        "next": nxt, "progress": progress,
    }


def test_card_shows_current_next_and_progress(app):
    card = CarouselCard(_entry(), Mock())
    assert card.kind_label.text() == "Ahora"
    assert card.next_label.text() == "Después: Luego"
    assert not card.next_label.isHidden()
    assert not card.progress_bar.isHidden()
    assert card.progress_bar.value() == round(0.5 * card.progress_bar.maximum())
    assert card.testAttribute(Qt.WA_StyledBackground)


def test_card_without_next_shows_only_current(app):
    card = CarouselCard(_entry(next_title=None), Mock())
    assert card.kind_label.text() == "Ahora"
    assert card.next_label.isHidden()
    assert not card.progress_bar.isHidden()


def test_plain_card_has_no_progress_or_next(app):
    card = CarouselCard({"type": "radio", "name": "R", "url": "u"}, Mock())
    assert card.next_label.isHidden()
    assert card.progress_bar.isHidden()


def test_update_entry_refreshes_progress_and_next(app):
    card = CarouselCard(_entry(progress=0.1), Mock())
    card.update_entry(_entry(next_title="Otro", progress=0.9))
    assert card.next_label.text() == "Después: Otro"
    assert card.progress_bar.value() == round(0.9 * card.progress_bar.maximum())
    card.update_entry({"type": "tv", "name": "Canal 1", "url": "u1"})
    assert card.next_label.isHidden() and card.progress_bar.isHidden()


def test_click_calls_activate_with_entry(app):
    activar = Mock()
    entry = _entry()
    card = CarouselCard(entry, activar)
    from PySide6.QtTest import QTest
    QTest.mouseClick(card, Qt.LeftButton)
    activar.assert_called_once_with(entry)


def test_carousel_without_guide_shows_empty_state(app):
    carousel = Carousel(on_activate=Mock(), empty_text="Sin guía")
    carousel.set_entries([])
    assert not carousel.empty_label.isHidden()
    assert carousel.scroll.isHidden()


def test_refresh_home_page_uses_now_next_entries(app):
    entries = [_entry()]
    win = SimpleNamespace(
        history=[], favorites=[], tv_channels_data=[],
        epg=SimpleNamespace(now_next_entries=Mock(return_value=entries)),
        home_recent_carousel=Mock(), home_on_air_carousel=Mock(),
        home_recommended_carousel=Mock(), home_fav_carousel=Mock(),
    )
    HomeController(win).refresh_home_page()
    win.home_on_air_carousel.set_entries.assert_called_once_with(entries)


def test_home_refreshes_when_the_guide_loads_while_on_inicio(make_window):
    """Con Inicio a la vista, una guía que termina de cargar actualiza el
    carrusel «Ahora en antena» sin salir y volver a entrar."""
    from datetime import datetime, timedelta

    from core.channels import Channel
    from core.epg import channel_key
    from ui.nav_sections import NAV_HOME

    win = make_window()
    win.nav_group.button(NAV_HOME).click()
    QApplication.processEvents()
    win.tv_channels_data = [Channel("Canal 1", "u1", tvg_id="c1")]
    win.home.refresh_home_page()
    assert win.home_on_air_carousel._cards == []
    fmt = "%Y%m%d%H%M%S"
    now = datetime.now()
    guide = {channel_key("c1"): [
        Programme("c1", "Ahora", (now - timedelta(minutes=10)).strftime(fmt), (now + timedelta(minutes=20)).strftime(fmt)),
        Programme("c1", "Luego", (now + timedelta(minutes=20)).strftime(fmt), (now + timedelta(minutes=50)).strftime(fmt)),
    ]}
    win.epg._on_loaded(guide, win.epg._generation)
    assert len(win.home_on_air_carousel._cards) == 1
    assert win.home_on_air_carousel._cards[0].next_label.text() == "Después: Luego"
