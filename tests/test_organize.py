import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from test_gui import make_pdf

from fatcat.mascot import scene
from fatcat.recovery import (
    MARKER,
    PARTS,
    install_restore,
    paths,
    prepare_restore,
    rollback_restore,
)
from fatcat.store import Library
from fatcat.window import Window


class Organization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.lib = Library(self.root / "Data")
        self.addCleanup(self.lib.close)
        self.folder = self.root / "Álbum" / "Unidad"
        self.folder.mkdir(parents=True)
        self.ids = []
        for name in ("A", "B", "C"):
            pdf = self.folder / (name + ".PDF")
            make_pdf(pdf, name, "#696399")
            self.ids.append(self.lib.import_pdf(pdf, 3)[0])
        self.win = Window(self.lib)
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self.cleanup)
        self.zip = self.root / "copy.zip"

    def cleanup(self):
        self.wait()
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def wait(self):
        for _ in range(600):
            if self.win.job is None:
                return
            QTest.qWait(10)
        self.fail("Job timeout")

    def test_group_selection(self):
        w = self.win
        shelf = w.shelf
        for i in [0, 2]:
            QTest.mouseClick(
                shelf.viewport(),
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.ControlModifier,
                shelf.visualItemRect(shelf.item(i)).center(),
            )
        self.assertEqual(w.selected_ids(), self.ids[::2])
        cid = self.lib.add_collection("Estudio", "#569ABC")
        w.move_books(w.selected_ids(), cid)
        self.assertEqual(len(self.lib.books(cid)), 2)
        w.undo()
        self.assertFalse(self.lib.books(cid))
        shelf.setFocus()
        QTest.keyClick(shelf, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(shelf, Qt.Key.Key_Delete)
        self.assertFalse(self.lib.books())
        QTest.keyClick(w, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(self.lib.books()), 3)

    def test_trash_and_progress(self):
        bid = self.ids[0]
        self.lib.opened(bid)
        self.win.change(bid, favorite=True)
        self.lib.update(bid, page=1, state="reading")
        self.win.undo()
        self.assertEqual(self.lib.book(bid)["state"], "reading")
        self.lib.toggle_bookmark(bid, 1)
        self.win.recycle_books([bid])
        self.assertFalse(self.lib.history())
        self.assertFalse(self.lib.books("reading"))
        self.win.show_trash()
        self.assertEqual(self.win.shelf.count(), 1)
        self.win.recycle_books([bid], False)
        self.assertEqual(self.lib.book(bid)["page"], 1)
        self.assertTrue(self.lib.bookmarks(bid))
        self.win.undo()
        with patch.object(
            QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes
        ):
            self.win.purge(self.ids)
        self.assertFalse(self.lib.path(bid).exists())
        self.assertEqual(len(self.lib.books()), 2)
        self.assertTrue((self.folder / "A.PDF").exists())

    def test_order_persists(self):
        self.win.order = "manual"
        self.win.rearrange(self.ids[1:], self.ids[0])
        with closing(Library(self.lib.root)) as db:
            self.assertEqual(
                [r["id"] for r in db.books(sort="manual")], self.ids[1:] + self.ids[:1]
            )
        self.win.undo()
        self.assertEqual(self.lib.sequence(), self.ids)

    def test_recursive_job(self):
        self.lib.recycle(self.ids[:1])
        make_pdf(self.folder / "D.pdf", "D", "#665522")
        (self.folder / "bad.pdf").write_bytes(b"bad")
        self.win.import_paths([self.root])
        job = self.win.job
        self.assertFalse(self.win.close())
        self.wait()
        self.assertEqual(
            job.stats,
            {"duplicate": 2, "in_trash": 1, "invalid": 1, "imported": 1, "unread": 0},
        )
        self.assertEqual(len(self.lib.books()), 3)
        self.win.start_job("verify")
        job = self.win.job
        self.wait()
        self.assertEqual(job.result, 0)

    def test_cancel(self):
        self.win.import_paths([self.folder] * 40)
        self.win.cancel_job()
        self.wait()
        self.assertEqual(len(self.lib.books()), 3)
        self.assertFalse(list(self.lib.files.glob("*.tmp")))

    def test_restore_copy(self):
        self.lib.recycle(self.ids[:1])
        self.lib.set("backup_days", 7)
        self.win.start_job("export_backup", self.zip)
        self.wait()
        root = self.root / "fresh"
        Library(root).close()
        token = prepare_restore(root, self.zip)
        previous = install_restore(root, token)
        with closing(Library(root)) as db:
            self.assertEqual(len(db.books()), 2)
            self.assertEqual(len(db.books("trash")), 1)
            self.assertEqual(db.get("backup_days", "0"), "0")
        with closing(Library(previous)) as db:
            self.assertFalse(db.books())

    def test_rollback(self):
        self.lib.backup(self.zip)
        for i in range(7):
            root = self.root / str(i)
            Library(root).close()
            token = prepare_restore(root, self.zip)
            stage, previous = paths(root, token)
            previous.mkdir()
            (root / MARKER).write_text(token)
            for n in PARTS[:i]:
                (root / n).rename(previous / n)
            for n in PARTS[: max(0, i - 3)]:
                (stage / n).rename(root / n)
            rollback_restore(root)
            rollback_restore(root)
            with closing(Library(root)) as db:
                self.assertFalse(db.books())
                self.assertFalse(list(db.files.iterdir()))

    def test_bad_backup(self):
        self.lib.backup(self.zip)
        corrupt = self.root / "broken.zip"
        with zipfile.ZipFile(self.zip) as src, zipfile.ZipFile(corrupt, "w") as dst:
            for name in src.namelist():
                dst.writestr(
                    name, b"%PDF-bad" if name.endswith(".pdf") else src.read(name)
                )
        with self.assertRaises(ValueError):
            prepare_restore(self.lib.root, corrupt)
        with zipfile.ZipFile(self.zip, "a") as dst:
            dst.writestr("../outside", b"bad")
        with self.assertRaises(ValueError):
            prepare_restore(self.lib.root, self.zip)
        self.assertFalse(list(self.lib.root.glob(".incoming-*")))
        self.assertEqual(len(self.lib.books()), 3)

    def test_close_stops_scheduled_reads(self):
        self.assertTrue(self.win.backup_clock.isActive())
        self.win.backup_start.start(20)
        self.win.close()
        self.assertFalse(self.win.backup_start.isActive())
        self.assertFalse(self.win.backup_clock.isActive())
        with patch.object(self.lib, "get") as get:
            QTest.qWait(50)
            get.assert_not_called()

    def test_mascot(self):
        cat = self.win.mascot_label
        for name in ("mask", "tuna", "scratch", "left", "right"):
            self.assertNotEqual(
                scene(22, name, "#AABBCC"), scene(22, "read", "#AABBCC")
            )
        for _ in range(4):
            cat.interact()
        self.assertEqual(cat.burst, 4)
        cat.grab()
        self.win.close()
        self.assertEqual(self.lib.get("joke_index", "0"), "4")
