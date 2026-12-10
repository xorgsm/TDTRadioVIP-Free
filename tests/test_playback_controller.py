"""
Cobertura de la lógica de ui/playback_controller.py: grabación frente a
zapeo, reintentos y fuentes de respaldo, auto-salto de canal, aviso de
auto-ocultar, fin de emisión con cola, y ajustes de volumen/silencio.

La ventana es un MagicMock (cualquier widget que toque el controlador
existe y acepta llamadas) con el estado relevante fijado a mano. Los
efectos visuales (fundido del título, logo, EPG) y QTimer se sustituyen:
lo que se prueba es la decisión de qué hacer, no el dibujo.
"""
from unittest.mock import MagicMock, Mock

import pytest

from ui import playback_controller as pc_module
from ui.playback_controller import PlaybackController


@pytest.fixture
def timers(monkeypatch):
    """Recoge las funciones programadas con QTimer.singleShot sin ejecutarlas."""
    pendientes = []
    timer = Mock()
    timer.singleShot.side_effect = lambda ms, fn: pendientes.append(fn)
    monkeypatch.setattr(pc_module, "QTimer", timer)
    return pendientes


@pytest.fixture
def stores(monkeypatch):
    tv = Mock(record_channel_failure=Mock(return_value=1))
    radio = Mock(record_channel_failure=Mock(return_value=1))
    monkeypatch.setattr(pc_module, "tv_channels", tv)
    monkeypatch.setattr(pc_module, "radio_stations", radio)
    monkeypatch.setattr(pc_module, "hist_store", Mock(add_entry=Mock(return_value=[])))
    monkeypatch.setattr(pc_module, "fav_store", Mock(is_favorite=Mock(return_value=False)))
    monkeypatch.setattr(pc_module, "recording_schedule", Mock())
    monkeypatch.setattr(pc_module, "make_glow", Mock())
    monkeypatch.setattr(pc_module, "QMessageBox", Mock())
    monkeypatch.setattr(pc_module, "show_toast", Mock())
    monkeypatch.setattr(pc_module.cfg, "save_settings", Mock(return_value=True))
    return SimpleStores(tv, radio)


class SimpleStores:
    def __init__(self, tv, radio):
        self.tv = tv
        self.radio = radio


@pytest.fixture
def win():
    w = MagicMock()
    w.recorder.is_recording = False
    w.recorder.is_stopping = False
    w.recorder.stop.return_value = ("C:/grab/x.mp4", True)
    w._scheduled_recording_active = None
    w._playback_token = 0
    w._playback_failed = False
    w._auto_skip_count = 0
    w._active_list = None
    w._active_item = None
    w._audio_only_tv = False
    w._current_alternate_urls = []
    w.current_url = None
    w.current_type = None
    w.current_name = None
    w.volume_slider.value.return_value = 70
    w.mute_btn.isChecked.return_value = False
    w.queue.has_items.return_value = False
    w.settings = {}
    w.radio_stations_data = []
    return w


@pytest.fixture
def ctrl(win, timers, stores, monkeypatch):
    controller = PlaybackController(win)
    for nombre in ("_pulse_now_playing", "update_now_logo", "update_epg_display",
                   "_set_play_button_state", "_update_favorite_button_icon"):
        monkeypatch.setattr(controller, nombre, Mock())
    return controller


def _playing(win, url="https://stream.test/la1", name="La 1", kind="tv"):
    win.current_url, win.current_name, win.current_type = url, name, kind


# --------------------------------------------------------------------------
# Grabación frente a zapeo / parar
# --------------------------------------------------------------------------

def test_play_saves_logo_epg_id_and_backups_in_history(ctrl, win):
    ctrl.play("tv", "La 1", "https://stream.test/la1", "la1", "https://logo/la1",
              ["https://respaldo/la1"])

    pc_module.hist_store.add_entry.assert_called_once_with(
        "tv", "La 1", "https://stream.test/la1", logo="https://logo/la1", tvg_id="la1",
        alternate_urls=["https://respaldo/la1"],
    )


def test_play_completes_a_favorite_with_epg_id_and_backups(ctrl, win):
    pc_module.fav_store.is_favorite.return_value = True
    pc_module.fav_store.complete_favorite.return_value = ["favs actualizados"]

    ctrl.play("tv", "La 1", "https://stream.test/la1", "la1", "https://logo/la1",
              ["https://respaldo/la1"])

    pc_module.fav_store.complete_favorite.assert_called_once_with(
        "tv", "La 1", logo="https://logo/la1", tvg_id="la1",
        alternate_urls=["https://respaldo/la1"],
    )
    assert win.favorites == ["favs actualizados"]
    win.lists.refresh_favorites_tab.assert_called()


def test_play_of_a_non_favorite_does_not_touch_favorites(ctrl, win):
    ctrl.play("tv", "La 1", "https://stream.test/la1", "la1")

    pc_module.fav_store.complete_favorite.assert_not_called()


def test_star_button_saves_epg_id_and_backups_in_favorites(ctrl, win):
    _playing(win)
    win.current_logo, win.current_tvg_id = "https://logo/la1", "la1"
    win._current_alternate_urls = ["https://respaldo/la1"]

    ctrl.toggle_favorite_current()

    pc_module.fav_store.toggle_favorite.assert_called_once_with(
        "tv", "La 1", "https://stream.test/la1", "https://logo/la1",
        tvg_id="la1", alternate_urls=["https://respaldo/la1"],
    )


def test_zapping_stops_a_manual_recording(ctrl, win):
    win.recorder.is_recording = True

    ctrl.play("tv", "Antena 3", "https://stream.test/a3")

    win.recorder.stop.assert_called_once()


def test_zapping_invalidates_pending_timers_before_stopping_the_recording(ctrl, win):
    """Parar la grabación bombea eventos: un reintento o auto-salto pendiente
    con el token aún válido se ejecutaba dentro y lanzaba un play() anidado."""
    win.recorder.is_recording = True
    token_inicial = win._playback_token
    token_al_parar = []
    win.recorder.stop.side_effect = lambda **k: (token_al_parar.append(win._playback_token), ("x.mp4", True))[1]

    ctrl.play("tv", "Antena 3", "https://stream.test/a3")

    assert token_al_parar == [token_inicial + 1]
    assert win._playback_token == token_inicial + 1  # y play() no lo sube dos veces


def test_stop_button_invalidates_pending_timers_before_stopping_the_recording(ctrl, win, monkeypatch):
    # stop_playback() pinta un QPixmap real: sin esto aborta sin QApplication.
    monkeypatch.setattr(pc_module, "app_icons", Mock())
    win.recorder.is_recording = True
    _playing(win)
    token_inicial = win._playback_token
    token_al_parar = []
    win.recorder.stop.side_effect = lambda **k: (token_al_parar.append(win._playback_token), ("x.mp4", True))[1]

    ctrl.stop_playback()

    assert token_al_parar and token_al_parar[0] > token_inicial


def test_zapping_does_not_stop_a_scheduled_recording(ctrl, win):
    """Una grabación programada arrancó sola, con su propio canal y hora de
    fin: cambiar lo que se está viendo no puede cortarla."""
    win.recorder.is_recording = True
    win._scheduled_recording_active = Mock(tvg_id="la1", title="Noticias", start="x")

    ctrl.play("tv", "Antena 3", "https://stream.test/a3")

    win.recorder.stop.assert_not_called()
    pc_module.recording_schedule.mark_done.assert_not_called()
    assert win._scheduled_recording_active is not None


def test_stop_button_does_not_stop_a_scheduled_recording(ctrl, win):
    win.recorder.is_recording = True
    win._scheduled_recording_active = Mock()
    _playing(win)

    ctrl.stop_playback()

    win.recorder.stop.assert_not_called()
    win.player.stop.assert_called()
    assert win.current_url is None


def test_stop_button_stops_a_manual_recording(ctrl, win):
    win.recorder.is_recording = True
    _playing(win)

    ctrl.stop_playback()

    win.recorder.stop.assert_called_once()


def test_record_button_stops_scheduled_recording_and_clears_schedule(ctrl, win):
    """El botón de grabar sí es una acción explícita sobre la grabación."""
    win.recorder.is_recording = True
    activa = Mock(tvg_id="la1", title="Noticias", start="20260925210000")
    win._scheduled_recording_active = activa

    ctrl.toggle_recording()

    win.recorder.stop.assert_called_once()
    pc_module.recording_schedule.mark_done.assert_called_once_with("la1", "Noticias", "20260925210000")
    assert win._scheduled_recording_active is None


def test_record_button_ignored_while_a_stop_is_in_progress(ctrl, win):
    """La parada bombea eventos: un segundo clic/atajo a mitad no debe
    arrancar otra parada ni otra grabacion."""
    win.recorder.is_recording = True
    win.recorder.is_stopping = True

    ctrl.toggle_recording()

    win.recorder.stop.assert_not_called()
    win.recorder.start.assert_not_called()


def test_record_stop_uses_a_pump_that_excludes_user_input(ctrl, win):
    win.recorder.is_recording = True

    ctrl.toggle_recording()

    assert win.recorder.stop.call_args.kwargs["on_wait"] is pc_module.pump_events_without_input


# --------------------------------------------------------------------------
# play()
# --------------------------------------------------------------------------

def test_play_tv_updates_state_and_schedules_confirmation(ctrl, win, timers):
    ctrl.play("tv", "La 1", "https://stream.test/la1", "La1.es", "logo.png", ["https://b"])

    win.player.play.assert_called_once_with("https://stream.test/la1")
    win.player.set_volume.assert_called_with(70)
    assert (win.current_type, win.current_name, win.current_url) == ("tv", "La 1", "https://stream.test/la1")
    assert win._current_alternate_urls == ["https://b"]
    assert win._playback_token == 1
    assert len(timers) == 1


def test_play_radio_starts_equalizer(ctrl, win):
    ctrl.play("radio", "Cadena SER", "https://stream.test/ser")

    win.player_stack.setCurrentWidget.assert_called_with(win.equalizer)
    win.equalizer.start.assert_called_once()


def test_confirmation_resets_failure_counter_only_for_current_playback(ctrl, win, timers, stores):
    ctrl.play("tv", "La 1", "https://stream.test/la1")
    confirmar = timers[-1]

    confirmar()
    stores.tv.reset_channel_failures.assert_called_once_with("La 1")

    stores.tv.reset_channel_failures.reset_mock()
    ctrl.play("tv", "Antena 3", "https://stream.test/a3")  # ya se cambió de canal
    confirmar()
    stores.tv.reset_channel_failures.assert_not_called()


# --------------------------------------------------------------------------
# Errores: reintentos, fuentes de respaldo, auto-salto, auto-ocultar
# --------------------------------------------------------------------------

def test_error_retries_same_url_then_alternate_then_gives_up(ctrl, win, timers, stores):
    _playing(win)
    win._current_alternate_urls = ["https://respaldo/la1"]

    ctrl.on_player_error("caída")          # 1er fallo -> reintento programado
    timers.pop()()                          # reintento 1: misma URL
    assert win.player.play.call_args.args[0] == "https://stream.test/la1"

    ctrl.on_player_error("caída")          # 2º fallo -> reintento programado
    timers.pop()()                          # reintento 2: primera URL de respaldo
    assert win.player.play.call_args.args[0] == "https://respaldo/la1"

    ctrl.on_player_error("caída")          # 3er fallo -> ya no reintenta
    stores.tv.record_channel_failure.assert_called_once_with("La 1")


def test_stale_retry_after_channel_change_does_nothing(ctrl, win, timers):
    _playing(win)
    ctrl.on_player_error("caída")
    reintento = timers.pop()
    win._playback_token += 5  # el usuario cambió de canal
    win.player.play.reset_mock()

    reintento()

    win.player.play.assert_not_called()


def test_new_playback_gets_its_own_retry_budget(ctrl, win, timers, stores):
    """Un canal que agotó sus reintentos no puede dejar sin ellos al
    siguiente que se ponga por una vía distinta de la lista (cola, paleta,
    EPG, portada...): un corte pasajero del nuevo canal se daba por caída
    definitiva y le sumaba un fallo de auto-ocultar."""
    _playing(win)
    ctrl._recovery_attempts = ctrl.MAX_STREAM_RETRIES   # el canal anterior agotó

    ctrl.play("tv", "Antena 3", "https://stream.test/a3")
    timers.clear()                                      # _confirm_playback_ok
    ctrl.on_player_error("caída")

    assert len(timers) == 1                             # reintento programado
    stores.tv.record_channel_failure.assert_not_called()


def test_exhausted_retries_auto_skip_to_next_visible_item(ctrl, win, timers):
    _playing(win)
    ctrl._recovery_attempts = ctrl.MAX_STREAM_RETRIES
    lista = MagicMock()
    lista.count.return_value = 3
    oculto, siguiente = MagicMock(), MagicMock()
    oculto.isHidden.return_value = True
    siguiente.isHidden.return_value = False
    siguiente.data.return_value = {"type": "tv", "name": "Cuatro", "url": "https://stream.test/c4"}
    lista.item.side_effect = lambda row: {1: oculto, 2: siguiente}[row]
    lista.row.return_value = 2
    win._active_list = lista
    win._active_row = 0

    ctrl.on_player_error("caída")
    assert win._auto_skip_count == 1
    timers.pop()()

    assert win.current_name == "Cuatro"
    assert win._active_row == 2


@pytest.fixture
def catalog(win):
    """Lista de TV real (ChannelListModel + ChannelListView) con cinco
    canales en orden de fuente; "Cuatro" está sonando (activado desde la
    lista). Ordenar o filtrar el modelo renumera sus filas visibles."""
    from PySide6.QtWidgets import QApplication

    from ui.channel_model import ChannelListModel, ChannelListView
    from ui.widgets import ROLE_DATA

    QApplication.instance() or QApplication([])
    model = ChannelListModel()
    view = ChannelListView()
    view.setModel(model)
    names = ["Cuatro", "Antena 3", "La 1", "Telecinco", "La 2"]
    model.set_entries([
        {ROLE_DATA: {"type": "tv", "name": n, "url": f"https://stream.test/{i}"}}
        for i, n in enumerate(names)
    ])
    view._model_ref = model  # que el modelo viva lo mismo que la vista
    return view


def _activate(ctrl, view, name):
    from ui.widgets import ROLE_DATA

    for row in range(view.count()):
        item = view.item(row)
        if item.data(ROLE_DATA)["name"] == name:
            ctrl.activate_item(item, view)
            return
    raise AssertionError(name)


def _sort_by_name(view):
    from ui.widgets import ROLE_DATA

    view.model().sort_entries(lambda e: e[ROLE_DATA]["name"].casefold())


def _filter_names(view, *names):
    from ui.widgets import ROLE_DATA

    view.model().set_filter(lambda e: e[ROLE_DATA]["name"] in names)


def test_next_after_sorting_catalog_plays_the_following_channel(ctrl, win, catalog):
    """Al ordenar A-Z el modelo renumera sus filas: "siguiente" volvía a
    poner el mismo canal porque la fila guardada ya apuntaba a otro."""
    _activate(ctrl, catalog, "Cuatro")
    _sort_by_name(catalog)          # Antena 3, Cuatro, La 1, La 2, Telecinco

    ctrl.play_next()

    assert win.current_name == "La 1"


def test_prev_after_sorting_catalog_plays_the_previous_channel(ctrl, win, catalog):
    _activate(ctrl, catalog, "Telecinco")
    _sort_by_name(catalog)          # Antena 3, Cuatro, La 1, La 2, Telecinco

    ctrl.play_prev()

    assert win.current_name == "La 2"


def test_next_after_filtering_catalog_follows_the_visible_results(ctrl, win, catalog):
    """Buscar reduce las filas visibles: la fila guardada señalaba otro
    canal de los resultados, o quedaba fuera de rango y "siguiente" no
    hacía nada."""
    _activate(ctrl, catalog, "Telecinco")
    _filter_names(catalog, "La 1", "Telecinco", "La 2")

    ctrl.play_next()

    assert win.current_name == "La 2"


def test_next_when_active_channel_is_filtered_out_plays_first_result(ctrl, win, catalog):
    _activate(ctrl, catalog, "Telecinco")
    _filter_names(catalog, "La 1", "La 2")
    win.player.play.reset_mock()

    ctrl.play_prev()
    win.player.play.assert_not_called()

    ctrl.play_next()
    assert win.current_name == "La 1"


def test_auto_skip_after_sorting_does_not_retry_the_failed_channel(ctrl, win, timers, catalog):
    _activate(ctrl, catalog, "Cuatro")
    _sort_by_name(catalog)
    timers.clear()
    ctrl._recovery_attempts = ctrl.MAX_STREAM_RETRIES

    ctrl.on_player_error("caída")
    timers.pop()()

    assert win.current_name == "La 1"


def test_stop_forgets_the_active_channel(ctrl, win, catalog):
    _activate(ctrl, catalog, "Cuatro")
    assert win._active_item is not None

    ctrl.stop_playback()

    assert win._active_list is None
    assert win._active_item is None


def test_auto_skip_stops_after_max_attempts(ctrl, win, timers):
    _playing(win)
    ctrl._recovery_attempts = ctrl.MAX_STREAM_RETRIES
    win._active_list = MagicMock()
    win._auto_skip_count = ctrl.MAX_AUTO_SKIP

    ctrl.on_player_error("caída")

    assert timers == []
    assert win._auto_skip_count == 0


def test_autohide_is_offered_only_when_crossing_threshold(ctrl, win, stores):
    _playing(win)
    ctrl._recovery_attempts = ctrl.MAX_STREAM_RETRIES
    for fallos, avisos in ((2, 0), (3, 1), (4, 1)):
        stores.tv.record_channel_failure.return_value = fallos
        ctrl.on_player_error("caída")
        assert pc_module.show_toast.call_count == avisos


# --------------------------------------------------------------------------
# Fin de emisión, volumen, silencio, solo audio
# --------------------------------------------------------------------------

def test_end_reached_plays_next_in_queue(ctrl, win):
    _playing(win)
    win.queue.has_items.return_value = True

    ctrl.on_player_end_reached()

    win.queue.play_next.assert_called_once()
    win.equalizer.stop.assert_not_called()


def test_confirm_playback_restores_controls_after_a_recovered_stream(ctrl, win, timers, stores):
    """Tras reconectar con éxito, la interfaz seguía en estado de error: sin
    indicador «en directo», con el botón de play y el subtítulo «Reconectando…»."""
    win.player.is_playing.return_value = True
    win.now_subtitle.text.return_value = "Reconectando… intento 1/3"
    ctrl._recovery_attempts = 1

    ctrl._confirm_playback_ok("radio", "Cadena X", win._playback_token)

    win.set_live_badge_visible.assert_called_once_with(True)
    ctrl._set_play_button_state.assert_called_once_with(paused=True)
    win.now_subtitle.setText.assert_called_once_with("Radio online")


def test_confirm_playback_keeps_a_stream_title_after_recovery(ctrl, win, timers, stores):
    win.player.is_playing.return_value = True
    win.now_subtitle.text.return_value = "Artista - Tema"
    ctrl._recovery_attempts = 1

    ctrl._confirm_playback_ok("radio", "Cadena X", win._playback_token)

    win.now_subtitle.setText.assert_not_called()


def test_confirm_playback_does_not_touch_controls_on_a_normal_start(ctrl, win, timers, stores):
    win.player.is_playing.return_value = True

    ctrl._confirm_playback_ok("tv", "La 1", win._playback_token)

    win.set_live_badge_visible.assert_not_called()
    ctrl._set_play_button_state.assert_not_called()


def test_end_reached_after_stop_is_ignored(ctrl, win):
    """Un fin ya encolado en libVLC llega después de Stop: no debe arrancar el
    siguiente de la cola."""
    win.current_url = None
    win.queue.has_items.return_value = True

    ctrl.on_player_end_reached()

    win.queue.play_next.assert_not_called()
    win.equalizer.stop.assert_not_called()


def test_confirm_playback_waits_until_the_player_is_really_playing(ctrl, win, timers, stores):
    """Que no haya llegado un error no prueba que suene: sin esto, un stream
    que cae siempre pasado el margen recuperaba la cuota de reintentos en cada
    vuelta y nunca llegaba a los respaldos ni al auto-salto."""
    win.player.is_playing.return_value = False
    ctrl._recovery_attempts = 2

    ctrl._confirm_playback_ok("tv", "La 1", win._playback_token)

    assert ctrl._recovery_attempts == 2
    stores.tv.reset_channel_failures.assert_not_called()
    assert len(timers) == 1                              # vuelve a comprobar


def test_confirm_playback_resets_budget_once_playing(ctrl, win, timers, stores):
    win.player.is_playing.return_value = True
    ctrl._recovery_attempts = 2

    ctrl._confirm_playback_ok("tv", "La 1", win._playback_token)

    assert ctrl._recovery_attempts == 0
    stores.tv.reset_channel_failures.assert_called_once_with("La 1")
    assert timers == []


def test_synchronous_player_error_is_handled_for_the_new_selection(ctrl, win, timers):
    """VLC puede emitir error_occurred dentro de play(): el error debe verse
    con el canal nuevo (para reintentarlo) y la interfaz no puede quedar
    como «en directo» encima del aviso."""
    _playing(win, url="https://stream.test/anterior", name="Anterior")
    win.player.play.side_effect = lambda url: ctrl.on_player_error("VLC no disponible")

    ctrl.play("tv", "La 1", "https://stream.test/la1")

    assert win.current_url == "https://stream.test/la1"
    assert "La 1" in win.statusBar().showMessage.call_args.args[0]
    assert win._playback_failed is True
    assert win.now_subtitle.setText.call_args.args[0].startswith("⚠")
    win.set_live_badge_visible.assert_called_once_with(False)
    ctrl._set_play_button_state.assert_called_once_with(paused=False)


def test_end_reached_after_failure_is_ignored(ctrl, win):
    win._playback_failed = True
    win.queue.has_items.return_value = True

    ctrl.on_player_end_reached()

    win.queue.play_next.assert_not_called()


def test_volume_change_is_saved_and_applied_to_radio_visualizer(ctrl, win):
    win.current_type = "radio"

    ctrl.on_volume_changed(40)

    win.player.set_volume.assert_called_with(40)
    assert win.settings["volume"] == 40
    win.equalizer.set_intensity.assert_called_with(0.4)


def test_audio_only_toggle_is_persisted_and_applied_to_tv(ctrl, win):
    win.current_type = "tv"

    ctrl.toggle_audio_only_tv()

    assert win.settings["audio_only_tv"] is True
    win.player.set_video_enabled.assert_called_with(False)
    ctrl.toggle_audio_only_tv()
    win.player.set_video_enabled.assert_called_with(True)


def test_toggle_play_without_selection_only_informs(ctrl, win):
    ctrl.toggle_play()

    win.player.pause_toggle.assert_not_called()
    pc_module.QMessageBox.information.assert_called_once()


def test_manual_recording_without_playback_is_refused(ctrl, win):
    ctrl.toggle_recording()

    win.recorder.start.assert_not_called()
    win.record_btn.setChecked.assert_called_with(False)


def test_manual_recording_starts_and_schedules_alive_check(ctrl, win, timers, monkeypatch):
    monkeypatch.setattr(pc_module.rec_module.Recorder, "ffmpeg_available", staticmethod(lambda: True))
    _playing(win, kind="radio")
    win.recorder.start.return_value = "C:/grab/la1.mka"

    ctrl.toggle_recording()

    win.recorder.start.assert_called_once_with("https://stream.test/la1", "La 1", kind="radio")
    win.record_btn.setChecked.assert_called_with(True)
    assert len(timers) == 1


# --------------------------------------------------------------------------
# Atajos (tecla M / Ctrl+D / barra de tareas) y temporizador de apagado
# --------------------------------------------------------------------------

def test_toggle_mute_from_shortcut_flips_the_button_state(ctrl, win):
    estado = {"checked": False}
    win.mute_btn.isChecked.side_effect = lambda: estado["checked"]
    win.mute_btn.setChecked.side_effect = lambda value: estado.update(checked=value)

    ctrl.toggle_mute()
    win.player.set_muted.assert_called_with(True)
    ctrl.toggle_mute()
    win.player.set_muted.assert_called_with(False)


def test_toggle_favorite_takes_button_state_from_storage(ctrl, win):
    _playing(win)
    pc_module.fav_store.is_favorite.return_value = True

    ctrl.toggle_favorite_current()

    win.fav_btn.setChecked.assert_called_with(True)


def test_sleep_timeout_cancels_a_pending_reconnection(ctrl, win, timers):
    _playing(win)
    win._playback_token = 5

    ctrl.on_sleep_timeout()
    ctrl._retry_current_stream(5)

    win.player.play.assert_not_called()
    assert win._active_list is None


# --------------------------------------------------------------------------
# Progreso del programa en el dock
# --------------------------------------------------------------------------

def test_epg_tick_runs_only_for_tv_with_epg_id(ctrl, win, timers):
    tick = pc_module.QTimer.return_value

    ctrl.play("radio", "Cadena SER", "https://stream.test/ser")
    pc_module.QTimer.assert_not_called()           # radio: ni se crea

    ctrl.play("tv", "La 1", "https://stream.test/la1", "la1")
    pc_module.QTimer.assert_called_once_with(win)
    tick.setInterval.assert_called_once_with(ctrl.EPG_TICK_MS)
    tick.timeout.connect.assert_called_once_with(ctrl.update_epg_display)
    tick.start.assert_called_once()

    ctrl.play("radio", "Cadena SER", "https://stream.test/ser")
    tick.stop.assert_called_once()

    ctrl.play("tv", "La 1", "https://stream.test/la1", "la1")
    tick.stop.reset_mock()
    ctrl.stop_playback()
    tick.stop.assert_called_once()
    pc_module.QTimer.assert_called_once()          # se reutiliza el mismo


def test_epg_tick_not_started_for_tv_without_epg_id(ctrl, win, timers):
    ctrl.play("tv", "Canal sin guía", "https://stream.test/x")
    pc_module.QTimer.assert_not_called()
