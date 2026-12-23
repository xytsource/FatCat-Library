from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QIntValidator, QShortcut
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .extras import FocusMode
from .progress import ReadingProgress
from .reading import file_name, release_title, titled_path


class LocalOnly(QWebEngineUrlRequestInterceptor):
    def __init__(self, path, parent):
        super().__init__(parent)
        self.path = path.resolve()

    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.isLocalFile():
            try:
                allowed = Path(url.toLocalFile()).resolve() == self.path
            except (ValueError, OSError):
                allowed = False
        else:
            allowed = url.scheme() in (
                "chrome-extension",
                "chrome",
                "data",
                "blob",
                "about",
                "qrc",
            )
        if not allowed:
            info.block(True)


class Classic(ReadingProgress, FocusMode, QDialog):
    def __init__(self, library, book, t, parent=None):
        super().__init__(parent)
        self.lib, self.book, self.t = library, book, t
        self.bid = book["id"]
        self.source = titled_path(library, book)
        self.printer = None
        self.setWindowTitle(book["title"])
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1100, 800)
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.setup_focus(layout, bar)
        self.view = QWebEngineView(self)
        self.profile = QWebEngineProfile(self)
        self.guard = LocalOnly(self.source, self.profile)
        self.profile.setUrlRequestInterceptor(self.guard)
        self.profile.downloadRequested.connect(self.save_as)
        self.page = QWebEnginePage(self.profile, self.view)
        self.view.setPage(self.page)
        settings = self.page.settings()
        for key in ("PluginsEnabled", "PdfViewerEnabled"):
            settings.setAttribute(getattr(QWebEngineSettings.WebAttribute, key), True)
        for key in (
            "JavascriptCanOpenWindows",
            "LocalContentCanAccessRemoteUrls",
            "AllowRunningInsecureContent",
            "FullScreenSupportEnabled",
        ):
            settings.setAttribute(getattr(QWebEngineSettings.WebAttribute, key), False)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.view.printRequested.connect(self.print_document)
        self.view.printFinished.connect(self.print_done)
        self.view.loadFinished.connect(self.loaded)
        self.view.renderProcessTerminated.connect(lambda *_: self.loaded(False))
        self.search = QLineEdit()
        self.search.setPlaceholderText(t("find"))
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(240)
        self.search.textChanged.connect(lambda text: self.view.findText(text))
        self.search.returnPressed.connect(
            lambda: self.view.findText(self.search.text())
        )
        self.search.setVisible(False)
        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setStyleSheet("color:#9995af;font-size:12px;")
        for key, slot in (
            ("back", self.close),
            ("find_button", self.find),
            ("save_page", self.remember),
            ("bookmarks", self.marks),
        ):
            button = QPushButton(t(key))
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            bar.addWidget(button)
            if key == "find_button":
                bar.addWidget(self.search)
                bar.addStretch()
        layout.addWidget(self.view, 1)
        layout.addWidget(self.info)
        self.page.findTextFinished.connect(self.matches)
        for key, slot in (
            ("Ctrl+F", self.find),
            ("Ctrl+P", self.print_document),
            ("Ctrl+D", self.remember),
        ):
            QShortcut(key, self, activated=slot)
        self.jump = None
        self.setup_progress()
        self.open_at(book["page"])
        if (
            getattr(parent, "animated", False)
            and QGuiApplication.platformName() == "windows"
        ):
            self.fade = QPropertyAnimation(self, b"windowOpacity", self)
            self.fade.setDuration(155)
            self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.fade.setStartValue(0.35)
            self.fade.setEndValue(1.0)
            self.fade.start()

    def find(self):
        if self.isFullScreen():
            self.fullscreen()
        self.search.show()
        self.search.setFocus()
        self.search.selectAll()

    def matches(self, result):
        self.schedule_position()
        if self.search.text():
            self.info.setText(f"{result.activeMatch()} / {result.numberOfMatches()}")
        else:
            self.saved_label()

    def saved_label(self):
        self.info.setText(
            self.t("saved_position").format(self.lib.book(self.bid)["page"] + 1)
        )

    def loaded(self, success):
        if success:
            self.watch_reader()
            if self.jump is not None:
                self.save_position(self.jump)
                self.jump = None
            if self.book["pages"] == 1:
                self.lib.update(self.bid, state="finished")
            elif self.lib.book(self.bid)["state"] == "pending":
                self.lib.update(self.bid, state="reading")
            self.saved_label()
        else:
            self.jump = None
            self.info.setText(self.t("classic_error"))

    def open_at(self, position):
        url = QUrl.fromLocalFile(str(self.source))
        url.setFragment(f"page={position + 1}")
        self.poll.stop()
        if not self.view.url().isEmpty():
            self.jump = position
            url.setQuery(f"position={position + 1}")
        if url == self.view.url():
            self.view.reload()
        else:
            self.view.setUrl(url)

    def remember(self):
        self.poll.stop()
        current = self.visible_page()
        if current is None:
            current = self.lib.book(self.bid)["page"]
        dialog = QDialog(self)
        dialog.setWindowTitle(self.t("save_page"))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        label = QLabel(self.t("current_page"))
        layout.addWidget(label)
        row = QHBoxLayout()
        field = QLineEdit(str(current + 1))
        field.setObjectName("pageNumber")
        label.setBuddy(field)
        total = self.book["pages"]
        field.setValidator(QIntValidator(1, total, field))
        field.setMaxLength(len(str(total)))
        field.setAlignment(Qt.AlignmentFlag.AlignCenter)
        field.setMinimumWidth(96)
        row.addWidget(field)
        row.addWidget(QLabel(f" / {total}"))
        layout.addLayout(row)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        save = buttons.button(QDialogButtonBox.StandardButton.Save)
        save.setText(self.t("save"))
        save.setObjectName("primary")
        save.setDefault(True)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("cancel"))
        field.textChanged.connect(
            lambda text: save.setEnabled(
                field.hasAcceptableInput() and text.isdecimal()
            )
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        field.selectAll()
        field.setFocus()
        if dialog.exec() and save.isEnabled():
            self.store_page(int(field.text()) - 1)
        dialog.deleteLater()

    def store_page(self, position):
        if not 0 <= position < self.book["pages"]:
            return
        self.poll.stop()
        self.observed = self.visible_page()
        if self.observed is None:
            self.observed = self.lib.book(self.bid)["page"]
        if position not in self.lib.bookmarks(self.bid):
            self.lib.toggle_bookmark(self.bid, position)
        self.lib.update(
            self.bid,
            page=position,
            state="finished" if position + 1 == self.book["pages"] else "reading",
        )
        self.saved_label()

    def marks(self):
        menu = QMenu(self)
        for pos in self.lib.bookmarks(self.bid):
            entry = menu.addMenu(f"{self.t('page')} {pos + 1}")
            entry.addAction(
                self.t("open"), lambda checked=False, index=pos: self.open_at(index)
            )
            entry.addAction(
                self.t("remove_bookmark"),
                lambda checked=False, index=pos: self.lib.toggle_bookmark(
                    self.bid, index
                ),
            )
        if not menu.actions():
            menu.addAction(self.t("save_page"), self.remember)
        menu.exec(self.cursor().pos())
        menu.deleteLater()

    def print_document(self):
        if self.printer is not None:
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if QPrintDialog(printer, self).exec():
            self.printer = printer
            self.view.print(printer)

    def print_done(self, ok):
        self.printer = None
        if not ok:
            QMessageBox.warning(self, "FatCat Library", self.t("failed"))

    def save_as(self, request):
        name, _ = QFileDialog.getSaveFileName(
            self, self.t("export"), file_name(self.book["title"]), "PDF (*.pdf)"
        )
        if not name or Path(name).resolve().is_relative_to(self.lib.root):
            request.cancel()
            return
        request.setDownloadDirectory(str(Path(name).parent))
        request.setDownloadFileName(Path(name).name)
        request.accept()

    def done(self, result):
        if self.printer is not None:
            return
        if self.poll.isActive():
            self.poll.stop()
            self.save_position(self.visible_page())
        self.view.stop()
        release_title(self.lib, self.bid)
        super().done(result)
