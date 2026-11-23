"""Constantes de las secciones de navegación (Inicio/TV/Radio/Favoritos/
Historial/Descargas). Extraídas de ui/main_window.py para que los módulos
que las necesitan (ui/nav_rail.py, ui/catalog_toolbar.py, controladores)
puedan importarlas a nivel de módulo sin crear un ciclo con main_window.
"""
from ui import palette

NAV_HOME, NAV_TV, NAV_RADIO, NAV_FAV, NAV_HIST, NAV_DOWNLOAD = range(6)
# El id de sección NO es el índice del QStackedWidget: cada página se enlaza
# por id en win.nav_pages. La Guía se muestra en el raíl tras Radio.
NAV_GUIDE = 6
NAV_RECORDINGS = 7
# Mi lista sustituye a Favoritos (mismo id, para no romper accesos antiguos).
NAV_LIST = NAV_FAV
# Títulos cortos a propósito: "Televisión (TDT)" y "Radio online" se
# comían casi todo el ancho disponible en la barra superior (título +
# botón Guía + filtro de categoría + buscador en una sola fila), dejando
# el propio título cortado en ventanas no muy anchas. La aclaración "TDT"
# y "online" ya la da el icono/tooltip de la barra de navegación superior,
# no hace falta repetirla aquí.
SECTION_TITLES = {
    NAV_HOME: "Inicio",
    NAV_TV: "Televisión",
    NAV_RADIO: "Radio",
    NAV_FAV: "Mi lista",
    NAV_HIST: "Mi lista",
    NAV_DOWNLOAD: "Descargas",
    NAV_GUIDE: "Guía",
    NAV_RECORDINGS: "Grabaciones",
}
# Color de identidad de cada sección: bloque de la pestaña activa, icono en
# reposo y título. Se define aquí, a nivel de módulo, para que tanto
# build_nav_rail() como _on_nav_changed() lean del mismo sitio.
SECTION_COLORS = {
    NAV_HOME: palette.ACCENT_HOME,
    NAV_TV: palette.ACCENT_TV,
    NAV_RADIO: palette.ACCENT_RADIO,
    NAV_FAV: palette.ACCENT_LIST,
    NAV_HIST: palette.ACCENT_LIST,
    NAV_DOWNLOAD: palette.ACCENT_DOWNLOAD,
    NAV_GUIDE: palette.ACCENT_GUIDE,
    NAV_RECORDINGS: palette.ACCENT_RECORD,
}
# Deben coincidir con las claves de SECTION_IDENTS en ui/style/builder.py.
SECTION_VARIANTS = {
    NAV_HOME: "home",
    NAV_TV: "tv",
    NAV_RADIO: "radio",
    NAV_FAV: "favorite",
    NAV_HIST: "history",
    NAV_DOWNLOAD: "download",
    NAV_GUIDE: "guide",
    NAV_RECORDINGS: "record",
}
