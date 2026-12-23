from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .icons import icon


class TitleBar(QFrame):
    def __init__(self, window, mascot, colors):
        super().__init__()
        self.owner = window
        self.colors = colors
        self.setObjectName("titlebar")
        self.setFixedHeight(39)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 0, 0, 0)
        layout.setSpacing(7)
        logo = QLabel()
        logo.setPixmap(mascot.pixmap(QSize(26, 26), window.devicePixelRatioF()))
        name = QLabel("FatCat Library")
        name.setStyleSheet("font-size:15px;font-weight:700;")
        for label in (logo, name):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(label)
        layout.addStretch()
        for k, callback, tip in (
            ("min", window.showMinimized, "minimize"),
            ("max", self.toggle, "maximize"),
            ("close", window.close, "close"),
        ):
            b = QPushButton()
            b.setObjectName("danger" if k == "close" else "window")
            b.setFixedSize(42, 34)
            b.setIcon(icon(k, colors["text"]))
            b.setIconSize(QSize(16, 16))
            b.setToolTip(window.t(tip))
            b.clicked.connect(callback)
            layout.addWidget(b)
            if k == "max":
                self.max_button = b
        self.update_state()

    def toggle(self):
        if self.owner.isMaximized():
            self.owner.showNormal()
        else:
            self.owner.showMaximized()
        self.update_state()

    def update_state(self):
        self.max_button.setIcon(
            icon("restore" if self.owner.isMaximized() else "max", self.colors["text"])
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.owner.windowHandle()
            if handle:
                handle.startSystemMove()
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()


class ResizeFrame:
    def edge_at(self, point):
        if self.isMaximized() or self.isFullScreen():
            return None
        border = 7
        edges = Qt.Edge(0)
        if point.x() < border:
            edges |= Qt.Edge.LeftEdge
        elif point.x() >= self.width() - border:
            edges |= Qt.Edge.RightEdge
        if point.y() < border:
            edges |= Qt.Edge.TopEdge
        elif point.y() >= self.height() - border:
            edges |= Qt.Edge.BottomEdge
        return edges if edges else None

    def eventFilter(self, watched, event):
        if (
            event.type() in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress)
            and isinstance(watched, QWidget)
            and QWidget.window(watched) == self
        ):
            if watched is not self.mascot_label:
                self.mascot_label.activity()
            point = self.mapFromGlobal(event.globalPosition().toPoint())
            edges = self.edge_at(point)
            if edges:
                if (
                    event.type() == QEvent.Type.MouseButtonPress
                    and event.button() == Qt.MouseButton.LeftButton
                ):
                    handle = self.windowHandle()
                    if handle and handle.startSystemResize(edges):
                        return True
                if event.type() == QEvent.Type.MouseMove:
                    horizontal = edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge)
                    vertical = edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge)
                    if horizontal and vertical:
                        shape = (
                            Qt.CursorShape.SizeFDiagCursor
                            if edges
                            in (
                                Qt.Edge.LeftEdge | Qt.Edge.TopEdge,
                                Qt.Edge.RightEdge | Qt.Edge.BottomEdge,
                            )
                            else Qt.CursorShape.SizeBDiagCursor
                        )
                    else:
                        shape = (
                            Qt.CursorShape.SizeHorCursor
                            if horizontal
                            else Qt.CursorShape.SizeVerCursor
                        )
                    self.setCursor(shape)
            elif event.type() == QEvent.Type.MouseMove:
                self.unsetCursor()
        return super().eventFilter(watched, event)
