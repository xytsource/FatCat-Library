import errno
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QLockFile
from PySide6.QtGui import QPainter, QPdfWriter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from test_gui import make_pdf

import main as program
from fatcat.classic import Classic
from fatcat.jobs import Job
from fatcat.reading import clear_reading, file_name, titled_path
from fatcat.recovery import MARKER, install_restore, prepare_restore, rollback_restore
from fatcat.storage import LegacyBusy, migrate, needs_migration
from fatcat.store import Library
from fatcat.window import Window


def snapshot(folder):
    return {
        p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.pdf = self.tmp / "Álgebra.pdf"
        make_pdf(self.pdf, "Libro", "#3878AA")


class Migration(Base):
    def setUp(self):
        super().setUp()
        self.old = self.tmp / "app" / "Data"
        self.new = self.tmp / "local" / "XYTSOURCE" / "FatCat Library"
        with closing(Library(self.old)) as lib:
            self.bid = lib.import_pdf(self.pdf, 3)[0]
            lib.update(self.bid, page=1, state="reading")

    def test_copy_keeps_original(self):
        before = snapshot(self.old)
        self.assertTrue(needs_migration(self.old, self.new))
        steps = []
        migrate(self.old, self.new, lambda *a: steps.append(a))
        self.assertEqual(snapshot(self.old), before)
        self.assertEqual(steps[-1][0], steps[-1][1])
        self.assertFalse(needs_migration(self.old, self.new))
        self.assertFalse(list(self.new.parent.glob("*.migrating")))
        with closing(Library(self.new)) as lib:
            lib.verify()
            self.assertEqual(lib.book(self.bid)["page"], 1)
            self.assertEqual(lib.path(self.bid).read_bytes(), self.pdf.read_bytes())

    def test_existing_library_wins(self):
        Library(self.new).close()
        self.assertFalse(needs_migration(self.old, self.new))
        self.assertFalse(needs_migration(self.old, self.old))

    def test_failure_can_be_retried(self):
        before = snapshot(self.old)
        full = OSError(errno.ENOSPC, "full")
        with (
            patch("fatcat.storage.shutil.copy2", side_effect=full),
            self.assertRaises(OSError),
        ):
            migrate(self.old, self.new)
        self.assertEqual(snapshot(self.old), before)
        self.assertTrue(needs_migration(self.old, self.new))
        # Corte entre el traslado de los libros y el del catálogo.
        (self.new / "books").mkdir(parents=True)
        (self.new / "books" / "resto.pdf").write_bytes(b"x")
        migrate(self.old, self.new)
        with closing(Library(self.new)) as lib:
            self.assertTrue(lib.path(self.bid).is_file())
        self.assertEqual(len(list(self.new.glob("books.old-*/resto.pdf"))), 1)

    def test_old_version_running(self):
        lock = QLockFile(str(self.old / "library.lock"))
        self.assertTrue(lock.tryLock(100))
        self.addCleanup(lock.unlock)
        with self.assertRaises(LegacyBusy):
            migrate(self.old, self.new)
        self.assertFalse(self.new.exists())

    def test_damaged_catalog(self):
        (self.old / "library.sqlite3").write_bytes(b"no es una base de datos" * 99)
        with self.assertRaises(sqlite3.DatabaseError):
            migrate(self.old, self.new)
        self.assertFalse((self.new / "library.sqlite3").exists())

    def test_interrupted_restore_travels(self):
        with closing(Library(self.old)) as lib:
            lib.backup(self.tmp / "b.zip")
        token = prepare_restore(self.old, self.tmp / "b.zip")
        previous = self.old / ("previous-" + token)
        previous.mkdir()
        (self.old / MARKER).write_text(token)
        (self.old / "books").rename(previous / "books")
        migrate(self.old, self.new)
        rollback_restore(self.new)
        with closing(Library(self.new)) as lib:
            self.assertTrue(lib.path(self.bid).is_file())

    def test_program_reports_failure(self):
        folder = self.old.parent
        with (
            patch.object(program, "app_folder", return_value=folder),
            patch.object(program, "migrate", side_effect=OSError(errno.ENOSPC, "x")),
            patch.object(QMessageBox, "warning") as warning,
        ):
            self.assertFalse(program.move_legacy(self.new))
        self.assertIn("espacio", warning.call_args[0][2])
        with (
            patch.object(program, "app_folder", return_value=folder),
            patch.object(QMessageBox, "information") as info,
        ):
            self.assertTrue(program.move_legacy(self.new))
            self.assertTrue(program.move_legacy(self.new))
        info.assert_called_once()

    def test_unwritable_folder(self):
        blocker = self.tmp / "archivo"
        blocker.write_text("x")
        argv = ["main.py", "--data-dir", str(blocker / "Data")]
        with (
            patch.object(sys, "argv", argv),
            patch.object(program, "QApplication", return_value=self.app),
            patch.object(QMessageBox, "warning") as warning,
        ):
            self.assertEqual(program.main(), 1)
        self.assertEqual(warning.call_args[0][2], program.NO_ACCESS)


class LibraryFixes(Base):
    def setUp(self):
        super().setUp()
        self.lib = Library(self.tmp / "Data")
        self.addCleanup(self.lib.close)
        self.bid = self.lib.import_pdf(self.pdf, 3)[0]
        self.win = Window(self.lib)
        self.addCleanup(self.win.deleteLater)
        self.addCleanup(self.win.close)

    def job(self):
        job = Job(self.win, "importing", ([str(self.pdf)], None))
        job.run()
        return job

    def test_backup_with_missing_pdf(self):
        other = self.tmp / "Otro.pdf"
        make_pdf(other, "Otro", "#AA3878")
        kept = self.lib.import_pdf(other, 3)[0]
        self.lib.path(self.bid).unlink()
        archive = self.tmp / "b.zip"
        self.assertEqual(self.lib.backup(archive), ["Álgebra"])
        self.assertEqual(self.lib.get("backup_missing", ""), "")
        root = self.tmp / "restored"
        Library(root).close()
        install_restore(root, prepare_restore(root, archive))
        with closing(Library(root)) as lib:
            self.assertEqual(len(lib.books()), 2)
            self.assertTrue(lib.path(kept).is_file())
            self.assertFalse(lib.path(self.bid).exists())
            self.assertEqual(lib.get("backup_missing", ""), "")

    def test_incomplete_zip_is_rejected(self):
        archive, cut = self.tmp / "b.zip", self.tmp / "cut.zip"
        self.assertEqual(self.lib.backup(archive), [])
        with zipfile.ZipFile(archive) as src, zipfile.ZipFile(cut, "w") as dst:
            for name in src.namelist():
                if not name.endswith(".pdf"):
                    dst.writestr(name, src.read(name))
        with self.assertRaises(OSError):
            prepare_restore(self.lib.root, cut)

    def test_backup_notice(self):
        self.lib.path(self.bid).unlink()
        with patch.object(self.win, "alert") as alert:
            self.win.start_job("export_backup", str(self.tmp / "b.zip"))
            for _ in range(300):
                if self.win.job is None:
                    break
                QTest.qWait(10)
        self.assertIn("Álgebra", alert.call_args[0][0])

    def test_import_errors(self):
        with patch.object(
            Library, "import_pdf", side_effect=OSError(errno.ENOSPC, "full")
        ):
            job = self.job()
        self.assertTrue(job.full)
        self.assertEqual(job.stats["invalid"], 0)
        with patch.object(Library, "import_pdf", side_effect=PermissionError()):
            job = self.job()
        self.assertFalse(job.full)
        self.assertEqual((job.stats["invalid"], job.stats["unread"]), (0, 1))
        self.pdf.write_bytes(b"esto no es un pdf")
        self.assertEqual(self.job().stats["invalid"], 1)

    def test_disk_full_notice(self):
        with (
            patch.object(
                Library, "import_pdf", side_effect=OSError(errno.ENOSPC, "full")
            ),
            patch.object(self.win, "alert") as alert,
        ):
            self.win.import_paths([str(self.pdf)])
            for _ in range(300):
                if self.win.job is None:
                    break
                QTest.qWait(10)
        alert.assert_called_once_with(self.win.t("disk_full"))

    def test_file_names(self):
        self.assertEqual(file_name("Cálculo I"), "Cálculo I.pdf")
        self.assertEqual(file_name("a/b:c#d%?"), "a_b_c_d__.pdf")
        for title in ("CON", "nul.txt", "...", "   ", "LPT1"):
            self.assertTrue(file_name(title).startswith("FatCat"))
        self.assertLessEqual(len(file_name("x" * 300)), 84)

    def test_titled_link(self):
        book = self.lib.book(self.bid)
        link = titled_path(self.lib, book)
        self.assertEqual(link.name, "Álgebra.pdf")
        self.assertTrue(link.samefile(self.lib.path(self.bid)))
        clear_reading(self.lib.root)
        self.assertFalse(link.exists())
        self.assertTrue(self.lib.path(self.bid).is_file())
        with patch("fatcat.reading.os.link", side_effect=OSError()):
            self.assertEqual(titled_path(self.lib, book), self.lib.path(self.bid))

    def test_single_page_finishes(self):
        path = self.tmp / "Hoja.pdf"
        writer = QPdfWriter(str(path))
        painter = QPainter(writer)
        painter.drawText(100, 100, "Hoja")
        painter.end()
        single = self.lib.import_pdf(path, 1)[0]
        for bid, state in ((single, "finished"), (self.bid, "reading")):
            reader = Classic(self.lib, self.lib.book(bid), self.win.t, self.win)
            reader.show()
            for _ in range(80):
                QTest.qWait(100)
                if self.lib.book(bid)["state"] != "pending":
                    break
            self.assertEqual(self.lib.book(bid)["state"], state)
            reader.close()
            self.assertFalse((self.lib.root / "reading" / bid).exists())
            reader.deleteLater()


if __name__ == "__main__":
    unittest.main()
