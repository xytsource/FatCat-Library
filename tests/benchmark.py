import argparse
import json
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fatcat.store import Library
from fatcat.window import Window


def measure(count=600):
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        lib = Library(Path(tmp))
        groups = [lib.add_collection(f"Collection {i}", "#afa4fa") for i in range(4)]
        image = QImage(128, 192, QImage.Format.Format_RGB32)
        with lib.db:
            for i in range(count):
                bid = f"{i:032x}"
                lib.db.execute(
                    "INSERT INTO books(id,title,hash,pages,collection) VALUES(?,?,?,?,?)",
                    (bid, f"Álgebra {i:04}", bid, 10, groups[i % 4]),
                )
                image.fill(0xFF253449 + i * 21)
                image.save(str(lib.cover(bid)))
        win = Window(lib)
        win.resize(1220, 800)
        win.show()

        def flush():
            app.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

        flush()
        nav = []
        for i in range(44):
            start = perf_counter()
            win.select_scope(groups[i % 4])
            flush()
            if i >= 4:
                nav.append(1000 * (perf_counter() - start))
        cat = win.mascot_label
        cat.react("read")
        for _ in range(160):
            cat.tick()
            cat.grab()
        start = process_time()
        for _ in range(1000):
            cat.tick()
            cat.grab()
        elapsed = 1000 * (process_time() - start)
        win.showMinimized()
        flush()
        calls = []
        cat.timer.timeout.connect(lambda: calls.append(1))
        QTest.qWait(1100)
        win.close()
        lib.close()
        print(
            json.dumps(
                {
                    "nav_median_ms": round(median(nav), 2),
                    "nav_p95_ms": round(sorted(nav)[37], 2),
                    "cpu_ms_1000_grabs": round(elapsed, 2),
                    "minimized_ticks": len(calls),
                }
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=600)
    measure(parser.parse_args().count)
