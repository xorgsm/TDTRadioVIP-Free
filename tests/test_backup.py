import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from core import backup


def test_backup_preserves_stream_health_for_the_active_profile(tmp_path, monkeypatch):
    app_data = tmp_path / "app"
    profile_data = tmp_path / "profile"
    app_data.mkdir()
    profile_data.mkdir()
    health_path = profile_data / "stream_health.json"
    health = {"version": 1, "streams": [{"kind": "tv", "url": "https://stream.example", "history": []}]}
    health_path.write_text(json.dumps(health), encoding="utf-8")
    monkeypatch.setattr(backup, "get_app_data_dir", lambda: app_data)
    monkeypatch.setattr(backup, "get_profile_data_dir", lambda: profile_data)

    archive = tmp_path / "backup.json"
    backup.export_backup(str(archive))
    payload = json.loads(archive.read_text(encoding="utf-8"))

    assert payload["stream_health"] == health

    health_path.unlink()
    assert "stream_health" in backup.import_backup(str(archive))
    assert json.loads(health_path.read_text(encoding="utf-8")) == health


def test_backup_includes_recordings_reminders_and_recurring_rules(tmp_path, monkeypatch):
    # Antes el backup solo cubría favoritos/historial/canales propios y se
    # perdían silenciosamente las grabaciones programadas y las reglas
    # recurrentes al restaurar en otro PC -- ver core/backup.py.
    app_data = tmp_path / "app"
    profile_data = tmp_path / "profile"
    app_data.mkdir()
    profile_data.mkdir()

    (profile_data / "epg_recordings.json").write_text(
        json.dumps([{"tvg_id": "la1", "channel_name": "La 1", "channel_url": "https://tv",
                     "title": "Telediario", "start": "20260824120000", "stop": "20260824130000"}]),
        encoding="utf-8"
    )
    (profile_data / "epg_reminders.json").write_text(
        json.dumps([{"tvg_id": "la1", "channel_name": "La 1", "title": "Telediario",
                     "start": "20260824120000"}]), encoding="utf-8"
    )
    (profile_data / "recurring_recordings.json").write_text(
        json.dumps([{"id": "rule-1", "channel_name": "La 1", "channel_url": "https://tv",
                     "days": [0, 1]}]), encoding="utf-8"
    )
    (profile_data / "recurring_recordings_sync.json").write_text(
        json.dumps({"rule-1": "2026-08-24"}), encoding="utf-8"
    )
    (profile_data / "tv_channels_hidden.json").write_text(
        json.dumps(["Canal oculto"]), encoding="utf-8"
    )

    monkeypatch.setattr(backup, "get_app_data_dir", lambda: app_data)
    monkeypatch.setattr(backup, "get_profile_data_dir", lambda: profile_data)

    archive = tmp_path / "backup.json"
    backup.export_backup(str(archive))
    payload = json.loads(archive.read_text(encoding="utf-8"))

    assert payload["epg_recordings"][0]["title"] == "Telediario"
    assert payload["recurring_recordings_sync"] == {"rule-1": "2026-08-24"}
    assert payload["hidden_tv_channels"] == ["Canal oculto"]

    for name in (
        "epg_recordings.json", "epg_reminders.json", "recurring_recordings.json",
        "recurring_recordings_sync.json", "tv_channels_hidden.json",
    ):
        (profile_data / name).unlink()

    restored = backup.import_backup(str(archive))
    assert "epg_recordings" in restored
    assert "recurring_recordings_sync" in restored
    assert json.loads((profile_data / "tv_channels_hidden.json").read_text(encoding="utf-8")) == ["Canal oculto"]


def test_automatic_backup_applies_interval_and_retention(tmp_path, monkeypatch):
    def fake_export(path):
        with open(path, "w", encoding="utf-8") as output:
            output.write("{}")

    monkeypatch.setattr(backup, "export_backup", fake_export)
    now = datetime(2026, 8, 24, 12, 0, 0)
    for index in range(3):
        old = tmp_path / f"TDTRadioVIP_auto_old{index}.json"
        old.write_text("{}", encoding="utf-8")
        timestamp = (now - timedelta(days=index + 2)).timestamp()
        os.utime(old, (timestamp, timestamp))

    result = backup.create_automatic_backup(tmp_path, retention=2, now=now)
    assert result is not None
    assert len(list(tmp_path.glob("TDTRadioVIP_auto_*.json"))) == 2
    assert backup.create_automatic_backup(tmp_path, retention=2, now=now) is None


def test_import_rejects_oversized_backup_before_reading(tmp_path, monkeypatch):
    archive = tmp_path / "backup.json"
    archive.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(backup, "MAX_BACKUP_BYTES", 1)

    with pytest.raises(ValueError, match="tamaño máximo"):
        backup.import_backup(str(archive))


def test_import_size_limit_is_enforced_again_during_read(tmp_path, monkeypatch):
    archive = tmp_path / "backup.json"
    archive.write_bytes(b"{}")
    monkeypatch.setattr(backup, "MAX_BACKUP_BYTES", 1)
    real_stat = Path.stat

    def stale_small_stat(path, *args, **kwargs):
        result = real_stat(path, *args, **kwargs)
        if path == archive:
            return type("Stat", (), {"st_size": 0})()
        return result

    monkeypatch.setattr(Path, "stat", stale_small_stat)

    with pytest.raises(ValueError, match="tamaño máximo"):
        backup.import_backup(str(archive))


def test_future_dated_backup_does_not_disable_automatic_backups(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "export_backup", lambda path: Path(path).write_text("{}"))
    now = datetime(2026, 8, 31, 12, 0, 0)
    future = tmp_path / "TDTRadioVIP_auto_future.json"
    future.write_text("{}", encoding="utf-8")
    future_timestamp = (now + timedelta(days=30)).timestamp()
    os.utime(future, (future_timestamp, future_timestamp))

    assert backup.create_automatic_backup(tmp_path, now=now) is not None


def test_automatic_backup_ignores_matching_directories(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "export_backup", lambda path: Path(path).write_text("{}"))
    (tmp_path / "TDTRadioVIP_auto_fake.json").mkdir()

    result = backup.create_automatic_backup(tmp_path, now=datetime(2026, 8, 31, 12, 0, 0))

    assert result is not None


def _import_settings(tmp_path, monkeypatch, settings):
    app_data = tmp_path / "app"
    profile_data = tmp_path / "profile"
    app_data.mkdir(exist_ok=True)
    profile_data.mkdir(exist_ok=True)
    monkeypatch.setattr(backup, "get_app_data_dir", lambda: app_data)
    monkeypatch.setattr(backup, "get_profile_data_dir", lambda: profile_data)
    archive = tmp_path / "backup.json"
    archive.write_text(json.dumps({
        "app": "TDT & Radio VIP",
        "backup_format_version": backup.BACKUP_FORMAT_VERSION,
        "settings": settings,
    }), encoding="utf-8")
    backup.import_backup(str(archive))
    return json.loads((app_data / "settings.json").read_text(encoding="utf-8"))


def test_import_drops_settings_with_the_wrong_type(tmp_path, monkeypatch):
    saved = _import_settings(tmp_path, monkeypatch, {
        "catalog_card_size": [1, 2],
        "volume": "alto",
        "onboarding_shown": 1,
        "accent_color": "#112233",
    })
    assert "catalog_card_size" not in saved
    assert "volume" not in saved
    assert "onboarding_shown" not in saved
    assert saved["accent_color"] == "#112233"


@pytest.mark.parametrize("key", ["epg_url", "update_check_url", "tv_playlist_url"])
@pytest.mark.parametrize("value", ["file:///C:/secreto.xml", "ftp://x/y", "javascript:alert(1)", "//host/share"])
def test_import_drops_urls_that_are_not_http(tmp_path, monkeypatch, key, value):
    saved = _import_settings(tmp_path, monkeypatch, {key: value})
    assert key not in saved


def test_import_keeps_valid_http_urls_and_empty_values(tmp_path, monkeypatch):
    saved = _import_settings(tmp_path, monkeypatch, {
        "epg_url": "https://example.com/guia.xml",
        "tv_playlist_url": "",
        "recordings_dir": None,
        "ajuste_desconocido": {"a": 1},
    })
    assert saved["epg_url"] == "https://example.com/guia.xml"
    assert saved["tv_playlist_url"] == ""
    assert saved["recordings_dir"] is None
    assert saved["ajuste_desconocido"] == {"a": 1}


@pytest.mark.parametrize("section,value", [
    ("settings", []),
    ("favorites", [42]),
    ("history", [{"type": "tv", "name": 42}]),
    ("custom_tv_channels", [{"name": "TV", "url": 42}]),
    ("custom_radio_stations", [{"name": "Radio", "url": [], "bitrate": 0}]),
    ("hidden_tv_channels", [42]),
    ("hidden_radio_stations", [{}]),
    ("tv_channels_failcount", {"TV": []}),
    ("radio_stations_failcount", {"Radio": True}),
    ("stream_health", {"streams": [42]}),
    ("torrent_history", [{"name": "archivo", "path": 42}]),
    ("epg_recordings", [{"tvg_id": "la1"}]),
    ("epg_reminders", [{"tvg_id": "la1"}]),
    ("recurring_recordings", [{"id": "1", "channel_name": "TV", "channel_url": "url", "days": ["lunes"]}]),
    ("recurring_recordings_sync", {"1": []}),
])
def test_import_rejects_invalid_sections_without_writing(tmp_path, monkeypatch, section, value):
    app_data = tmp_path / "app"
    profile_data = tmp_path / "profile"
    app_data.mkdir()
    profile_data.mkdir()
    existing = app_data / "settings.json"
    existing.write_text('{"volume": 10}', encoding="utf-8")
    monkeypatch.setattr(backup, "get_app_data_dir", lambda: app_data)
    monkeypatch.setattr(backup, "get_profile_data_dir", lambda: profile_data)
    archive = tmp_path / "backup.json"
    payload = {"app": "TDT & Radio VIP", "backup_format_version": backup.BACKUP_FORMAT_VERSION,
               "settings": {"volume": 20}, "favorites": [{"type": "tv", "name": "TV"}]}
    payload[section] = value
    archive.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match=section):
        backup.import_backup(str(archive))

    assert existing.read_text(encoding="utf-8") == '{"volume": 10}'
    assert list(profile_data.iterdir()) == []
