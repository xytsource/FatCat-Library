from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .jackets import POSE_SLOTS, illustration
from .store import COLORS


def jacket(row):
    img = QImage(488, 768, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    shade = QColor(COLORS[int(row["id"][:4], 16) % len(COLORS)])
    grad = QLinearGradient(0, 0, 488, 768)
    grad.setColorAt(0, shade.darker(310))
    grad.setColorAt(1, QColor("#17172d"))
    p.fillRect(img.rect(), grad)
    p.setPen(shade)
    p.drawRect(22, 22, 444, 724)
    pose = dict(row).get("pose", "")
    if pose not in POSE_SLOTS:
        pose = POSE_SLOTS[int(row["id"][-8:], 16) % len(POSE_SLOTS)]
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(shade.darker(213))
    p.drawEllipse(71, 361, 346, 346)
    for x, y in ((65, 414), (409, 374), (424, 648), (74, 677)):
        p.fillRect(x - 3, y - 13, 6, 26, shade)
        p.fillRect(x - 12, y - 3, 24, 6, shade)
    p.drawImage(QRect(52, 377, 384, 324), illustration(pose))
    p.setPen(QColor("#fff4dc"))
    font = QFont("Georgia")
    font.setBold(True)
    rect = QRect(49, 52, 390, 302)
    title = row["title"][:240]
    flags = Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter
    for size in range(52, 20, -2):
        font.setPixelSize(size)
        p.setFont(font)
        bounds = p.boundingRect(rect, flags, title)
        if bounds.width() <= rect.width() and bounds.height() <= rect.height():
            break
    else:
        flags = Qt.TextFlag.TextWrapAnywhere | Qt.AlignmentFlag.AlignCenter
        while (
            len(title) > 1
            and p.boundingRect(rect, flags, title).height() > rect.height()
        ):
            title = title[:-2].rstrip() + "…"
    p.setClipRect(rect)
    p.drawText(rect, flags, title)
    p.end()
    return img


class FocusMode:
    def setup_focus(self, layout, bar):
        self.controls = QWidget()
        self.controls.setLayout(bar)
        bar.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.controls)
        self.focus_key = QShortcut("F11", self, activated=self.fullscreen)

    def fullscreen(self):
        entering = not self.isFullScreen()
        if entering:
            self.was_max = self.isMaximized()
        self.controls.setVisible(not entering)
        if hasattr(self, "info"):
            self.info.setVisible(not entering)
        self.layout().setContentsMargins(*([0] * 4 if entering else [10] * 4))
        if entering:
            self.showFullScreen()
        elif self.was_max:
            self.showMaximized()
        else:
            self.showNormal()

    def reject(self):
        if self.isFullScreen():
            self.fullscreen()
        else:
            super().reject()


class Extras:
    def presets(self, menu):
        sub = menu.addMenu(self.t("themes"))
        for key, color in (
            ("lavender", "#BDA5F1"),
            ("mint", "#74DCC1"),
            ("apricot", "#FFB477"),
            ("sky", "#87C8FF"),
            ("rose", "#F59BBA"),
        ):
            sub.addAction(self.t(key), lambda c=color: self.apply_accent(c))
        sub.addAction(self.t("accent"), self.change_accent)
        sub = menu.addMenu(self.t("automatic"))
        for key, days in (("disabled", 0), ("daily", 1), ("weekly", 7)):
            a = sub.addAction(
                self.t(key), lambda checked=False, d=days: self.set_backup(d)
            )
            a.setCheckable(True)
            a.setChecked(str(days) == self.lib.get("backup_days", "0"))
        a = menu.addAction(self.t("resume"))
        a.setCheckable(True)
        a.setChecked(self.lib.get("resume", "1") == "1")
        a.triggered.connect(self.set_resume)
        a = menu.addAction(self.t("auto_cover"))
        a.setCheckable(True)
        a.setChecked(self.lib.get("auto_cover", "0") == "1")
        a.triggered.connect(lambda checked: self.lib.set("auto_cover", int(checked)))

    def set_resume(self, enabled):
        self.lib.set("resume", int(enabled))
        self.refresh()

    def apply_accent(self, color):
        self.accent = color
        self.lib.set("accent", color)
        self.build()

    def set_backup(self, days):
        if days:
            folder = QFileDialog.getExistingDirectory(self, self.t("automatic"))
            if not folder:
                return
            if Path(folder).resolve().is_relative_to(self.lib.root):
                self.alert(self.t("outside"))
                return
            self.lib.set("backup_dir", folder)
            self.lib.set("backup_last", "")
        self.lib.set("backup_days", days)
        self.check_backup()

    def check_backup(self):
        if not self.job and self.lib.get("backup_days", "0") in ("1", "7"):
            self.start_job("automatic")

    def reorder(self, cid, direction):
        self.lib.shift(cid, direction)
        self.build()

    def history(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("history"))
        dialog.resize(480, 420)
        layout = QVBoxLayout(dialog)
        items = QListWidget()
        layout.addWidget(items)
        for row in self.lib.history():
            item = QListWidgetItem(str(row["stamp"]) + "   ·   " + row["title"])
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            items.addItem(item)
        if not items.count():
            layout.addWidget(QLabel(self.t("no_results")))
        items.itemActivated.connect(dialog.accept)
        if dialog.exec() and items.currentItem():
            self.read(items.currentItem().data(Qt.ItemDataRole.UserRole))
        dialog.deleteLater()

    def resume_latest(self):
        if self.resume_id:
            self.read(self.resume_id)

    def set_jacket(self, bid, enabled):
        self.lib.set("jacket_" + bid, int(enabled))
        self.refresh()


def save_cover(image, path):
    from PySide6.QtCore import QIODevice, QSaveFile

    output = QSaveFile(str(path))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        return False
    if not image.save(output, "PNG"):
        output.cancelWriting()
        return False
    return output.commit()
