"""Diálogo "Añadir lista pública de TV…": la lista de un país sin pegar URLs."""
from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QVBoxLayout

from core import public_sources
from ui.visual import set_surface

from ui.dialogs._common import _header, _panel


class AddPublicTvListDialog(QDialog):
    """
    Añadir una lista pública de TV (por país, categoría, idioma o región)
    sin buscar ni pegar ninguna URL -- a diferencia de ImportPlaylistDialog,
    aquí el origen no lo escribe el usuario: sale del catálogo curado de
    core.public_sources, que para un país es la misma URL que usa
    CatalogLoadController con el país configurado en Preferencias.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        set_surface(self, "dialog")
        self.setWindowTitle("Añadir lista pública de TV")
        self.setMinimumWidth(440)

        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.setContentsMargins(20, 18, 20, 18)
        root.addLayout(_header(
            "Añadir lista pública de TV",
            "Elige un país, una categoría, un idioma o una región y se "
            "añadirán a tu lista personalizada los canales de su lista "
            "pública (iptv-org), sin duplicar los que ya tengas. No hace "
            "falta buscar ni pegar ninguna URL.",
        ))

        panel, form = _panel("Lista")
        self.kind_combo = QComboBox()
        for kind, label in public_sources.KIND_LABELS:
            self.kind_combo.addItem(label, kind)
        self.entry_combo = QComboBox()
        form.addRow("Tipo:", self.kind_combo)
        form.addRow("Lista de:", self.entry_combo)
        self.kind_combo.currentIndexChanged.connect(self._fill_entries)
        self._fill_entries()
        root.addWidget(panel)
        root.addStretch(1)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setObjectName("primaryButton")
        buttons.button(QDialogButtonBox.Ok).setText("Añadir")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _fill_entries(self) -> None:
        kind = self.kind_combo.currentData()
        self.entry_combo.clear()
        for key, label in public_sources.entries_for(kind):
            self.entry_combo.addItem(label, key)
        if kind == public_sources.KIND_COUNTRY:
            idx = self.entry_combo.findData("ES")
            self.entry_combo.setCurrentIndex(max(idx, 0))

    def selected_source_url(self) -> str | None:
        return public_sources.source_url(
            self.kind_combo.currentData(), self.entry_combo.currentData()
        )

    def selected_source_name(self) -> str:
        return self.entry_combo.currentText()
