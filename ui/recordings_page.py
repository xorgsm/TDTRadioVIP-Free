"""
Sección «Grabaciones»: biblioteca, programadas y recurrentes en una sola
página con pestañas planas. Reutiliza los paneles que también alojan los
diálogos antiguos. Cada panel se construye la primera vez que se abre su
pestaña (la biblioteca recorre la carpeta de grabaciones) y se recarga al
entrar en la sección.

Coder By X@R
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QStackedWidget, QTabBar, QVBoxLayout, QWidget

from ui import palette
from ui.nav_sections import NAV_RECORDINGS

TAB_LIBRARY = "library"
TAB_SCHEDULED = "scheduled"
TAB_RECURRING = "recurring"
TABS = (TAB_LIBRARY, TAB_SCHEDULED, TAB_RECURRING)
_TAB_LABELS = {TAB_LIBRARY: "Biblioteca", TAB_SCHEDULED: "Programadas", TAB_RECURRING: "Recurrentes"}
# Las reglas recurrentes se editan con la lista de canales que había al abrir
# el panel: se recrea al entrar para no ofrecer un catálogo caducado.
_REBUILD_ON_ENTER = (TAB_RECURRING,)


class RecordingsPage(QWidget):
    """Pestañas (QTabBar) sobre un QStackedWidget; un panel por pestaña.

    `factories` asocia cada pestaña con una función sin argumentos que crea su
    panel; se llama una sola vez, al abrir la pestaña.
    """

    tab_changed = Signal(str)

    def __init__(self, factories: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("recordingsPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._factories = dict(factories)
        self._panels = {}
        self._hosts = {}
        self.tab_bar = QTabBar()
        self.tab_bar.setObjectName("recordingsTabs")
        self.tab_bar.setExpanding(False)
        self.tab_bar.setDrawBase(False)
        self.tab_bar.setCursor(Qt.PointingHandCursor)
        self.tab_bar.setStyleSheet(
            "QTabBar::tab {"
            f" background: transparent; color: {palette.TEXT_MUTED};"
            " padding: 6px 14px; border: none; border-bottom: 2px solid transparent; }"
            f"QTabBar::tab:selected {{ color: {palette.TEXT_PRIMARY};"
            f" border-bottom: 2px solid {palette.ACCENT_RECORD}; }}"
            f"QTabBar::tab:hover:!selected {{ color: {palette.TEXT_PRIMARY}; }}"
        )
        self.pages = QStackedWidget()
        for tab in TABS:
            self.tab_bar.addTab(_TAB_LABELS[tab])
            host = QWidget()
            host.setAttribute(Qt.WA_StyledBackground, True)
            layout = QVBoxLayout(host)
            layout.setContentsMargins(0, 12, 0, 0)
            self._hosts[tab] = host
            self.pages.addWidget(host)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tab_bar)
        layout.addWidget(self.pages, stretch=1)
        self.tab_bar.currentChanged.connect(self._on_index_changed)

    def tab(self) -> str:
        return TABS[self.tab_bar.currentIndex()]

    def set_tab(self, tab: str) -> None:
        if self.tab() == tab:
            self._refresh(tab)  # ya activa: datos al día, como un diálogo nuevo
        else:
            self.tab_bar.setCurrentIndex(TABS.index(tab))

    def built_tabs(self) -> tuple:
        return tuple(tab for tab in TABS if tab in self._panels)

    def panel(self, tab: str) -> QWidget:
        """Panel de la pestaña; lo crea la primera vez."""
        if tab not in self._panels:
            panel = self._factories[tab]()
            self._hosts[tab].layout().addWidget(panel)
            self._panels[tab] = panel
        return self._panels[tab]

    def discard(self, tab: str) -> None:
        """Olvida el panel de la pestaña; se vuelve a crear al abrirla."""
        panel = self._panels.pop(tab, None)
        if panel is not None:
            panel.setParent(None)
            panel.deleteLater()
        # Si es la pestaña a la vista no puede quedar el hueco vacío.
        if tab == self.tab() and self.isVisibleTo(self.window()):
            self.panel(tab)

    def reload_visible(self) -> None:
        """Vuelve a leer los datos del panel visible (al entrar en la sección)."""
        self._refresh(self.tab())

    def _refresh(self, tab: str) -> None:
        if tab in self._panels and tab in _REBUILD_ON_ENTER:
            self.discard(tab)
        fresh = tab not in self._panels
        panel = self.panel(tab)
        if not fresh:
            panel.reload()

    def _on_index_changed(self, index: int) -> None:
        tab = TABS[index]
        self.pages.setCurrentWidget(self._hosts[tab])
        self._refresh(tab)
        self.tab_changed.emit(tab)


def build_recordings_page(win) -> QWidget:
    def make_library():
        from ui.dialogs.recordings_library import RecordingsLibraryPanel

        return RecordingsLibraryPanel(win.recordings_dir)

    def make_scheduled():
        from ui.scheduled_recordings_dialog import ScheduledRecordingsPanel

        # La cancelación para además la grabación en curso (bandeja).
        panel = ScheduledRecordingsPanel(cancel_scheduled=win.tray.cancel_scheduled)
        # El título de la sección ya dice «Grabaciones»: se omite el del panel.
        title = panel.findChild(QLabel, "dialogTitle")
        if title is not None:
            title.hide()
        return panel

    def make_recurring():
        from ui.recurring_dialog import RecurringRecordingsPanel

        return RecurringRecordingsPanel(win.tv_channels_data)

    page = RecordingsPage({
        TAB_LIBRARY: make_library, TAB_SCHEDULED: make_scheduled, TAB_RECURRING: make_recurring,
    })
    win.recordings_page = page
    return page


def select_recordings_tab(win, tab: str) -> None:
    """Abre Grabaciones (si no lo está) en la pestaña indicada."""
    if tab not in TABS:
        raise ValueError(f"Pestaña desconocida: {tab}")
    button = win.nav_group.button(NAV_RECORDINGS)
    if button is not None and win.stack.currentWidget() is not win.recordings_page:
        button.click()
    win.recordings_page.set_tab(tab)  # emite tab_changed si cambia
