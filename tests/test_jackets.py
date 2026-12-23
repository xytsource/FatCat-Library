import tempfile
import unittest
from contextlib import closing

from PySide6.QtWidgets import QApplication

from fatcat.extras import jacket
from fatcat.jackets import POSE_SLOTS, illustration
from fatcat.store import Library


class JacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_distinct_poses(self):
        covers = []
        for index, pose in enumerate(POSE_SLOTS):
            row = {"title": "El gerente", "id": f"{index:032x}"}
            cat = illustration(pose)
            self.assertFalse(cat.isNull())
            self.assertEqual((cat.width(), cat.height()), (128, 108))
            cover = jacket(row).copy(52, 377, 384, 324)
            if index == 4:
                self.assertEqual(cover, covers[0])
                continue
            self.assertNotIn(cover, covers)
            covers.append(cover)
        self.assertEqual(len(covers), 11)

    def test_previous_cover_slots(self):
        self.assertEqual(
            POSE_SLOTS,
            (
                "reader",
                "tuna",
                "box",
                "mask",
                "reader",
                "shuffle",
                "boss",
                "sleep",
                "buried",
                "scratch",
                "opera",
                "fire",
            ),
        )

    def test_stable_after_reopening_and_renaming(self):
        with tempfile.TemporaryDirectory() as root:
            bid = "abcd" * 8
            with closing(Library(root)) as lib:
                with lib.db:
                    lib.db.execute(
                        "INSERT INTO books(id,title,hash,pages) VALUES(?,?,?,?)",
                        (bid, "Temario", bid, 3),
                    )
                lib.set("jacket_" + bid, 1)
                before = jacket(lib.book(bid))
            illustration.cache_clear()
            with closing(Library(root)) as lib:
                self.assertEqual(lib.book(bid)["illustrated"], "1")
                self.assertEqual(before, jacket(lib.book(bid)))
                lib.update(bid, title="Capítulo " * 80, color="#112233")
                after = jacket(lib.book(bid))
                self.assertNotEqual(before, after)
                self.assertEqual(
                    before.copy(0, 360, 488, 408), after.copy(0, 360, 488, 408)
                )
