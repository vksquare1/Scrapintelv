"""Backup to one ZIP file and restore from it.

A backup can be made while the server runs. A restore needs it stopped, checks the file completely before it
touches anything, and moves the current data aside instead of deleting it.
"""

import os
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .config import Settings
from .models import new_id

DATABASE = "scrapintel.db"
PHOTO = re.compile(r"uploads/[0-9a-f-]{36}\.jpg")


class BackupError(Exception):
    """The message is shown to the operator."""


def lock(settings: Settings):
    """Held by a running server and during a restore. The system releases it when the process ends."""
    path = settings.database_path.with_suffix(".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    try:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise BackupError("ScrapIntel is running with this database. Stop the server first.") from None
    return handle


def _stamp() -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{new_id()[:4]}"


def create(settings: Settings, folder: Path | None = None) -> tuple[Path, int]:
    """Returns the file and how many photos had no file on disk."""
    if settings.database_dsn:
        raise BackupError("SQLite backup is unavailable for the Supabase sandbox.")
    if not settings.database_path.is_file():
        raise BackupError(f"There is no database at {settings.database_path}.")
    folder = folder or settings.database_path.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"scrapintel-{_stamp()}.zip"
    partial = target.with_suffix(".partial")
    missing = 0
    try:
        with tempfile.TemporaryDirectory(dir=folder) as work:
            snapshot = Path(work) / DATABASE
            with (
                closing(sqlite3.connect(settings.database_path)) as source,
                closing(sqlite3.connect(snapshot)) as copy,
            ):
                source.backup(copy)  # A consistent moment, even while the server writes.
                copy.execute("PRAGMA journal_mode=DELETE")
                photos = [row[0] for row in copy.execute("SELECT id FROM photos")]
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(snapshot, DATABASE)
                for photo_id in photos:
                    try:
                        content = (settings.upload_path / f"{photo_id}.jpg").read_bytes()
                    except FileNotFoundError:
                        missing += 1
                        continue
                    archive.writestr(f"uploads/{photo_id}.jpg", content, zipfile.ZIP_STORED)
        _check_archive(partial)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return target, missing


def _check_archive(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            ours = DATABASE in names and all(n == DATABASE or PHOTO.fullmatch(n) for n in names)
            if not ours or len(set(names)) != len(names):
                raise BackupError("This is not a ScrapIntel backup.")
            if archive.testzip():
                raise BackupError("The backup is damaged.")
    except (OSError, zipfile.BadZipFile) as exc:
        raise BackupError("The backup can't be read or is damaged.") from exc


def _check_database(path: Path) -> None:
    try:
        with closing(sqlite3.connect(path)) as db:
            sound = db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            if not sound or db.execute("PRAGMA foreign_key_check").fetchone():
                raise BackupError("The database in this backup is damaged.")
    except sqlite3.DatabaseError as exc:
        raise BackupError("The database in this backup is damaged.") from exc


def _deleted_accounts(path: Path) -> set[str]:
    if not path.is_file():  # Connecting would create it.
        return set()
    try:
        with closing(sqlite3.connect(path)) as db:
            return {row[0] for row in db.execute("SELECT id FROM users WHERE deleted_at IS NOT NULL")}
    except sqlite3.DatabaseError:  # Damaged or older data is a normal reason to restore.
        return set()


def restore(settings: Settings, source: Path, migrate) -> tuple[Path | None, list[str]]:
    """Returns where the replaced data went, and emails of deleted accounts that the backup brought back."""
    if settings.database_dsn:
        raise BackupError("SQLite restore is unavailable for the Supabase sandbox.")
    with lock(settings):
        _check_archive(source)
        data = settings.database_path.parent
        work = Path(tempfile.mkdtemp(prefix="restoring-", dir=data))
        try:
            with zipfile.ZipFile(source) as archive:
                archive.extractall(work)
            database = work / DATABASE
            _check_database(database)
            try:
                migrate(settings.model_copy(update={"database_path": database}))
            except Exception as exc:
                raise BackupError(f"This version of ScrapIntel can't open the backup: {exc}") from exc
            returned = _prepare(database, _deleted_accounts(settings.database_path))
            (work / "uploads").mkdir(exist_ok=True)
            return _swap(settings, work), returned
        finally:
            shutil.rmtree(work, ignore_errors=True)


def _prepare(database: Path, deleted: set[str]) -> list[str]:
    with closing(sqlite3.connect(database)) as db:
        # Otherwise sessions that were signed out since, and old email links, would work again.
        db.execute("DELETE FROM sessions")
        db.execute("DELETE FROM email_tokens")
        db.commit()
        db.execute("PRAGMA journal_mode=DELETE")
        people = db.execute("SELECT id, email FROM users WHERE deleted_at IS NULL").fetchall()
    return [email for user_id, email in people if user_id in deleted]


def _swap(settings: Settings, work: Path) -> Path | None:
    """Moves the current data aside and the new data in. Undone completely if a step fails."""
    current = settings.database_path
    moves = [(current.with_name(current.name + end), current.name + end) for end in ("", "-wal", "-shm")]
    moves = [(path, name) for path, name in [*moves, (settings.upload_path, "uploads")] if path.exists()]
    aside = current.parent / f"replaced-{_stamp()}" if moves else None
    done = []
    try:
        if aside:
            aside.mkdir()
        for path, name in moves:
            path.rename(aside / name)
            done.append((path, aside / name))
        for path, target in ((work / "uploads", settings.upload_path), (work / DATABASE, current)):
            path.rename(target)
            done.append((path, target))
    except OSError as exc:
        for path, target in reversed(done):
            target.rename(path)
        if aside and aside.exists():
            aside.rmdir()
        raise BackupError(f"Nothing was changed, because a file is in use: {exc}") from exc
    return aside

