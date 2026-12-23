import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QLockFile, QStandardPaths, Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from fatcat import __version__
from fatcat.mascot import cat_icon
from fatcat.reading import clear_reading
from fatcat.recovery import install_restore, rollback_restore
from fatcat.storage import LegacyBusy, app_folder, disk_full, migrate, needs_migration
from fatcat.store import Library
from fatcat.window import Window

OPEN_ELSEWHERE = "La biblioteca está abierta en otra instancia. / The library is open in another instance."
NO_ACCESS = "FatCat no puede guardar en esta carpeta. Elige otra o revisa sus permisos. / FatCat cannot save to this folder. Choose another one or check its permissions."


def warn(text):
    QMessageBox.warning(None, "FatCat Library", text)


def move_legacy(root):
    legacy = app_folder(sys.executable if getattr(sys, "frozen", False) else None)
    legacy = legacy / "Data"
    if not needs_migration(legacy, root):
        return True
    dialog = QProgressDialog(
        "Copiando tu biblioteca… / Copying your library…", "", 0, 0
    )
    dialog.setWindowTitle("FatCat Library")
    dialog.setCancelButton(None)
    dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
    dialog.setMinimumDuration(0)
    dialog.show()

    def progress(done, total):
        dialog.setMaximum(total + 1)
        dialog.setValue(done)
        QCoreApplication.processEvents()

    QCoreApplication.processEvents()
    try:
        migrate(legacy, root, progress)
    except LegacyBusy:
        warn(OPEN_ELSEWHERE)
        return False
    except (OSError, sqlite3.Error, ValueError) as error:
        if disk_full(error):
            reason = "No hay espacio suficiente en el disco. / There is not enough disk space."
        else:
            reason = (
                "No se pudo copiar la biblioteca. / The library could not be copied."
            )
        warn(
            f"{reason}\n\nTu biblioteca original sigue intacta en: / Your original library is untouched in:\n{legacy}"
        )
        return False
    finally:
        dialog.close()
        dialog.deleteLater()
    QMessageBox.information(
        None,
        "FatCat Library",
        f"Tu biblioteca se copió a: / Your library was copied to:\n{root}\n\nLa anterior sigue intacta. Bórrala solo cuando compruebes que todo está bien: / The previous one is untouched. Delete it only after checking that everything is fine:\n{legacy}",
    )
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path)
    args = parser.parse_args()
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "XYTSOURCE.FatCatLibrary"
        )
    app = QApplication(sys.argv[:1])
    app.setWindowIcon(cat_icon())
    app.setApplicationName("FatCat Library")
    app.setOrganizationName("XYTSOURCE")
    app.setApplicationVersion(__version__)
    root = args.data_dir or Path(
        QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
    )
    root = root.resolve()
    if not args.data_dir and not move_legacy(root):
        return 1
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError:
        warn(NO_ACCESS)
        return 1
    lock = QLockFile(str(root / "library.lock"))
    if not lock.tryLock(100):
        busy = lock.error() == QLockFile.LockError.LockFailedError
        warn(OPEN_ELSEWHERE if busy else NO_ACCESS)
        return 1
    try:
        rollback_restore(root)
        clear_reading(root)
        while True:
            with closing(Library(root)) as library:
                library.verify()
                library.recover_interrupted()
                window = Window(library)
                window.show()
                code = app.exec()
                token = window.restore_token
                window.backup_clock.stop()
                window.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                if not token:
                    return code
            install_restore(root, token)
    except (OSError, sqlite3.Error, ValueError):
        QMessageBox.critical(
            None,
            "FatCat Library",
            f"No se pudo abrir la biblioteca. No borres esta carpeta y revisa tu copia de seguridad: / Could not open the library. Keep this folder and check your backup:\n{root}",
        )
        return 1
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
