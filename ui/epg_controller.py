"""
Controlador de la guía de programación (EPG) de TDT & Radio VIP: cargarla
en segundo plano, abrir su diálogo y sintonizar un canal elegido ahí.

Extraído de ui/main_window.py por el mismo motivo que
ui.playback_controller.PlaybackController y el resto de controladores —
ver el docstring de PlaybackController para la explicación completa del
porqué del patrón (estado en MainWindow, comportamiento aquí).

Coder By X@R
"""

from datetime import datetime

from core import epg as epg_module
from ui.fetch_worker import FetchWorker
from ui.nav_sections import NAV_GUIDE, NAV_HOME, NAV_TV


class EpgController:
    """Carga, diálogo y sintonía de la guía de programación (XMLTV)."""

    def __init__(self, window):
        self.win = window
        self._generation = 0
        self._request = None

    def load(self):
        """Descarga la guía de los canales de TV ya cargados.

        Sin canales no hay nada que emparejar: se espera a que termine la
        carga de TV (que vuelve a llamar aquí) en vez de bajar y parsear la
        guía pública entera, que compite con ella por CPU y disco.
        """
        win = self.win
        wanted = {
            epg_module.channel_key(ch.tvg_id)
            for ch in win.tv_channels_data
            if getattr(ch, "tvg_id", "")
        }
        wanted.discard("")
        if not wanted:
            return
        url = win.settings["epg_url"]
        request = (url, frozenset(wanted))
        previous = getattr(win, "_epg_worker", None)
        if previous is not None and previous.isRunning():
            if request == self._request:
                return
            # Otra URL u otros canales: la descarga en curso ya no sirve.
            previous.cancel()
        self._request = request
        self._generation += 1
        worker = FetchWorker(epg_module.fetch_epg, url, False, wanted)
        worker.done.connect(
            lambda guide, token=self._generation: self._on_loaded(guide, token)
        )
        win._epg_worker = worker
        worker.start()

    def _on_loaded(self, guide, generation=None):
        win = self.win
        if getattr(win, "_is_closing", False):
            return
        if generation is not None and generation != self._generation:
            return
        guide = guide or {}
        # Guías públicas como EPG_dobleM traen TODOS los canales de España
        # (miles de claves, cientos de miles de programas) aunque el usuario
        # solo tenga unos pocos en su lista -- guardar eso entero en
        # win.epg_guide inflaba la RAM residente muy por encima de lo que la
        # app llega a usar nunca. Se recorta a los canales que de verdad
        # están en tv_channels_data; si esa lista aún no se ha poblado (caso
        # raro, ver el comentario de abajo) se deja la guía completa por
        # esta vez en vez de perder datos.
        if win.tv_channels_data:
            claves_propias = {
                epg_module.channel_key(getattr(ch, "tvg_id", ""))
                for ch in win.tv_channels_data
                if getattr(ch, "tvg_id", "")
            }
            guide = {clave: progs for clave, progs in guide.items() if clave in claves_propias}
        win.epg_guide = guide
        guide_view = getattr(win, "guide_view", None)
        if guide_view is not None:
            guide_view.set_guide(guide)
        win.playback.update_epg_display()
        # La lista de canales de TV normalmente ya se pobló antes de que
        # esta guía terminara de descargarse (_load_tv_channels() se lanza
        # al arrancar, y esta carga va aparte, ver MainWindow.__init__) --
        # sin actualizar aquí, el mini-EPG de cada fila ("Ahora: ...", ver
        # ChannelListsController._epg_now_text) se quedaría vacío hasta el
        # próximo "Actualizar canales" aunque la guía ya esté disponible.
        # update_epg_subtitles() en vez de populate_tv_list(): repoblar
        # entera solo para cambiar un texto recreaba todas las filas,
        # volvía a ordenar y volvía a encolar el logo de cada canal -- ver
        # el docstring de update_epg_subtitles para el porqué importaba con
        # catálogos grandes.
        if win.tv_channels_data:
            win.lists.update_epg_subtitles()
        # Inicio guarda una instantánea de «ahora y después» al entrar: si la
        # guía llega con Inicio a la vista, se refresca solo esa fila (sin
        # red; solo si la página ya está construida).
        if getattr(win, "_current_nav_id", None) == NAV_HOME and hasattr(win, "home_on_air_carousel"):
            win.home_on_air_carousel.set_entries(win.epg.now_next_entries())

    def open_dialog(self):
        """La guía ya no es un diálogo: activa la sección «Guía» del raíl."""
        win = self.win
        win.nav_group.button(NAV_GUIDE).setChecked(True)
        win.navigation.on_nav_changed(NAV_GUIDE)

    def now_on_air_entries(self, limit: int = 12) -> list:
        """
        Para el panel "Ahora en antena" de la portada de Inicio: qué está
        emitiendo cada canal ahora mismo, según la guía ya cargada en
        memoria (win.epg_guide) -- sin ninguna llamada de red aquí, esa la
        hace load() aparte. Se limita a canales con tvg_id que la EPG
        conozca y que de verdad tengan un programa en curso; si no hay
        nada emitiéndose para ese canal ahora mismo, se omite en vez de
        enseñar una tarjeta vacía.
        """
        win = self.win
        if not win.epg_guide:
            return []
        entradas = []
        for ch in win.tv_channels_data:
            if not ch.tvg_id or epg_module.channel_key(ch.tvg_id) not in win.epg_guide:
                continue
            current, _ = epg_module.get_now_next(win.epg_guide, ch.tvg_id)
            if current is None:
                continue
            entradas.append({
                "type": "tv", "name": ch.name, "url": ch.url,
                "logo": ch.logo, "tvg_id": ch.tvg_id,
                "subtitle": current.title,
            })
            if len(entradas) >= limit:
                break
        return entradas

    @staticmethod
    def _progress(programme) -> float:
        """Fracción [0, 1] transcurrida del programa; 0.0 si las fechas no valen."""
        if programme is None:
            return 0.0
        start = getattr(programme, "_start_dt", None)
        stop = getattr(programme, "_stop_dt", None)
        if start is None or stop is None:
            start = epg_module.parse_xmltv_time(programme.start)
            stop = epg_module.parse_xmltv_time(programme.stop)
        if start is None or stop is None or stop <= start:
            return 0.0
        fraccion = (datetime.now() - start) / (stop - start)
        return max(0.0, min(1.0, fraccion))

    def now_next_entries(self, limit: int = 12) -> list:
        """
        Para «Ahora y después» de Inicio: por cada canal con programa en
        curso, los campos de reproducción de now_on_air_entries más
        ``current``, ``next`` (programa o None) y ``progress`` en [0, 1].
        Sin red: usa la guía ya cargada en win.epg_guide.
        """
        win = self.win
        if limit <= 0 or not win.epg_guide:
            return []
        entradas = []
        for ch in win.tv_channels_data:
            if not ch.tvg_id or epg_module.channel_key(ch.tvg_id) not in win.epg_guide:
                continue
            current, upcoming = epg_module.get_now_next(win.epg_guide, ch.tvg_id)
            if current is None:
                continue
            entradas.append({
                "type": "tv", "name": ch.name, "url": ch.url,
                "logo": ch.logo, "tvg_id": ch.tvg_id,
                "subtitle": current.title,
                "current": current, "next": upcoming,
                "progress": self._progress(current),
            })
            if len(entradas) >= limit:
                break
        return entradas

    def tune_to_tvg_id(self, tvg_id: str):
        win = self.win
        for ch in win.tv_channels_data:
            if ch.tvg_id == tvg_id:
                win.playback.play("tv", ch.name, ch.url, ch.tvg_id, ch.logo)
                win.nav_group.button(NAV_TV).setChecked(True)
                win.navigation.on_nav_changed(NAV_TV)
                return
