import hashlib
import os
import re
import shutil
import sqlite3
import uuid
import zipfile
from contextlib import closing
from pathlib import Path

from .store import Library

PARTS = ("books", "covers", "library.sqlite3")
MARKER = ".restore-pending"


def validate_schema(db, template):
    db.execute("PRAGMA trusted_schema=OFF")

    def schema(conn):
        return {
            name: " ".join(sql.split())
            for name, sql in conn.execute(
                "SELECT name,sql FROM sqlite_master WHERE sql IS NOT NULL"
            )
        }

    known = schema(template)
    supplied = schema(db)
    if not {
        "books",
        "collections",
        "preferences",
        "bookmarks",
    } <= supplied.keys() or any(known.get(k) != v for k, v in supplied.items()):
        raise ValueError("Unknown schema")
    if (
        db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
        or db.execute("PRAGMA foreign_key_check").fetchone()
    ):
        raise ValueError("Invalid catalog")


def prepare_restore(root, archive):
    root = Path(root)
    token = uuid.uuid4().hex
    stage = root / (".incoming-" + token)
    stage.mkdir()
    try:
        with zipfile.ZipFile(archive) as z:
            members = z.infolist()
            names = {m.filename for m in members}
            if len(names) != len(members) or "library.sqlite3" not in names:
                raise ValueError("Invalid file list")
            if (
                sum(m.file_size for m in members)
                > shutil.disk_usage(root).free - 1024**2
            ):
                raise OSError("Insufficient space")
            for member in members:
                if not re.fullmatch(
                    r"library\.sqlite3|books/[a-f0-9]{32}\.pdf|covers/[a-f0-9]{32}\.png",
                    member.filename,
                ):
                    raise ValueError("Unexpected file")
                target = stage / member.filename
                target.parent.mkdir(exist_ok=True)
                with z.open(member) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
        with (
            closing(sqlite3.connect(root / "library.sqlite3")) as template,
            closing(sqlite3.connect(stage / "library.sqlite3")) as db,
        ):
            validate_schema(db, template)
        with closing(Library(stage)) as lib:
            lib.verify()
            absent = set(lib.get("backup_missing", "").split(","))
            with lib.db:
                lib.db.execute("DELETE FROM preferences WHERE key LIKE 'backup_%'")
            allowed = {"library.sqlite3"}
            for row in lib.db.execute("SELECT * FROM books"):
                bid = row["id"]
                pdf = lib.path(bid)
                lib.color(row["color"])
                if (
                    not isinstance(row["title"], str)
                    or not 0 <= row["page"] < row["pages"]
                    or row["state"] not in ("reading", "pending", "finished")
                ):
                    raise ValueError("Invalid metadata")
                if bid not in absent or pdf.exists():
                    with pdf.open("rb") as handle:
                        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
                    if checksum != row["hash"]:
                        raise ValueError("PDF checksum mismatch")
                allowed.update(("books/" + pdf.name, "covers/" + lib.cover(bid).name))
            if names - allowed:
                raise ValueError("Unlisted file")
            for row in lib.collections():
                lib.color(row["color"])
            if lib.get("view", "grid") not in ("list", "grid") or lib.get(
                "language", "es"
            ) not in ("es", "en"):
                raise ValueError("Invalid settings")
            lib.color(lib.get("accent", "#BDA5F1"))
            int(lib.get("size", "144"))
            int(lib.get("joke_index", "0"))
            if lib.get("order", "sort_title") not in (
                "manual",
                "sort_title",
                "sort_added",
                "recent",
            ):
                raise ValueError("Invalid order")
            if any(
                not isinstance(r[0], str)
                for r in lib.db.execute("SELECT value FROM preferences")
            ):
                raise ValueError("Invalid preferences")
        return token
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def paths(root, token):
    if not re.fullmatch("[a-f0-9]{32}", token):
        raise ValueError("Invalid restore ID")
    result = (root / (".incoming-" + token), root / ("previous-" + token))
    if any(path.is_symlink() for path in result):
        raise ValueError("Unexpected link")
    return result


def rollback_restore(root):
    marker = root / MARKER
    if not marker.is_file():
        return
    incoming, previous = paths(root, marker.read_text(encoding="ascii"))
    if not previous.is_dir() or not incoming.is_dir():
        raise OSError("Restore folders unavailable")
    for name in PARTS:
        if (previous / name).exists():
            if (root / name).exists():
                (root / name).rename(incoming / name)
            (previous / name).rename(root / name)
    marker.unlink()


def install_restore(root, token):
    incoming, previous = paths(root, token)
    marker = root / MARKER
    if marker.exists() or not all(
        (incoming / n).exists() and (root / n).exists() for n in PARTS
    ):
        raise ValueError("Restore incomplete")
    previous.mkdir()
    temp = incoming / "marker"
    with temp.open("x", encoding="ascii") as out:
        out.write(token)
        out.flush()
        os.fsync(out.fileno())
    temp.rename(marker)
    try:
        for name in PARTS:
            (root / name).rename(previous / name)
        for name in PARTS:
            (incoming / name).rename(root / name)
        marker.unlink()
    except OSError:
        rollback_restore(root)
        raise
    incoming.rmdir()
    return previous
