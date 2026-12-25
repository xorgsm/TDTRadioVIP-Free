"""
Catálogo curado de listas públicas de TV (iptv-org) que se pueden añadir sin
pegar URLs: por país, categoría, idioma o región.

Solo hay fuentes de una única organización (iptv-org, https), cuyas URLs se
comprobaron una a una. No se descubre nada en tiempo de ejecución: una lista
nueva entra aquí tras revisarla, no porque la app la encuentre sola.
"""
from core import channels, countries

KIND_COUNTRY = "country"
KIND_CATEGORY = "category"
KIND_LANGUAGE = "language"
KIND_REGION = "region"

KIND_LABELS = (
    (KIND_COUNTRY, "País"),
    (KIND_CATEGORY, "Categoría"),
    (KIND_LANGUAGE, "Idioma"),
    (KIND_REGION, "Región"),
)

# (clave en la URL de iptv-org, etiqueta)
CATEGORIES = (
    ("news", "Noticias"),
    ("sports", "Deportes"),
    ("music", "Música"),
    ("kids", "Infantil"),
    ("movies", "Cine"),
    ("documentary", "Documentales"),
    ("religious", "Religión"),
)

LANGUAGES = (
    ("spa", "Español"),
    ("eng", "Inglés"),
    ("fra", "Francés"),
    ("por", "Portugués"),
    ("deu", "Alemán"),
    ("ita", "Italiano"),
)

REGIONS = (
    ("eur", "Europa"),
    ("amer", "América"),
    ("hispam", "Hispanoamérica"),
)

_FOLDERS = {
    KIND_CATEGORY: ("categories", CATEGORIES),
    KIND_LANGUAGE: ("languages", LANGUAGES),
    KIND_REGION: ("regions", REGIONS),
}


def entries_for(kind: str) -> tuple:
    """Pares (clave, etiqueta) disponibles para un tipo de lista."""
    if kind == KIND_COUNTRY:
        return tuple(countries.COUNTRIES)
    return _FOLDERS[kind][1] if kind in _FOLDERS else ()


def source_url(kind: str, key: str) -> str | None:
    """URL de la lista, o None si la clave no está en el catálogo (así nunca
    se construye una URL a partir de texto libre)."""
    if kind == KIND_COUNTRY:
        if key not in {code for code, _name in countries.COUNTRIES}:
            return None
        return channels.playlist_url_for(key)
    if kind not in _FOLDERS:
        return None
    folder, entries = _FOLDERS[kind]
    if key not in {k for k, _label in entries}:
        return None
    base = channels.IPTV_ORG_BASE.rsplit("/", 1)[0]
    return f"{base}/{folder}/{key}.m3u"
