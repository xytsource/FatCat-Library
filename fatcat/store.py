import hashlib
import os
import re
import sqlite3
import tempfile
import unicodedata
import uuid
import zipfile
from pathlib import Path

COLORS = ("#B7AAE7", "#FC858D", "#54B5DF", "#F7CB68", "#83C8A1", "#E59C6D")
VALID_COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")


BOOK_QUERY = "SELECT books.*, COALESCE((SELECT value FROM preferences WHERE key='jacket_'||books.id),'0') AS illustrated, COALESCE((SELECT value FROM preferences WHERE key='pose_'||books.id),'') AS pose FROM books"


class Library:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.files = self.root / "books"
        self.covers = self.root / "covers"
        self.files.mkdir(parents=True, exist_ok=True)
        self.covers.mkdir(exist_ok=True)
        self.db = sqlite3.connect(self.root / "library.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.create_function(
            "fold",
            1,
            lambda value: "".join(
                c
                for c in unicodedata.normalize("NFKD", value.casefold())
                if not unicodedata.combining(c)
            ),
            deterministic=True,
        )
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS trash(book TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE, removed TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS positions(book TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE, rank INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS collections(id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE, color TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY, title TEXT NOT NULL, hash TEXT NOT NULL UNIQUE, collection INTEGER REFERENCES collections(id) ON DELETE SET NULL,
             color TEXT NOT NULL DEFAULT '#B7AAE7', favorite INTEGER NOT NULL DEFAULT 0, page INTEGER NOT NULL DEFAULT 0, pages INTEGER NOT NULL,
             state TEXT NOT NULL DEFAULT 'pending', added TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS reading_options(book TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE, mode TEXT NOT NULL, opened INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(book TEXT REFERENCES books(id) ON DELETE CASCADE,stamp TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS ordering(cid INTEGER PRIMARY KEY REFERENCES collections(id) ON DELETE CASCADE,rank INTEGER);
            CREATE TABLE IF NOT EXISTS bookmarks(book TEXT REFERENCES books(id) ON DELETE CASCADE, page INTEGER, PRIMARY KEY(book,page));
        """)
        self.db.commit()

    def verify(self):
        if (
            self.db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            or self.db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise sqlite3.DatabaseError("Catalog integrity check failed")

    def recycle(self, ids, remove=True):
        sql = (
            "INSERT OR IGNORE INTO trash(book) VALUES(?)"
            if remove
            else "DELETE FROM trash WHERE book=?"
        )
        with self.db:
            self.db.executemany(sql, [(bid,) for bid in ids])

    def relocate(self, ids, cid):
        target = self.collection(cid)
        if cid is not None and not target:
            raise ValueError("Unknown collection")
        color = target["color"] if target else COLORS[0]
        old = []
        with self.db:
            for bid in ids:
                row = self.book(bid)
                if row is None:
                    raise ValueError("Unknown book")
                old.append((row["collection"], row["color"], bid))
                before = self.collection(row["collection"])
                inherited = before["color"] if before else COLORS[0]
                self.db.execute(
                    "UPDATE books SET collection=?,color=? WHERE id=?",
                    (cid, color if row["color"] == inherited else row["color"], bid),
                )
        return old

    def sequence(self):
        return [
            r[0]
            for r in self.db.execute(
                "SELECT id FROM books LEFT JOIN positions ON book=id ORDER BY rank IS NULL,rank,fold(title),id"
            )
        ]

    def set_sequence(self, ids):
        with self.db:
            self.db.executemany(
                "INSERT OR REPLACE INTO positions VALUES(?,?)",
                ((bid, i) for i, bid in enumerate(ids)),
            )

    def recover_interrupted(self):
        folder = self.root / "recovered"
        if folder.is_symlink():
            return
        for path in self.files.iterdir():
            if (
                not re.fullmatch(r"[a-f0-9]{32}\.(tmp|pdf)", path.name)
                or path.is_symlink()
                or not path.is_file()
            ):
                continue
            if self.book(path.stem) is None:
                try:
                    folder.mkdir(exist_ok=True)
                    path.rename(folder / (uuid.uuid4().hex + "-" + path.name))
                except OSError:
                    continue

    @staticmethod
    def color(value):
        if not VALID_COLOR.fullmatch(value):
            raise ValueError("Invalid color")
        return value

    def collections(self):
        return self.db.execute(
            "SELECT collections.* FROM collections LEFT JOIN ordering ON cid=id ORDER BY rank IS NULL,rank,name COLLATE NOCASE"
        ).fetchall()

    def shift(self, cid, direction):
        ids = [r["id"] for r in self.collections()]
        i = ids.index(cid)
        j = i + direction
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            with self.db:
                self.db.executemany(
                    "INSERT OR REPLACE INTO ordering VALUES(?,?)",
                    [(v, k) for k, v in enumerate(ids)],
                )

    def history(self):
        return self.db.execute(
            "SELECT id,title,strftime('%d/%m/%Y %H:%M',stamp,'localtime') AS stamp FROM sessions JOIN books ON book=id WHERE id NOT IN (SELECT book FROM trash) ORDER BY sessions.rowid DESC"
        ).fetchall()

    def scheduled_backup(self, today):
        from datetime import date

        days = int(self.get("backup_days", "0"))
        if not days:
            return None
        last = self.get("backup_last", "")
        if last and (today - date.fromisoformat(last)).days < days:
            return None
        folder = Path(self.get("backup_dir", ""))
        if not folder.is_absolute() or not folder.is_dir():
            raise OSError()
        if not self.db.execute("SELECT 1 FROM books LIMIT 1").fetchone():
            return None
        missing = self.backup(folder / f"FatCat-{today}-{uuid.uuid4().hex[:8]}.zip")
        self.set("backup_last", today.isoformat())
        return missing

    def add_collection(self, name, color):
        name = name.strip()
        if not name:
            raise ValueError("Empty name")
        with self.db:
            return self.db.execute(
                "INSERT INTO collections(name,color) VALUES (?,?)",
                (name, self.color(color)),
            ).lastrowid

    def update_collection(self, cid, name, color):
        if not name.strip():
            raise ValueError("Empty name")
        with self.db:
            self.db.execute(
                "UPDATE books SET color=? WHERE collection=? AND color=(SELECT color FROM collections WHERE id=?)",
                (self.color(color), cid, cid),
            )
            self.db.execute(
                "UPDATE collections SET name=?,color=? WHERE id=?",
                (name.strip(), self.color(color), cid),
            )

    def delete_collection(self, cid):
        with self.db:
            self.db.execute("DELETE FROM collections WHERE id=?", (cid,))

    def collection(self, cid):
        return self.db.execute(
            "SELECT * FROM collections WHERE id=?", (cid,)
        ).fetchone()

    def opened(self, bid):
        import time

        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO reading_options VALUES(?, 'classic', ?)",
                (bid, time.time_ns()),
            )
            self.db.execute("INSERT INTO sessions(book) VALUES(?)", (bid,))
            self.db.execute(
                "DELETE FROM sessions WHERE rowid NOT IN (SELECT rowid FROM sessions ORDER BY rowid DESC LIMIT 200)"
            )

    def has_books(self):
        return self.db.execute("SELECT 1 FROM books LIMIT 1").fetchone() is not None

    def books(self, scope="all", query="", sort="sort_title", *, limit=None):
        clauses = [
            "id IN (SELECT book FROM trash)"
            if scope == "trash"
            else "id NOT IN (SELECT book FROM trash)"
        ]
        args = []
        if isinstance(scope, int):
            clauses.append("collection=?")
            args.append(scope)
        elif scope == "favorites":
            clauses.append("favorite=1")
        elif scope in ("reading", "finished", "pending"):
            clauses.append("state=?")
            args.append(scope)
        if query.strip():
            clauses.append("instr(fold(title),fold(?))>0")
            args.append(query.strip())
        ordering = {
            "manual": "coalesce((SELECT rank FROM positions WHERE book=books.id),9223372036854775807),fold(title),id",
            "recent": "coalesce((SELECT opened FROM reading_options WHERE book=books.id),0) DESC,fold(title)",
            "sort_added": "added DESC,rowid DESC",
        }.get(sort, "fold(title)")
        return self.db.execute(
            BOOK_QUERY
            + (" WHERE " + " AND ".join(clauses) if clauses else "")
            + " ORDER BY "
            + ordering
            + (" LIMIT ?" if limit is not None else ""),
            args if limit is None else [*args, limit],
        ).fetchall()

    def book(self, bid):
        return self.db.execute(BOOK_QUERY + " WHERE id=?", (bid,)).fetchone()

    def path(self, bid):
        if not re.fullmatch(r"[a-f0-9]{32}", bid):
            raise ValueError("Invalid ID")
        return self.files / (bid + ".pdf")

    def cover(self, bid):
        if not re.fullmatch(r"[a-f0-9]{32}", bid):
            raise ValueError("Invalid ID")
        return self.covers / (bid + ".png")

    def import_pdf(self, source, pages, collection=None):
        source = Path(source)
        if source.suffix.lower() != ".pdf" or pages < 1:
            raise ValueError("Invalid PDF")
        bid = uuid.uuid4().hex
        target = self.path(bid)
        temp = target.with_suffix(".tmp")
        digest = hashlib.sha256()
        try:
            with source.open("rb") as src, temp.open("xb") as dst:
                first = src.read(1024)
                if b"%PDF-" not in first:
                    raise ValueError("Invalid PDF")
                digest.update(first)
                dst.write(first)
                while chunk := src.read(1024 * 1024):
                    digest.update(chunk)
                    dst.write(chunk)
            checksum = digest.hexdigest()
            old = self.db.execute(
                "SELECT id FROM books WHERE hash=?", (checksum,)
            ).fetchone()
            if old:
                return old["id"], False
            os.replace(temp, target)
            color = (
                self.collection(collection)["color"]
                if collection is not None and self.collection(collection)
                else COLORS[0]
            )
            with self.db:
                self.db.execute(
                    "INSERT INTO books(id,title,hash,collection,color,pages) VALUES(?,?,?,?,?,?)",
                    (bid, source.stem, checksum, collection, color, pages),
                )
            return bid, True
        except Exception:
            target.unlink(missing_ok=True)
            raise
        finally:
            temp.unlink(missing_ok=True)

    def update(self, bid, **changes):
        allowed = {"title", "collection", "color", "favorite", "page", "state"}
        if not changes or not set(changes) <= allowed:
            raise ValueError("Invalid changes")
        if "title" in changes:
            changes["title"] = changes["title"].strip()
            if not changes["title"]:
                raise ValueError("Empty title")
        if "color" in changes:
            self.color(changes["color"])
        if "state" in changes and changes["state"] not in (
            "pending",
            "reading",
            "finished",
        ):
            raise ValueError("Invalid state")
        if "favorite" in changes:
            changes["favorite"] = int(bool(changes["favorite"]))
        if "page" in changes:
            row = self.book(bid)
            changes["page"] = max(0, min(int(changes["page"]), row["pages"] - 1))
        with self.db:
            self.db.execute(
                "UPDATE books SET "
                + ",".join(f"{key}=?" for key in changes)
                + " WHERE id=?",
                (*changes.values(), bid),
            )

    def delete(self, bid):
        if self.book(bid) is None:
            return
        pdf, cover = self.path(bid), self.cover(bid)
        with self.db:
            self.db.execute("DELETE FROM books WHERE id=?", (bid,))
            self.db.execute(
                "DELETE FROM preferences WHERE key IN (?,?,?)",
                ("jacket_" + bid, "zoom_" + bid, "pose_" + bid),
            )
        pdf.unlink(missing_ok=True)
        cover.unlink(missing_ok=True)

    def bookmarks(self, bid):
        return [
            r[0]
            for r in self.db.execute(
                "SELECT page FROM bookmarks WHERE book=? ORDER BY page", (bid,)
            )
        ]

    def toggle_bookmark(self, bid, page):
        with self.db:
            if page in self.bookmarks(bid):
                self.db.execute(
                    "DELETE FROM bookmarks WHERE book=? AND page=?", (bid, page)
                )
                return False
            self.db.execute("INSERT INTO bookmarks VALUES(?,?)", (bid, page))
            return True

    def get(self, key, default):
        row = self.db.execute(
            "SELECT value FROM preferences WHERE key=?", (key,)
        ).fetchone()
        return row[0] if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute(
                "INSERT INTO preferences VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    def backup(self, destination):
        """Devuelve los títulos cuyo PDF no estaba en la biblioteca."""
        target = Path(destination).resolve()
        if target.is_relative_to(self.root):
            raise ValueError("Export outside the library directory")
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "library.sqlite3"
            with sqlite3.connect(snapshot) as db:
                self.db.backup(db)
                books = db.execute("SELECT id,title FROM books").fetchall()
                absent = {
                    bid: title
                    for bid, title in books
                    if not self.path(bid).is_symlink() and not self.path(bid).exists()
                }
                db.execute(
                    "DELETE FROM preferences WHERE key IN ('backup_dir','backup_days','backup_last')"
                )
                # Así la restauración distingue un PDF ya ausente de un ZIP incompleto.
                if absent:
                    db.execute(
                        "INSERT INTO preferences VALUES('backup_missing',?)",
                        (",".join(absent),),
                    )
            db.close()
            fd, partial = tempfile.mkstemp(dir=target.parent, suffix=".tmp")
            os.close(fd)
            try:
                with zipfile.ZipFile(
                    partial, "w", compression=zipfile.ZIP_DEFLATED
                ) as archive:
                    archive.write(snapshot, "library.sqlite3")
                    for bid, _ in books:
                        for file in (self.path(bid), self.cover(bid)):
                            if file.is_symlink():
                                raise ValueError("Unexpected link")
                            if (
                                file.suffix == ".pdf"
                                and bid not in absent
                                and not file.is_file()
                            ):
                                raise FileNotFoundError(file)
                            if file.is_file():
                                archive.write(file, file.relative_to(self.root))
                with zipfile.ZipFile(partial) as check:
                    if check.testzip():
                        raise OSError("Invalid backup")
                os.replace(partial, target)
            finally:
                Path(partial).unlink(missing_ok=True)
        return list(absent.values())

    def close(self):
        self.db.close()
