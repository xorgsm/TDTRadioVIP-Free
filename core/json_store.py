"""Lectura y escritura segura de los pequeños almacenes JSON de la app."""
import json
import logging
import os
import shutil
import tempfile
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TypeVar
from uuid import uuid4


logger = logging.getLogger(__name__)
T = TypeVar("T")


def _unlink_with_logging(path: Path, artifact_kind: str) -> None:
    """Intenta limpiar un artefacto sin ocultar la excepción en curso."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning(
            "No se pudo eliminar %s %s",
            artifact_kind,
            path,
            exc_info=True,
        )


def _set_aside_corrupt(path: Path) -> None:
    """Aparta un JSON corrupto a ``<nombre>.corrupt[N]`` sin pisar copias previas.

    Si solo se devolviera el default, la siguiente escritura sobrescribiría
    el fichero y el usuario perdería sus datos sin remedio.
    """
    candidate = path.with_name(path.name + ".corrupt")
    counter = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.corrupt{counter}")
        counter += 1
    try:
        path.replace(candidate)
    except OSError:
        logger.warning("No se pudo apartar el JSON corrupto %s", path, exc_info=True)
        return
    logger.warning("JSON corrupto al leer %s; copia conservada en %s", path, candidate)


def read_json(path: Path, default: T) -> T:
    """Carga JSON o devuelve ``default`` si falta, está corrupto o es ilegible.

    Un fichero corrupto se aparta a ``.corrupt`` para que no lo pise la
    siguiente escritura.
    """
    try:
        with path.open("r", encoding="utf-8") as source:
            return json.load(source)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, UnicodeDecodeError):
        _set_aside_corrupt(path)
        return default
    except OSError:
        logger.warning("JSON ilegible al leer %s", path)
        return default


def write_json_atomic(path: Path, value: object, *, indent: int | None = None) -> None:
    """Escribe ``value`` en ``path`` sin exponer nunca un JSON parcial."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(value, temporary, ensure_ascii=False, indent=indent)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            _unlink_with_logging(temporary_path, "el temporal")


STALE_TEMPORARY_AGE_SECONDS = 24 * 3600


def remove_stale_temporaries(
    directory: Path, max_age_seconds: float = STALE_TEMPORARY_AGE_SECONDS
) -> int:
    """Borra los ``tmp*.tmp`` que ``write_json_atomic`` dejó huérfanos.

    Si el proceso muere entre crear el temporal y reemplazar el destino, el
    temporal queda para siempre (llegaron a ocupar cientos de MB). Solo se
    tocan los de más de ``max_age_seconds``: uno reciente puede ser una
    escritura en curso. Devuelve cuántos se borraron.
    """
    cutoff = time.time() - max_age_seconds
    removed = 0
    try:
        candidates = list(directory.glob("tmp*.tmp"))
    except OSError:
        return 0
    for candidate in candidates:
        try:
            if candidate.is_file() and candidate.stat().st_mtime < cutoff:
                candidate.unlink()
                removed += 1
        except OSError:
            logger.warning("No se pudo eliminar el temporal huérfano %s", candidate, exc_info=True)
    return removed


_TRANSACTION_PREFIX = ".restore-transaction-"


def _sync_directory(directory: Path) -> None:
    """Sincroniza el directorio cuando el sistema permite abrirlo con fsync."""
    if os.name == "nt":
        return  # Windows no permite abrir directorios con os.open para fsync.
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _restore_transaction(items: list[dict]) -> None:
    """Revierte sin consumir las copias, para poder repetir tras otra interrupción."""
    for item in reversed(items):
        destination = Path(item["destination"])
        backup = item["backup"]
        if backup is None:
            destination.unlink(missing_ok=True)
        else:
            # Una copia intermedia evita consumir el backup durante el rollback.
            with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as temp:
                temporary = Path(temp.name)
                with Path(backup).open("rb") as source:
                    shutil.copyfileobj(source, temp)
                temp.flush()
                os.fsync(temp.fileno())
            try:
                os.replace(temporary, destination)
            finally:
                _unlink_with_logging(temporary, "el temporal del rollback")
        _sync_directory(destination.parent)


def _finish_transaction(journal: Path, items: list[dict]) -> None:
    # Marcar la operación resuelta antes de borrar copias permite repetir la
    # limpieza si se interrumpe, sin intentar de nuevo un rollback incompleto.
    write_json_atomic(journal, {"state": "complete", "items": items})
    _sync_directory(journal.parent)
    for item in items:
        for name in (item["temporary"], item["backup"]):
            if name is not None:
                Path(name).unlink(missing_ok=True)
    journal.unlink()
    _sync_directory(journal.parent)


def _read_journal(journal: Path) -> tuple[str, list[dict]]:
    """Lee y valida un diario; lanza ValueError/OSError si no es utilizable."""
    try:
        with journal.open(encoding="utf-8") as source:
            data = json.load(source)
        items = data["items"]
        if (
            data["state"] not in ("pending", "complete")
            or not isinstance(items, list)
            or not items
            or any(
                not isinstance(item, dict)
                or not isinstance(item.get("destination"), str)
                or not isinstance(item.get("temporary"), str)
                or not isinstance(item.get("backup"), (str, type(None)))
                for item in items
            )
        ):
            raise ValueError("contenido inválido")
    except (TypeError, KeyError) as exc:
        raise ValueError("contenido inválido") from exc
    return data["state"], items


def recover_pending_transactions(directories: Iterable[Path]) -> None:
    """Revierte transacciones pendientes y limpia las ya completadas.

    Nunca lanza: un fallo de recuperación no debe impedir que la aplicación
    arranque. Un diario ilegible o inválido se aparta como ``*.journal.corrupt``
    (sin tocar copias ni temporales, porque no es seguro adivinar qué archivos
    se reemplazaron) y un fallo de E/S durante la recuperación se registra y se
    reintenta en el siguiente arranque.
    """
    for directory in directories:
        try:
            journals = sorted(Path(directory).glob(f"{_TRANSACTION_PREFIX}*.journal"))
        except OSError:
            logger.warning("No se pudo buscar diarios de restauración en %s", directory, exc_info=True)
            continue
        for journal in journals:
            try:
                state, items = _read_journal(journal)
            except (OSError, ValueError):
                logger.error("Diario de restauración inválido: %s", journal, exc_info=True)
                _set_aside_corrupt(journal)
                continue
            try:
                if state == "pending":
                    _restore_transaction(items)
                _finish_transaction(journal, items)
            except OSError:
                logger.error(
                    "No se pudo completar la recuperación de %s; se reintentará al arrancar",
                    journal, exc_info=True,
                )


def replace_json_files_atomically(
    values: Mapping[Path, object], *, indent: int | None = None
) -> None:
    """Sustituye varios JSON con un diario recuperable tras una interrupción."""
    prepared: list[dict] = []
    journal: Path | None = None
    journal_published = False
    try:
        for path, value in values.items():
            path = Path(path).absolute()
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path: Path | None = None
            backup_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
                ) as temporary:
                    temporary_path = Path(temporary.name)
                    json.dump(value, temporary, ensure_ascii=False, indent=indent)
                    temporary.flush()
                    os.fsync(temporary.fileno())
                if path.exists():
                    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".bak", delete=False) as backup:
                        backup_path = Path(backup.name)
                        with path.open("rb") as source:
                            shutil.copyfileobj(source, backup)
                        backup.flush()
                        os.fsync(backup.fileno())
                _sync_directory(path.parent)
                prepared.append({
                    "destination": str(path),
                    "temporary": str(temporary_path),
                    "backup": str(backup_path) if backup_path else None,
                })
            except BaseException:
                for artifact in (temporary_path, backup_path):
                    if artifact is not None:
                        _unlink_with_logging(artifact, "el artefacto preparado")
                raise

        if not prepared:
            return
        journal = Path(prepared[0]["destination"]).parent / f"{_TRANSACTION_PREFIX}{uuid4().hex}.journal"
        data = {"state": "pending", "items": prepared}
        write_json_atomic(journal, data)
        journal_published = True
        _sync_directory(journal.parent)
        try:
            for item in prepared:
                os.replace(item["temporary"], item["destination"])
                _sync_directory(Path(item["destination"]).parent)
        except BaseException:
            _restore_transaction(prepared)
            _finish_transaction(journal, prepared)
            journal_published = False
            raise
        data["state"] = "complete"
        write_json_atomic(journal, data)
        _sync_directory(journal.parent)
        _finish_transaction(journal, prepared)
        journal_published = False
    finally:
        if not journal_published:
            if journal is not None:
                _unlink_with_logging(journal, "el diario")
            for item in prepared:
                for name in (item["temporary"], item["backup"]):
                    if name is not None:
                        _unlink_with_logging(Path(name), "el artefacto preparado")
