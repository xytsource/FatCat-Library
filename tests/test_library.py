import tempfile
import unittest
from pathlib import Path

from fatcat.store import Library


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.lib = Library(self.root / "library")
        self.pdf = self.root / "sample.pdf"
        self.pdf.write_bytes(b"%PDF-1.4\nfixture")

    def tearDown(self):
        self.lib.close()
        self.temp.cleanup()

    def test_import_duplicate_and_original(self):
        bid, created = self.lib.import_pdf(self.pdf, 7)
        self.assertTrue(created)
        self.assertEqual(self.lib.path(bid).read_bytes(), self.pdf.read_bytes())
        self.assertEqual(self.lib.import_pdf(self.pdf, 7), (bid, False))
        self.lib.delete(bid)
        self.assertTrue(self.pdf.exists())
        self.assertFalse(self.lib.path(bid).exists())

    def test_collections_and_status(self):
        c = self.lib.add_collection("Manga", "#FC858D")
        bid, _ = self.lib.import_pdf(self.pdf, 7, c)
        self.lib.update(
            bid, favorite=True, page=100, state="reading", title="New title"
        )
        self.assertEqual(self.lib.book(bid)["page"], 6)
        self.assertEqual(len(self.lib.books("favorites", "new")), 1)
        self.assertEqual(len(self.lib.books(c)), 1)
        self.lib.delete_collection(c)
        self.assertIsNone(self.lib.book(bid)["collection"])
        self.assertEqual(len(self.lib.books()), 1)

    def test_bookmarks_and_preferences(self):
        bid, _ = self.lib.import_pdf(self.pdf, 2)
        self.assertTrue(self.lib.toggle_bookmark(bid, 1))
        self.assertEqual(self.lib.bookmarks(bid), [1])
        self.assertFalse(self.lib.toggle_bookmark(bid, 1))
        self.lib.set("language", "en")
        self.assertEqual(self.lib.get("language", "es"), "en")

    def test_invalid_and_traversal(self):
        with self.assertRaises(ValueError):
            self.lib.path("../sample")
        with self.assertRaises(ValueError):
            self.lib.add_collection("test", "bad")
        self.pdf.write_bytes(b"not pdf")
        with self.assertRaises(ValueError):
            self.lib.import_pdf(self.pdf, 2)
        self.assertEqual(self.lib.books(), [])
        self.assertEqual(list(self.lib.files.iterdir()), [])

    def test_backup_and_unicode_search(self):
        import zipfile

        bid, _ = self.lib.import_pdf(self.pdf, 4)
        self.lib.update(bid, title="Álgebra")
        self.assertEqual(len(self.lib.books(query="algebra")), 1)
        backup = self.root / "backup.zip"
        self.lib.backup(backup)
        with zipfile.ZipFile(backup) as archive:
            self.assertIn("library.sqlite3", archive.namelist())
            self.assertEqual(archive.read(f"books/{bid}.pdf"), self.pdf.read_bytes())
            self.assertIsNone(archive.testzip())
        with self.assertRaises(ValueError):
            self.lib.backup(self.lib.root / "backup.zip")
