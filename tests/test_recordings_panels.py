"""Paneles de Grabaciones reutilizables fuera de sus diálogos."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

from core import recording_schedule
from core import recurring_recordings as rr
from ui.dialogs.recordings_library import RecordingsLibraryDialog, RecordingsLibraryPanel
from ui.recurring_dialog import RecurringRecordingsDialog, RecurringRecordingsPanel
from ui.scheduled_recordings_dialog import ScheduledRecordingsDialog, ScheduledRecordingsPanel

_app = QApplication.instance() or QApplication([])


@pytest.fixture
def profile_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(rr, "get_profile_data_dir", lambda: tmp_path)
    monkeypatch.setattr(recording_schedule, "get_profile_data_dir", lambda: tmp_path)
    return tmp_path


def _sched(title="Noticias", start="20260101200000"):
    return recording_schedule.ScheduledRecording(
        tvg_id="la1", channel_name="La 1", channel_url="http://x/la1",
        title=title, start=start, stop="20260101210000",
    )


def _check_widget(panel):
    assert isinstance(panel, QWidget)
    assert panel.testAttribute(Qt.WA_StyledBackground)
    assert panel.minimumSizeHint().width() <= 560
    assert panel.minimumWidth() <= 560
    assert callable(panel.reload)


def test_library_panel_standalone_and_reload(tmp_path):
    panel = RecordingsLibraryPanel(str(tmp_path))
    _check_widget(panel)
    assert panel.table.rowCount() == 0
    assert not panel.open_btn.isEnabled()
    (tmp_path / "a.mp4").write_bytes(b"x")
    panel.reload()
    assert panel.table.rowCount() == 1
    assert panel.open_btn.isEnabled()


def test_scheduled_panel_standalone_reload_and_cancel(profile_dir):
    calls = []
    panel = ScheduledRecordingsPanel(lambda *identity: calls.append(identity))
    _check_widget(panel)
    assert not panel.cancel_btn.isEnabled()
    recording_schedule.add_scheduled(_sched())
    panel.reload()
    assert panel.cancel_btn.isEnabled()
    panel.list_widget.setCurrentRow(0)
    panel.cancel_btn.click()
    assert calls == [("la1", "Noticias", "20260101200000")]


def test_recurring_panel_standalone_and_reload(profile_dir):
    panel = RecurringRecordingsPanel([])
    _check_widget(panel)
    assert panel.list_widget.count() == 0
    rr.add_rule("La 1", "http://x/la1", [0], "20:00", 60)
    panel.reload()
    assert panel.list_widget.count() == 1


def test_dialogs_still_host_panels(profile_dir, tmp_path):
    lib = RecordingsLibraryDialog(str(tmp_path))
    assert isinstance(lib.findChild(RecordingsLibraryPanel), RecordingsLibraryPanel)
    called = []
    sched = ScheduledRecordingsDialog(None, cancel_scheduled=lambda *a: called.append(a))
    assert isinstance(sched.findChild(ScheduledRecordingsPanel), ScheduledRecordingsPanel)
    rec = RecurringRecordingsDialog(None, [])
    assert isinstance(rec.findChild(RecurringRecordingsPanel), RecurringRecordingsPanel)
