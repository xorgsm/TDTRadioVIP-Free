"""Sección «Grabaciones»: biblioteca + programadas + recurrentes en pestañas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core import recording_schedule
from ui import palette
from ui.nav_sections import NAV_HOME, NAV_RECORDINGS, SECTION_COLORS, SECTION_TITLES, SECTION_VARIANTS
from ui.recordings_page import select_recordings_tab


def _rec(status):
    return recording_schedule.ScheduledRecording(
        tvg_id="x", channel_name="Canal X", channel_url="http://x", title="Peli",
        start="20300101200000", stop="20300101220000", status=status,
    )


def test_rail_has_a_red_recordings_entry(make_window):
    win = make_window()
    button = win.nav_group.button(NAV_RECORDINGS)
    assert button is not None and button.toolTip() == "Grabaciones"
    assert SECTION_COLORS[NAV_RECORDINGS] == palette.ACCENT_RECORD
    assert SECTION_VARIANTS[NAV_RECORDINGS] == "record"
    assert button.property("uiVariant") == "record"
    assert SECTION_TITLES[NAV_RECORDINGS] == "Grabaciones"


def test_button_shows_the_page_with_three_tabs(make_window):
    win = make_window()
    win.nav_group.button(NAV_RECORDINGS).click()
    QApplication.processEvents()
    page = win.recordings_page
    assert win.stack.currentWidget() is page is win.nav_pages[NAV_RECORDINGS]
    assert page.testAttribute(Qt.WA_StyledBackground)
    assert [page.tab_bar.tabText(i) for i in range(3)] == ["Biblioteca", "Programadas", "Recurrentes"]
    assert win.section_title.text() == "Grabaciones"
    assert not win.search_box.isVisibleTo(win)


def test_select_tab_opens_the_section_on_that_tab(make_window):
    win = make_window()
    for tab in ("scheduled", "recurring", "library"):
        select_recordings_tab(win, tab)
        QApplication.processEvents()
        assert win.stack.currentWidget() is win.recordings_page
        assert win.recordings_page.tab() == tab
        assert win.nav_group.button(NAV_RECORDINGS).isChecked()


def test_unknown_tab_is_rejected(make_window):
    import pytest

    win = make_window()
    with pytest.raises(ValueError):
        select_recordings_tab(win, "nope")


def test_entering_the_section_reloads_the_visible_panel(make_window, monkeypatch):
    rec = _rec("pending")
    monkeypatch.setattr(recording_schedule, "load_scheduled", lambda: [rec])
    win = make_window()
    select_recordings_tab(win, "scheduled")
    QApplication.processEvents()
    panel = win.recordings_page.panel("scheduled")
    assert "Canal X" in panel.list_widget.item(0).text()
    monkeypatch.setattr(recording_schedule, "load_scheduled", lambda: [])
    win.nav_group.button(NAV_HOME).click()
    win.nav_group.button(NAV_RECORDINGS).click()
    QApplication.processEvents()
    assert panel.list_widget.item(0).text() == "No hay grabaciones programadas."


def test_cancel_goes_through_tray_cancel_scheduled(make_window, monkeypatch):
    rec = _rec("recording")
    monkeypatch.setattr(recording_schedule, "load_scheduled", lambda: [rec])
    win = make_window()
    calls = []
    monkeypatch.setattr(win.tray, "cancel_scheduled", lambda *a: calls.append(a))
    select_recordings_tab(win, "scheduled")
    QApplication.processEvents()
    panel = win.recordings_page.panel("scheduled")
    panel.list_widget.setCurrentRow(0)
    panel.cancel_btn.click()
    assert calls == [("x", "Peli", "20300101200000")]


def test_old_entry_points_open_the_section(make_window, monkeypatch):
    win = make_window()
    win.dialogs.open_recurring_dialog()
    assert win.stack.currentWidget() is win.recordings_page
    assert win.recordings_page.tab() == "recurring"
    win.dialogs.open_scheduled_recordings_dialog()
    assert win.recordings_page.tab() == "scheduled"
    win.library.open_recordings_library()
    assert win.recordings_page.tab() == "library"


def test_scheduled_panel_does_not_repeat_the_section_title(make_window):
    win = make_window()
    select_recordings_tab(win, "scheduled")
    panel = win.recordings_page.panel("scheduled")
    from PySide6.QtWidgets import QLabel

    title = panel.findChild(QLabel, "dialogTitle")
    assert title is not None and title.isHidden()


def test_panels_are_built_lazily(make_window):
    win = make_window()
    assert win.recordings_page.built_tabs() == ()
    select_recordings_tab(win, "recurring")
    # Entrar en la sección abre la biblioteca; programadas sigue sin construirse.
    assert win.recordings_page.built_tabs() == ("library", "recurring")


def test_reselecting_the_active_tab_reloads_it(make_window, monkeypatch):
    monkeypatch.setattr(recording_schedule, "load_scheduled", lambda: [_rec("pending")])
    win = make_window()
    select_recordings_tab(win, "scheduled")
    panel = win.recordings_page.panel("scheduled")
    assert "Canal X" in panel.list_widget.item(0).text()
    monkeypatch.setattr(recording_schedule, "load_scheduled", lambda: [])
    win.dialogs.open_scheduled_recordings_dialog()
    assert panel.list_widget.item(0).text() == "No hay grabaciones programadas."


def test_settings_discard_rebuilds_the_visible_library_panel(make_window):
    win = make_window()
    win.show()
    select_recordings_tab(win, "library")
    QApplication.processEvents()
    old = win.recordings_page.panel("library")
    win.recordings_page.discard("library")
    assert "library" in win.recordings_page.built_tabs()
    assert win.recordings_page.panel("library") is not old
    # Con otra pestaña visible, la reconstrucción queda en perezoso.
    select_recordings_tab(win, "scheduled")
    win.recordings_page.discard("library")
    assert "library" not in win.recordings_page.built_tabs()
