import os
import sqlite3
import zipfile
import zlib
from contextlib import closing
from datetime import date
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import QFileDialog, QMessageBox

from .crop import crop_image
from .extras import save_cover
from .pdf import open_pdf, render
from .recovery import prepare_restore
from .storage import disk_full
from .store import Library


def pdf_paths(paths, root, stop):
    for entry in paths:
        path = Path(entry)
        if stop():
            return
        if (
            path.is_symlink()
            or path.is_junction()
            or path.resolve().is_relative_to(root)
        ):
            continue
        if path.is_file() and path.suffix.lower() == ".pdf":
            yield path
        elif path.is_dir():
            for base, dirs, files in os.walk(path):
                if stop():
                    return
                dirs[:] = sorted(
                    d
                    for d in dirs
                    if not (Path(base) / d).is_symlink()
                    and not (Path(base) / d).is_junction()
                    and not (Path(base) / d).resolve().is_relative_to(root)
                )
                for name in sorted(files):
                    file = Path(base) / name
                    if file.suffix.lower() == ".pdf" and not file.is_symlink():
                        yield file


class Job(QThread):
    progress = Signal(int)

    def __init__(self, owner, kind, payload):
        super().__init__(owner)
        self.kind = kind
        self.payload = payload
        self.root = owner.lib.root
        self.error = True
        self.result = None
        self.stats = {
            "imported": 0,
            "duplicate": 0,
            "invalid": 0,
            "in_trash": 0,
            "unread": 0,
        }
        self.full = False

    def run(self):
        try:
            if self.kind == "restore_zip":
                self.result = prepare_restore(self.root, self.payload)
                self.error = False
                return
            with closing(Library(self.root)) as lib:
                if self.kind == "importing":
                    self.load(lib)
                elif self.kind == "automatic":
                    self.result = lib.scheduled_backup(date.today())
                elif self.kind == "export_backup":
                    self.result = lib.backup(self.payload)
                elif self.kind == "verify":
                    lib.verify()
                    self.result = sum(
                        not lib.path(row[0]).is_file()
                        for row in lib.db.execute("SELECT id FROM books")
                    )
            self.error = False
        except (
            OSError,
            ValueError,
            TypeError,
            RuntimeError,
            sqlite3.Error,
            zipfile.BadZipFile,
            zipfile.LargeZipFile,
            OverflowError,
            EOFError,
            zlib.error,
        ):
            return

    def load(self, lib):
        paths, cid = self.payload
        illustrated = lib.get("auto_cover", "0") == "1"
        for i, path in enumerate(
            pdf_paths(paths, self.root, self.isInterruptionRequested), 1
        ):
            if self.isInterruptionRequested():
                break
            if i % 5 == 1:
                self.progress.emit(i)
            doc = None
            try:
                # Qt no distingue un archivo bloqueado de un PDF dañado.
                with path.open("rb"):
                    pass
                doc = open_pdf(path)
                if doc is None:
                    self.stats["invalid"] += 1
                    continue
                pages = doc.pageCount()
                bid, new = lib.import_pdf(path, pages, cid)
                if new:
                    self.stats["imported"] += 1
                    if illustrated:
                        lib.set("jacket_" + bid, 1)
                    elif not lib.cover(bid).exists():
                        image = render(doc, 0, 720)
                        if not image.isNull() and not lib.cover(bid).exists():
                            save_cover(crop_image(image), lib.cover(bid))
                elif lib.db.execute(
                    "SELECT 1 FROM trash WHERE book=?", (bid,)
                ).fetchone():
                    self.stats["in_trash"] += 1
                else:
                    self.stats["duplicate"] += 1
            except ValueError:
                self.stats["invalid"] += 1
            except (OSError, sqlite3.Error) as error:
                if disk_full(error):
                    self.full = True
                    break
                self.stats["unread"] += 1
            finally:
                if doc is not None:
                    doc.close()
                    # En Windows el PDF sigue en uso hasta que se destruye el documento.
                    doc = None


class Jobs:
    def start_job(self, kind, payload=None):
        if self.job:
            self.status.setText(self.t("busy"))
            return
        self.job = Job(self, kind, payload)
        self.job.progress.connect(self.job_progress)
        self.job.finished.connect(self.job_done)
        self.status.setText(self.t(kind) + "…")
        self.stop_btn.setVisible(kind == "importing")
        if kind == "restore_zip":
            self.centralWidget().setEnabled(False)
        self.job.start()

    @Slot(int)
    def job_progress(self, n):
        if self.job:
            self.status.setText(f"{self.t('importing')} · {n}")

    def cancel_job(self):
        if self.job and self.job.kind == "importing":
            self.job.requestInterruption()
            self.job.cancelled = True

    @Slot()
    def job_done(self):
        job = self.job
        self.job = None
        self.stop_btn.hide()
        self.centralWidget().setEnabled(True)
        job.deleteLater()
        if job.error:
            self.status.setText(
                self.t(
                    "failed"
                    if job.kind == "importing"
                    else "backup_failed"
                    if job.kind in ("automatic", "export_backup")
                    else "check_failed"
                )
            )
            if job.kind == "importing":
                self.refresh()
            return
        if job.kind == "importing":
            self.refresh()
            added = job.stats["imported"]
            if added:
                self.mascot_label.react("pile" if added > 1 else "win")
                if added > 1 and self.animated:
                    self.mascot_label.say(self.t("pile_joke"))
            summary = " · ".join(f"{self.t(k)} {n}" for k, n in job.stats.items() if n)
            if getattr(job, "cancelled", False):
                summary = self.t("cancelled") + " " + summary
            if job.full:
                summary = (self.t("disk_full") + " " + summary).strip()
            self.status.setText(summary or self.t("no_results"))
            self.status.setToolTip(self.status.text())
            if job.full:
                self.alert(self.t("disk_full"))
        elif job.kind == "restore_zip":
            self.restore_token = job.result
            self.close()
        elif job.kind == "verify":
            self.status.setText(self.t("verified").format(job.result))
        elif job.result:
            self.status.setText(self.t("backup_partial").format(len(job.result)))
            self.status.setToolTip("\n".join(job.result[:20]))
            if job.kind == "export_backup":
                titles = "\n".join("· " + title for title in job.result[:10])
                if len(job.result) > 10:
                    titles += "\n…"
                self.alert(self.t("backup_absent") + "\n\n" + titles)
        else:
            self.status.setText("" if job.result is None else self.t("backup_ok"))

    def import_paths(self, paths):
        if paths:
            if self.scope == "trash":
                self.select_scope("all")
            self.start_job(
                "importing",
                (list(paths), self.scope if isinstance(self.scope, int) else None),
            )

    def import_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.t("folder"))
        if folder:
            self.import_paths([folder])

    def restore_backup(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.t("restore_zip"), "", "ZIP (*.zip)"
        )
        if (
            path
            and QMessageBox.question(
                self,
                self.t("restore_zip"),
                self.t("confirm_restore"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.start_job("restore_zip", path)

    def closeEvent(self, event):
        if self.job:
            self.status.setText(self.t("busy"))
            event.ignore()
            return
        self.backup_start.stop()
        self.backup_clock.stop()
        self.search_delay.stop()
        self.cover_timer.stop()
        if not self.restore_token:
            try:
                self.lib.set(
                    "library_bounds", bytes(self.saveGeometry().toHex()).decode()
                )
                self.lib.set("joke_index", self.joke_index)
            except sqlite3.Error:
                pass
        super().closeEvent(event)
