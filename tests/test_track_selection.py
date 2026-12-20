"""Pruebas de adaptación de las descripciones de pistas."""

from unittest.mock import Mock

from player.track_selection import adaptar_descripciones
from tests.vlc_fakes import track_list


def test_adapta_listas_python_sin_liberarlas():
    liberar = Mock()
    descripciones = [(-1, b"Desactivar"), (1, b"\xff"), (2, ""), (3, "Original")]

    assert adaptar_descripciones(descripciones, liberar, Mock()) == [
        (-1, "Desactivar"), (1, "\ufffd"), (2, "2"), (3, "Original")
    ]
    liberar.assert_not_called()


def test_adapta_y_libera_lista_enlazada():
    descripciones = track_list((-1, "Desactivar"), (1, "Español"), (2, None))
    liberar = Mock()

    assert adaptar_descripciones(descripciones, liberar, Mock()) == [
        (-1, "Desactivar"), (1, "Español"), (2, "2")
    ]
    liberar.assert_called_once_with(descripciones)


def test_lista_vacia_no_se_libera():
    liberar = Mock()

    assert adaptar_descripciones(None, liberar, Mock()) == []
    liberar.assert_not_called()


def test_error_al_liberar_conserva_las_pistas_y_avisa():
    descripciones = track_list((1, "Audio"))
    liberar = Mock(side_effect=RuntimeError("error"))
    log = Mock()

    assert adaptar_descripciones(descripciones, liberar, log) == [(1, "Audio")]
    log.warning.assert_called_once_with(
        "No se pudo liberar la lista de descripciones de pistas", exc_info=True
    )
