"""
Guía de programación (EPG) en formato XMLTV.

Es OPCIONAL: la app funciona sin ella. Las URLs de EPG gratuitas de
terceros cambian con el tiempo, así que se configura manualmente desde
Configuración > Preferencias con la URL XMLTV que prefieras.

Nota importante sobre el emparejamiento de canales:
Cada fuente EPG usa su propia convención de identificadores de canal, y
casi nunca coincide con el tvg-id que trae la lista M3U de canales. Por
ejemplo, la lista de iptv-org (fuente de TV por defecto de la app) usa
tvg-id="La1.es@SD", mientras que una guía EPG típica de terceros usa
id="la 1.es" o id="La 1 HD" con <display-name>La 1</display-name>. Si se
compara tal cual con "==" (como hacía esta app antes), la guía nunca
cruza ni un solo canal aunque la URL esté viva y con datos frescos —
justo el "la guía nunca funciona" que se reportó. channel_key() normaliza
ambos lados (tvg-id de la lista Y id/display-name del XMLTV) a una misma
forma comparable para que el emparejamiento funcione entre fuentes
distintas.
"""
import logging
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Dict, FrozenSet, Iterable, List, Optional, Tuple

import requests

from core.config import get_app_data_dir
from core.http_limits import MAX_EPG_BYTES, fetch_limited
from core.json_store import read_json, remove_stale_temporaries, write_json_atomic
from core.net_safety import redirect_validator_for
from core.safe_xml import iter_top_level_elements

# (conexión, lectura) y plazo total: la guía puede pesar cientos de MB (tope de
# 256 MB, unos 11 minutos a ~3 Mbit/s), así que el plazo solo corta los casos
# patológicos, no un enlace lento pero constante.
EPG_TIMEOUT = (4, 15)
EPG_DEADLINE_SECONDS = 900

# Máximo global de programas que esperan la declaración de su canal.
MAX_PROGRAMMES_WITHOUT_CHANNEL = 10000

logger = logging.getLogger(__name__)

CACHE_FILE = "epg_cache.json"
CACHE_TTL_SECONDS = 6 * 3600

# "@SD", "@HD", "@Originals"... -- sufijo de calidad/variante que iptv-org
# añade a sus tvg-id, y que ninguna fuente EPG externa usa jamás.
_SUFIJO_CALIDAD_RE = re.compile(r"@[A-Za-z0-9]+$")


def channel_key(identificador: str) -> str:
    """
    Normaliza un tvg-id (de la lista M3U) o un id/display-name de canal
    (de un XMLTV) a una clave comparable entre fuentes: quita el sufijo
    de calidad de iptv-org si lo trae, quita acentos, pasa a minúsculas,
    quita el sufijo de país ".es" si va al final, y se queda solo con
    letras/números (fuera espacios, puntos, guiones...).

    Ver la nota del docstring del módulo para el porqué. Ejemplos:
        "La1.es@SD"    -> "la1"
        "la 1.es"      -> "la1"
        "La 1 HD"      -> "la1hd"   (display-name "La 1" -> "la1" aparte)
        "antena 3.es"  -> "antena3"
    """
    if not identificador:
        return ""
    texto = _SUFIJO_CALIDAD_RE.sub("", identificador)
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    texto = texto.lower()
    texto = re.sub(r"\.es$", "", texto)
    return re.sub(r"[^a-z0-9]", "", texto)


@dataclass
class Programme:
    channel_id: str
    title: str
    start: str
    stop: str
    description: str = ""


def parse_xmltv_time(value: str) -> Optional[datetime]:
    """Convierte una hora XMLTV ("20260824193000" o "20260824193000 +0200",
    también "Z") a un datetime naive en hora LOCAL del sistema.

    XMLTV admite opcionalmente una zona horaria tras un espacio. Antes se
    descartaba sin más (`.split(" ")[0]`), lo que desplazaba horas y
    minutos enteros en cualquier guía que no estuviera ya en hora local del
    equipo (el caso normal de una guía servida en UTC) -- afectaba a
    "ahora/siguiente", los avisos EPG y el arranque/parada real de
    grabaciones programadas. Sin zona horaria en el valor, se sigue
    asumiendo que ya viene en hora local (comportamiento histórico, sigue
    siendo correcto para las guías que no la incluyen).
    """
    value = (value or "").strip()
    if not value:
        return None
    base, _, tz_part = value.partition(" ")
    tz_part = tz_part.strip()
    if tz_part.upper() == "Z":
        tz_part = "+0000"
    if tz_part:
        try:
            aware = datetime.strptime(f"{base} {tz_part}", "%Y%m%d%H%M%S %z")
        except ValueError:
            pass
        else:
            return aware.astimezone().replace(tzinfo=None)
    try:
        return datetime.strptime(base, "%Y%m%d%H%M%S")
    except ValueError:
        return None


# Nombre histórico: este módulo lo sigue usando por dentro (y los tests lo
# sustituyen con monkeypatch para comprobar que no se reparsea), así que se
# conserva como alias del público.
_parse_xmltv_time = parse_xmltv_time


def _prepare_guide(guide: Dict[str, List[Programme]]) -> Dict[str, List[Programme]]:
    """Parsea y ordena una guía una sola vez, al entrar en memoria.

    ``Programme`` no usa ``slots``, así que las fechas preparadas pueden
    guardarse como atributos internos sin contaminar ``asdict()`` ni el
    formato compatible del caché JSON.
    """
    for programmes in guide.values():
        for programme in programmes:
            programme._start_dt = _parse_xmltv_time(programme.start)
            programme._stop_dt = _parse_xmltv_time(programme.stop)
        programmes.sort(key=lambda programme: programme._start_dt or datetime.max)
    return guide


def _programme_from_cache(data) -> Optional[Programme]:
    if not isinstance(data, dict):
        return None
    try:
        programme = Programme(**data)
    except TypeError:
        return None
    if not all(type(getattr(programme, f.name)) is str for f in fields(programme)):
        return None
    return programme


def _cache_covers(cached_keys, wanted: Optional[FrozenSet[str]]) -> bool:
    """¿Sirve un caché hecho para ``cached_keys`` a quien pide ``wanted``?

    ``None`` en ``cached_keys`` es una guía completa (también los cachés del
    formato anterior, que no guardaban las claves): sirve para todo. Un
    caché filtrado solo sirve si contiene todos los canales pedidos.
    """
    if cached_keys is None:
        return True
    if wanted is None or not isinstance(cached_keys, list):
        return False
    return wanted <= set(cached_keys)


def _read_cache_entry(
    cache_path,
    epg_url: str,
    wanted: Optional[FrozenSet[str]] = None,
    *,
    allow_incomplete: bool = False,
) -> Optional[Dict[str, List[Programme]]]:
    """Guía cacheada, solo si se descargó de ``epg_url``.

    Con ``wanted`` solo se materializan esos canales. Un caché filtrado que
    no cubre lo pedido se descarta salvo ``allow_incomplete`` (último
    recurso cuando la descarga falla: mejor una guía parcial que ninguna).

    El caché guarda la URL de origen: antes era solo la guía, y cambiar la
    URL de la EPG en Configuración seguía mostrando la guía de la URL
    anterior hasta que caducaba (CACHE_TTL_SECONDS), porque la recarga que
    lanza guardar los ajustes no fuerza la descarga. Un caché del formato
    anterior (sin URL) no se reutiliza: no hay forma de saber de qué guía
    viene.

    Devuelve ``None`` si no hay un caché utilizable y ``{}`` si lo hay pero
    ninguno de los canales pedidos aparece en la guía: esa respuesta vacía
    también vale durante el TTL, o cada arranque la volvería a descargar.
    """
    raw = read_json(cache_path, None)
    if not isinstance(raw, dict) or raw.get("url") != epg_url:
        return None
    raw_guide = raw.get("guide")
    if not isinstance(raw_guide, dict):
        return None
    if not allow_incomplete and not _cache_covers(raw.get("keys"), wanted):
        return None
    guide = {}
    for cid, progs in raw_guide.items():
        if not isinstance(progs, list):
            continue
        if wanted is not None and cid not in wanted:
            continue
        programmes = [p for p in map(_programme_from_cache, progs) if p is not None]
        if programmes:
            guide[cid] = programmes
    return _prepare_guide(guide)


def _read_cache(cache_path, epg_url: str, wanted=None, *, allow_incomplete: bool = False):
    """Como :func:`_read_cache_entry`, pero ``{}`` cuando no hay caché útil."""
    entry = _read_cache_entry(cache_path, epg_url, wanted, allow_incomplete=allow_incomplete)
    return entry or {}


def _parse_xmltv(content: bytes, wanted: Optional[FrozenSet[str]]) -> Dict[str, List[Programme]]:
    """
    XMLTV -> guía indexada por clave, en una sola pasada incremental (ver
    core.safe_xml.iter_top_level_elements): el árbol completo de una guía
    pública pesaba en RAM varias veces el tamaño del XML aunque solo se
    quisieran unos pocos canales.

    Un <programme channel="X"> se registra bajo TODAS las claves de su
    <channel>: su id y todos sus <display-name> (algunas guías, como
    EPG_dobleM, listan media docena de variantes del mismo canal: "La 1",
    "La 1 HD", "La 1 SD"...), para que un tvg-id de la lista M3U que
    coincida con cualquiera de ellas encuentre la programación igualmente.
    """
    claves_por_id_crudo: Dict[str, set] = {}
    guide: Dict[str, List[Programme]] = {}
    # XMLTV declara los <channel> antes que los <programme>; si alguna guía
    # no lo hace, sus programas esperan aquí a conocer todas las claves.
    sin_canal: Dict[str, List[Programme]] = {}
    pendientes = 0
    descartados = 0

    def registrar(channel_id: str, programme: Programme) -> None:
        claves = claves_por_id_crudo.get(channel_id) or {channel_key(channel_id)}
        for clave in claves:
            if clave and (wanted is None or clave in wanted):
                guide.setdefault(clave, []).append(programme)

    for element in iter_top_level_elements(content):
        if element.tag == "channel":
            raw_id = element.get("id", "")
            if not raw_id:
                continue
            candidatos = {raw_id}
            for nombre_el in element.findall("display-name"):
                if nombre_el.text:
                    candidatos.add(nombre_el.text)
            claves = {channel_key(c) for c in candidatos}
            claves.discard("")
            if claves:
                claves_por_id_crudo[raw_id] = claves
                programmes = sin_canal.pop(raw_id, [])
                pendientes -= len(programmes)
                for programme in programmes:
                    registrar(raw_id, programme)
        elif element.tag == "programme":
            channel_id = element.get("channel", "")
            if channel_id not in claves_por_id_crudo and pendientes >= MAX_PROGRAMMES_WITHOUT_CHANNEL:
                descartados += 1
                continue
            title_el = element.find("title")
            desc_el = element.find("desc")
            programme = Programme(
                channel_id=channel_id,
                # Ojo: un <title></title> vacío devuelve None, no "". Ese None
                # llegaría hasta la interfaz y rompería al pintar el texto.
                title=(title_el.text or "") if title_el is not None else "",
                start=element.get("start", ""),
                stop=element.get("stop", ""),
                description=(desc_el.text or "") if desc_el is not None else "",
            )
            if channel_id in claves_por_id_crudo:
                registrar(channel_id, programme)
            else:
                sin_canal.setdefault(channel_id, []).append(programme)
                pendientes += 1

    for channel_id, programmes in sin_canal.items():
        for programme in programmes:
            registrar(channel_id, programme)
    if descartados:
        logger.warning(
            "XMLTV: descartados %d programas anteriores a su canal por superar el límite de %d pendientes",
            descartados, MAX_PROGRAMMES_WITHOUT_CHANNEL,
        )
    return guide


def fetch_epg(
    epg_url: str,
    force_refresh: bool = False,
    wanted_keys: Optional[Iterable[str]] = None,
) -> Dict[str, List[Programme]]:
    """Guía XMLTV indexada por :func:`channel_key`.

    ``wanted_keys`` limita la guía (y su caché en disco) a esos canales: la
    guía pública trae miles y la app solo usa los de su lista. ``None`` mantiene
    la guía completa.
    """
    if not epg_url:
        return {}
    wanted = None if wanted_keys is None else frozenset(wanted_keys)
    if wanted is not None and not wanted:
        return {}

    cache_path = get_app_data_dir() / "cache" / CACHE_FILE
    remove_stale_temporaries(cache_path.parent)

    if not force_refresh and cache_path.exists():
        age = time.time() - cache_path.stat().st_mtime
        if age < CACHE_TTL_SECONDS:
            cached = _read_cache_entry(cache_path, epg_url, wanted)
            if cached is not None:
                return cached

    try:
        content = fetch_limited(
            epg_url, max_bytes=MAX_EPG_BYTES,
            timeout=EPG_TIMEOUT, deadline=EPG_DEADLINE_SECONDS,
            validate_url=redirect_validator_for(epg_url),
        )
        guide = _parse_xmltv(content, wanted)
    except (requests.RequestException, ET.ParseError):
        return _read_cache(cache_path, epg_url, wanted, allow_incomplete=True)
    del content

    if guide or wanted is not None:
        _prepare_guide(guide)
        try:
            write_json_atomic(cache_path, {
                "url": epg_url,
                "keys": None if wanted is None else sorted(wanted),
                "guide": {cid: [asdict(p) for p in progs] for cid, progs in guide.items()},
            })
        except OSError:
            # Sin permisos o disco lleno: no es motivo para tirar la guía ya
            # descargada, simplemente esta vez no se cachea.
            pass
    return guide or _read_cache(cache_path, epg_url, wanted, allow_incomplete=True)


def get_now_next(
    guide: Dict[str, List[Programme]], channel_id: str
) -> Tuple[Optional[Programme], Optional[Programme]]:
    # guide está indexado por channel_key(), no por el tvg-id/id crudo --
    # ver el docstring del módulo y channel_key() para el porqué.
    programmes = guide.get(channel_key(channel_id), [])
    if programmes and not hasattr(programmes[0], "_start_dt"):
        programmes = sorted(programmes, key=lambda programme: programme.start)
    now = datetime.now()
    current = None
    upcoming = None
    for prog in programmes:
        # Las guías de fetch_epg ya traen ambos valores preparados. El
        # fallback conserva compatibilidad con guías construidas a mano por
        # integraciones/pruebas, sin volver a parsear las ya preparadas.
        start = getattr(prog, "_start_dt", None)
        stop = getattr(prog, "_stop_dt", None)
        if not hasattr(prog, "_start_dt"):
            start = _parse_xmltv_time(prog.start)
            stop = _parse_xmltv_time(prog.stop)
        if start and stop and start <= now <= stop:
            current = prog
        elif start and start > now and upcoming is None:
            upcoming = prog
            # La lista está ordenada: después del primer programa futuro no
            # puede aparecer otro programa actual.
            break
    return current, upcoming
