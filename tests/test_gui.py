import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPdfWriter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fatcat.classic import Classic
from fatcat.crop import CropDialog, crop_image
from fatcat.pdf import open_pdf, render
from fatcat.shelf_style import PROGRESS_ROLE
from fatcat.store import Library
from fatcat.window import Window


def make_pdf(path, title, color):
    writer = QPdfWriter(str(path))
    writer.setResolution(100)
    painter = QPainter(writer)
    painter.fillRect(0, 0, writer.width(), writer.height(), QColor(color))
    painter.setPen(QColor("#FFFFFF"))
    painter.setFont(QFont("Arial", 30, QFont.Weight.Bold))
    painter.drawText(70, 130, title)
    writer.newPage()
    painter.drawText(70, 130, "Page 2")
    writer.newPage()
    painter.drawText(70, 130, "Page 3")
    painter.end()


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            library = Library(root / "data")
            collection = library.add_collection("Manga", "#FC858D")
            path = root / "Example.pdf"
            make_pdf(path, "Example", "#4C527D")
            pdf = open_pdf(path)
            self.assertIsNotNone(pdf)
            self.assertEqual(pdf.pageCount(), 3)
            self.assertFalse(render(pdf, 0, 300).isNull())
            pdf.close()
            del pdf
            win = Window(library)
            win.show()
            self.app.processEvents()
            win.import_paths([path, path])
            for _ in range(500):
                if win.job is None:
                    break
                QTest.qWait(10)
            self.assertIsNone(win.job)
            self.assertEqual(len(library.books()), 1)
            self.assertEqual(win.shelf.count(), 1)
            bid = library.books()[0]["id"]
            self.assertTrue(library.cover(bid).exists())
            win.move(bid, collection)
            win.select_scope(collection)
            self.assertEqual(win.shelf.count(), 1)
            win.search.setText("no matches")
            win.refresh()
            self.assertEqual(win.shelf.count(), 0)
            win.search.setText("")
            win.refresh()
            self.assertEqual(win.shelf.count(), 1)
            win.change_view("list")
            self.assertEqual(win.shelf.count(), 1)
            win.change_view("grid")
            win.change_language("en")
            self.assertEqual(win.t("all"), "Library")
            win.switch_theme()
            win.resize(820, 560)
            self.app.processEvents()
            win.showMaximized()
            self.app.processEvents()
            win.showNormal()
            win.showMinimized()
            self.app.processEvents()
            win.showNormal()
            reader = Classic(library, library.book(bid), win.t, win)
            reader.store_page(1)
            self.assertEqual(library.bookmarks(bid), [1])
            reader.store_page(2)
            self.assertEqual(library.book(bid)["state"], "finished")
            reader.close()
            reader.deleteLater()
            image = QImage(900, 300, QImage.Format.Format_RGB32)
            image.fill(QColor("red"))
            crop = crop_image(image, 140, 80, 80)
            self.assertEqual((crop.width(), crop.height()), (480, 720))
            dialog = CropDialog(image, win.t, win)
            dialog.rotate()
            self.assertEqual(dialog.result_image().width(), 480)
            dialog.close()
            win.close()
            library.close()

    def test_white_pdf_and_existing_cover(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            library = Library(root / "data")
            path = root / "Blank background.pdf"
            writer = QPdfWriter(str(path))
            writer.setResolution(100)
            painter = QPainter(writer)
            painter.setPen(QColor("#000000"))
            painter.drawText(80, 100, "Black text")
            writer.newPage()
            painter.fillRect(0, 0, writer.width(), writer.height(), QColor("#D03434"))
            painter.end()
            del writer
            doc = open_pdf(path)
            self.assertIsNotNone(doc)
            paper = render(doc, 0, 300)
            self.assertEqual(paper.pixelColor(10, 10).name(), "#ffffff")
            self.assertEqual(paper.pixelColor(10, 10).alpha(), 255)
            original = render(doc, 1, 300).pixelColor(150, 150)
            self.assertGreater(original.red(), original.green() + 75)
            doc.close()
            del doc
            cid = library.add_collection("Blue", "#0044CC")
            bid, _ = library.import_pdf(path, 2, cid)
            cached = QImage(480, 720, QImage.Format.Format_ARGB32)
            cached.fill(Qt.GlobalColor.transparent)
            painter = QPainter(cached)
            painter.fillRect(120, 120, 200, 200, QColor("#171717"))
            painter.end()
            cached.save(str(library.cover(bid)))
            before = library.cover(bid).read_bytes()
            win = Window(library)
            win.show()
            self.app.processEvents()
            icon = win.cover_icon(library.book(bid)).pixmap(256, 384).toImage()
            self.assertEqual(icon.pixelColor(6, 100).name(), "#0044cc")
            self.assertEqual(icon.pixelColor(230, 100).name(), "#ffffff")
            self.assertEqual(icon.pixelColor(140, 100).name(), "#171717")
            self.assertEqual(library.cover(bid).read_bytes(), before)
            library.update(bid, color="#DC4477")
            win.refresh()
            pink = win.cover_icon(library.book(bid)).pixmap(256, 384).toImage()
            self.assertEqual(pink.pixelColor(6, 100).name(), "#dc4477")
            self.assertEqual(pink.pixelColor(230, 100).name(), "#ffffff")
            reader = Classic(library, library.book(bid), win.t, win)
            reader.store_page(1)
            self.assertEqual(library.book(bid)["page"], 1)
            reader.close()
            reader.deleteLater()
            win.refresh()
            self.assertEqual(win.shelf.item(0).data(PROGRESS_ROLE), 1.0)
            win.titlebar.toggle()
            self.app.processEvents()
            self.assertTrue(win.isMaximized())
            win.titlebar.toggle()
            self.app.processEvents()
            self.assertFalse(win.isMaximized())
            win.close()
            library.close()
