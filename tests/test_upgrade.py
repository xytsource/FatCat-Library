import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_gui import make_pdf

from fatcat.store import Library
from fatcat.window import Window


class UpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = Library(self.root / "Data")
        self.path = self.root / "Algebra.pdf"
        make_pdf(self.path, "FatCat", "#255377")
        self.bid, _ = self.lib.import_pdf(self.path, 3)
        self.win = Window(self.lib)
        self.win.show()
        self.app.processEvents()

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.lib.close()
        self.tmp.cleanup()

    def test_legacy_modes_open_classic(self):
        from PySide6.QtWidgets import QPushButton

        for mode in ("manga", "single", "spread", "classic"):
            with self.lib.db:
                self.lib.db.execute(
                    "INSERT OR REPLACE INTO reading_options VALUES(?,?,1)",
                    (self.bid, mode),
                )
            seen = []

            def advance(seen=seen):
                reader = self.app.activeModalWidget()
                if reader is not None:
                    seen.append(type(reader).__name__)
                    seen.extend(
                        b.text()
                        for b in reader.findChildren(QPushButton)
                        if "manga" in b.text().lower()
                    )
                    reader.store_page(1)
                    reader.close()

            QTimer.singleShot(320, advance)
            self.win.read(self.bid)
            self.assertEqual(seen, ["Classic"])
            self.assertEqual(self.lib.bookmarks(self.bid), [1])
            self.assertEqual(self.lib.book(self.bid)["page"], 1)
            self.assertEqual(
                self.lib.db.execute(
                    "SELECT mode FROM reading_options WHERE book=?", (self.bid,)
                ).fetchone()[0],
                "classic",
            )

    def test_plain_page_entry(self):
        from PySide6.QtWidgets import QAbstractSpinBox, QDialogButtonBox, QLineEdit

        from fatcat.classic import Classic

        reader = Classic(self.lib, self.lib.book(self.bid), self.win.t, self.win)
        reader.show()
        seen = []

        def inspect():
            box = self.app.activeModalWidget()
            field = box.findChild(QLineEdit, "pageNumber")
            save = box.findChild(QDialogButtonBox).button(
                QDialogButtonBox.StandardButton.Save
            )
            seen.append(len(box.findChildren(QAbstractSpinBox)))
            for text in ("", "0", "4", "2"):
                field.setText(text)
                seen.append(save.isEnabled())
            QTest.keyClick(field, Qt.Key.Key_Return)

        QTimer.singleShot(100, inspect)
        QTimer.singleShot(
            900,
            reader,
            lambda: (
                self.app.activeModalWidget().reject()
                if self.app.activeModalWidget()
                else None
            ),
        )
        reader.remember()
        self.assertEqual(seen, [0, False, False, False, True])
        self.assertEqual(self.lib.book(self.bid)["page"], 1)
        self.assertEqual(self.lib.bookmarks(self.bid), [1])
        reader.close()
        reader.deleteLater()

    def test_classic_search_and_resume(self):
        from fatcat.classic import Classic

        self.lib.update(self.bid, page=1)
        reader = Classic(self.lib, self.lib.book(self.bid), self.win.t, self.win)
        reader.show()
        try:
            QTest.qWait(1800)
            self.assertEqual(reader.view.url().fragment(), "page=2")
            reader.find()
            reader.search.setText("FatCat")
            for _ in range(40):
                QTest.qWait(100)
                if reader.info.text() == "1 / 1":
                    break
            self.assertEqual(reader.info.text(), "1 / 1")
            reader.store_page(2)
            self.assertEqual(self.lib.book(self.bid)["state"], "finished")
        finally:
            reader.close()
            reader.deleteLater()

    def test_color_inheritance(self):
        c = self.lib.add_collection("Math", "#FFAA22")
        self.win.move(self.bid, c)
        self.assertEqual(self.lib.book(self.bid)["color"], "#FFAA22")
        self.lib.update_collection(c, "Class", "#134455")
        self.assertEqual(self.lib.book(self.bid)["color"], "#134455")
        self.lib.update(self.bid, color="#DD8800")
        self.win.move(self.bid, None)
        self.assertEqual(self.lib.book(self.bid)["color"], "#DD8800")

    def test_large_shelf(self):
        for i in range(35):
            path = self.root / f"Book-{i}.pdf"
            make_pdf(path, f"Book {i}", "#555566")
            self.lib.import_pdf(path, 3)
        self.win.refresh()
        self.win.search.setText("Book-2")
        self.win.refresh()
        self.win.search.setText("")
        self.win.refresh()
        for _ in range(60):
            self.app.processEvents()
            if not self.win.pending_icons:
                break
            QTest.qWait(20)
        self.assertFalse(self.win.pending_icons)
        self.assertEqual(self.win.shelf.count(), 36)
        self.assertFalse(self.win.shelf.item(35).icon().isNull())
        self.lib.opened(self.bid)
        self.assertEqual(self.lib.books(sort="recent")[0]["id"], self.bid)

    def test_animations(self):
        self.win.toggle_animation(False)
        self.assertFalse(self.win.mascot_label.timer.isActive())
        self.win.toggle_animation(True)
        QTest.mouseClick(self.win.mascot_label, Qt.MouseButton.LeftButton)
        self.assertEqual(self.win.mascot_label.action, "escape")
        self.win.change_language("en")
        self.assertTrue(self.win.animated)
        self.assertEqual(self.win.t("save_page"), "Save page")

    def test_sleep_wake_and_frames(self):
        from fatcat.mascot import scene

        cat = self.win.mascot_label
        cat.last_input -= 40
        cat.tick()
        self.assertEqual(cat.action, "sleep")
        cat.activity()
        self.assertEqual(cat.action, "wake")
        for action in ("read", "laugh", "win", "sleep", "pile", "wake"):
            self.assertNotEqual(
                scene(0, action, self.win.accent), scene(9, action, self.win.accent)
            )

    def test_collection_order_and_theme(self):
        a = self.lib.add_collection("A", "#aabbcc")
        b = self.lib.add_collection("B", "#ffeeaa")
        self.win.reorder(b, -1)
        self.assertEqual([v["id"] for v in self.lib.collections()], [b, a])
        self.win.apply_accent("#74DCC1")
        self.assertEqual(self.lib.get("accent", ""), "#74DCC1")

    def test_history_and_resume(self):
        self.lib.opened(self.bid)
        self.lib.update(self.bid, state="reading", page=1)
        self.win.set_resume(True)
        self.assertEqual(self.win.resume_id, self.bid)
        self.assertEqual(self.lib.history()[0]["id"], self.bid)
        self.win.set_resume(False)
        self.assertTrue(self.win.resume_button.isHidden())
        self.lib.delete(self.bid)
        self.assertFalse(self.lib.history())

    def test_cover_switch(self):
        original = self.lib.cover(self.bid).read_bytes()
        self.win.set_jacket(self.bid, True)
        decorated = self.win.shelf.item(0).icon().cacheKey()
        self.win.set_jacket(self.bid, False)
        self.assertNotEqual(decorated, self.win.shelf.item(0).icon().cacheKey())
        self.assertEqual(self.lib.cover(self.bid).read_bytes(), original)

    def test_weekly_backup(self):
        from datetime import date

        self.lib.set("backup_days", 7)
        self.lib.set("backup_dir", str(self.root))
        self.assertEqual(self.lib.scheduled_backup(date(2026, 12, 1)), [])
        self.assertIsNone(self.lib.scheduled_backup(date(2026, 12, 7)))
        self.assertEqual(self.lib.scheduled_backup(date(2026, 12, 8)), [])
        self.assertEqual(len(list(self.root.glob("*.zip"))), 2)

    def test_recover_interrupted(self):
        for name in ("a" * 32 + ".tmp", "b" * 32 + ".pdf", "user.pdf"):
            (self.lib.files / name).write_bytes(b"partial")
        self.lib.recover_interrupted()
        self.assertEqual(len(list((self.lib.root / "recovered").iterdir())), 2)
        self.assertTrue((self.lib.files / "user.pdf").exists())
        self.assertEqual(self.lib.path(self.bid).read_bytes(), self.path.read_bytes())

    def test_focus(self):
        from fatcat.classic import Classic

        reader = Classic(self.lib, self.lib.book(self.bid), self.win.t, self.win)
        reader.show()
        reader.fullscreen()
        self.assertTrue(reader.isFullScreen())
        self.assertTrue(reader.controls.isHidden())
        reader.fullscreen()
        self.assertFalse(reader.isFullScreen())
        reader.close()

    def test_favorite_click(self):
        from PySide6.QtCore import QPoint

        shelf = self.win.shelf
        pt = shelf.visualItemRect(shelf.item(0)).topLeft() + QPoint(
            shelf.book_width - 8, 17
        )
        QTest.mouseMove(shelf.viewport(), pt)
        QTest.mouseClick(shelf.viewport(), Qt.MouseButton.LeftButton, pos=pt)
        self.assertTrue(self.lib.book(self.bid)["favorite"])

    def test_lazy_grid(self):
        for i in range(100):
            path = self.root / f"Item-{i}.pdf"
            make_pdf(path, f"Book {i}", "#555566")
            self.lib.import_pdf(path, 3)
        self.win.refresh()
        shelf = self.win.shelf
        self.assertEqual(len(shelf.lazy_rows), 101)
        for index in (0, 50, 100):
            shelf.scrollToItem(shelf.item(index))
            self.app.processEvents()
            shelf.grab()
            self.assertTrue(self.lib.cover(shelf.lazy_rows[index]["id"]).exists())
        self.assertLessEqual(len(self.win.cache), 96)

    def test_turn_stays_on_paper(self):
        from PySide6.QtGui import QColor

        from fatcat.mascot import Pixels, book

        def draw(t):
            g = Pixels(86, 72)
            g.p.translate(43, 0)
            book(g, t)
            return g.finish()

        base = draw(None)
        paper = {QColor(c).rgba() for c in ("#fff9ef", "#c5bed1", "#c2acc9", "#ff9db7")}
        self.assertEqual(draw(0), base)
        self.assertEqual(draw(1), base)
        for i in range(1, 20):
            img = draw(i / 20)
            changed = [
                (x, y)
                for y in range(72)
                for x in range(86)
                if img.pixel(x, y) != base.pixel(x, y)
            ]
            self.assertTrue(changed)
            for x, y in changed:
                self.assertIn(base.pixel(x, y), paper, (x, y, i))

    def test_icon_matches_character(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QIcon

        from fatcat.mascot import cat_icon

        icon = cat_icon()
        asset = QIcon(
            str(
                Path(__file__).resolve().parents[1] / "fatcat" / "assets" / "FatCat.ico"
            )
        )
        for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
            expected = icon.pixmap(size, size).toImage()
            self.assertEqual(
                self.win.windowIcon().pixmap(size, size).toImage(), expected
            )
            self.assertIn(QSize(size, size), asset.availableSizes())
            self.assertFalse(asset.pixmap(size, size).isNull())

    def test_multi_import_and_keyboard(self):
        paths = []
        for i in range(2):
            path = self.root / f"Demo {i}.pdf"
            make_pdf(path, f"Demo {i}", "#777777")
            paths.append(path)
        self.win.import_paths(paths)
        for _ in range(500):
            if self.win.job is None:
                break
            QTest.qWait(10)
        self.assertIsNone(self.win.job)
        cat = self.win.mascot_label
        self.assertEqual(cat.joke, self.win.t("pile_joke"))
        QTest.keyClick(cat, Qt.Key.Key_Space)
        self.assertEqual(cat.action, "escape")
        self.assertTrue(cat.dismiss.isActive())
        self.assertNotEqual(cat.joke, self.win.t("pile_joke"))

    def test_mark_finished_joke(self):
        def finish():
            reader = self.app.activeModalWidget()
            reader.store_page(2)
            reader.close()

        QTimer.singleShot(400, finish)
        self.win.read(self.bid)
        self.assertEqual(self.win.mascot_label.joke, self.win.t("finished_joke"))
        self.assertEqual(self.lib.book(self.bid)["state"], "finished")
        self.assertEqual(len(self.lib.history()), 1)

    def test_jokes_never_touch_library(self):
        cat = self.win.mascot_label
        self.lib.update(self.bid, favorite=True, page=1, state="reading")
        self.lib.toggle_bookmark(self.bid, 1)
        before = list(self.lib.db.iterdump())

        def files():
            return {
                p.relative_to(self.lib.root): p.read_bytes()
                for folder in (self.lib.files, self.lib.covers)
                for p in folder.iterdir()
            }

        original = files()
        for _ in range(30):
            cat.interact()
            for _ in range(80):
                cat.tick()
                cat.grab()
        self.assertEqual(before, list(self.lib.db.iterdump()))
        self.assertEqual(original, files())
