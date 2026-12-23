import shutil
import sqlite3

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QMimeData,
    QRect,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    QUrl,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QDrag,
    QFont,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .actions import Actions
from .chrome import ResizeFrame, TitleBar
from .crop import CropDialog, crop_image, load_image
from .details import Details, restore_bounds
from .extras import Extras, jacket, save_cover
from .i18n import EN, ES
from .icons import icon as ui_icon
from .jobs import Jobs
from .mascot import Librarian, cat_icon
from .pdf import first_cover, white_paper
from .reading import file_name
from .shelf_style import PROGRESS_ROLE, ShelfDelegate
from .store import COLORS
from .theme import palette, stylesheet

MIME = "application/x-fatcat-book"


class CollectionButton(QPushButton):
    def __init__(self, text, callback, parent=None):
        super().__init__(text, parent)
        self.setAcceptDrops(True)
        self.callback = callback

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME) and isinstance(event.source(), Shelf):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasFormat(MIME) and isinstance(event.source(), Shelf):
            self.callback(event.source().window.selected_ids())
            event.acceptProposedAction()


class Shelf(QListWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.book_width = window.cover_width
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setWordWrap(True)
        self.setUniformItemSizes(True)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSpacing(0)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setItemDelegate(ShelfDelegate(window, self))

        self.drop_row = None
        self.hovered = -1
        self.lift = 0
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(155)
        self.motion.setStartValue(0)
        self.motion.setEndValue(5)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.valueChanged.connect(self.slide)
        self.reveal = QVariantAnimation(self)
        self.reveal.setDuration(175)
        self.reveal.setStartValue(0.0)
        self.reveal.setEndValue(1.0)
        self.reveal.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.reveal.valueChanged.connect(self.fade)
        self.visibility = 1.0
        self.lazy_rows = []
        self.pulse_row = -1
        self.pulse = QVariantAnimation(self)
        self.pulse.setDuration(260)
        self.pulse.setStartValue(1.0)
        self.pulse.setKeyValueAt(0.32, 1.36)
        self.pulse.setEndValue(1.0)
        self.pulse.valueChanged.connect(self.animate_star)

    def animate_star(self, value):
        self.repaint_row(self.pulse_row)

    def fade(self, value):
        self.visibility = value
        self.viewport().update()

    def stop_effects(self):
        self.motion.stop()
        self.reveal.stop()
        self.pulse.stop()
        self.pulse_row = -1
        self.visibility = 1.0
        self.drop_row = None
        self.hovered = -1
        self.lift = 0
        self.viewport().update()

    def repaint_row(self, row):
        if 0 <= row < self.count():
            self.viewport().update(self.visualItemRect(self.item(row)))

    def slide(self, value):
        self.lift = value
        self.repaint_row(self.hovered)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.window.view == "grid":
            self.adjust_cells()

    def adjust_cells(self):
        space = max(
            1, self.width() - max(16, self.verticalScrollBar().sizeHint().width()) - 6
        )
        columns = max(1, round(space / (self.window.cover_width + 18)))
        cell = max(90, space // columns)
        inset = (
            max(0, (space - self.count() * cell) // 2)
            if 0 < self.count() < columns
            else 0
        )
        if self.viewportMargins().left() != inset:
            self.setViewportMargins(inset, 0, inset, 0)
        self.book_width = max(72, min(cell - 18, 240))
        grid = QSize(cell, round(self.book_width * 1.5) + 72)
        if self.gridSize() != grid:
            self.setGridSize(grid)

    def mouseMoveEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        if index.row() != self.hovered:
            self.repaint_row(self.hovered)
            self.hovered = index.row()
            self.motion.stop()
            self.lift = 0
            if self.window.animated and self.hovered >= 0:
                self.motion.start()
            self.repaint_row(self.hovered)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.motion.stop()
        self.repaint_row(self.hovered)
        self.hovered = -1
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        if (
            self.window.view == "grid"
            and self.window.scope != "trash"
            and not event.modifiers()
            and item
            and event.button() == Qt.MouseButton.LeftButton
        ):
            rect = self.visualItemRect(item)
            if QRect(rect.x() + self.book_width - 23, rect.y() + 4, 32, 36).contains(
                pos
            ):
                bid = item.data(Qt.ItemDataRole.UserRole)
                favorite = not item.data(PROGRESS_ROLE + 1)
                if self.window.scope == "favorites" and not favorite:
                    self.window.change(bid, favorite=False)
                    return
                self.window.remember_metadata(bid)
                self.window.lib.update(bid, favorite=favorite)
                row = self.row(item)
                if self.lazy_rows:
                    self.lazy_rows[row] = self.window.lib.book(bid)
                item.setData(PROGRESS_ROLE + 1, favorite)
                self.pulse.stop()
                self.repaint_row(self.pulse_row)
                self.pulse_row = -1
                if favorite:
                    self.window.mascot_label.react("win")
                    if self.window.animated:
                        self.pulse_row = row
                        self.pulse.start()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete and self.window.scope != "trash":
            self.window.recycle_books(self.window.selected_ids())
            return
        super().keyPressEvent(event)

    def startDrag(self, actions):
        if self.window.scope == "trash":
            return
        item = self.currentItem()
        if item is None:
            return
        mime = QMimeData()
        mime.setData(MIME, b"fatcat")
        drag = QDrag(self)
        drag.setMimeData(mime)
        icon = (
            self.window.cover_icon(self.lazy_rows[self.row(item)])
            if self.lazy_rows
            else item.icon()
        )
        drag.setPixmap(icon.pixmap(QSize(80, 120)))
        drag.exec(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() or (
            event.source() is self
            and self.window.order == "manual"
            and self.window.scope != "trash"
        ):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)
        if event.isAccepted() and event.source() is self:
            item = self.itemAt(event.position().toPoint())
            self.drop_row = self.row(item) if item else self.count()
            self.viewport().update()

    def dragLeaveEvent(self, event):
        self.drop_row = None
        self.viewport().update()
        super().dragLeaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.drop_row is None or not self.count():
            return
        end = self.drop_row >= self.count()
        rect = self.visualItemRect(self.item(min(self.drop_row, self.count() - 1)))
        p = QPainter(self.viewport())
        accent = QColor(self.window.accent)
        if self.window.view == "grid":
            x = rect.right() - 3 if end else rect.left() + 2
            p.fillRect(x, rect.y() + 6, 4, rect.height() - 17, accent)
        else:
            y = rect.bottom() - 3 if end else rect.top()
            p.fillRect(rect.x(), y, rect.width(), 4, accent)
        p.end()

    def dropEvent(self, event):
        self.drop_row = None
        self.viewport().update()
        if event.source() is self and self.window.order == "manual":
            item = self.itemAt(event.position().toPoint())
            target = item.data(Qt.ItemDataRole.UserRole) if item else None
            self.window.rearrange(self.window.selected_ids(), target)
            event.acceptProposedAction()
        elif event.mimeData().hasUrls():
            self.window.import_paths(
                [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            )
            event.acceptProposedAction()
        else:
            event.ignore()


class Window(Details, Jobs, Actions, Extras, ResizeFrame, QMainWindow):
    def __init__(self, library):
        super().__init__()
        self.lib = library
        self.job = None
        self.restore_token = None
        self.undo_log = []
        self.lang = library.get("language", "es")
        self.light = library.get("theme", "dark") == "light"
        self.accent = library.get("accent", "#BDA5F1")
        self.scope = "all"
        self.query = ""
        self.view = library.get("view", "grid")
        self.cover_width = max(100, min(220, int(library.get("size", "144"))))
        self.setWindowTitle("FatCat Library")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowIcon(cat_icon())
        self.setMinimumSize(880, 570)
        area = self.screen().availableGeometry()
        self.resize(min(1260, area.width() - 42), min(790, area.height() - 48))
        self.setAcceptDrops(True)
        self.joke_index = int(library.get("joke_index", "0")) % 30
        self.mascot = self.windowIcon()
        self.animated = library.get("animations", "1") == "1"
        self.order = library.get("order", "sort_title")
        self.cache = {}
        self.backup_clock = QTimer(self)
        self.backup_clock.timeout.connect(self.check_backup)
        self.backup_start = QTimer(self)
        self.backup_start.setSingleShot(True)
        self.backup_start.timeout.connect(self.check_backup)
        QShortcut("Ctrl+Z", self, activated=self.undo)
        QShortcut("Ctrl+O", self, activated=self.choose_files)
        QShortcut("Ctrl+F", self, activated=self.focus_search)
        QShortcut("Ctrl+Shift+O", self, activated=self.import_folder)
        QShortcut("Ctrl+Shift+T", self, activated=self.show_trash)
        self.search_delay = QTimer(self)
        self.search_delay.setSingleShot(True)
        self.search_delay.timeout.connect(self.refresh)
        self.build()
        restore_bounds(self, self.lib, "library_bounds")

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def t(self, key):
        return (ES if self.lang == "es" else EN).get(key, key)

    def btn(self, text, callback, objectname=None, tip=None):
        button = QPushButton(text)
        if objectname:
            button.setObjectName(objectname)
        if tip:
            button.setToolTip(tip)
        button.clicked.connect(callback)
        return button

    def build(self):
        p = palette(self.light, self.accent)
        self.setStyleSheet(stylesheet(p))
        root = QWidget()
        vertical = QVBoxLayout(root)
        vertical.setContentsMargins(0, 0, 0, 0)
        vertical.setSpacing(0)
        self.titlebar = TitleBar(self, self.mascot, p)
        vertical.addWidget(self.titlebar)
        body = QWidget()
        vertical.addWidget(body, 1)
        outer = QHBoxLayout(body)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(218)
        sl = QVBoxLayout(side)
        self.side_layout = sl
        sl.setContentsMargins(12, 16, 12, 14)
        sl.setSpacing(5)
        self.nav = {}
        for k in ("all", "favorites", "reading", "finished", "pending"):
            b = self.btn(
                self.t(k), lambda checked=False, key=k: self.select_scope(key), "nav"
            )
            b.setIcon(ui_icon(k, p["ink"] if self.scope == k else p["text"]))
            b.setIconSize(QSize(22, 22))
            self.nav[k] = b
            b.setProperty("active", self.scope == k)
            sl.addWidget(b)
        sl.addSpacing(12)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"color:{p['line']};")
        sl.addWidget(line)
        ch = QHBoxLayout()
        heading = QLabel(self.t("collections"))
        heading.setStyleSheet("font-weight:600;")
        ch.addWidget(heading, 1)
        ch.addWidget(self.btn("+", self.new_collection, tip=self.t("new_collection")))
        sl.addLayout(ch)
        coll_scroll = QScrollArea(widgetResizable=True)
        coll_scroll.setMinimumHeight(45)
        coll_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        coll_body = QWidget()
        coll_body.setObjectName("sidebar")
        coll_layout = QVBoxLayout(coll_body)
        coll_layout.setContentsMargins(0, 0, 0, 0)
        coll_layout.setSpacing(4)
        for row in self.lib.collections():
            cid = row["id"]
            b = CollectionButton(
                self.fontMetrics()
                .elidedText(row["name"], Qt.TextElideMode.ElideRight, 139)
                .replace("&", "&&"),
                lambda ids, c=cid: self.move_books(ids, c),
            )
            b.setIcon(ui_icon("dot", row["color"]))
            b.setIconSize(QSize(18, 18))
            b.setObjectName("nav")
            self.nav[cid] = b
            b.setProperty("active", self.scope == cid)
            b.clicked.connect(lambda checked=False, c=cid: self.select_scope(c))
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(
                lambda pos, c=cid, w=b: self.collection_menu(c, w.mapToGlobal(pos))
            )
            b.setToolTip(row["name"])
            coll_layout.addWidget(b)
        coll_layout.addStretch()
        coll_scroll.setWidget(coll_body)
        sl.addWidget(coll_scroll, 1)
        self.mascot_label = Librarian(self)
        self.mascot_label.setStyleSheet(f"background:{p['side']};")
        sl.addWidget(self.mascot_label)
        self.update_mascot()
        signature = QLabel("@xytsource", alignment=Qt.AlignmentFlag.AlignCenter)
        signature.setStyleSheet(f"font-size:12px;color:{p['muted']};")
        sl.addWidget(signature)
        bottom = QHBoxLayout()
        for lang in ("es", "en"):
            b = self.btn(
                lang.upper(), lambda checked=False, l=lang: self.change_language(l)
            )
            b.setProperty("active", self.lang == lang)
            bottom.addWidget(b)
        theme_btn = self.btn("", self.switch_theme, tip=self.t("theme"))
        theme_btn.setIcon(ui_icon("theme", p["text"]))
        theme_btn.setIconSize(QSize(21, 21))
        bottom.addWidget(theme_btn)
        bottom.addWidget(self.btn("•••", self.settings_menu, tip=self.t("settings")))
        sl.addLayout(bottom)
        outer.addWidget(side)
        main = QWidget()
        ml = QVBoxLayout(main)
        ml.setContentsMargins(22, 18, 16, 10)
        ml.setSpacing(16)
        head = QHBoxLayout()
        title = QVBoxLayout()
        title.setSpacing(0)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.heading.setStyleSheet(
            "font-size:24px;font-weight:700;"
            if self.width() < 980
            else "font-size:32px;font-weight:700;"
        )
        self.count = QLabel()
        self.count.setStyleSheet(f"color:{p['muted']};font-size:13px;")
        title.addWidget(self.heading)
        title.addWidget(self.count)
        head.addLayout(title, 1)
        self.search = QLineEdit(self.query)
        self.search.setPlaceholderText(self.t("search"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(120)
        self.search.addAction(
            ui_icon("search", p["muted"]), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.search.setMaximumWidth(248)
        self.search.setFixedHeight(38)
        self.search.textChanged.connect(self.queue_search)
        self.search.returnPressed.connect(self.refresh)
        head.addWidget(self.search, 1)
        for key in ("grid", "list"):
            b = self.btn(
                "", lambda checked=False, v=key: self.change_view(v), tip=self.t(key)
            )
            b.setIcon(ui_icon(key, p["ink"] if self.view == key else p["text"]))
            b.setIconSize(QSize(20, 20))
            b.setFixedSize(42, 38)
            b.setProperty("active", self.view == key)
            head.addWidget(b)
        add_button = self.btn("+  " + self.t("add"), self.choose_files, "primary")
        add_button.setFixedHeight(38)
        head.addWidget(add_button)
        ml.addLayout(head)
        self.resume_button = self.btn("", self.resume_latest)
        self.resume_button.setStyleSheet(
            "text-align:left;padding:8px 14px;font-weight:600;"
        )
        ml.addWidget(self.resume_button)
        self.shelf = Shelf(self)
        self.shelf.itemSelectionChanged.connect(self.selection_count)
        self.shelf.itemActivated.connect(
            lambda item: (
                self.read(item.data(Qt.ItemDataRole.UserRole))
                if self.scope != "trash" and not self.reader_open
                else None
            )
        )
        self.reader_open = False
        self.shelf.customContextMenuRequested.connect(self.book_menu)
        ml.addWidget(self.shelf, 1)
        self.empty = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.empty.setStyleSheet(f"font-size:16px;color:{p['muted']};")
        ml.addWidget(self.empty, 1)
        footer = QHBoxLayout()
        self.order_button = self.btn(
            "⇅  " + self.t(self.order), self.order_menu, tip=self.t("sort")
        )
        self.order_button.setStyleSheet(
            "border:0;background:transparent;font-size:12px;padding:3px"
        )
        footer.addWidget(self.order_button)
        self.status = QLabel("")
        self.status.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.status.setStyleSheet(f"font-size:12px;color:{p['muted']};")
        footer.addWidget(self.status, 1)
        self.stop_btn = self.btn(self.t("cancel"), self.cancel_job)
        footer.addWidget(self.stop_btn)
        self.stop_btn.setVisible(bool(self.job and self.job.kind == "importing"))
        self.trash_btn = self.btn(
            "", self.show_trash, tip=self.t("trash") + " · Ctrl+Shift+T"
        )
        self.trash_btn.setIcon(ui_icon("trash", p["text"]))
        self.trash_btn.setFixedSize(32, 30)
        self.trash_btn.setStyleSheet("padding:3px;")
        footer.addWidget(self.trash_btn)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(100, 220)
        slider.setValue(self.cover_width)
        slider.setFixedWidth(115)
        slider.setToolTip(self.t("cover_size"))
        slider.sliderReleased.connect(lambda: self.change_size(slider.value()))
        slider.valueChanged.connect(lambda value: self.resize_covers(value))
        footer.addWidget(QLabel("−"))
        footer.addWidget(slider)
        footer.addWidget(QLabel("+"))
        ml.addLayout(footer)
        outer.addWidget(main, 1)
        self.setCentralWidget(root)
        for child in root.findChildren(QWidget):
            child.setMouseTracking(True)
            child.installEventFilter(self)
        self.refresh()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "titlebar"):
            self.titlebar.update_state()
            self.sync_motion()

    def sync_motion(self):
        self.mascot_label.sync_timer()
        if self.isMinimized() or self.reader_open or not self.isVisible():
            self.shelf.stop_effects()
            self.cover_timer.stop()
        elif self.pending_icons and not self.cover_timer.isActive():
            self.cover_timer.start(12)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.backup_clock.isActive():
            self.backup_clock.start(3600000)
            self.backup_start.start(900)
        self.sync_motion()

    def hideEvent(self, event):
        self.cover_timer.stop()
        self.shelf.stop_effects()
        super().hideEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "mascot_label"):
            self.update_mascot()
            if hasattr(self, "heading"):
                self.heading.setStyleSheet(
                    "font-size:24px;font-weight:700;"
                    if self.width() < 980
                    else "font-size:32px;font-weight:700;"
                )
                self.heading.setText(
                    self.heading.fontMetrics().elidedText(
                        self.heading.toolTip(),
                        Qt.TextElideMode.ElideRight,
                        max(168, self.width() - 692),
                    )
                )

    def update_mascot(self):
        compact = self.height() < 625
        self.side_layout.setContentsMargins(
            12, 6 if compact else 16, 12, 6 if compact else 14
        )
        self.side_layout.setSpacing(3 if compact else 5)
        h = max(145, min(208, self.height() - 480))
        self.mascot_label.setVisible(self.height() >= 565)
        self.mascot_label.setFixedHeight(h)

    def queue_search(self, value):
        self.query = value
        if value and (self.shelf.count() > 96 or self.search_delay.isActive()):
            self.search_delay.start(100)
        else:
            self.refresh()

    def select_scope(self, scope):
        previous = self.scope
        self.scope = scope
        self.query = ""
        with QSignalBlocker(self.search):
            self.search.clear()
        p = palette(self.light, self.accent)
        for key in {previous, scope}:
            button = self.nav.get(key)
            if button is None:
                continue
            button.setProperty("active", key == scope)
            if isinstance(key, str):
                button.setIcon(ui_icon(key, p["ink" if key == scope else "text"]))
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()
        self.refresh()
        self.shelf.scrollToTop()
        if (
            previous != scope
            and self.animated
            and self.shelf.isVisible()
            and not self.isMinimized()
        ):
            self.shelf.fade(0.0)
            self.shelf.reveal.start()

    def change_language(self, lang):
        self.lang = lang
        self.lib.set("language", lang)
        self.build()

    def switch_theme(self):
        self.light = not self.light
        self.lib.set("theme", "light" if self.light else "dark")
        self.build()

    def change_view(self, v):
        self.view = v
        self.lib.set("view", v)
        self.build()

    def resize_covers(self, value):
        self.cover_width = value
        self.resize_shelf()

    def change_size(self, value):
        self.lib.set("size", value)

    def resize_shelf(self):
        w = self.cover_width
        icon = QSize(w, round(w * 1.5))
        if self.view == "grid":
            self.shelf.setViewMode(QListWidget.ViewMode.IconMode)
            self.shelf.setMovement(QListWidget.Movement.Static)
            self.shelf.setDragEnabled(True)
            self.shelf.setIconSize(icon)
            self.shelf.adjust_cells()
        else:
            self.shelf.setViewMode(QListWidget.ViewMode.ListMode)
            self.shelf.setDragEnabled(True)
            self.shelf.setIconSize(QSize(44, 72))
            self.shelf.setGridSize(QSize())

    def cover_icon(self, row):
        bid = row["id"]
        illustrated = row["illustrated"] == "1"
        key = (
            bid,
            self.view,
            row["title"],
            row["color"],
            row["favorite"] if self.view == "list" else False,
            illustrated,
            row["pose"] if illustrated else "",
        )
        if key in self.cache:
            self.cache[key] = self.cache.pop(key)
            return self.cache[key]
        image = jacket(row) if illustrated else QImage(str(self.lib.cover(bid)))
        if image.isNull():
            image = first_cover(self.lib.path(bid))
            if not image.isNull():
                image = crop_image(image)
                save_cover(image, self.lib.cover(bid))
        surface = QImage(256, 384, QImage.Format.Format_ARGB32_Premultiplied)
        surface.fill(Qt.GlobalColor.transparent)
        painter = QPainter(surface)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, 256, 384), 7, 7)
        painter.setClipPath(clip)
        painter.fillRect(0, 0, 256, 384, QColor("#FFFFFF"))
        if not image.isNull():
            paper = white_paper(image)
            painter.drawImage(QRect(12, 0, 244, 384), paper)
        else:
            painter.setPen(QColor("#24242D"))
            painter.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
            painter.drawText(
                QRect(24, 15, 218, 350),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                row["title"],
            )
        painter.fillRect(0, 0, 12, 384, QColor(row["color"]))
        if row["favorite"] and self.view == "list":
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#F7CB68"))
            painter.drawEllipse(220, 8, 28, 28)
            painter.setPen(QColor("#24242D"))
            painter.setFont(QFont("Segoe UI", 12))
            painter.drawText(225, 29, "★")
        painter.end()
        if self.view == "list":
            surface = surface.scaled(
                96,
                144,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        icon = QIcon(QPixmap.fromImage(surface))
        if len(self.cache) >= 96:
            self.cache.pop(next(iter(self.cache)))
        self.cache[key] = icon
        return icon

    def refresh(self):
        self.search_delay.stop()
        active = self.scope == "trash"
        if self.trash_btn.property("active") != active:
            self.trash_btn.setProperty("active", active)
            tones = palette(self.light, self.accent)
            self.trash_btn.setIcon(ui_icon("trash", tones["ink" if active else "text"]))
            self.trash_btn.style().unpolish(self.trash_btn)
            self.trash_btn.style().polish(self.trash_btn)
        self.shelf.stop_effects()
        title = (
            self.lib.collection(self.scope)["name"]
            if isinstance(self.scope, int) and self.lib.collection(self.scope)
            else self.t("my_library" if self.scope == "all" else self.scope)
        )
        self.heading.setText(
            self.heading.fontMetrics().elidedText(
                title, Qt.TextElideMode.ElideRight, max(168, self.width() - 692)
            )
        )
        self.heading.setToolTip(title)
        self.resume_button.hide()
        self.resume_id = None
        if (
            self.scope == "all"
            and not self.query
            and self.lib.get("resume", "1") == "1"
        ):
            recent = self.lib.books("reading", "", "recent", limit=1)
            if recent:
                latest = recent[0]
                self.resume_id = latest["id"]
                title = self.fontMetrics().elidedText(
                    latest["title"], Qt.TextElideMode.ElideRight, 270
                )
                self.resume_button.setText(
                    f"▷   {self.t('resume')}     {title.replace('&', '&&')}    ·    {latest['page'] + 1} / {latest['pages']}"
                )
                self.resume_button.show()
        rows = self.lib.books(self.scope, self.query, self.order)
        self.count.setText(
            f"{len(rows)} {self.t('book' if len(rows) == 1 else 'books')}"
        )
        self.resize_shelf()
        self.shelf.lazy_rows = []
        self.shelf.blockSignals(True)
        self.shelf.clear()
        self.pending_icons = []
        if not hasattr(self, "cover_timer"):
            self.cover_timer = QTimer(self)
            self.cover_timer.timeout.connect(self.load_batch)
        self.cover_timer.stop()
        self.shelf.lazy_rows = rows if len(rows) > 96 else []
        for index, row in enumerate(rows):
            item = QListWidgetItem(row["title"])
            if not self.shelf.lazy_rows:
                if index < 12:
                    item.setIcon(self.cover_icon(row))
                else:
                    self.pending_icons.append((item, row))
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            item.setData(PROGRESS_ROLE + 2, row["state"] == "finished")
            item.setData(PROGRESS_ROLE + 1, bool(row["favorite"]))
            if row["state"] != "pending":
                item.setData(
                    PROGRESS_ROLE,
                    1.0
                    if row["state"] == "finished"
                    else (row["page"] + 1) / row["pages"],
                )
            item.setToolTip(f"{row['title']} · {row['pages']} {self.t('pages')}")
            self.shelf.addItem(item)
        if self.view == "grid":
            self.shelf.adjust_cells()
        else:
            self.shelf.setViewportMargins(0, 0, 0, 0)
        self.shelf.blockSignals(False)
        self.selection_count()
        if self.pending_icons:
            self.pending_icons.reverse()
            if self.isVisible() and not self.isMinimized() and not self.reader_open:
                self.cover_timer.start(12)
        self.shelf.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        vacant = (
            not rows
            and self.scope == "all"
            and not self.query
            and not self.lib.has_books()
        )
        if vacant and self.animated and not getattr(self, "was_empty", False):
            self.mascot_label.react("flutter")
        self.was_empty = vacant
        if not rows:
            self.empty.setText(
                self.t("empty_trash")
                if self.scope == "trash" and not self.query
                else self.t("empty") + "\n\n" + self.t("empty_sub")
                if not self.lib.has_books()
                else self.t("no_results")
            )

    def load_batch(self):
        for _ in range(min(3, len(self.pending_icons))):
            item, row = self.pending_icons.pop()
            item.setIcon(self.cover_icon(row))
        if not self.pending_icons:
            self.cover_timer.stop()

    def alert(self, message):
        QMessageBox.warning(self, "FatCat Library", message)

    def choose_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, self.t("add"), "", "PDF (*.pdf)")
        if files:
            self.import_paths(files)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            self.import_paths(
                [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            )
            event.acceptProposedAction()

    def collection_dialog(self, row=None):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("edit" if row else "new_collection"))
        layout = QVBoxLayout(dialog)
        name = QLineEdit(row["name"] if row else "")
        name.setPlaceholderText(self.t("name"))
        name.setMaxLength(80)
        color = [
            row["color"] if row else COLORS[len(self.lib.collections()) % len(COLORS)]
        ]

        def edit_color():
            selected = QColorDialog.getColor(QColor(color[0]), dialog, self.t("color"))
            if selected.isValid():
                color[0] = selected.name()
                button.setStyleSheet(f"background:{color[0]};color:#171920;")

        button = QPushButton(self.t("color"))
        button.setStyleSheet(f"background:{color[0]};color:#171920;")
        button.clicked.connect(edit_color)
        layout.addWidget(name)
        layout.addWidget(button)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.t("save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("cancel"))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() and name.text().strip():
            try:
                if row:
                    self.lib.update_collection(row["id"], name.text(), color[0])
                else:
                    self.scope = self.lib.add_collection(name.text(), color[0])
                self.query = ""
                self.build()
            except sqlite3.IntegrityError:
                self.alert(self.t("collection_exists"))

    def new_collection(self):
        self.collection_dialog()

    def collection_menu(self, cid, pos):
        menu = QMenu(self)
        menu.addAction(
            self.t("edit"), lambda: self.collection_dialog(self.lib.collection(cid))
        )
        menu.addAction(self.t("up"), lambda: self.reorder(cid, -1))
        menu.addAction(self.t("down"), lambda: self.reorder(cid, 1))
        menu.addAction(self.t("remove"), lambda: self.remove_collection(cid))
        menu.exec(pos)
        menu.deleteLater()

    def remove_collection(self, cid):
        if self.job:
            self.status.setText(self.t("busy"))
            return
        if (
            QMessageBox.question(self, "FatCat Library", self.t("delete_collection"))
            == QMessageBox.StandardButton.Yes
        ):
            self.undo_log.clear()
            self.lib.delete_collection(cid)
            self.scope = "all"
            self.build()

    def book_menu(self, pos):
        item = self.shelf.itemAt(pos)
        if item is None:
            return
        bid = item.data(Qt.ItemDataRole.UserRole)
        ids = self.selected_ids()
        if bid not in ids:
            ids = [bid]
        if len(ids) > 1 or self.scope == "trash":
            self.group_menu(ids, pos)
            return
        row = self.lib.book(bid)
        menu = QMenu(self)
        menu.addAction(self.t("open"), lambda: self.read(bid))
        menu.addSeparator()
        menu.addAction(self.t("rename"), lambda: self.rename(bid))
        menu.addAction(
            self.t("unfavorite" if row["favorite"] else "favorite"),
            lambda: self.change(bid, favorite=not row["favorite"]),
        )
        move = menu.addMenu(self.t("move"))
        move.addAction(self.t("no_collection"), lambda: self.move(bid, None))
        for c in self.lib.collections():
            move.addAction(
                c["name"].replace("&", "&&"),
                lambda checked=False, cid=c["id"]: self.move(bid, cid),
            )
        state = menu.addMenu(self.t("status"))
        for k in ("pending", "reading", "finished"):
            state.addAction(
                self.t(k), lambda checked=False, s=k: self.change(bid, state=s)
            )
        menu.addAction(self.t("spine"), lambda: self.spine(bid))
        illustrated = self.lib.get("jacket_" + bid, "0") == "1"
        if illustrated:
            menu.addAction(self.t("original"), lambda: self.set_jacket(bid, False))
        menu.addAction(self.t("pick_pose"), lambda: self.pick_pose(bid))
        menu.addAction(self.t("cover"), lambda: self.edit_cover(bid))
        menu.addAction(self.t("reset_cover"), lambda: self.reset_cover(bid))
        menu.addAction(self.t("export"), lambda: self.export_pdf(bid))
        menu.addSeparator()
        menu.addAction(self.t("to_trash"), lambda: self.recycle_books([bid]))
        menu.exec(self.shelf.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def remember_metadata(self, bid, keys=("favorite",)):
        row = self.lib.book(bid)
        self.record("metadata", (bid, {key: row[key] for key in keys}))

    def change(self, bid, **changes):
        self.remember_metadata(bid, changes)
        offset = self.shelf.verticalScrollBar().value()
        self.lib.update(bid, **changes)
        if changes.get("state") == "finished":
            self.mascot_label.react("win")
        if changes.get("favorite"):
            self.mascot_label.react("win")
        self.refresh()
        self.shelf.doItemsLayout()
        self.shelf.verticalScrollBar().setValue(offset)

    def rename(self, bid):
        row = self.lib.book(bid)
        name, ok = QInputDialog.getText(
            self, self.t("rename"), self.t("name"), text=row["title"]
        )
        if ok and name.strip():
            self.change(bid, title=name)

    def spine(self, bid):
        color = QColorDialog.getColor(
            QColor(self.lib.book(bid)["color"]), self, self.t("spine")
        )
        if color.isValid():
            self.change(bid, color=color.name())

    def edit_cover(self, bid):
        path, _ = QFileDialog.getOpenFileName(
            self, self.t("choose_image"), "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not path:
            return
        image = load_image(path)
        if image.isNull():
            self.alert(self.t("failed"))
            return
        dialog = CropDialog(image, self.t, self)
        if dialog.exec():
            if not save_cover(dialog.result_image(), self.lib.cover(bid)):
                self.alert(self.t("failed"))
                return
            self.lib.set("jacket_" + bid, 0)
            self.cache.clear()
            self.refresh()

    def reset_cover(self, bid):
        try:
            self.lib.cover(bid).unlink(missing_ok=True)
            self.lib.set("jacket_" + bid, 0)
        except OSError:
            self.alert(self.t("failed"))
            return
        self.cache.clear()
        self.refresh()

    def export_pdf(self, bid):
        title = self.lib.book(bid)["title"]
        path, _ = QFileDialog.getSaveFileName(
            self, self.t("export"), file_name(title), "PDF (*.pdf)"
        )
        if path:
            try:
                shutil.copyfile(self.lib.path(bid), path)
                self.status.setText(self.t("export_ok"))
            except OSError:
                self.alert(self.t("failed"))

    def read(self, bid):
        if self.reader_open:
            return
        row = self.lib.book(bid)
        if not row:
            return
        if not self.lib.path(bid).is_file():
            self.alert(self.t("file_missing"))
            return
        initial = row["state"]
        position = self.shelf.verticalScrollBar().value()
        self.reader_open = True
        self.sync_motion()
        reader = None
        try:
            from .classic import Classic

            reader = Classic(self.lib, row, self.t, self)
            area = self.screen().availableGeometry()
            reader.resize(
                min(reader.width(), area.width() - 36),
                min(reader.height(), area.height() - 70),
            )
            restore_bounds(reader, self.lib, "reader_bounds")
            self.lib.opened(bid)
            reader.exec()
            if not reader.isFullScreen():
                self.lib.set(
                    "reader_bounds", bytes(reader.saveGeometry().toHex()).decode()
                )
        except ImportError:
            self.alert(self.t("classic_error"))
        except (ValueError, OSError, sqlite3.Error):
            self.alert(self.t("pdf_error"))
        finally:
            if reader is not None:
                reader.deleteLater()
            self.reader_open = False
            self.sync_motion()
            self.mascot_label.activity()
            if initial != "finished" and self.lib.book(bid)["state"] == "finished":
                self.mascot_label.react("win")
                if self.animated:
                    self.mascot_label.say(self.t("finished_joke"))
            self.refresh()
            self.shelf.verticalScrollBar().setValue(position)
            if self.animated and self.shelf.isVisible():
                self.shelf.reveal.start()

    def order_menu(self):
        menu = QMenu(self)
        for option in ("sort_title", "recent", "sort_added", "manual"):
            action = menu.addAction(self.t(option))
            action.setData(option)
        chosen = menu.exec(
            self.order_button.mapToGlobal(self.order_button.rect().topLeft())
        )
        if chosen:
            self.order = chosen.data()
            self.lib.set("order", self.order)
            self.status.setText(self.t("manual_hint") if self.order == "manual" else "")
            self.order_button.setText("⇅  " + self.t(self.order))
            self.refresh()
        menu.deleteLater()

    def toggle_animation(self, checked):
        self.animated = checked
        self.lib.set("animations", int(checked))
        self.shelf.stop_effects()
        self.mascot_label.react("read")
        self.mascot_label.update()

    def settings_menu(self):
        menu = QMenu(self)
        menu.addAction(self.t("folder") + "   Ctrl+Shift+O", self.import_folder)
        menu.addAction(self.t("undo") + "   Ctrl+Z", self.undo).setEnabled(
            bool(self.undo_log)
        )
        menu.addAction(self.t("trash"), self.show_trash)
        menu.addSeparator()
        action = menu.addAction(self.t("animations"))
        action.setCheckable(True)
        action.setChecked(self.animated)
        action.toggled.connect(self.toggle_animation)
        self.presets(menu)
        menu.addAction(self.t("history"), self.history)
        menu.addSeparator()
        menu.addAction(self.t("verify"), lambda: self.start_job("verify"))
        menu.addAction(self.t("export_backup"), self.export_backup)
        menu.addAction(self.t("restore_zip"), self.restore_backup)
        menu.addAction(
            self.t("data_folder"),
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.lib.root))),
        )
        menu.addSeparator()
        menu.addAction(self.t("about"), self.about)
        menu.exec(self.cursor().pos())
        menu.deleteLater()

    def export_backup(self):
        path, _ = QFileDialog.getSaveFileName(
            self, self.t("export_backup"), "FatCat-Library-backup.zip", "ZIP (*.zip)"
        )
        if path:
            self.start_job("export_backup", path)

    def change_accent(self):
        color = QColorDialog.getColor(QColor(self.accent), self, self.t("accent"))
        if color.isValid():
            self.accent = color.name()
            self.lib.set("accent", self.accent)
            self.build()
