"""
Paleta de colores compartida por la interfaz — Coder By X@R.

Antes estos valores vivían repetidos como literales sueltos en varios
archivos de ui/ (main_window.py, widgets.py, epg_dialog.py, cast_dialog.py,
splash.py, download_panel.py, torrent_panel.py...). Cambiar un tono
obligaba a buscar y tocar cada coincidencia de texto en vez de un solo
sitio; con constantes con nombre, se cambia aquí y se propaga sola.

Los tonos que sí varían con el "color de acento" que el usuario
elige en Configuración > Apariencia siguen resolviéndose en tiempo real vía
ui.style.accent_shades() — este módulo solo cubre los tonos fijos del tema
oscuro (fondos, texto, bordes) y los acentos secundarios por función
(cast, sleep, info...) que no cambian con el acento del usuario.

Uso en código Python (QColor, argumentos de icon_*(), texto de
setStyleSheet() de una sola línea):

    from ui import palette
    QColor(palette.ACCENT)
    icon_tv(palette.ACCENT_TV)

Los estilos estructurales compartidos se construyen en ui.style. Solo se
mantienen junto al widget los estilos que dependen de datos dinámicos o de
un estado local que no forma parte del sistema visual común.
"""

# ── Fondos ───────────────────────────────────────────────────────────────
# Tinta de plató: negro cálido, neutro para que los bloques de color de
# cada sección sean lo único saturado de la pantalla.
BG_ROOT = "#12110e"
BG_PANEL = "#1a1814"
BG_CARD = "#23211b"
BG_PANEL_ALT = "#2d2a22"
BG_HOVER = "#38342a"
BORDER = "#3d3930"
BORDER_STRONG = "#6b6454"
# Marco del vídeo: nunca tintado, el color de la imagen manda.
VIDEO_BLACK = "#08060c"
# Texto e iconos sobre un bloque de color vivo. Es fijo en ambos temas (a
# diferencia de BG_ROOT, que el tema claro sustituye por un tono claro).
INK = "#12110e"
# Texto e iconos sobre el negro del vídeo, también fijos en ambos temas.
ON_VIDEO = "#faf7ff"

# ── Texto ────────────────────────────────────────────────────────────────
# Todos cumplen WCAG AA (4.5:1) sobre los cinco fondos, BG_HOVER incluido:
# lo vigila tests/test_palette_contrast.py.
TEXT_PRIMARY = "#f3edde"
TEXT_SECONDARY = "#d9d2bf"
TEXT_MUTED = "#cdc6b0"
TEXT_DIM = "#bfb8a2"

# ── Acento de marca (magenta por defecto) ────────────────────────────────
ACCENT = "#ff2d78"
ACCENT_LIGHT = "#ff6299"
ACCENT_LIGHTER = "#ff96bb"

# ── Semánticos ───────────────────────────────────────────────────────────
DANGER = "#ff6b6b"
SUCCESS = "#3de68f"
WARNING = "#ffc53d"

# ── Color de identidad de cada sección ──────────────────────────────────
# Fijos, no siguen al acento del usuario: cada sección se reconoce por su
# bloque de color, como una cadena por su cabecera.
ACCENT_HOME = "#ff9f1c"
ACCENT_TV = "#19b5f0"  # Televisión
ACCENT_RADIO = "#f0338f"  # Radio y podcasts
ACCENT_GUIDE = "#ffd92e"  # Guía de programación
# Favoritos, Historial y «Mi lista»: el crema del texto, sin color propio.
ACCENT_LIST = "#f3edde"
ACCENT_RECORD = "#f2452f"
ACCENT_DOWNLOAD = "#2fbf71"
ACCENT_TOOLS = "#8a7bf5"

# ── Acentos secundarios por función ─────────────────────────────────────
# Cada función tiene su propio color para no confundirse visualmente entre
# sí (cast ≠ favorito ≠ grabando ≠ apagado programado).
ACCENT_CAST = "#19e3c2"
ACCENT_SLEEP = "#b794ff"

# ── Guía EPG (rejilla de programación) ──────────────────────────────────
# Celda del programa en emisión ahora mismo vs. resto de celdas de la
# rejilla (ui/epg_dialog.py). Distintos de BG_PANEL/TEXT_SECONDARY porque
# necesitan más contraste dentro de una tabla densa.
# Negro cálido como el resto; la celda en emisión, tintada de magenta sobre
# BG_CARD (como el programa en curso de la maqueta v10).
EPG_NOW_BG = "#502535"
EPG_CELL_BG = "#1a1814"
EPG_CELL_TEXT = "#d9d2bf"

# ── Tema ─────────────────────────────────────────────────────────────────
# Tono de cada color en el tema claro. Los que no aparecen aquí son iguales
# en ambos temas. Para cambiar de tema se reescriben estas constantes, así
# que hay que leerlas siempre como palette.X, nunca copiarlas al importar.
_LIGHT = {
    "BG_ROOT": "#f7f3e8",
    "BG_PANEL": "#ede8da",
    "BG_CARD": "#fffdf6",
    "BG_PANEL_ALT": "#e2dccb",
    "BG_HOVER": "#d6cfbb",
    "BORDER": "#cfc7b2",
    "BORDER_STRONG": "#a39a82",
    "TEXT_PRIMARY": "#1c1a14",
    "TEXT_SECONDARY": "#3d392d",
    "TEXT_MUTED": "#4d4838",
    "TEXT_DIM": "#585340",
    "ACCENT_LIGHT": "#d01a5e",
    "ACCENT_LIGHTER": "#b3104f",
    "DANGER": "#c81e3a",
    "SUCCESS": "#0d7a45",
    "WARNING": "#8a5f00",
    "ACCENT_HOME": "#995200",
    "ACCENT_TV": "#0a6e99",
    "ACCENT_RADIO": "#b8105f",
    "ACCENT_GUIDE": "#756000",
    "ACCENT_LIST": "#4d4838",
    "ACCENT_RECORD": "#c42a14",
    "ACCENT_DOWNLOAD": "#16783f",
    "ACCENT_TOOLS": "#5b4bd0",
    "ACCENT_CAST": "#0a7d6b",
    "ACCENT_SLEEP": "#6a3fd0",
    "EPG_NOW_BG": "#ffd6e5",
    "EPG_CELL_BG": "#fffdf6",
    "EPG_CELL_TEXT": "#1c1a14",
}
_DARK = {name: globals()[name] for name in _LIGHT}


# Temas oscuros alternativos. Solo cambian las superficies, bordes, texto y
# la rejilla de la guía; los colores de identidad y los semánticos son los
# del oscuro base. Los textos cumplen WCAG AA sobre las cinco superficies
# (lo vigila tests/test_palette_contrast.py).
_DARK_VARIANTS = {
    "amoled": {
        "BG_ROOT": "#000000", "BG_PANEL": "#0a0a0a", "BG_CARD": "#141414",
        "BG_PANEL_ALT": "#1e1e1e", "BG_HOVER": "#2a2a2a",
        "BORDER": "#2e2e2e", "BORDER_STRONG": "#666666",
        "TEXT_PRIMARY": "#f5f5f5", "TEXT_SECONDARY": "#dcdcdc",
        "TEXT_MUTED": "#cfcfcf", "TEXT_DIM": "#c0c0c0",
        "ACCENT_LIST": "#f5f5f5",
        "EPG_CELL_BG": "#0a0a0a", "EPG_CELL_TEXT": "#dcdcdc",
    },
    "midnight": {
        "BG_ROOT": "#0b1020", "BG_PANEL": "#111830", "BG_CARD": "#18213f",
        "BG_PANEL_ALT": "#202b50", "BG_HOVER": "#2a3763",
        "BORDER": "#2c3860", "BORDER_STRONG": "#6572a0",
        "TEXT_PRIMARY": "#e8ecff", "TEXT_SECONDARY": "#d0d6f0",
        "TEXT_MUTED": "#c3cae6", "TEXT_DIM": "#b4bcdb",
        "ACCENT_LIST": "#e8ecff",
        "EPG_CELL_BG": "#111830", "EPG_CELL_TEXT": "#d0d6f0",
    },
    "graphite": {
        "BG_ROOT": "#16181b", "BG_PANEL": "#1d2024", "BG_CARD": "#262a2f",
        "BG_PANEL_ALT": "#30353b", "BG_HOVER": "#3b4148",
        "BORDER": "#3a3f46", "BORDER_STRONG": "#6f767f",
        "TEXT_PRIMARY": "#eceff2", "TEXT_SECONDARY": "#d5d9de",
        "TEXT_MUTED": "#c8cdd3", "TEXT_DIM": "#b9bfc6",
        "ACCENT_LIST": "#eceff2",
        "EPG_CELL_BG": "#1d2024", "EPG_CELL_TEXT": "#d5d9de",
    },
    "forest": {
        "BG_ROOT": "#0c1410", "BG_PANEL": "#121c17", "BG_CARD": "#1a2822",
        "BG_PANEL_ALT": "#23352d", "BG_HOVER": "#2d443a",
        "BORDER": "#2f4a3f", "BORDER_STRONG": "#648677",
        "TEXT_PRIMARY": "#e6f2ea", "TEXT_SECONDARY": "#cfe0d5",
        "TEXT_MUTED": "#c1d4c8", "TEXT_DIM": "#b2c6b9",
        "ACCENT_LIST": "#e6f2ea",
        "EPG_CELL_BG": "#121c17", "EPG_CELL_TEXT": "#cfe0d5",
    },
}

# (clave guardada en settings, nombre visible) para el selector.
THEME_CHOICES = (
    ("dark", "Oscuro"),
    ("amoled", "AMOLED"),
    ("midnight", "Medianoche"),
    ("graphite", "Grafito"),
    ("forest", "Bosque"),
    ("light", "Claro"),
)


def tone(name: str, theme: str) -> str:
    """El valor de una constante de este módulo en el tema pedido."""
    if theme == "light":
        return _LIGHT[name]
    return _DARK_VARIANTS.get(theme, {}).get(name, _DARK[name])


def apply_theme(theme: str) -> None:
    """Hace de `theme` el tema activo para todo lo que lea palette.X."""
    globals().update({name: tone(name, theme) for name in _LIGHT})
