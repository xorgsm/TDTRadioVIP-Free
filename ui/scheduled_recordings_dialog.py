"""Centro de próximas grabaciones EPG y recurrentes materializadas."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)

from core import recording_schedule
from ui.visual import set_surface


def _format_xmltv(value: str) -> str:
    try:
        return datetime.strptime(value[:14], "%Y%m%d%H%M%S").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return value or "Hora desconocida"


class ScheduledRecordingsPanel(QWidget):
    """Lista de próximas grabaciones; reutilizable fuera del diálogo."""

    def __init__(self, cancel_scheduled=recording_schedule.remove_scheduled, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        # Quien aloja el panel pasa la cancelación que además detiene una
        # grabación en curso (TrayReminderController.cancel_scheduled).
        self._cancel_scheduled = cancel_scheduled

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Próximas grabaciones")
        title.setObjectName("dialogTitle")
        root.addWidget(title)
        subtitle = QLabel(
            "Reservas creadas desde la guía y reglas recurrentes ya preparadas para grabar."
        )
        subtitle.setObjectName("dialogSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self.list_widget = QListWidget()
        root.addWidget(self.list_widget, 1)

        actions = QHBoxLayout()
        refresh = QPushButton("Actualizar")
        refresh.clicked.connect(self.reload)
        actions.addWidget(refresh)
        self.cancel_btn = QPushButton("Cancelar seleccionada")
        self.cancel_btn.clicked.connect(self._cancel_selected)
        actions.addWidget(self.cancel_btn)
        actions.addStretch(1)
        root.addLayout(actions)
        self.reload()

    def reload(self) -> None:
        self.list_widget.clear()
        status_labels = {"pending": "Pendiente", "recording": "Grabando", "error": "Fallida"}
        records = sorted(recording_schedule.load_scheduled(), key=lambda rec: rec.start)
        for rec in records:
            text = (
                f"{_format_xmltv(rec.start)} · {rec.channel_name}\n"
                f"{rec.title} · {status_labels.get(rec.status, rec.status)}"
            )
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, (rec.tvg_id, rec.title, rec.start))
            self.list_widget.addItem(item)
        if not records:
            empty = QListWidgetItem("No hay grabaciones programadas.")
            empty.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(empty)
        self.cancel_btn.setEnabled(bool(records))

    def _cancel_selected(self):
        item = self.list_widget.currentItem()
        identity = item.data(Qt.UserRole) if item else None
        if not identity:
            return
        self._cancel_scheduled(*identity)
        self.reload()


class ScheduledRecordingsDialog(QDialog):
    def __init__(self, parent=None, cancel_scheduled=recording_schedule.remove_scheduled):
        super().__init__(parent)
        set_surface(self, "dialog")
        self.setWindowTitle("Centro de grabaciones programadas")
        self.setMinimumSize(620, 420)

        root = QVBoxLayout(self)
        self.panel = ScheduledRecordingsPanel(cancel_scheduled, self)
        root.addWidget(self.panel, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.accept)
        root.addWidget(buttons)

        self.list_widget = self.panel.list_widget
        self.cancel_btn = self.panel.cancel_btn

    def _reload(self):
        self.panel.reload()

    def _cancel_selected(self):
        self.panel._cancel_selected()
