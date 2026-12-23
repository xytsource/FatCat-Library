import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_gui import make_pdf

from fatcat.classic import Classic
from fatcat.details import POSES, CoverPicker
from fatcat.progress import page_index
from fatcat.store import Library
from fatcat.window import Window


class Refinements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.lib = Library(folder / "Data")
        self.addCleanup(self.lib.close)
        src = folder / "Álgebra.pdf"
        make_pdf(src, "Libro", "#3878AA")
        self.bid = self.lib.import_pdf(src, 3)[0]
        self.win = Window(self.lib)
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.win.close()
        self.win.deleteLater()
        from PySide6.QtCore import QEvent

        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def test_picker(self):
        cover = self.lib.cover(self.bid).read_bytes()

        def choose():
            picker = self.app.activeModalWidget()
            picker.buttons["box"].click()
            picker.accept()

        QTimer.singleShot(50, choose)
        self.win.pick_pose(self.bid)
        self.assertEqual(self.lib.book(self.bid)["pose"], "box")
        self.assertEqual(self.lib.book(self.bid)["illustrated"], "1")
        self.win.change_language("en")
        picker = CoverPicker(self.win, self.lib.book(self.bid))
        self.assertTrue(picker.buttons["box"].isChecked())
        for key in (*POSES, ""):
            picker.buttons[key].click()
            self.assertEqual(picker.choice, key)
        picker.reject()
        self.win.set_jacket(self.bid, False)
        self.assertEqual(self.lib.cover(self.bid).read_bytes(), cover)
        self.lib.delete(self.bid)
        self.assertEqual(self.lib.get("pose_" + self.bid, "none"), "none")

    def test_window_state(self):
        self.win.showMaximized()
        self.app.processEvents()
        self.win.close()
        restored = Window(self.lib)
        self.assertTrue(restored.isMaximized())
        restored.showNormal()
        restored.showMinimized()
        restored.close()
        reopened = Window(self.lib)
        self.assertFalse(reopened.isMinimized())
        reopened.deleteLater()
        restored.deleteLater()

    def test_ambiguous_indicator(self):
        bar = QImage(290, 20, QImage.Format.Format_RGB32)
        for c in (0xFF202020, 0xFFFFFFFF, 0xFF666666):
            bar.fill(c)
            self.assertIsNone(page_index(bar, 300, 1))

    def reader(self):
        reader = Classic(self.lib, self.lib.book(self.bid), self.win.t, self.win)
        reader.resize(920, 650)
        reader.show()
        self.addCleanup(reader.deleteLater)
        self.addCleanup(reader.close)
        for _ in range(50):
            QTest.qWait(100)
            if reader.visible_page() is not None:
                break
        return reader

    def wait_page(self, reader, page):
        for _ in range(100):
            if reader.visible_page() == page == self.lib.book(self.bid)["page"]:
                return
            QTest.qWait(100)
        self.fail(f"Page {page} not reached, viewer shows {reader.visible_page()}")

    def test_scrolling_and_resume(self):
        reader = self.reader()
        self.assertEqual(reader.visible_page(), 0)
        target = reader.view.focusProxy()
        pos = QPoint(640, 280)
        for _ in range(11):
            event = QWheelEvent(
                QPointF(pos),
                QPointF(target.mapToGlobal(pos)),
                QPoint(),
                QPoint(0, -120),
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
                Qt.ScrollPhase.NoScrollPhase,
                False,
            )
            self.app.sendEvent(target, event)
            QTest.qWait(42)
        QTest.qWait(1100)
        saved = self.lib.book(self.bid)["page"]
        self.assertGreater(saved, 0)
        self.assertEqual(saved, reader.visible_page())
        self.assertEqual(self.lib.bookmarks(self.bid), [])
        reader.close()
        reader = self.reader()
        QTest.qWait(450)
        self.assertEqual(reader.visible_page(), saved)
        reader.open_at(0)
        self.wait_page(reader, 0)
        target = reader.view.focusProxy()
        QTest.mouseClick(
            target, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos
        )
        QTest.qWait(200)
        QTest.keyClick(target, Qt.Key.Key_End)
        self.wait_page(reader, 2)
        self.assertEqual(self.lib.bookmarks(self.bid), [])
        reader.store_page(1)
        reader.close()
        self.assertEqual(self.lib.bookmarks(self.bid), [1])
        self.assertEqual(self.lib.book(self.bid)["page"], 1)
