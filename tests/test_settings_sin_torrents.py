"""El diálogo de ajustes debe funcionar sin el módulo privado de torrents (edición Free)."""

import pytest
from PySide6.QtWidgets import QApplication

from core import config as cfg
from ui.dialogs import settings as settings_module
from ui.dialogs.settings import SettingsDialog


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_dialogo_sin_modulo_de_torrents_no_muestra_el_panel(app, monkeypatch):
    # En Free core.torrent_client no existe: el import falla y queda en None.
    monkeypatch.setattr(settings_module, "enumerar_interfaces", None)
    ajustes = dict(cfg.DEFAULT_SETTINGS)
    ajustes.pop("torrent_interfaz", None)

    dialogo = SettingsDialog(ajustes)

    assert dialogo.torrent_interfaz_combo is None
    assert "torrent_interfaz" not in dialogo.get_settings()
