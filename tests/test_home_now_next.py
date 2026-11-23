"""Ahora y después por canal (EpgController.now_next_entries), sin red."""

from datetime import datetime, timedelta
from types import SimpleNamespace

from core.epg import Programme, channel_key
from ui.epg_controller import EpgController

_FMT = "%Y%m%d%H%M%S"


def _t(delta_min):
    return (datetime.now() + timedelta(minutes=delta_min)).strftime(_FMT)


def _prog(tvg_id, title, start_min, stop_min):
    return Programme(tvg_id, title, _t(start_min), _t(stop_min))


def _ctrl(guide, channels):
    win = SimpleNamespace(epg_guide=guide, tv_channels_data=channels)
    return EpgController(win)


def _ch(n, tvg_id=None):
    return SimpleNamespace(name=f"Canal {n}", url=f"u{n}", logo="", tvg_id=tvg_id or f"c{n}")


def test_empty_guide_returns_empty_list():
    assert _ctrl({}, [_ch(1)]).now_next_entries() == []


def test_current_and_next_with_progress():
    guide = {channel_key("c1"): [
        _prog("c1", "Ahora", -30, 30),
        _prog("c1", "Luego", 30, 90),
    ]}
    entries = _ctrl(guide, [_ch(1)]).now_next_entries()
    assert len(entries) == 1
    e = entries[0]
    assert e["name"] == "Canal 1" and e["url"] == "u1" and e["type"] == "tv"
    assert e["current"].title == "Ahora"
    assert e["next"].title == "Luego"
    assert 0 < e["progress"] < 1


def test_without_next_programme_next_is_none():
    guide = {channel_key("c1"): [_prog("c1", "Ahora", -10, 10)]}
    e = _ctrl(guide, [_ch(1)]).now_next_entries()[0]
    assert e["next"] is None
    assert e["current"].title == "Ahora"


def test_invalid_dates_give_zero_progress():
    bad = Programme("c1", "Raro", "xx", "yy")
    inverted = Programme("c2", "Invertido", _t(-10), _t(-20))
    assert _ctrl({}, [])._progress(bad) == 0.0
    assert _ctrl({}, [])._progress(inverted) == 0.0
    assert _ctrl({}, [])._progress(None) == 0.0


def test_limit_caps_results():
    guide = {channel_key(f"c{i}"): [_prog(f"c{i}", "P", -5, 5)] for i in range(6)}
    channels = [_ch(i) for i in range(6)]
    assert len(_ctrl(guide, channels).now_next_entries(limit=3)) == 3


def test_non_positive_limit_returns_empty():
    guide = {channel_key("c1"): [_prog("c1", "P", -5, 5)]}
    ctrl = _ctrl(guide, [_ch(1)])
    assert ctrl.now_next_entries(limit=0) == []
    assert ctrl.now_next_entries(limit=-1) == []
