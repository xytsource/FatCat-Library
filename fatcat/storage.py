import errno
import os
import shutil
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QLockFile

from .recovery import MARKER, PARTS, paths

DATABASE = "library.sqlite3"


class LegacyBusy(OSError):
    pass


def disk_full(error):
    if isinstance(error, sqlite3.Error):
        return getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL
    return getattr(error, "errno", None) in (errno.ENOSPC, errno.EDQUOT)


def needs_migration(legacy, root):
    return (
        legacy.resolve() != root.resolve()
        and (legacy / DATABASE).is_file()
        and not (root / DATABASE).exists()
    )


def legacy_files(legacy):
    names = [*PARTS, DATABASE + "-journal", DATABASE + "-wal"]
    # Una restauración a medias solo se puede deshacer si viajan también sus carpetas.
    if (legacy / MARKER).is_file():
        token = (legacy / MARKER).read_text(encoding="ascii")
        names += [MARKER, *(p.name for p in paths(legacy, token))]
    files = []
    for name in names:
        entry = legacy / name
        if entry.is_symlink():
            raise OSError("Unexpected link")
        if entry.is_file():
            files.append(entry)
        elif entry.is_dir():
            files.extend(
                p for p in entry.rglob("*") if p.is_file() and not p.is_symlink()
            )
    return files


def migrate(legacy, root, progress=lambda done, total: None):
    """Copia la biblioteca antigua a la carpeta de datos. Nunca modifica la original."""
    lock = QLockFile(str(legacy / "library.lock"))
    locked = lock.tryLock(100)
    if not locked and lock.error() == QLockFile.LockError.LockFailedError:
        raise LegacyBusy("Library in use")
    stage = root.with_name(root.name + ".migrating")
    try:
        if stage.exists():
            shutil.rmtree(stage)
        stage.mkdir(parents=True)
        files = legacy_files(legacy)
        needed = sum(p.stat().st_size for p in files)
        if needed > shutil.disk_usage(stage).free - 1024**2:
            raise OSError(errno.ENOSPC, "No space left")
        for i, source in enumerate(files, 1):
            target = stage / source.relative_to(legacy)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if target.stat().st_size != source.stat().st_size:
                raise OSError("Incomplete copy")
            progress(i, len(files))
        if (stage / DATABASE).is_file():
            with closing(sqlite3.connect(stage / DATABASE)) as db:
                if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("Damaged catalog")
        root.mkdir(parents=True, exist_ok=True)
        # El catálogo va al final: mientras no exista, un corte de luz solo obliga a repetir.
        for entry in sorted(stage.iterdir(), key=lambda p: p.name == DATABASE):
            target = root / entry.name
            if target.exists():
                target.rename(root / f"{entry.name}.old-{uuid.uuid4().hex[:8]}")
            os.replace(entry, target)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
        if locked:
            lock.unlock()


def app_folder(frozen_executable=None):
    if frozen_executable:
        return Path(frozen_executable).resolve().parent
    return Path(__file__).resolve().parent.parent
