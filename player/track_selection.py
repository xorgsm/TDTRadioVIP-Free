"""Adaptación de descripciones de pistas a pares de identificador y nombre."""


def adaptar_descripciones(descs, liberar, log):
    """Adapta las listas de python-vlc o recorre y libera la lista nativa."""
    if isinstance(descs, list):
        # python-vlc ya ha liberado la lista nativa en este caso.
        return [
            (ident, nombre.decode("utf-8", "replace") if isinstance(nombre, bytes) and nombre
             else (nombre or str(ident)))
            for ident, nombre in descs
        ]

    tracks = []
    node = descs
    while node:
        try:
            item = node.contents
        except ValueError:
            break
        nombre = item.name.decode("utf-8", "replace") if item.name else str(item.id)
        tracks.append((item.id, nombre))
        node = item.next
    if descs:
        try:
            liberar(descs)
        except Exception:
            log.warning("No se pudo liberar la lista de descripciones de pistas", exc_info=True)
    return tracks
