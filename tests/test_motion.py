import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QAbstractAnimation, QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_gui import make_pdf

from fatcat.mascot import _render, scene
from fatcat.store import Library
from fatcat.window import Window


class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = Library(self.root / "data")
        self.groups = [
            self.lib.add_collection(n, "#8788aa") for n in ("Alpha", "Beta", "Gamma")
        ]
        with self.lib.db:
            for i in range(303):
                bid = f"{i:032x}"
                self.lib.db.execute(
                    "INSERT INTO books(id,title,hash,pages,collection) VALUES(?,?,?,?,?)",
                    (bid, f"Álgebra {i:03}", bid, 3, self.groups[i % 3]),
                )
        self.win = Window(self.lib)
        self.win.show()
        self.flush()
        self.cat = self.win.mascot_label

    def flush(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        self.flush()
        self.lib.close()
        self.tmp.cleanup()

    def test_navigation_preserves_character(self):
        self.cat.react("flutter")
        self.win.select_scope(self.groups[0])
        self.assertIs(self.win.mascot_label, self.cat)
        self.assertEqual(self.cat.action, "flutter")
        self.assertEqual(self.win.shelf.count(), 101)
        self.assertTrue(self.win.nav[self.groups[0]].property("active"))
        self.assertFalse(self.win.nav["all"].property("active"))
        QTest.qWait(235)
        self.assertEqual(self.win.shelf.visibility, 1.0)

    def test_rapid_switch_and_search(self):
        for i in range(60):
            self.win.search.setText("algebra 009")
            self.win.select_scope(self.groups[i % 3])
            self.flush()
        self.assertEqual(self.win.search.text(), "")
        self.assertFalse(self.win.search_delay.isActive())
        self.assertEqual(self.win.heading.text(), "Gamma")
        self.assertEqual(self.win.shelf.count(), 101)
        self.assertTrue(
            all(r["collection"] == self.groups[2] for r in self.win.shelf.lazy_rows)
        )

    def test_search_coalesces(self):
        for i in range(20):
            self.win.search.setText(f"algebra {i:03}")
        self.assertTrue(self.win.search_delay.isActive())
        QTest.qWait(175)
        self.assertFalse(self.win.search_delay.isActive())
        self.assertEqual(self.win.shelf.count(), 1)
        self.assertEqual(self.win.shelf.item(0).text(), "Álgebra 019")

    def test_clear_or_rebuild_during_search(self):
        self.win.search.setText("xyz")
        self.win.search.clear()
        self.assertEqual(self.win.shelf.count(), 303)
        self.win.search.setText("algebra 020")
        self.win.switch_theme()
        self.flush()
        self.assertFalse(self.win.search_delay.isActive())
        self.assertEqual(self.win.shelf.count(), 1)

    def test_minimized_timer(self):
        self.win.select_scope(self.groups[1])
        self.win.showMinimized()
        self.flush()
        self.assertFalse(self.cat.timer.isActive())
        self.assertEqual(
            self.win.shelf.reveal.state(), QAbstractAnimation.State.Stopped
        )
        self.win.showNormal()
        self.flush()
        self.assertTrue(self.cat.timer.isActive())
        self.win.hide()
        self.assertFalse(self.cat.timer.isActive())
        self.win.show()
        self.flush()
        self.assertTrue(self.cat.timer.isActive())

    def test_pause_during_read(self):
        bid = self.lib.books()[0]["id"]
        make_pdf(self.lib.path(bid), "Example", "#aaaaff")
        active = []

        def check():
            active.append(self.cat.timer.isActive())
            reader = self.app.activeModalWidget()
            if reader:
                reader.close()

        QTimer.singleShot(120, check)
        self.win.read(bid)
        self.assertEqual(active, [False])
        self.assertTrue(self.cat.timer.isActive())

    def test_disable_during_transition(self):
        self.win.select_scope(self.groups[1])
        self.win.toggle_animation(False)
        self.win.select_scope(self.groups[0])
        self.assertEqual(self.win.shelf.visibility, 1.0)
        self.assertFalse(self.cat.timer.isActive())
        before = self.cat.grab().toImage()
        self.cat.react("win")
        self.cat.tick()
        self.assertEqual(before, self.cat.grab().toImage())
        self.win.showMinimized()
        self.win.showNormal()
        self.assertFalse(self.cat.timer.isActive())

    def test_idle_cycle(self):
        self.cat.last_input -= 33
        self.cat.tick()
        self.assertEqual(self.cat.action, "yawn")
        self.cat.last_input -= 2
        for _ in range(41):
            self.cat.tick()
        self.assertEqual(self.cat.action, "sleep")
        self.assertEqual(self.cat.timer.interval(), 165)
        self.cat.activity()
        self.assertEqual(self.cat.action, "wake")
        for _ in range(26):
            self.cat.tick()
        self.assertEqual(self.cat.action, "stretch")
        for _ in range(46):
            self.cat.tick()
        self.assertEqual(self.cat.action, "read")
        self.assertEqual(self.cat.timer.interval(), 50)

    def test_click_sequence(self):
        from fatcat.banter import ACTIONS

        for name in ACTIONS:
            QTest.mouseClick(self.cat, Qt.MouseButton.LeftButton)
            self.assertEqual(self.cat.action, name)

    def test_frame_cache(self):
        _render.cache_clear()
        for f in range(960):
            scene(f, "read", "#bb99ff")
        self.assertEqual(_render.cache_info().misses, 96)
        for action in (
            "stretch",
            "laugh",
            "sleep",
            "yawn",
            "wake",
            "pile",
            "flutter",
            "win",
        ):
            for f in range(60):
                self.assertFalse(scene(f, action, "#bb99ff").isNull())
        self.assertLessEqual(_render.cache_info().currsize, 192)

    def test_cached_images_are_isolated(self):
        a = scene(3, "sleep", "#bb99ff")
        a.fill(0)
        self.assertNotEqual(a, scene(3, "sleep", "#bb99ff"))

    def test_lazy_list(self):
        self.win.change_view("list")
        self.flush()
        shelf = self.win.shelf
        self.assertEqual(len(shelf.lazy_rows), 303)
        self.assertFalse(self.win.pending_icons)
        for i in range(0, 303, 12):
            shelf.scrollToItem(shelf.item(i))
            self.flush()
            shelf.grab()
        self.assertTrue(any(k[1] == "list" for k in self.win.cache))
        self.assertLessEqual(len(self.win.cache), 96)
        self.assertTrue(shelf.visualItemRect(shelf.item(0)).height() >= 66)

    def test_multi_resize(self):
        for w, h in [(880, 570), (1280, 720), (1920, 1080), (1024, 768)] * 3:
            self.win.resize(w, h)
            self.flush()
            self.assertLessEqual(self.cat.sprite_area().height(), 160)
            self.assertGreater(self.cat.height(), 0)
            self.assertTrue(self.win.shelf.gridSize().isValid())
            self.assertFalse(self.win.grab().isNull())

    def test_cover_cache_reuse(self):
        row = self.lib.books()[0]
        before = self.win.cover_icon(row).cacheKey()
        self.lib.update(row["id"], favorite=1)
        self.assertEqual(
            before, self.win.cover_icon(self.lib.book(row["id"])).cacheKey()
        )

    def test_star_preserves_scroll(self):
        from PySide6.QtCore import QPoint

        shelf = self.win.shelf
        shelf.scrollToItem(shelf.item(180))
        self.flush()
        item = shelf.item(180)
        bid = item.data(Qt.ItemDataRole.UserRole)
        offset = shelf.verticalScrollBar().value()
        pt = shelf.visualItemRect(item).topLeft() + QPoint(shelf.book_width - 8, 17)
        QTest.mouseClick(shelf.viewport(), Qt.MouseButton.LeftButton, pos=pt)
        self.assertTrue(self.lib.book(bid)["favorite"])
        self.assertEqual(shelf.pulse_row, 180)
        self.assertEqual(offset, shelf.verticalScrollBar().value())
        self.win.select_scope("favorites")
        self.flush()
        self.assertEqual(shelf.count(), 1)
        pt = shelf.visualItemRect(shelf.item(0)).topLeft() + QPoint(
            shelf.book_width - 8, 17
        )
        QTest.mouseClick(shelf.viewport(), Qt.MouseButton.LeftButton, pos=pt)
        self.assertEqual(shelf.count(), 0)
        self.assertFalse(self.lib.book(bid)["favorite"])

    def test_resume_limit(self):
        for row in self.lib.books(limit=10):
            self.lib.update(row["id"], state="reading")
            self.lib.opened(row["id"])
        self.win.refresh()
        self.assertEqual(self.win.resume_id, row["id"])

    def test_jokes(self):
        from fatcat.banter import JOKES

        for lang in ("es", "en"):
            self.win.change_language(lang)
            self.flush()
            cat = self.win.mascot_label
            seen = set()
            for _ in range(30):
                QTest.mouseClick(cat, Qt.MouseButton.LeftButton)
                self.assertIn(cat.joke, JOKES[lang])
                seen.add(cat.joke)
                self.assertFalse(cat.grab().isNull())
            self.assertEqual(len(seen), 30)
            cat.clear_joke()
            self.assertEqual(cat.joke, "")
            self.assertFalse(cat.dismiss.isActive())

    def test_no_resize_on_speech(self):
        from fatcat.banter import JOKES

        for light in range(2):
            for width, height in [(880, 570), (1024, 625), (1240, 800)]:
                self.win.resize(width, height)
                self.flush()
                cat = self.win.mascot_label
                cat.timer.stop()
                cat.clear_joke()
                area = cat.sprite_area()
                self.assertGreaterEqual(area.height(), 95)
                before = cat.grab(area).toImage()
                for lang in ("es", "en"):
                    for text in JOKES[lang]:
                        cat.say(text)
                        self.assertEqual(area, cat.sprite_area())
                        self.assertEqual(before, cat.grab(area).toImage())
                cat.clear_joke()
                self.assertEqual(before, cat.grab(area).toImage())
            self.win.switch_theme()
            self.flush()

    def test_escape_and_pranks_are_visual_only(self):
        from fatcat.banter import ACTIONS
        from fatcat.mascot import scene

        before = list(self.lib.db.iterdump())
        for name, frames in (("escape", 78), ("fire", 66), ("shuffle", 62)):
            self.assertIn(name, ACTIONS)
            self.cat.react(name)
            for _ in range(frames):
                self.cat.tick()
                self.cat.grab()
            self.assertEqual(self.cat.action, "read")
            self.assertNotEqual(scene(0, name, "#aaaaaa"), scene(34, name, "#aaaaaa"))
        self.assertEqual(before, list(self.lib.db.iterdump()))

    def test_cycle_survives_rebuild(self):
        from fatcat.banter import JOKES

        for i in range(31):
            if i in (4, 14, 29):
                self.win.switch_theme()
                self.flush()
            cat = self.win.mascot_label
            cat.interact()
            self.assertEqual(cat.joke, JOKES["es"][i % 30])

    def test_static_speech(self):
        self.win.toggle_animation(False)
        cat = self.win.mascot_label
        before = cat.grab(cat.sprite_area()).toImage()
        cat.interact()
        self.assertTrue(cat.joke)
        self.assertFalse(cat.timer.isActive())
        self.assertEqual(cat.grab(cat.sprite_area()).toImage(), before)

    def test_manager_breathing(self):
        from fatcat.mascot import scene

        still = scene(0, "read", self.win.accent)
        inhale = scene(12, "read", self.win.accent)
        self.assertEqual(still.size(), inhale.size())
        self.assertNotEqual(still.copy(60, 33, 38, 20), inhale.copy(60, 33, 38, 20))
        self.assertEqual(still.copy(2, 60, 14, 26), inhale.copy(2, 60, 14, 26))
        self.assertEqual(still, scene(96, "read", self.win.accent))

    def test_manager_book(self):
        from PySide6.QtGui import QColor

        from fatcat.mascot import WHITE, scene

        def paper(frame):
            img = scene(frame, "read", self.win.accent)
            return sum(
                img.pixel(x, y) == QColor(WHITE).rgba()
                for x in range(61, 94)
                for y in range(36, 52)
            )

        self.assertGreater(paper(55), paper(0))
        self.assertGreater(paper(85), paper(95))
