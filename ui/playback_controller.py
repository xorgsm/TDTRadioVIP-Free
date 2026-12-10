"""
Controlador de reproducción de TDT & Radio VIP.

Extraído de ui/main_window.py (antes una única clase de más de 2.000 líneas
que mezclaba construcción de interfaz, reproducción, grabación, temporizador
de apagado, navegación de listas, favoritos, historial, Chromecast y EPG).
Este módulo agrupa todo lo relacionado con "qué se está reproduciendo ahora
y cómo se controla": arrancar/parar, saltar de canal automáticamente si uno
falla, silenciar, grabar y el temporizador de apagado.

El estado real (self.win.current_type, self.win.player, self.win.recorder,
los widgets de la barra "reproduciendo ahora"...) sigue viviendo en
MainWindow, porque se lee y escribe desde muchas otras zonas de la ventana
(listas, favoritos, Chromecast, EPG) que no tiene sentido mover aquí solo
por esto — moverlo habría obligado a reescribir esos otros sitios sin
poder probar el resultado en una GUI real. Este controlador recibe la
ventana en el constructor ('window', guardada como self.win) y opera sobre
sus widgets y su estado: es una extracción de COMPORTAMIENTO, no de
estado. Sirve igual al propósito de reducir el tamaño de MainWindow — esta
lógica ya no vive mezclada con la construcción de la interfaz, la carga de
canales o el resto de secciones, y se puede leer y razonar sobre ella de
forma aislada.

Coder By X@R
"""
import logging
from datetime import datetime

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QInputDialog, QListWidget, QListWidgetItem, QMenu,
    QMessageBox,
)

from core import channels as tv_channels
from core import config as cfg
from core import epg as epg_module
from core import favorites as fav_store
from core import history as hist_store
from core import radio as radio_stations
from core import recorder as rec_module
from core import recording_schedule
from ui import icons as app_icons
from ui import palette
from ui.channel_model import ChannelListModel, ChannelListView
from ui.dock_progress import programme_progress, quality_badge
from ui.event_pump import pump_events_without_input
from ui.now_playing_bar_builder import set_quality_badge
from ui.toast import show_toast
from ui.visual import make_glow
from ui.widgets import ROLE_DATA, ROLE_HEALTH


logger = logging.getLogger(__name__)


class PlaybackController:
    """Reproducción, grabación y temporizador de apagado de MainWindow."""

    MAX_AUTO_SKIP = 6
    MAX_STREAM_RETRIES = 2
    AUTO_SKIP_DELAY_MS = 2200
    # A partir de este número de fallos SEGUIDOS del mismo canal/emisora
    # (no total histórico, ver core.channels.record_channel_failure), se
    # ofrece ocultarlo -- ver _maybe_offer_autohide().
    AUTO_HIDE_THRESHOLD = 3
    # Refresco del progreso del programa en el dock: nadie más llama a
    # update_epg_display() de forma periódica (solo al reproducir y al
    # cargar la guía). Medio minuto basta para una barra de un programa.
    EPG_TICK_MS = 30_000

    def __init__(self, window):
        self.win = window
        self._recovery_attempts = 0
        # QTimer creado al primer canal de TV con guía (ver _sync_epg_tick).
        self._epg_tick = None

    # ---------- Reproducción ----------

    def play(
        self, item_type: str, name: str, url: str, tvg_id: str = "", logo: str = "",
        alternate_urls=None,
    ):
        win = self.win
        # Antes de parar la grabación: esa parada bombea eventos y un QTimer
        # pendiente (reintento, auto-salto) con el token aún válido podía
        # ejecutarse dentro y lanzar un play() anidado que este pisaba después.
        win._playback_token += 1
        self._stop_manual_recording()
        # Cada reproducción nueva empieza con su propia cuota de reintentos.
        # Sin esto, si el canal anterior había agotado los suyos, el nuevo
        # (puesto desde la cola, la paleta, la EPG, la portada...) no se
        # reintentaba ni una vez ante un corte pasajero, se saltaba sus
        # fuentes de respaldo y se le sumaba un fallo de auto-ocultar.
        # _retry_current_stream no pasa por aquí, así que no reinicia la
        # cuota de la emisión que se está recuperando.
        self._recovery_attempts = 0

        win.player.stop()
        win.equalizer.stop()
        win._playback_failed = False
        win.retry_btn.setVisible(False)
        # En reposo el panel de vídeo está plegado (ver
        # MainWindow.set_player_panel_collapsed); stop_playback lo vuelve a
        # plegar a través de HomeController._refresh_player_idle_view.
        win.set_player_panel_collapsed(False)

        # La selección se fija ANTES de arrancar el reproductor: play() puede
        # emitir error_occurred de forma síncrona (VLC no disponible, URL
        # rechazada) y on_player_error debe verla ya, no la del canal anterior.
        win.current_type = item_type
        win.current_name = name
        win.current_url = url
        win.current_tvg_id = tvg_id
        win.current_logo = logo
        win._current_alternate_urls = list(alternate_urls or [])

        if item_type == "tv":
            win.player_stack.setCurrentWidget(win.player)
            win.player.play(url)
            win.player.set_volume(win.volume_slider.value())
            # VLCPlayer recrea su media_player en cada play() (ver
            # _recrear_media_player en player/vlc_player.py), así que la
            # pista de vídeo vuelve a activarse por defecto en cada canal
            # nuevo -- hay que reafirmar el modo "solo audio" aquí si
            # estaba activo, no solo cuando el usuario lo alterna a mano.
            self._apply_audio_only_state()
        else:
            win.player_stack.setCurrentWidget(win.equalizer)
            win.player.play(url)
            win.player.set_volume(win.volume_slider.value())
            win.equalizer.set_intensity(0.0 if win.mute_btn.isChecked() else win.volume_slider.value() / 100)
            win.equalizer.set_station(name, logo, self._find_station_tags(name))
            if not win._playback_failed:
                win.equalizer.start()

        icon = "TV" if item_type == "tv" else "FM"
        win.now_title.setText(f"{icon} · {name}")
        # Si el arranque ya falló de forma síncrona, on_player_error dejó el
        # aviso, el rótulo y el botón en estado de error: no se pisan.
        if not win._playback_failed:
            win.set_live_badge_visible(True)
            win.now_subtitle.setText("TV en directo" if item_type == "tv" else "Radio online")
            # El rótulo toma el azul/naranja de TV/Radio para que se note de un
            # vistazo qué se está escuchando sin tener que leer el subtítulo.
            self._set_rotulo_on_air()
        self.update_now_logo(logo)
        if not win._playback_failed:
            self._set_play_button_state(paused=True)
        self._pulse_now_playing()
        # Se desactivan hasta confirmar (_confirm_playback_ok) si el
        # contenido nuevo admite avance rápido -- is_seekable() de libVLC
        # no da una respuesta fiable hasta que la reproducción arranca de
        # verdad, así que dejarlos activos aquí los volvería un botón que
        # no hace nada durante ese margen en directo.
        self._update_seek_buttons_enabled(False)

        es_favorito = fav_store.is_favorite(win.favorites, item_type, name)
        win.fav_btn.setChecked(es_favorito)
        self._update_favorite_button_icon()
        if es_favorito:
            # Los favoritos guardados antes de 8.6.22 no traen tvg_id ni
            # respaldos: se completan con los de esta reproducción.
            favoritos = fav_store.complete_favorite(
                item_type, name, logo=logo, tvg_id=tvg_id,
                alternate_urls=win._current_alternate_urls,
            )
            if favoritos != win.favorites:
                win.favorites = favoritos
                win.lists.refresh_favorites_tab()

        win.history = hist_store.add_entry(
            item_type, name, url, logo=logo, tvg_id=tvg_id,
            alternate_urls=win._current_alternate_urls,
        )
        win.lists.refresh_history_tab()
        win.lists.mark_playing_everywhere()
        win.home._refresh_home_now_playing()

        self.update_epg_display()
        self._sync_epg_tick()
        self.refresh_quality_badge()

        # Si tras el margen de auto-salto esto sigue siendo lo que suena y
        # no ha fallado, se da por buena la reproducción y se resetea el
        # contador de fallos consecutivos de este canal/emisora (ver
        # on_player_error/_maybe_offer_autohide). El token evita marcar
        # como "ok" algo de lo que ya se cambió mientras tanto.
        token = win._playback_token
        QTimer.singleShot(self.AUTO_SKIP_DELAY_MS, lambda: self._confirm_playback_ok(item_type, name, token))

    def _confirm_playback_ok(self, item_type: str, name: str, token: int):
        win = self.win
        if token != win._playback_token or win._playback_failed:
            return
        if not win.player.is_playing():
            # Que no haya llegado un error no prueba que suene: con la caché de
            # red (3 s) el arranque puede tardar más que este margen. Se vuelve
            # a comprobar en vez de devolver la cuota de reintentos a una
            # emisión que cae siempre pasado el margen y nunca llegaría a las
            # fuentes de respaldo ni al auto-salto. El token corta el ciclo.
            QTimer.singleShot(
                self.AUTO_SKIP_DELAY_MS,
                lambda: self._confirm_playback_ok(item_type, name, token),
            )
            return
        recuperada = self._recovery_attempts > 0
        store = tv_channels if item_type == "tv" else radio_stations
        store.reset_channel_failures(name)
        self._recovery_attempts = 0
        if recuperada:
            # on_player_error dejó la interfaz en estado de error y
            # _retry_current_stream no la restaura: con la emisión ya sonando
            # se vuelve a mostrar «en directo» y el botón de pausa. El
            # subtítulo solo se toca si sigue siendo el de la reconexión, para
            # no pisar un título de pista (ICY) llegado entretanto.
            win.set_live_badge_visible(True)
            self._set_play_button_state(paused=True)
            if win.now_subtitle.text().startswith("Reconectando"):
                win.now_subtitle.setText("TV en directo" if item_type == "tv" else "Radio online")
        self._update_seek_buttons_enabled(win.player.is_seekable())

    def _find_station_tags(self, name: str) -> str:
        """Género/tags de Radio-Browser para 'name', o '' si no se encuentra
        (emisora personalizada, o cargada desde favoritos/historial sin
        pasar por el catálogo). Ver RadioHeroWidget.set_station()."""
        for station in self.win.radio_stations_data:
            if station.name == name:
                return station.tags
        return ""

    def update_now_logo(self, url: str):
        """Icono del tipo de contenido hasta que llegue el logo, si lo hay."""
        win = self.win
        icon = app_icons.icon_tv if win.current_type == "tv" else app_icons.icon_radio
        win.now_logo.setPixmap(icon(palette.ON_VIDEO, size=26).pixmap(26, 26))
        if not url:
            return

        # Token capturado ANTES de la carga asíncrona del logo: si el
        # usuario cambia de canal mientras se descarga/lee de caché, este
        # callback no debe poner el logo viejo en el canal NUEVO cuando por
        # fin llegue.
        token = win._playback_token

        def _on_ready(pixmap):
            if token != win._playback_token:
                return  # logo de un canal anterior que llega tarde
            win.now_logo.setPixmap(pixmap)

        win.logo_loader.load(url, _on_ready, size=44)

    def _set_rotulo_on_air(self):
        win = self.win
        win.now_rotulo.set_state("tv" if win.current_type == "tv" else "radio")

    def _pulse_now_playing(self):
        """
        Pequeño fundido de entrada en el nombre/logo de "reproduciendo
        ahora" al cambiar de canal: sin esto, el texto cambiaba de golpe y
        con canales parecidos (nombre similar, mismo logo mientras carga)
        no siempre se notaba a simple vista que había arrancado algo nuevo.
        """
        win = self.win
        effect = QGraphicsOpacityEffect(win.now_title)
        win.now_title.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", win.now_title)
        anim.setDuration(260)
        anim.setStartValue(0.25)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda: win.now_title.setGraphicsEffect(None))
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        win._now_playing_anim = anim

    def toggle_play(self):
        win = self.win
        if win.current_url is None:
            QMessageBox.information(
                win, "Nada seleccionado",
                "Elige primero un canal de TV o una emisora de radio en la lista."
            )
            return
        win.player.pause_toggle()
        playing = win.player.is_playing()
        self._set_play_button_state(paused=playing)
        win._taskbar.update_play_state(playing)
        if win.current_type == "radio":
            win.equalizer.start() if playing else win.equalizer.stop()
        win.home._refresh_home_now_playing()

    def seek(self, offset_ms: int):
        """Salta offset_ms hacia adelante (positivo) o atrás (negativo) --
        botones ⏪/⏩ de 30 s en la barra de reproducción. No hace nada en
        directo puro (ver VLCPlayer.seek_relative)."""
        win = self.win
        if win.current_url is None:
            return
        win.player.seek_relative(offset_ms)

    def _update_seek_buttons_enabled(self, enabled: bool):
        win = self.win
        win.seek_back_btn.setEnabled(enabled)
        win.seek_fwd_btn.setEnabled(enabled)

    def on_player_error(self, message: str):
        win = self.win
        win.set_live_badge_visible(False)
        win._playback_failed = True
        win.equalizer.stop()
        self._set_play_button_state(paused=False)
        win.retry_btn.setVisible(True)
        self._update_seek_buttons_enabled(False)
        win.now_subtitle.setText(f"⚠ {message}")
        win.now_rotulo.set_state("error")
        self.refresh_quality_badge()
        name = win.current_name or "el canal seleccionado"
        win.lists.mark_playing_everywhere()

        # Antes de abandonar el canal se reintenta la misma URL. Muchos
        # streams HLS fallan de forma transitoria al cambiar de segmento;
        # saltar inmediatamente al siguiente canal hacía que una caída de
        # uno o dos segundos pareciera una emisora permanentemente rota.
        if win.current_url and self._recovery_attempts < self.MAX_STREAM_RETRIES:
            token = win._playback_token
            attempt = self._recovery_attempts + 1
            win.statusBar().showMessage(
                f"«{name}» perdió la conexión. Reintentando "
                f"({attempt}/{self.MAX_STREAM_RETRIES})…",
                self.AUTO_SKIP_DELAY_MS,
            )
            QTimer.singleShot(
                self.AUTO_SKIP_DELAY_MS,
                lambda: self._retry_current_stream(token),
            )
            return

        if win.current_type and win.current_name:
            store = tv_channels if win.current_type == "tv" else radio_stations
            fallos = store.record_channel_failure(win.current_name)
            self._maybe_offer_autohide(win.current_type, win.current_name, fallos)

        if win._active_list is not None and win._auto_skip_count < self.MAX_AUTO_SKIP:
            win._auto_skip_count += 1
            token = win._playback_token
            seconds = self.AUTO_SKIP_DELAY_MS / 1000
            win.statusBar().showMessage(
                f"«{name}» no responde. Probando el siguiente en {seconds:.0f}s…", self.AUTO_SKIP_DELAY_MS
            )
            QTimer.singleShot(self.AUTO_SKIP_DELAY_MS, lambda: self.auto_skip_next(token))
        else:
            win.statusBar().showMessage(
                f"No se pudo conectar con «{name}». Puede que el servidor esté caído.", 8000
            )
            win._auto_skip_count = 0

    def _retry_current_stream(self, token: int):
        """Reconecta la emisión actual sin duplicarla en el historial."""
        win = self.win
        if token != win._playback_token or not win.current_url:
            return
        self._recovery_attempts += 1
        # El primer intento reconecta la URL original. A partir del segundo
        # se prueban las fuentes de respaldo conservadas al deduplicar el
        # catálogo M3U/Radio-Browser.
        alternate_index = self._recovery_attempts - 2
        if 0 <= alternate_index < len(win._current_alternate_urls):
            win.current_url = win._current_alternate_urls[alternate_index]
        win._playback_token += 1
        retry_token = win._playback_token
        win._playback_failed = False
        win.retry_btn.setVisible(False)
        self.refresh_quality_badge()
        win.now_subtitle.setText(
            f"Reconectando… intento {self._recovery_attempts}/{self.MAX_STREAM_RETRIES}"
        )
        self._set_rotulo_on_air()
        win.player.stop()
        win.player.play(win.current_url)
        win.player.set_volume(win.volume_slider.value())
        if win.current_type == "tv":
            self._apply_audio_only_state()
        else:
            win.equalizer.start()
        QTimer.singleShot(
            self.AUTO_SKIP_DELAY_MS,
            lambda: self._confirm_playback_ok(
                win.current_type, win.current_name, retry_token
            ),
        )

    def _maybe_offer_autohide(self, item_type: str, name: str, fallos: int):
        """
        A partir de AUTO_HIDE_THRESHOLD fallos SEGUIDOS del mismo
        canal/emisora, se ofrece ocultarlo de la lista pública con un
        aviso no bloqueante (ver ui/toast.py) en vez de un
        QMessageBox.question() modal -- esto se dispara en pleno
        auto-salto (ver on_player_error), y un diálogo modal ahí
        interrumpiría esa secuencia en vez de dejarla seguir de fondo
        mientras el usuario decide con calma.

        Solo se avisa la primera vez que se cruza el umbral (== en vez de
        >=): si el usuario descarta el aviso sin actuar, repetirlo en cada
        fallo posterior del mismo canal sería machacón.
        """
        if fallos != self.AUTO_HIDE_THRESHOLD:
            return
        win = self.win
        etiqueta = "Este canal" if item_type == "tv" else "Esta emisora"
        show_toast(
            win,
            f"«{name}» lleva {fallos} fallos seguidos. {etiqueta} podría estar caído.",
            undo_text="Ocultar",
            on_undo=lambda: win.library.hide_entries(item_type, [name]),
        )

    def on_player_end_reached(self):
        win = self.win
        # Sin emisión actual es que se paró con Stop: un fin ya encolado en
        # libVLC no debe arrancar el siguiente de la cola.
        if win._playback_failed or not win.current_url:
            return
        # Si hay algo en la cola "Reproduciendo a continuación", se pasa a
        # ello automáticamente en vez de quedarse parado — igual que hace
        # Spotify al terminar una pista con cola pendiente.
        if win.queue.has_items():
            win.queue.play_next()
            return
        self._set_play_button_state(paused=False)
        win.set_live_badge_visible(False)
        win.equalizer.stop()
        win.statusBar().showMessage("La emisión se ha detenido.", 5000)
        win.lists.mark_playing_everywhere()
        self._update_seek_buttons_enabled(False)

    def retry_playback(self):
        win = self.win
        if not win.current_url:
            return
        self.play(
            win.current_type, win.current_name, win.current_url,
            win.current_tvg_id, win.current_logo, win._current_alternate_urls,
        )

    def stop_playback(self):
        win = self.win
        # Igual que en play(): invalidar los timers pendientes antes de que la
        # parada de la grabación bombee eventos.
        win._playback_token += 1
        self._stop_manual_recording()
        win.player.stop()
        win.equalizer.stop()
        self._set_play_button_state(paused=False)
        win.set_live_badge_visible(False)
        win.now_title.setText("Nada en reproducción")
        win.now_subtitle.setText("Elige un canal o una emisora")
        win.now_rotulo.set_state("default")
        win.retry_btn.setVisible(False)
        win._playback_failed = False
        win._playback_token += 1
        win._active_list = None
        win._active_item = None
        self._update_seek_buttons_enabled(False)
        win._auto_skip_count = 0
        win.now_logo.setPixmap(app_icons.icon_play(palette.TEXT_DIM, 22).pixmap(22, 22))
        win.current_type = None
        win.current_name = None
        win.current_url = None
        win._current_alternate_urls = []
        self.update_epg_display()
        self._sync_epg_tick()
        self.refresh_quality_badge()
        win.lists.mark_playing_everywhere()
        win.home._refresh_home_now_playing()

    def on_volume_changed(self, value: int):
        win = self.win
        win.player.set_volume(value)
        win.settings["volume"] = value
        if not cfg.save_settings(win.settings):
            logger.warning("No se pudieron guardar los ajustes de reproducción")
        if win.current_type == "radio" and not win.mute_btn.isChecked():
            win.equalizer.set_intensity(value / 100)

    def toggle_mute(self):
        """Alterna el silencio desde fuera del botón (tecla M, barra de tareas)."""
        self.win.mute_btn.setChecked(not self.win.mute_btn.isChecked())
        self.apply_mute()

    def apply_mute(self):
        """Aplica el estado actual de mute_btn (el clic ya lo ha alternado)."""
        win = self.win
        muted = win.mute_btn.isChecked()
        win.player.set_muted(muted)
        # "muted" pinta el icono con palette.INK, igual que
        # #muteButton[uiVariant="info"]:checked en ui/style.py sobre el
        # fondo palette.ACCENT_TV -- mismo patrón que cast_btn/sleep_btn
        # en main_window.py.
        win.mute_btn.setIcon(app_icons.icon_speaker(palette.INK if muted else palette.ACCENT_TV, muted=muted))
        win.mute_btn.setToolTip("Activar sonido" if muted else "Silenciar")
        win._taskbar.update_mute_state(muted)
        if win.current_type == "radio":
            win.equalizer.set_intensity(0.0 if muted else win.volume_slider.value() / 100)

    def toggle_audio_only_tv(self):
        """
        Alterna el modo "solo audio" para canales de TV: desactiva la
        pista de vídeo del stream (ahorra CPU/batería, sobre todo en
        portátiles, cuando solo se quiere escuchar) y muestra el mismo
        ecualizador animado que ya se usa para radio en vez de un vídeo
        congelado o en negro. Es una preferencia persistente (se guarda en
        settings.json), no un estado de "esta reproducción concreta": se
        mantiene activa al cambiar de canal de TV -- ver la llamada a
        _apply_audio_only_state() en play().
        """
        win = self.win
        win._audio_only_tv = not win._audio_only_tv
        win.settings["audio_only_tv"] = win._audio_only_tv
        if not cfg.save_settings(win.settings):
            logger.warning("No se pudieron guardar los ajustes de reproducción")
        if win.current_type == "tv":
            self._apply_audio_only_state()
        estado = "activado" if win._audio_only_tv else "desactivado"
        win.statusBar().showMessage(f"Modo solo audio (TV) {estado}.", 5000)

    def _apply_audio_only_state(self):
        """
        Aplica (o quita) el modo "solo audio" al canal de TV en curso,
        según win._audio_only_tv -- ver toggle_audio_only_tv(). Solo debe
        llamarse cuando se sabe que hay un canal de TV activo (desde la
        rama "tv" de play(), o desde el propio toggle ya comprobado allí).
        """
        win = self.win
        if win._audio_only_tv:
            win.player.set_video_enabled(False)
            win.player_stack.setCurrentWidget(win.equalizer)
            win.equalizer.set_intensity(0.0 if win.mute_btn.isChecked() else win.volume_slider.value() / 100)
            win.equalizer.start()
        else:
            win.player.set_video_enabled(True)
            win.player_stack.setCurrentWidget(win.player)
            win.equalizer.stop()

    # ---------- Grabación ----------

    def _stop_manual_recording(self):
        """Para la grabación en curso al cambiar de canal o parar, pero solo
        si es MANUAL (graba "lo que estás viendo"). Una grabación
        programada arrancó sola, con su propio canal y hora de fin (ver
        ui.tray_controller): antes, zapear o pulsar "parar" la cortaba y la
        daba por terminada aunque no tuviera nada que ver con lo que se
        estaba viendo. Para cortarla a mano sigue estando el botón de
        grabar (toggle_recording)."""
        win = self.win
        if win.recorder.is_recording and win._scheduled_recording_active is None:
            self.toggle_recording()

    def toggle_recording(self):
        win = self.win
        if win.recorder.is_stopping:
            # La parada en curso bombea eventos; un segundo clic o atajo a
            # mitad no debe lanzar otra parada ni otra grabación.
            return
        if not win.recorder.is_recording:
            if not win.current_url:
                QMessageBox.information(
                    win, "Nada en reproducción",
                    "Selecciona y reproduce un canal o emisora antes de grabar."
                )
                win.record_btn.setChecked(False)
                return
            if not rec_module.Recorder.ffmpeg_available():
                QMessageBox.warning(
                    win, "ffmpeg no encontrado",
                    "No se encontró ffmpeg en el PATH del sistema. Instálalo para poder grabar streams."
                )
                win.record_btn.setChecked(False)
                return
            try:
                output_file = win.recorder.start(
                    win.current_url, win.current_name, kind=win.current_type or "tv"
                )
                win.record_btn.setChecked(True)
                win.record_btn.setGraphicsEffect(make_glow(QColor(palette.DANGER), blur=24, alpha=170))
                win.statusBar().showMessage(f"Grabando en: {output_file}")
                # ffmpeg puede arrancar el proceso sin problema y aun así no
                # llegar a grabar nada (URL que rechaza la conexión,
                # cabeceras que no acepta el servidor...) -- antes eso no se
                # detectaba nunca, y la app seguía diciendo "Grabando en..."
                # con un archivo que no se llegaba a escribir. Este chequeo
                # tardío (no bloqueante: el margen de espera vive en el
                # QTimer, no dentro de recorder.start()) lo detecta y avisa.
                QTimer.singleShot(
                    rec_module.STARTUP_GRACE_MS,
                    lambda f=output_file: self._check_recording_alive(f),
                )
            except RuntimeError as exc:
                QMessageBox.warning(win, "No se pudo grabar", str(exc))
                win.record_btn.setChecked(False)
        else:
            # on_wait=pump_events_without_input: parar la grabación puede
            # tardar unos segundos (ffmpeg cerrando el archivo con
            # limpieza) -- sin esto, esa espera bloqueaba el hilo de la
            # interfaz entero y Windows llegaba a marcar la ventana como
            # "no responde" si tardaba lo bastante. Sin entrada de usuario
            # para que no se pueda reentrar desde un clic o un atajo.
            finished_file, ok = win.recorder.stop(on_wait=pump_events_without_input)
            win.record_btn.setChecked(False)
            win.record_btn.setGraphicsEffect(None)
            # Si lo que se acaba de parar a mano era en realidad una
            # grabación programada desde la EPG (ver
            # ui.tray_controller.TrayReminderController.check_scheduled_recordings),
            # hay que limpiar también su entrada en core.recording_schedule -- si no,
            # check_stops_due() la encontraría más tarde todavía marcada
            # "recording" e intentaría parar un self.recorder que ya
            # estaría libre para entonces (inofensivo, pero deja la
            # entrada colgada hasta esa hora en vez de irse ya).
            if win._scheduled_recording_active is not None:
                rec = win._scheduled_recording_active
                recording_schedule.mark_done(rec.tvg_id, rec.title, rec.start)
                win._scheduled_recording_active = None
            if ok:
                win.statusBar().showMessage(f"Grabación guardada: {finished_file}", 8000)
            elif finished_file:
                QMessageBox.warning(
                    win, "Grabación incompleta",
                    f"Se detuvo la grabación, pero el archivo no tiene contenido "
                    f"real o ffmpeg no pudo cerrarlo bien, así que puede no "
                    f"reproducirse (si no tiene contenido, probablemente ffmpeg "
                    f"no llegó a conectar con el stream):\n\n{finished_file}"
                )

    def _check_recording_alive(self, expected_file):
        """
        Llamado desde el QTimer que arranca toggle_recording() al iniciar
        una grabación. Si mientras tanto el usuario ya paró la grabación a
        mano, o empezó una distinta, esta comprobación tardía ya no aplica
        y no hace nada.
        """
        win = self.win
        if not win.recorder.is_recording or win.recorder.current_file != expected_file:
            return
        motivo = win.recorder.check_early_failure()
        if motivo is not None:
            win.record_btn.setChecked(False)
            win.record_btn.setGraphicsEffect(None)
            QMessageBox.warning(win, "La grabación no arrancó", motivo)

    # ---------- Navegación entre canales de la lista activa ----------

    def auto_skip_next(self, token: int):
        win = self.win
        if token != win._playback_token or win._active_list is None:
            return
        lst = win._active_list
        row = self._active_row_now() + 1
        while row < lst.count() and lst.item(row).isHidden():
            row += 1
        if row >= lst.count():
            win.statusBar().showMessage("No quedan más canales que probar automáticamente en esta lista.", 6000)
            win._auto_skip_count = 0
            return
        win.statusBar().showMessage("Canal no disponible, probando el siguiente…", self.AUTO_SKIP_DELAY_MS)
        self.activate_item(lst.item(row), lst, is_auto=True)

    def on_item_activated(self, item: QListWidgetItem, list_widget: QListWidget):
        self.activate_item(item, list_widget, is_auto=False)

    def activate_item(self, item: QListWidgetItem, list_widget: QListWidget, is_auto: bool = False):
        win = self.win
        data = item.data(ROLE_DATA)
        if not data or not data.get("url"):
            if not is_auto:
                QMessageBox.warning(win, "Sin enlace", "Este elemento no tiene un enlace de reproducción válido.")
            return
        win._active_list = list_widget
        win._active_item = item
        win._active_row = list_widget.row(item)
        if not is_auto:
            win._auto_skip_count = 0
        self._recovery_attempts = 0
        self.play(
            data["type"], data["name"], data["url"], data.get("tvg_id", ""),
            data.get("logo", ""), data.get("alternate_urls", []),
        )

    def _active_row_now(self) -> int:
        """Fila visible actual del canal activo en su lista.

        En los catálogos de TV/radio (ChannelListView sobre
        ChannelListModel) filtrar u ordenar renumera las filas visibles, así
        que la fila guardada al activar el canal deja de señalarlo: "siguiente"
        volvía a poner el mismo canal tras ordenar A-Z, y tras una búsqueda
        saltaba a otro cualquiera o no hacía nada. Por eso ahí se busca el
        canal en el momento de usarlo; -1 si ha quedado fuera del filtro (la
        siguiente fila es entonces el primer resultado visible). En los
        QListWidget (favoritos, historial) filtrar solo oculta filas y no se
        reordenan por ajuste, así que ahí vale la fila guardada.
        """
        win = self.win
        if isinstance(win._active_list, ChannelListView) and win._active_item is not None:
            return win._active_list.row(win._active_item)
        return win._active_row

    def play_prev(self):
        win = self.win
        if win._active_list is None:
            return
        row = self._active_row_now() - 1
        while row >= 0 and win._active_list.item(row).isHidden():
            row -= 1
        if row >= 0:
            self.activate_item(win._active_list.item(row), win._active_list)

    def play_next(self):
        win = self.win
        # El botón "siguiente" (y la tecla multimedia equivalente) mira
        # primero la cola manual antes de caer al siguiente canal de la
        # lista activa: si el usuario ha puesto algo en cola a propósito,
        # "siguiente" debe respetar esa intención antes que el orden de la
        # lista.
        if win.queue.has_items():
            win.queue.play_next()
            return
        if win._active_list is None:
            return
        row = self._active_row_now() + 1
        while row < win._active_list.count() and win._active_list.item(row).isHidden():
            row += 1
        if row < win._active_list.count():
            self.activate_item(win._active_list.item(row), win._active_list)

    # ---------- Temporizador de apagado ----------

    def on_sleep_btn_clicked(self):
        """Muestra un menú contextual para elegir el tiempo de apagado."""
        win = self.win
        if win._sleep_timer.isActive():
            self.cancelar_sleep()
            return
        menu = QMenu(win)
        acento = win.settings.get("accent_color", palette.ACCENT)
        menu.setStyleSheet(
            f"QMenu {{ background-color: {palette.BG_PANEL}; color: {palette.TEXT_PRIMARY}; "
            f"border: 1px solid {palette.BORDER}; }}"
            f"QMenu::item:selected {{ background-color: {acento}; color: {palette.INK}; }}"
        )
        menu.addAction("60 minutos", lambda: self.iniciar_sleep(60))
        menu.addAction("90 minutos", lambda: self.iniciar_sleep(90))
        menu.addAction("120 minutos", lambda: self.iniciar_sleep(120))
        menu.addAction("15 minutos", lambda: self.iniciar_sleep(15))
        menu.addAction("30 minutos", lambda: self.iniciar_sleep(30))
        menu.addAction("Personalizado…", self._custom_sleep_timer)
        menu.addSeparator()
        menu.addAction("Cancelar temporizador", self.cancelar_sleep)
        # Se ancla a sleep_btn cuando se ve en el dock; con el dock compacto
        # (ver update_now_playing_bar_compact) está oculto y su posición no
        # sería fiable para mapToGlobal, así que se ancla a more_btn.
        anchor = win.sleep_btn if win.sleep_btn.isVisible() else win.more_btn
        menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
        # Si el usuario cierra el menú sin elegir nada, desmarcar el botón.
        if not win._sleep_timer.isActive():
            win.sleep_btn.setChecked(False)

    def _custom_sleep_timer(self):
        minutes, accepted = QInputDialog.getInt(
            self.win, "Temporizador personalizado", "Minutos:", 45, 1, 1440, 5
        )
        if accepted:
            self.iniciar_sleep(minutes)

    def iniciar_sleep(self, minutos: int):
        win = self.win
        win._sleep_minutes_left = minutos
        win._sleep_timer.start(minutos * 60 * 1000)
        win._sleep_countdown.start()
        win.sleep_btn.setChecked(True)
        win.sleep_btn.setToolTip(f"Apagado en {minutos} min — clic para cancelar")
        win.statusBar().showMessage(
            f"⏾  Temporizador activo: apagado en {minutos} minutos.", 6000
        )

    def cancelar_sleep(self):
        win = self.win
        win._sleep_timer.stop()
        win._sleep_countdown.stop()
        win._sleep_minutes_left = 0
        win.sleep_btn.setChecked(False)
        win.sleep_btn.setToolTip("Temporizador de apagado")
        win.statusBar().showMessage("Temporizador cancelado.", 4000)

    def update_sleep_tooltip(self):
        win = self.win
        win._sleep_minutes_left = max(0, win._sleep_minutes_left - 1)
        if win._sleep_minutes_left > 0:
            win.sleep_btn.setToolTip(
                f"Apagado en {win._sleep_minutes_left} min — clic para cancelar"
            )

    def on_sleep_timeout(self):
        win = self.win
        win._sleep_countdown.stop()
        win._sleep_minutes_left = 0
        win.sleep_btn.setChecked(False)
        win.sleep_btn.setToolTip("Temporizador de apagado")
        # Invalida reconexiones y auto-saltos ya programados: sin esto un
        # reintento pendiente volvía a reproducir tras el apagado.
        win._playback_token += 1
        win._active_list = None
        win._auto_skip_count = 0
        win.player.stop()
        win.equalizer.stop()
        self._set_play_button_state(paused=False)
        win.statusBar().showMessage("Temporizador: reproducción detenida.", 8000)

    # ---------- EPG ----------

    def update_epg_display(self):
        """Programa en curso: subtítulo del rótulo y progreso del dock.

        Se llama al reproducir, al cargar la guía y cada EPG_TICK_MS
        mientras suena un canal de TV con guía (ver _sync_epg_tick).
        """
        win = self.win
        current = upcoming = None
        if win.current_type == "tv" and win.current_tvg_id and win.epg_guide:
            current, upcoming = epg_module.get_now_next(win.epg_guide, win.current_tvg_id)
            # Un aviso de error o de reconexión no se tapa con la guía.
            if not win._playback_failed:
                if current:
                    win.now_subtitle.setText(f"Ahora: {current.title}")
                elif upcoming:
                    win.now_subtitle.setText(f"A continuación: {upcoming.title}")
        # Sin programa en curso (radio, canal sin guía) la fila se oculta.
        win.dock_progress.set_progress(*programme_progress(current, datetime.now()))

    def _sync_epg_tick(self):
        """Mantiene el progreso al día solo mientras haya algo que medir:
        un canal de TV con tvg-id. Un tick cada EPG_TICK_MS, sin red."""
        win = self.win
        wanted = win.current_type == "tv" and bool(win.current_tvg_id)
        if self._epg_tick is None:
            if not wanted:
                return
            self._epg_tick = QTimer(win)
            self._epg_tick.setInterval(self.EPG_TICK_MS)
            self._epg_tick.timeout.connect(self.update_epg_display)
        if wanted:
            self._epg_tick.start()
        else:
            self._epg_tick.stop()

    # ---------- Calidad del canal (etiqueta del dock) ----------

    def _current_health_status(self) -> str | None:
        """Último diagnóstico guardado del stream que suena, leído de las
        filas del catálogo ya en memoria (ROLE_HEALTH, ver
        ChannelListsController.populate_*): sin disco ni red."""
        win = self.win
        lists = {"tv": win.tv_list, "radio": win.radio_list}
        view = lists.get(win.current_type)
        if view is None or not win.current_url:
            return None
        model = view.model()
        if not isinstance(model, ChannelListModel):
            return None
        for entry in model.entries():
            if (entry.get(ROLE_DATA) or {}).get("url") == win.current_url:
                return entry.get(ROLE_HEALTH)
        return None

    def refresh_quality_badge(self):
        win = self.win
        if not win.current_url:
            set_quality_badge(win, "", "")
            return
        text, state = quality_badge(self._current_health_status(), failed=win._playback_failed)
        set_quality_badge(win, text, state)

    # ---------- Favoritos del elemento en reproducción ----------

    def toggle_favorite_current(self):
        win = self.win
        if not win.current_name:
            win.fav_btn.setChecked(False)
            return
        win.favorites = fav_store.toggle_favorite(
            win.current_type, win.current_name, win.current_url or "", win.current_logo or "",
            tvg_id=win.current_tvg_id or "", alternate_urls=win._current_alternate_urls,
        )
        # El estado sale del almacenamiento y no del botón: con Ctrl+D el
        # botón no se ha pulsado y su isChecked() sería el de antes.
        win.fav_btn.setChecked(fav_store.is_favorite(win.favorites, win.current_type, win.current_name))
        self._update_favorite_button_icon()
        win.lists.refresh_favorites_tab()
        win.lists.mark_favorites_everywhere()

    def _update_favorite_button_icon(self) -> None:
        checked = self.win.fav_btn.isChecked()
        self.win.fav_btn.setIcon(
            app_icons.icon_favorite(palette.ACCENT_LIST, size=18, filled=checked)
        )
        self.win.fav_btn.setToolTip(
            "Quitar de favoritos" if checked else "Añadir a favoritos"
        )
        self.win.fav_btn.setAccessibleName(self.win.fav_btn.toolTip())

    def _set_play_button_state(self, *, paused: bool) -> None:
        """Muestra pausa si está reproduciendo, play en cualquier otro estado."""
        action = "Pausar" if paused else "Reproducir"
        self.win.play_btn.setIcon(
            app_icons.icon_play(palette.INK, size=22, paused=paused)
        )
        self.win.play_btn.setToolTip(action)
        self.win.play_btn.setAccessibleName(action)
