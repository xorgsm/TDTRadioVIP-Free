"""
Configuración y rutas de la aplicación.
Coder By X@R - TDT & Radio VIP
"""
import logging
import os
import shutil
import sys
from functools import lru_cache
from pathlib import Path
from typing import Optional

from core.json_store import read_json, write_json_atomic


logger = logging.getLogger(__name__)

APP_NAME = "TDTRadioVIP"
APP_ORG = "CoderByXOR"
# Esta edición conserva sus ajustes, favoritos, caché y licencia en una
# carpeta propia, para poder probarla junto a 7.5.11 sin modificar sus datos.
APP_DATA_NAME = "TDTRadioVIP_7.6.0"
LEGACY_APP_ORG = "CoderByXOR"
APP_VERSION = "10.4.0"
# Correo al que el cliente envía su ID de equipo para pedir el código de
# activación. Centralizado aquí para no tener que buscarlo por el código
# si algún día cambia.
SUPPORT_EMAIL = "xordj2020@gmail.com"

SETTINGS_FILE = "settings.json"

DEFAULT_SETTINGS = {
    # Guía XMLTV gratuita de España (proyecto EPG_dobleM, activo desde hace
    # años y actualizado varias veces al día -- ver
    # https://github.com/davidmuma/EPG_dobleM). Es solo un valor de arranque
    # razonable para instalaciones nuevas -- el usuario puede cambiarla o
    # vaciarla libremente desde Configuración > Preferencias, igual que con
    # cualquier otra URL.
    #
    # Antes de la 6.4.1 el valor por defecto era el EPG de globetvapp, que
    # dejó de recibir programación nueva -- ver _migrate_legacy_epg_url()
    # más abajo para la migración de instalaciones ya existentes.
    "epg_url": "https://raw.githubusercontent.com/davidmuma/EPG_dobleM/master/guiatv.xml",
    "volume": 80,
    "recordings_dir": None,
    "downloads_dir": None,
    "torrent_interfaz": "",
    # "tv_playlist_url" es una anulación manual para usuarios avanzados: si
    # está vacía (el caso normal), la URL se construye a partir de
    # "tv_country_code" — ver core/channels.playlist_url_for(). Se deja vacía
    # por defecto para que el país mande.
    "tv_playlist_url": "",
    "tv_country_code": "ES",
    "radio_country_code": "ES",
    "accent_color": "#ff2d78",
    "theme_mode": "dark",
    # Vista del catálogo compartida por TV y Radio. Se conserva entre
    # sesiones para que la interfaz no vuelva siempre al modo lista.
    "catalog_grid_view": False,
    "catalog_card_size": 168,
    "catalog_compact_rows": False,
    "catalog_sort_tv": "source",
    "catalog_sort_radio": "source",
    "catalog_filters": {},
    # Se pone a True la primera vez que se muestra el tour de bienvenida
    # (ver ui/onboarding.py), para no volver a enseñarlo en cada arranque.
    "onboarding_shown": False,
    # Se pone a True cuando el usuario pulsa "Continuar en modo gratuito"
    # en el splash de la edición VIP sin activar licencia: en arranques
    # siguientes el splash se salta y se entra directo (Configuración >
    # Activar VIP… lo reabre cuando haga falta). Ver ui/application.run_vip.
    "splash_free_seen": False,
    # Modo "solo audio" para canales de TV (desactiva la pista de vídeo
    # para ahorrar CPU/batería) -- ver
    # PlaybackController.toggle_audio_only_tv(). Persistente entre
    # sesiones, no un estado de "esta reproducción concreta".
    "audio_only_tv": False,
    # URL opcional (vacía = comprobación de actualizaciones desactivada,
    # igual que epg_url) de un JSON {"version": "X.Y.Z", "url": "..."} con
    # la última versión publicada. Ver core/updater.py.
    #
    # Manifiesto público en el repo Free (github.com/xorgsm/TDTRadioVIP-Free):
    # /releases/latest/download/manifest.json es una URL estable de GitHub
    # que siempre resuelve al asset "manifest.json" de la ÚLTIMA release, sin
    # necesidad de cambiar esta URL en cada versión -- solo hay que subir un
    # manifest.json nuevo (con su propio sha256) a cada release futura.
    # El instalador que describe trae ambas ediciones (Licenciada + Free);
    # se sirve desde el repo público aunque la con licencia no publique su
    # código fuente -- ver la conversación de la release 7.6.2.1 sobre por
    # qué un repo privado no sirve aquí (GitHub bloquea la descarga anónima
    # de assets privados, y no hay forma segura de meter un token en la app).
    "update_check_url": "https://github.com/xorgsm/TDTRadioVIP-Free/releases/latest/download/manifest.json",
    # Comprobación automática al arrancar (como mucho una vez al día, ver
    # core.updater.check_for_update_if_due) -- solo avisa con un aviso no
    # bloqueante si hay una versión nueva, nunca descarga ni instala sola.
    # Desactivarlo deja solo la comprobación manual de Ayuda > Buscar
    # actualizaciones.
    "automatic_update_check": True,
    "automatic_backups_enabled": True,
    "automatic_backup_interval_days": 1,
    "automatic_backup_retention": 7,
    "automatic_stream_diagnostics": True,
    "automatic_stream_diagnostics_limit": 20,
    "resume_last_stream": False,
    # Perfil activo -- "Default" es la carpeta raíz de siempre (ver
    # get_profile_data_dir() más abajo), así que instalaciones existentes
    # no cambian de sitio sus datos al actualizar a esta versión.
    "active_profile": "Default",
    # Ecualizador de audio (TV y radio, ver player/vlc_player.py y
    # ui/equalizer_dialog.py). "equalizer_bands" se deja vacío por defecto
    # a propósito: el número de bandas lo decide libVLC en tiempo de
    # ejecución (equalizer_band_count()), no un valor fijo de aquí -- se
    # rellena con ceros (plano) la primera vez que se abre el diálogo.
    "equalizer_enabled": False,
    "equalizer_preamp": 0.0,
    "equalizer_bands": [],
    # Al entrar en pantalla completa del reproductor, ocultar la cabecera
    # ("AHORA SUENA"/"EN DIRECTO") y la barra inferior de controles hasta
    # que se mueva el ratón -- ver WindowChrome.enter_player_fullscreen().
    # Desactivarlo vuelve al comportamiento anterior: siempre visibles.
    "fullscreen_autohide_ui": True,
}

# URL fija que usaban las versiones anteriores a la selección de país (solo
# España, sin desplegable). Sirve para detectar instalaciones antiguas en
# load_settings() y migrarlas al nuevo esquema por código de país en vez de
# dejarlas ancladas para siempre a esa URL como si fuera una anulación manual.
_LEGACY_TV_PLAYLIST_URL = "https://iptv-org.github.io/iptv/countries/es.m3u"


@lru_cache(maxsize=1)
def get_app_data_dir() -> Path:
    """
    Carpeta de datos de la app en %APPDATA% (Windows) o home (otros SO).
    Cacheada: se consulta en cada descarga, grabación y carga de logo, y no
    tiene sentido repetir los mkdir cada vez.
    """
    base = os.getenv("APPDATA") or str(Path.home())
    path = Path(base) / APP_ORG / APP_DATA_NAME
    path.mkdir(parents=True, exist_ok=True)
    (path / "recordings").mkdir(exist_ok=True)
    (path / "cache").mkdir(exist_ok=True)
    return path


# --------------------------------------------------------------------------
# Perfiles de usuario
# --------------------------------------------------------------------------
#
# Pensados para que varias personas que comparten el mismo PC (o un mismo
# usuario con "familia" y "solo" separados) no mezclen favoritos, historial,
# canales/emisoras propias ni grabaciones programadas. Diseño a propósito
# retrocompatible: el perfil "Default" ES la carpeta raíz de siempre
# (get_app_data_dir()), así que quien actualiza sin crear ningún perfil
# nuevo no nota ningún cambio -- sus datos ya estaban ahí. Solo los
# perfiles adicionales que cree el usuario viven en su propia subcarpeta.
#
# No todo se separa por perfil: settings.json, license.json, logs, cache/
# y tools/ siguen siendo compartidos (son ajustes de la instalación, no
# datos de "quién los usa"), igual que la guía EPG y los podcasts
# suscritos. Solo lo que de verdad identifica a una persona -- favoritos,
# historial, canales/emisoras añadidos a mano y grabaciones programadas --
# se separa. Ver core/favorites.py, core/history.py, core/channels.py,
# core/radio.py y core/recording_schedule.py.

PROFILES_DIR_NAME = "profiles"
DEFAULT_PROFILE = "Default"

_PROFILE_NAME_CHARS_PROHIBIDOS = set('\\/:*?"<>|')

# Nombres de archivo/carpeta reservados por Windows (con o sin extensión).
_NOMBRES_RESERVADOS_WINDOWS = {
    "con", "prn", "aux", "nul",
    *(f"com{d}" for d in "123456789"),
    *(f"lpt{d}" for d in "123456789"),
}


def _validate_profile_name(name: str) -> str:
    """Devuelve un nombre de perfil seguro para usar como carpeta."""
    if not isinstance(name, str):
        raise ValueError("Nombre de perfil no válido.")
    clean_name = name.strip()
    base_name = clean_name.split(".", 1)[0].lower()
    if (
        not clean_name
        or clean_name in (".", "..")
        or clean_name != clean_name.rstrip(". ")
        or _PROFILE_NAME_CHARS_PROHIBIDOS & set(clean_name)
        or base_name in _NOMBRES_RESERVADOS_WINDOWS
    ):
        raise ValueError(f"Nombre de perfil no válido: {name!r}")
    return clean_name


@lru_cache(maxsize=None)
def _profile_dir_for(profile: str) -> Path:
    profile = _validate_profile_name(profile)
    if profile == DEFAULT_PROFILE:
        return get_app_data_dir()
    profiles_dir = get_app_data_dir() / PROFILES_DIR_NAME
    path = profiles_dir / profile
    try:
        path.resolve().relative_to(profiles_dir.resolve())
    except ValueError as exc:
        raise ValueError(f"Nombre de perfil no válido: {profile!r}") from exc
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_profile_data_dir(profile: Optional[str] = None) -> Path:
    """Carpeta de datos del perfil indicado (o del perfil activo, si no se
    especifica ninguno) -- ver el bloque de comentario de arriba."""
    return _profile_dir_for(profile if profile is not None else get_current_profile())


def list_profiles() -> list:
    """["Default", ...] -- Default siempre presente y siempre primero."""
    base = get_app_data_dir() / PROFILES_DIR_NAME
    perfiles = [DEFAULT_PROFILE]
    if base.exists():
        for path in sorted(base.iterdir(), key=lambda item: item.name):
            if not path.is_dir():
                continue
            try:
                name = _validate_profile_name(path.name)
            except ValueError:
                continue
            if name != DEFAULT_PROFILE:
                perfiles.append(name)
    return perfiles


def _existing_profile_name(name: str) -> Optional[str]:
    """Devuelve la grafía real de un perfil, comparando como Windows.

    Windows no distingue mayúsculas en nombres de carpeta. Comparar los
    perfiles con ``in`` permitía tratar ``Familia`` y ``familia`` como dos
    destinos distintos aunque ambos apuntasen al mismo directorio.
    """
    folded_name = name.casefold()
    return next(
        (profile for profile in list_profiles() if profile.casefold() == folded_name),
        None,
    )


# Perfil fijado para esta sesión (ver pin_session_profile). Mientras es None
# se lee el de los ajustes en cada llamada (arranque, splash, tests).
_session_profile: Optional[str] = None


def pin_session_profile() -> str:
    """
    Fija el perfil activo para el resto de la sesión. Se llama justo antes
    de crear la ventana principal: cambiar de perfil en Configuración solo
    guarda el del próximo arranque. Sin esto, favoritos, catálogo y
    grabaciones de la sesión (cargados del perfil viejo) se guardaban en
    los archivos del perfil nuevo en cuanto se tocaban.
    """
    global _session_profile
    _session_profile = None
    _session_profile = get_current_profile()
    return _session_profile


def get_current_profile() -> str:
    if _session_profile is not None:
        return _session_profile
    profile = load_settings().get("active_profile", DEFAULT_PROFILE)
    try:
        profile = _validate_profile_name(profile)
    except ValueError:
        return DEFAULT_PROFILE
    return _existing_profile_name(profile) or DEFAULT_PROFILE


def set_current_profile(profile: str) -> bool:
    profile = _validate_profile_name(profile)
    existing_profile = _existing_profile_name(profile)
    if existing_profile is None:
        raise ValueError("Perfil inexistente.")
    settings = load_settings()
    settings["active_profile"] = existing_profile
    return save_settings(settings)

# Datos que pertenecen a una persona concreta. El perfil Default comparte la
# raíz con ajustes, caché y la carpeta ``profiles``; copiar todo ese directorio
# al duplicarlo incluiría la copia dentro de su propio origen.
_PROFILE_DATA_FILES = (
    "favorites.json", "history.json", "tv_channels_custom.json",
    "radio_stations_custom.json", "tv_channels_hidden.json",
    "radio_stations_hidden.json", "tv_channels_failcount.json",
    "radio_stations_failcount.json", "stream_health.json",
    "torrent_history.json", "epg_recordings.json", "epg_reminders.json",
    "recurring_recordings.json", "recurring_recordings_sync.json",
)


def create_profile(name: str) -> str:
    """Crea (si no existía) el perfil `name` y devuelve su nombre ya
    saneado (sin espacios sobrantes).

    El nombre se usa tal cual como componente de carpeta bajo
    profiles/ (ver _profile_dir_for) -- sin validar, un nombre como
    "..\\Otro" o "../../Escritorio" escaparía de esa carpeta y
    crearía/escribiría rutas fuera del árbol de datos de la app.
    """
    name = _validate_profile_name(name)
    existing_profile = _existing_profile_name(name)
    if existing_profile is not None:
        return existing_profile
    _profile_dir_for(name)  # crea la carpeta y la deja en caché
    return name


def duplicate_profile(source: str, destination: str) -> str:
    source = _validate_profile_name(source)
    destination = _validate_profile_name(destination)
    source = _existing_profile_name(source)
    if source is None:
        raise ValueError("Perfil de origen inválido.")
    if _existing_profile_name(destination) is not None:
        raise ValueError("Ya existe un perfil con ese nombre.")

    destination = create_profile(destination)
    source_path = _profile_dir_for(source)
    destination_path = _profile_dir_for(destination)
    try:
        for filename in _PROFILE_DATA_FILES:
            source_file = source_path / filename
            if source_file.is_file():
                shutil.copy2(source_file, destination_path / filename)
    except OSError:
        shutil.rmtree(destination_path, ignore_errors=True)
        _profile_dir_for.cache_clear()
        raise
    return destination


def rename_profile(current: str, new_name: str) -> str:
    current = _validate_profile_name(current)
    current = _existing_profile_name(current)
    if current is None:
        raise ValueError("Perfil de origen inválido.")
    if current.casefold() == DEFAULT_PROFILE.casefold():
        raise ValueError("El perfil Default no se puede renombrar.")
    if _session_profile is not None and current.casefold() == _session_profile.casefold():
        raise ValueError("Es el perfil en uso: no se puede renombrar hasta reiniciar con otro perfil.")
    new_name = _validate_profile_name(new_name)
    if _existing_profile_name(new_name) is not None:
        raise ValueError("Ya existe un perfil con ese nombre.")
    create_profile(new_name)
    source, destination = _profile_dir_for(current), _profile_dir_for(new_name)
    shutil.rmtree(destination)
    source.rename(destination)
    _profile_dir_for.cache_clear()
    return new_name


def delete_profile(name: str) -> None:
    name = _validate_profile_name(name)
    name = _existing_profile_name(name)
    if name is None:
        raise ValueError("Perfil inexistente.")
    if name.casefold() == DEFAULT_PROFILE.casefold():
        raise ValueError("El perfil Default no se puede eliminar.")
    if _session_profile is not None and name.casefold() == _session_profile.casefold():
        raise ValueError("Es el perfil en uso: cambia de perfil y reinicia la app antes de eliminarlo.")
    path = _profile_dir_for(name)
    if path.exists():
        shutil.rmtree(path)
    _profile_dir_for.cache_clear()


# --------------------------------------------------------------------------
# Localización de ffmpeg (único punto de verdad para toda la app)
# --------------------------------------------------------------------------

@lru_cache(maxsize=1)
def get_ffmpeg_dir() -> Optional[str]:
    """
    Carpeta del ffmpeg empaquetado con la app, o None si no viaja incluido.

    Al ejecutar como EXE (PyInstaller) el contenido se extrae a sys._MEIPASS;
    en desarrollo se busca en resources/ffmpeg del propio proyecto.
    """
    base_dir = getattr(
        sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    candidato = os.path.join(base_dir, "resources", "ffmpeg")
    nombre = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    if os.path.isfile(os.path.join(candidato, nombre)):
        return candidato
    return None


@lru_cache(maxsize=1)
def get_ffmpeg_exe() -> Optional[str]:
    """
    Ruta al ejecutable de ffmpeg utilizable, o None si no hay ninguno.

    Prioriza el ffmpeg empaquetado: en un PC sin ffmpeg instalado (el caso
    normal de quien recibe el EXE) el PATH no lo tiene, y buscarlo solo ahí
    dejaba la grabación inservible pese a ir incluido en el ejecutable.
    """
    carpeta = get_ffmpeg_dir()
    if carpeta:
        nombre = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
        return os.path.join(carpeta, nombre)
    return shutil.which("ffmpeg")


@lru_cache(maxsize=1)
def get_icon_path() -> Optional[str]:
    """
    Ruta al icono de la app (resources/icon.ico), empaquetado con el EXE o
    presente en el proyecto en desarrollo. None si no se encuentra.

    Punto único de verdad para todo lo que necesite el .ico: antes main.py
    y main_free.py calculaban esta misma ruta cada uno por su cuenta con
    sys._MEIPASS, y ui/main_window.py no tenía forma de encontrarlo por sí
    misma para fijar el icono nativo de la ventana (ver _set_native_icon en
    ui/taskbar_controls.py) — con un icon=None ahí, ese fix no hacía nada.
    """
    base_dir = getattr(
        sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    candidato = os.path.join(base_dir, "resources", "icon.ico")
    return candidato if os.path.isfile(candidato) else None


# Tipografías empaquetadas en resources/fonts/: Figtree para el texto y
# Barlow Condensed (Bold y ExtraBold) para títulos, horas y canales.
BUNDLED_FONT_FILES = (
    "Figtree-Variable.ttf",
    "BarlowCondensed-Bold.ttf",
    "BarlowCondensed-ExtraBold.ttf",
)


@lru_cache(maxsize=1)
def get_font_paths() -> tuple[str, ...]:
    """Rutas de las tipografías empaquetadas que existen (puede ser vacío)."""
    base_dir = getattr(
        sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    candidatos = (
        os.path.join(base_dir, "resources", "fonts", nombre)
        for nombre in BUNDLED_FONT_FILES
    )
    return tuple(ruta for ruta in candidatos if os.path.isfile(ruta))



def load_settings() -> dict:
    path = get_app_data_dir() / SETTINGS_FILE
    settings = DEFAULT_SETTINGS.copy()
    data = read_json(path, {})
    if isinstance(data, dict):
        settings.update(data)
    if not settings.get("recordings_dir"):
        settings["recordings_dir"] = str(get_app_data_dir() / "recordings")
    _migrate_legacy_country_settings(settings)
    _migrate_legacy_epg_url(settings)
    _migrate_legacy_accent(settings)
    return settings


_LEGACY_DEFAULT_ACCENT = "#7c6cff"


def _migrate_legacy_accent(settings: dict) -> None:
    """
    El violeta fue el acento por defecto hasta la 8.6.42. Quien lo tenía
    guardado pasa al nuevo por defecto de la 9.0; un acento elegido a mano
    se respeta y no se toca.
    """
    accent = settings.get("accent_color")
    if isinstance(accent, str) and accent.strip().lower() == _LEGACY_DEFAULT_ACCENT:
        settings["accent_color"] = DEFAULT_SETTINGS["accent_color"]


_LEGACY_EPG_URL = "https://raw.githubusercontent.com/globetvapp/epg/main/Spain/spain2.xml"


def _migrate_legacy_epg_url(settings: dict) -> None:
    """
    El EPG de globetvapp (valor por defecto hasta la 6.4.1) dejó de recibir
    programación nueva. Si el usuario nunca tocó esa preferencia (sigue
    siendo exactamente ese valor por defecto antiguo), se cambia sola al
    nuevo por defecto -- si en cambio puso su propia URL a mano, esa
    elección se respeta y no se toca.
    """
    if settings.get("epg_url") == _LEGACY_EPG_URL:
        settings["epg_url"] = DEFAULT_SETTINGS["epg_url"]


def _migrate_legacy_country_settings(settings: dict) -> None:
    """
    Instalaciones de antes del selector de país guardaban la URL de TV fija
    a España y un "radio_country": "Spain" en vez de un código. Sin esto, un
    usuario que actualiza vería su "tv_playlist_url" antigua tratada como
    anulación manual y el nuevo selector de país no tendría ningún efecto.
    """
    if settings.get("tv_playlist_url") == _LEGACY_TV_PLAYLIST_URL:
        settings["tv_playlist_url"] = ""
        settings.setdefault("tv_country_code", "ES")

    old_radio_country = settings.pop("radio_country", None)
    if old_radio_country and not settings.get("radio_country_code"):
        # El único valor que existió en versiones anteriores era "Spain"
        # (no había desplegable de país); de ahí el único mapeo conocido.
        settings["radio_country_code"] = {"Spain": "ES"}.get(old_radio_country, "ES")


def save_settings(settings: dict) -> bool:
    path = get_app_data_dir() / SETTINGS_FILE
    try:
        write_json_atomic(path, settings, indent=2)
    except OSError:
        logger.warning("No se pudieron guardar los ajustes en %s", path, exc_info=True)
        return False
    return True
