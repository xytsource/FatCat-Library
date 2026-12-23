"""Abre el ejecutable, lee un libro y comprueba que guarda la página."""

import ctypes
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from ctypes import wintypes
from pathlib import Path

from PySide6.QtWidgets import QApplication
from test_gui import make_pdf

from fatcat.store import Library

user32 = ctypes.windll.user32
user32.FindWindowW.restype = wintypes.HWND
TITLE = "Libro de prueba"
PAGE_DOWN = 0x22
WM_CLOSE = 0x10


def wait_for(check, seconds, what):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        value = check()
        if value:
            return value
        time.sleep(0.3)
    raise SystemExit("Timeout: " + what)


def window(title):
    return user32.FindWindowW(None, title)


def point(handle, x, y):
    rect = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(handle), ctypes.byref(rect))
    user32.SetForegroundWindow(wintypes.HWND(handle))
    user32.SetCursorPos(
        rect.left + round((rect.right - rect.left) * x), rect.top + round(y)
    )


def click():
    user32.mouse_event(2, 0, 0, 0, 0)
    user32.mouse_event(4, 0, 0, 0, 0)


def main(exe):
    app = QApplication([])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        data = Path(tmp) / "data"
        pdf = Path(tmp) / (TITLE + ".pdf")
        make_pdf(pdf, "Libro", "#3878AA")
        with closing(Library(data)) as lib:
            bid = lib.import_pdf(pdf, 3)[0]
            lib.update(bid, state="reading")
        app.processEvents()
        process = subprocess.Popen([exe, "--data-dir", str(data)])
        try:
            shelf = wait_for(lambda: window("FatCat Library"), 60, "window")
            time.sleep(3)

            def resume():
                for y in (140, 150, 160):
                    point(shelf, 0.6, y)
                    click()
                    time.sleep(1)
                    if window(TITLE):
                        return window(TITLE)

            reader = wait_for(resume, 40, "reader")

            def scrolled():
                point(reader, 0.7, 350)
                click()
                for flags in (1, 3):
                    user32.keybd_event(PAGE_DOWN, 0, flags, 0)
                time.sleep(1)
                with closing(sqlite3.connect(data / "library.sqlite3")) as db:
                    return db.execute("SELECT page FROM books").fetchone()[0]

            page = wait_for(scrolled, 60, "saved page")

            # Qt puede recrear la ventana, así que se busca otra vez por su título.
            def closed(title):
                handle = window(title)
                if handle:
                    user32.PostMessageW(wintypes.HWND(handle), WM_CLOSE, 0, 0)
                    time.sleep(1)
                return not window(title)

            wait_for(lambda: closed(TITLE), 30, "reader closed")
            wait_for(lambda: closed("FatCat Library"), 30, "window closed")
            wait_for(lambda: process.poll() is not None, 30, "process exit")
            if process.returncode:
                raise SystemExit(f"Exit code {process.returncode}")
            print("Executable OK, saved page", page + 1)
        finally:
            process.kill()


if __name__ == "__main__":
    main(sys.argv[1])
