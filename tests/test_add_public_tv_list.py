"""
Pruebas de "Añadir lista pública de TV…" (AddPublicTvListDialog +
LibraryController.open_add_public_tv_list_dialog) -- ver
ui/dialogs/add_public_tv_list.py y ui/library_controller.py.
"""
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QDialog

from core import channels as tv_channels
from ui.dialogs import AddPublicTvListDialog
from ui.library_controller import LibraryController


def _app():
    return QApplication.instance() or QApplication([])


def test_dialog_defaults_to_spain_and_exposes_selection():
    _app()
    dialog = AddPublicTvListDialog()
    assert dialog.selected_source_url() == tv_channels.playlist_url_for("ES")
    assert dialog.selected_source_name()

    idx = dialog.entry_combo.findData("FR")
    assert idx >= 0
    dialog.entry_combo.setCurrentIndex(idx)
    assert dialog.selected_source_url() == tv_channels.playlist_url_for("FR")


def test_dialog_switches_between_curated_kinds():
    _app()
    dialog = AddPublicTvListDialog()
    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("category"))
    dialog.entry_combo.setCurrentIndex(dialog.entry_combo.findData("news"))
    assert dialog.selected_source_url() == "https://iptv-org.github.io/iptv/categories/news.m3u"

    dialog.kind_combo.setCurrentIndex(dialog.kind_combo.findData("language"))
    assert dialog.entry_combo.findData("news") == -1
    dialog.entry_combo.setCurrentIndex(dialog.entry_combo.findData("spa"))
    assert dialog.selected_source_url() == "https://iptv-org.github.io/iptv/languages/spa.m3u"


def test_open_add_public_tv_list_dialog_fetches_playlist_url_for_chosen_country(monkeypatch):
    """
    Al aceptar el diálogo con un país elegido, debe lanzarse un FetchWorker
    sobre exactamente tv_channels.playlist_url_for(código) -- el mismo
    origen que usa el catálogo por defecto para ese país -- sin que el
    usuario haya escrito ninguna URL, y el resultado debe entrar por el
    mismo callback que usa la importación M3U normal (_on_playlist_fetched
    con entry_type="tv").
    """
    _app()

    class _FakeDialog:
        def __init__(self, parent=None):
            pass

        def exec(self):
            return QDialog.Accepted

        def selected_source_url(self):
            return tv_channels.playlist_url_for("FR")

        def selected_source_name(self):
            return "Francia"

    monkeypatch.setattr("ui.library_controller.AddPublicTvListDialog", _FakeDialog)

    started_workers = []

    class _FakeWorker:
        def __init__(self, fn, *args):
            self.fn = fn
            self.args = args
            self.done = SimpleNamespace(connect=lambda cb: started_workers.append((fn, args, cb)))

        def start(self):
            pass

    monkeypatch.setattr("ui.library_controller.FetchWorker", _FakeWorker)

    win = SimpleNamespace(statusBar=lambda: SimpleNamespace(showMessage=lambda *a, **k: None))
    controller = LibraryController(win)

    controller.open_add_public_tv_list_dialog()

    assert len(started_workers) == 1
    fn, args, _cb = started_workers[0]
    assert fn is LibraryController._fetch_and_parse_playlist
    assert args == (tv_channels.playlist_url_for("FR"),)
    assert win._import_worker is not None


def test_imported_channels_with_unplayable_schemes_are_dropped(monkeypatch):
    """Una lista de terceros no puede colar file:/javascript: en el catálogo."""
    _app()
    warnings = []
    monkeypatch.setattr("ui.library_controller.QMessageBox.warning", lambda *a, **k: warnings.append(a))

    win = SimpleNamespace(
        _is_closing=False, tv_channels_data=[], radio_stations_data=[],
        statusBar=lambda: SimpleNamespace(showMessage=lambda *a, **k: None),
    )
    controller = LibraryController(win)
    parsed = [
        tv_channels.Channel(name="Mala 1", url="file:///C:/Windows/win.ini"),
        tv_channels.Channel(name="Mala 2", url="javascript:alert(1)"),
    ]
    controller._on_playlist_fetched(parsed, "tv")

    assert warnings and win.tv_channels_data == []
