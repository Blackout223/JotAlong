"""One file with everything that JotAlong knows, and the way back from it.

A backup holds the database, the screenshots, templates and settings. Keys for other services are left out, because
backups are copied to places that are less private than the data folder.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from .config import SECRET_KEYS

DATABASE = "jotalong.db"
SETTINGS = "settings.json"
FOLDERS = ("media", "templates")
NEWEST = 4  # the version of the database that this JotAlong understands, see storage.py
WAITING = "restore.zip"  # a checked backup that the next start puts in place


class BackupError(Exception):
    """Says in plain words why a file cannot be used."""


def copy_database(source: Path, target: Path) -> None:
    """A consistent copy, also while somebody writes."""
    with sqlite3.connect(source) as db, sqlite3.connect(target) as out:
        db.backup(out)
    db.close()
    out.close()


def create(home: Path) -> Path:
    """Write a backup into the data folder. It only gets its name when it is complete."""
    folder = home / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"jotalong-backup-{datetime.now():%Y-%m-%d-%H%M%S}.zip"
    unfinished = target.with_suffix(".part")
    with tempfile.TemporaryDirectory(dir=folder) as temporary:
        database = Path(temporary) / DATABASE
        copy_database(home / DATABASE, database)
        with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as out:
            out.write(database, DATABASE)
            if (home / SETTINGS).exists():
                settings = json.loads((home / SETTINGS).read_text("utf-8"))
                kept = {k: v for k, v in settings.items() if k not in SECRET_KEYS}
                out.writestr(SETTINGS, json.dumps(kept, indent=2, ensure_ascii=False))
            for path in _files(home):
                out.write(path, path.relative_to(home).as_posix(), zipfile.ZIP_STORED)
    unfinished.replace(target)
    return target


def _files(home: Path) -> Iterable[Path]:
    """Screenshots and templates. Sound is left out: it only exists until it has been turned into text."""
    for folder in FOLDERS:
        for path in sorted((home / folder).rglob("*")):
            if path.is_file() and path.suffix != ".wav":
                yield path


def check(file: Path) -> None:
    """Refuse anything that is not a whole backup, before a single file is replaced."""
    try:
        with zipfile.ZipFile(file) as data:
            for name in data.namelist():
                parts = Path(name.replace("\\", "/")).parts
                if not parts or ".." in parts or name.startswith("/") or ":" in name:
                    raise BackupError("This file holds a name that no backup has, so it was not used.")
                if name not in (DATABASE, SETTINGS) and parts[0] not in FOLDERS:
                    raise BackupError("This is not a backup of JotAlong.")
            if DATABASE not in data.namelist():
                raise BackupError("This is not a backup of JotAlong.")
            if data.testzip():
                raise BackupError("This backup is damaged.")
            with tempfile.TemporaryDirectory() as temporary:
                data.extract(DATABASE, temporary)
                db = sqlite3.connect(Path(temporary) / DATABASE)
                try:
                    whole = db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                    db.execute("SELECT id FROM lessons LIMIT 1")
                    if db.execute("PRAGMA user_version").fetchone()[0] > NEWEST:
                        raise BackupError("This backup is from a newer version of JotAlong. Update JotAlong first.")
                finally:
                    db.close()
                if not whole:
                    raise BackupError("The database in this backup is damaged.")
    except (zipfile.BadZipFile, sqlite3.DatabaseError):
        raise BackupError("This is not a backup of JotAlong, or it is damaged.") from None


def accept(home: Path, file: Path) -> None:
    """Keep a backup for the next start. Files that are in use cannot be replaced safely now."""
    check(file)
    shutil.copy2(file, home / f"{WAITING}.part")
    (home / f"{WAITING}.part").replace(home / WAITING)


def restore_waiting(home: Path) -> bool:
    """Put an accepted backup in place. What was there before is moved to the backups folder, never deleted."""
    file = home / WAITING
    if not file.exists():
        return False
    try:
        check(file)
    except BackupError:
        file.replace(home / f"{WAITING}.damaged")
        return False
    before = home / "backups" / f"before-restore-{datetime.now():%Y-%m-%d-%H%M%S}"
    fresh = home / "restoring"
    shutil.rmtree(fresh, ignore_errors=True)
    with zipfile.ZipFile(file) as data:
        data.extractall(fresh)
    if (home / SETTINGS).exists() and (fresh / SETTINGS).exists():
        # The keys of this computer stay, since the backup has none.
        now = json.loads((home / SETTINGS).read_text("utf-8"))
        then = json.loads((fresh / SETTINGS).read_text("utf-8"))
        kept = {k: v for k, v in now.items() if k in SECRET_KEYS}
        (fresh / SETTINGS).write_text(json.dumps({**then, **kept}, indent=2, ensure_ascii=False), "utf-8")
        os.chmod(fresh / SETTINGS, 0o600)
    before.mkdir(parents=True)
    for name in (DATABASE, f"{DATABASE}-wal", f"{DATABASE}-shm", SETTINGS, *FOLDERS):
        if (home / name).exists() and ((fresh / name).exists() or name.startswith(DATABASE) or name == "media"):
            (home / name).replace(before / name)
        if (fresh / name).exists():
            (fresh / name).replace(home / name)
    shutil.rmtree(fresh)
    file.unlink()
    return True
