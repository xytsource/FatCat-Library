from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
)

from . import __version__
from .extras import jacket
from .jackets import POSE_SLOTS
from .mascot import portrait
from .theme import palette

POSES = tuple(dict.fromkeys(POSE_SLOTS))


def restore_bounds(widget, lib, key):
    data = lib.get(key, "")
    if 0 < len(data) < 512 and all(v in "0123456789abcdef" for v in data):
        widget.restoreGeometry(QByteArray.fromHex(data.encode()))
        widget.setWindowState(
            widget.windowState()
            & ~(Qt.WindowState.WindowMinimized | Qt.WindowState.WindowFullScreen)
        )


class CoverPicker(QDialog):
    def __init__(self, owner, row):
        super().__init__(owner)
        t = owner.t
        colors = palette(owner.light, owner.accent)
        self.setWindowTitle(t("pick_pose"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)
        heading = QLabel(t("pick_pose"))
        heading.setStyleSheet("font-size:20px;font-weight:700;")
        layout.addWidget(heading)
        grid = QGridLayout()
        grid.setSpacing(8)
        layout.addLayout(grid)
        self.choice = row["pose"] if row["pose"] in POSES else ""
        self.buttons = {}
        for i, pose in enumerate((*POSES, "")):
            btn = QToolButton()
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setText(t("pose_names")[i])
            btn.setIconSize(QSize(88, 134))
            btn.setFixedSize(110, 171)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setChecked(pose == self.choice)
            btn.setStyleSheet(
                f"QToolButton {{ padding: 3px; font-size:12px; border:2px solid {colors['line']}; }} QToolButton:hover {{border-color:{colors['muted']};}} QToolButton:checked {{border-color:{colors['accent']};background:{colors['side']};}}"
            )
            if pose:
                pic = QPixmap.fromImage(jacket(dict(row, pose=pose)))
            else:
                pic = QPixmap(88, 134)
                pic.fill(Qt.GlobalColor.transparent)
                painter = QPainter(pic)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(colors["accent"]))
                painter.drawRoundedRect(19, 42, 50, 50, 9, 9)
                painter.setBrush(QColor(colors["ink"]))
                for x, y in ((31, 54), (57, 54), (44, 67), (31, 80), (57, 80)):
                    painter.drawEllipse(x - 4, y - 4, 8, 8)
                painter.end()
            btn.setIcon(QIcon(pic))
            btn.clicked.connect(lambda checked=False, key=pose: self.choose(key))
            self.buttons[pose] = btn
            grid.addWidget(btn, i // 6, i % 6)
        actions = QDialogButtonBox()
        actions.addButton(t("cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        save = actions.addButton(t("save"), QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        save.setDefault(True)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)

    def choose(self, key):
        self.choice = key


class Details:
    def pick_pose(self, bid):
        dialog = CoverPicker(self, self.lib.book(bid))
        if dialog.exec():
            with self.lib.db:
                self.lib.db.executemany(
                    "INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)",
                    [("pose_" + bid, dialog.choice), ("jacket_" + bid, "1")],
                )
            self.refresh()
        dialog.deleteLater()

    def about(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("about"))
        box = QVBoxLayout(dialog)
        box.setContentsMargins(46, 24, 46, 24)
        box.setSpacing(10)
        image = QLabel()
        image.setPixmap(QPixmap.fromImage(portrait()).scaled(104, 104))
        box.addWidget(image, 0, Qt.AlignmentFlag.AlignCenter)
        title = QLabel("FatCat Library")
        title.setStyleSheet("font-size:22px;font-weight:bold")
        box.addWidget(title, 0, Qt.AlignmentFlag.AlignCenter)
        for text in (f"v{__version__}  ·  MIT", "@xytsource"):
            box.addWidget(QLabel(text), 0, Qt.AlignmentFlag.AlignCenter)
        close = QPushButton(self.t("back"))
        close.clicked.connect(dialog.accept)
        box.addWidget(close)
        dialog.exec()
        dialog.deleteLater()
