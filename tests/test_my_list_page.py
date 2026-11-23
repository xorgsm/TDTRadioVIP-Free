"""Sección «Mi lista»: Favoritos + Historial + personalizados en pestañas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu

from core import channels as core_channels
from core import radio as core_radio
from ui.library_sidebar import ROLE_ACTION
from ui.widgets import ROLE_CUSTOM, ROLE_DATA
from ui.my_list_page import select_my_list_tab
from ui.nav_sections import NAV_HIST, NAV_LIST


def test_page_has_three_tabs_and_keeps_the_lists(make_window):
    win = make_window()
    page = win.nav_pages[NAV_LIST]
    assert page is win.my_list_page
    assert page.testAttribute(Qt.WA_StyledBackground)
    assert [page.tab_bar.tabText(i) for i in range(3)] == ["Favoritos", "Historial", "Personalizados"]
    assert win.fav_list.parent() is not None and page.isAncestorOf(win.fav_list)
    assert page.isAncestorOf(win.hist_list)
    assert win.stack.indexOf(page) >= 0


def test_rail_has_no_history_button(make_window):
    win = make_window()
    assert win.nav_group.button(NAV_HIST) is None
    assert win.nav_group.button(NAV_LIST).toolTip() == "Mi lista"


def test_nav_hist_opens_my_list_on_history_tab(make_window):
    win = make_window()
    win._go_to_section(NAV_HIST)
    QApplication.processEvents()
    assert win.stack.currentWidget() is win.my_list_page
    assert win.my_list_page.tab() == "history"
    assert win.nav_group.button(NAV_LIST).isChecked()
    assert win.my_list_page.active_widget() is win.hist_list


def test_command_palette_history_action_opens_history_tab(make_window, monkeypatch):
    import ui.dialog_actions as da

    captured = {}

    class FakePalette:
        def __init__(self, win, acciones):
            captured["acciones"] = dict(acciones)

        def show_centered(self):
            pass

    monkeypatch.setattr(da, "CommandPalette", FakePalette)
    win = make_window()
    win.dialogs.open_command_palette()
    captured["acciones"]["Ir a Historial"]()
    QApplication.processEvents()
    assert win.my_list_page.tab() == "history"
    captured["acciones"]["Ir a Favoritos"]()
    assert win.my_list_page.tab() == "favorites"


def test_select_tab_switches_active_list_and_group_filter(make_window):
    win = make_window()
    select_my_list_tab(win, "favorites")
    assert win.my_list_page.active_widget() is win.fav_list
    assert not win.group_filter.isHidden()
    select_my_list_tab(win, "history")
    assert win.group_filter.isHidden()
    select_my_list_tab(win, "custom")
    assert win.my_list_page.active_widget() is win.custom_list


def test_every_tab_has_empty_state_text(make_window):
    win = make_window()
    assert win.fav_list.empty_text
    assert win.hist_list.empty_text
    assert win.custom_list.empty_text


def _visible(widget):
    return [widget.item(r).data(ROLE_DATA)["name"]
            for r in range(widget.count()) if not widget.item(r).isHidden()]


def test_search_filters_the_active_tab_list(make_window):
    win = make_window()
    win.favorites = [
        {"type": "tv", "name": "La 1", "url": "u1"},
        {"type": "tv", "name": "Antena 3", "url": "u2"},
    ]
    win.history = [
        {"type": "radio", "name": "La Ser", "url": "u3", "timestamp": ""},
        {"type": "radio", "name": "Cope", "url": "u4", "timestamp": ""},
    ]
    win.lists.refresh_favorites_tab()
    win.lists.refresh_history_tab()

    select_my_list_tab(win, "favorites")
    win.search_box.setText("la 1")
    win.lists.filter_current_list()
    assert _visible(win.fav_list) == ["La 1"]

    # Al cambiar de pestaña se reaplica la consulta vigente a la nueva lista.
    select_my_list_tab(win, "history")
    assert _visible(win.hist_list) == []
    win.search_box.setText("cope")
    win.lists.filter_current_list()
    assert _visible(win.hist_list) == ["Cope"]
    assert _visible(win.fav_list) == ["La 1"]  # la inactiva no se toca

    select_my_list_tab(win, "custom")
    win.lists.filter_current_list()  # lista de personalizados vacía: no lanza


class _Custom:
    """Personalizados en memoria: sustituye al JSON del perfil."""

    def __init__(self, monkeypatch):
        self.tv = [core_channels.Channel("Mi canal", "https://tv.test/mio", logo="l.png", group="Casa")]
        self.radio = [core_radio.Station(name="Mi radio", url="https://fm.test/mia", tags="Pop")]
        monkeypatch.setattr(core_channels, "load_custom_channels", lambda: list(self.tv))
        monkeypatch.setattr(core_radio, "load_custom_stations", lambda: list(self.radio))
        monkeypatch.setattr(core_channels, "custom_channel_names", lambda: frozenset(c.name for c in self.tv))
        monkeypatch.setattr(
            core_channels, "remove_custom_channel",
            lambda name: setattr(self, "tv", [c for c in self.tv if c.name != name]),
        )


def _custom_names(win):
    return [win.custom_list.item(r).data(ROLE_DATA)["name"] for r in range(win.custom_list.count())]


def test_custom_tab_lists_tv_and_radio_entries(make_window, monkeypatch):
    _Custom(monkeypatch)
    win = make_window()
    win.lists.refresh_custom_tab()
    assert _custom_names(win) == ["Mi canal", "Mi radio"]
    tv, radio = (win.custom_list.item(r).data(ROLE_DATA) for r in range(2))
    assert (tv["type"], tv["url"], tv["logo"], tv["group"]) == ("tv", "https://tv.test/mio", "l.png", "Casa")
    assert (radio["type"], radio["url"]) == ("radio", "https://fm.test/mia")
    assert all(win.custom_list.item(r).data(ROLE_CUSTOM) for r in range(2))
    assert win.custom_list.empty_text


def test_custom_tab_empty_shows_empty_state(make_window, monkeypatch):
    fake = _Custom(monkeypatch)
    fake.tv, fake.radio = [], []
    win = make_window()
    select_my_list_tab(win, "custom")
    assert win.custom_list.count() == 0
    assert win.custom_list.empty_text.strip()


def test_custom_tab_refreshes_when_opened_after_a_change(make_window, monkeypatch):
    fake = _Custom(monkeypatch)
    win = make_window()
    select_my_list_tab(win, "favorites")
    fake.tv.append(core_channels.Channel("Otro", "https://tv.test/otro"))
    win.lists.populate_tv_list(win.tv_channels_data)  # lo que hacen alta/edición/borrado
    select_my_list_tab(win, "custom")
    assert _custom_names(win) == ["Mi canal", "Otro", "Mi radio"]


def test_deleting_a_custom_entry_refreshes_the_tab_and_undo_restores_it(make_window, monkeypatch):
    import ui.library_controller as lc

    fake = _Custom(monkeypatch)
    monkeypatch.setattr(
        core_channels, "add_custom_channel", lambda ch: fake.tv.append(ch)
    )
    toast = []
    monkeypatch.setattr(lc, "show_toast", lambda *a, **k: toast.append(k))
    win = make_window()
    win.tv_channels_data = list(fake.tv)
    select_my_list_tab(win, "custom")
    data = win.custom_list.item(0).data(ROLE_DATA)
    win.library.delete_custom_entry(data)
    assert _custom_names(win) == ["Mi radio"]
    assert toast and toast[0].get("undo_text") == "Deshacer"

    toast[0]["on_undo"]()
    assert _custom_names(win) == ["Mi canal", "Mi radio"]
    assert [c.name for c in fake.tv] == ["Mi canal"]


def _menu_choosing(monkeypatch, text):
    import ui.channel_menu_controller as cmc

    class ChoosingMenu(QMenu):
        def exec(self, *args):
            return next((x for x in self.actions() if x.text() == text), None)

    monkeypatch.setattr(cmc, "QMenu", ChoosingMenu)


def test_custom_context_menu_edits_with_the_entry_data(make_window, monkeypatch):
    _Custom(monkeypatch)
    win = make_window()
    select_my_list_tab(win, "custom")
    seen = []
    monkeypatch.setattr(win.library, "edit_custom_entry", lambda data: seen.append(data))
    _menu_choosing(monkeypatch, "Editar…")
    rect = win.custom_list.visualItemRect(win.custom_list.item(0))
    win.channel_menu.show_context_menu(rect.center(), win.custom_list)
    assert [d["name"] for d in seen] == ["Mi canal"]
    assert seen[0]["url"] == "https://tv.test/mio" and seen[0]["type"] == "tv"


def test_custom_context_menu_offers_delete(make_window, monkeypatch):
    _Custom(monkeypatch)
    win = make_window()
    select_my_list_tab(win, "custom")
    seen = []
    monkeypatch.setattr(win.library, "delete_custom_entry", lambda data: seen.append(data))
    _menu_choosing(monkeypatch, "Eliminar")
    rect = win.custom_list.visualItemRect(win.custom_list.item(1))
    win.channel_menu.show_context_menu(rect.center(), win.custom_list)
    assert [d["name"] for d in seen] == ["Mi radio"]


def test_custom_search_filters_the_custom_list(make_window, monkeypatch):
    _Custom(monkeypatch)
    win = make_window()
    select_my_list_tab(win, "custom")
    win.search_box.setText("radio")
    win.lists.filter_current_list()
    assert _visible(win.custom_list) == ["Mi radio"]


def test_sidebar_folder_opens_favorites_with_that_filter(make_window):
    win = make_window()
    win.favorites = [{"type": "tv", "name": "La 1", "url": "u", "folder": "Noticias"}]
    win.lists.refresh_favorites_tab()
    select_my_list_tab(win, "custom")
    sidebar = win.library_sidebar
    item = next(
        sidebar.playlists_list.item(r) for r in range(sidebar.playlists_list.count())
        if sidebar.playlists_list.item(r).data(ROLE_ACTION) == "Noticias"
    )
    sidebar._activate_playlist(item)
    QApplication.processEvents()
    assert win.stack.currentWidget() is win.my_list_page
    assert win.my_list_page.tab() == "favorites"
    assert win.group_filter.currentText() == "Noticias"
