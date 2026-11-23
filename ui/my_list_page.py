"""
Sección «Mi lista»: Favoritos, Historial y personalizados en una sola
página con pestañas planas. Reutiliza win.fav_list, win.hist_list y win.custom_list
(mismas señales, filtros y arrastre de favoritos): solo cambia su contenedor.

Coder By X@R
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QStackedWidget, QTabBar, QVBoxLayout, QWidget

from ui import palette
from ui.nav_sections import NAV_LIST

TAB_FAVORITES = "favorites"
TAB_HISTORY = "history"
TAB_CUSTOM = "custom"
TABS = (TAB_FAVORITES, TAB_HISTORY, TAB_CUSTOM)
_TAB_LABELS = {TAB_FAVORITES: "Favoritos", TAB_HISTORY: "Historial", TAB_CUSTOM: "Personalizados"}


class MyListPage(QWidget):
    """Pestañas (QTabBar) sobre un QStackedWidget; una lista por pestaña."""

    tab_changed = Signal(str)

    def __init__(self, fav_list: QWidget, hist_list: QWidget, custom_list: QWidget, parent=None):
        super().__init__(parent)
        self.setObjectName("myListPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.tab_bar = QTabBar()
        self.tab_bar.setObjectName("myListTabs")
        self.tab_bar.setExpanding(False)
        self.tab_bar.setDrawBase(False)
        self.tab_bar.setCursor(Qt.PointingHandCursor)
        self.tab_bar.setStyleSheet(
            "QTabBar::tab {"
            f" background: transparent; color: {palette.TEXT_MUTED};"
            " padding: 6px 14px; border: none; border-bottom: 2px solid transparent; }"
            f"QTabBar::tab:selected {{ color: {palette.TEXT_PRIMARY};"
            f" border-bottom: 2px solid {palette.ACCENT_LIST}; }}"
            f"QTabBar::tab:hover:!selected {{ color: {palette.TEXT_PRIMARY}; }}"
        )
        self.pages = QStackedWidget()
        self._widgets = {TAB_FAVORITES: fav_list, TAB_HISTORY: hist_list, TAB_CUSTOM: custom_list}
        for tab in TABS:
            self.tab_bar.addTab(_TAB_LABELS[tab])
            self.pages.addWidget(self._widgets[tab])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tab_bar)
        layout.addWidget(self.pages, stretch=1)
        self.tab_bar.currentChanged.connect(self._on_index_changed)

    def tab(self) -> str:
        return TABS[self.tab_bar.currentIndex()]

    def set_tab(self, tab: str) -> None:
        self.tab_bar.setCurrentIndex(TABS.index(tab))

    def active_widget(self) -> QWidget:
        """Widget de la pestaña activa (la lista que filtra el buscador)."""
        return self._widgets[self.tab()]

    def _on_index_changed(self, index: int) -> None:
        self.pages.setCurrentWidget(self._widgets[TABS[index]])
        self.tab_changed.emit(TABS[index])


def build_my_list_page(win) -> QWidget:
    page = MyListPage(win.fav_list, win.hist_list, win.custom_list)
    page.tab_changed.connect(lambda _tab: on_my_list_tab_changed(win))
    win.my_list_page = page
    return page


def on_my_list_tab_changed(win) -> None:
    """Ajusta la barra superior y los filtros a la pestaña activa."""
    if win.stack.currentWidget() is not win.my_list_page:
        return
    if win.my_list_page.tab() == TAB_CUSTOM:
        win.lists.refresh_custom_tab_if_stale()
    is_favorites = win.my_list_page.tab() == TAB_FAVORITES
    win.group_filter.setVisible(is_favorites)
    if is_favorites:
        win.lists.refresh_folder_filter()
    win.lists.filter_current_list()


def select_my_list_tab(win, tab: str) -> None:
    """Abre Mi lista (si no lo está) en la pestaña indicada."""
    if tab not in TABS:
        raise ValueError(f"Pestaña desconocida: {tab}")
    button = win.nav_group.button(NAV_LIST)
    if button is not None and win.stack.currentWidget() is not win.my_list_page:
        button.click()
    win.my_list_page.set_tab(tab)  # emite tab_changed si cambia
