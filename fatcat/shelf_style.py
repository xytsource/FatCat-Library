from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from .icons import star
from .theme import palette

PROGRESS_ROLE = int(Qt.ItemDataRole.UserRole) + 1


class ShelfDelegate(QStyledItemDelegate):
    def __init__(self, window, parent):
        super().__init__(parent)
        self.window = window

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if self.window.view == "list" and self.parent().lazy_rows and index.isValid():
            option.icon = self.window.cover_icon(self.parent().lazy_rows[index.row()])
            option.features |= option.ViewItemFeature.HasDecoration
            option.decorationSize = QSize(44, 66)

    def sizeHint(self, option, index):
        if self.window.view == "grid":
            w = self.parent().book_width
            return QSize(w + 14, round(w * 1.5) + 73)
        return QSize(option.rect.width(), 78)

    def paint(self, painter, option, index):
        painter.save()
        visibility = self.parent().visibility
        if visibility < 1:
            lag = (index.row() % 6) * 0.036
            visibility = max(0, (visibility - lag) / (1 - lag))
            painter.setOpacity(0.42 + 0.58 * visibility)
            painter.translate(0, round(5 * (1 - visibility)))
        if self.window.view != "grid":
            super().paint(painter, option, index)
            painter.restore()
            return
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        p = palette(self.window.light, self.window.accent)
        width = self.parent().book_width
        height = round(width * 1.5)
        x = option.rect.x() + 9
        hover = index.row() == self.parent().hovered
        y = option.rect.y() + 7 - (self.parent().lift if hover else 0)
        book = QRect(x, y, width, height)
        painter.setPen(Qt.PenStyle.NoPen)
        for pad in (2, 4, 6, 8):
            painter.setBrush(QColor(0, 0, 0, 19 if hover else 11))
            painter.drawRoundedRect(book.adjusted(-pad // 2, 2, pad // 2, pad), 6, 6)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.setPen(QPen(QColor(p["accent"]), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(book.adjusted(-2, -2, 2, 2), 7, 7)
        rows = self.parent().lazy_rows
        decoration = (
            self.window.cover_icon(rows[index.row()])
            if rows
            else index.data(Qt.ItemDataRole.DecorationRole)
        )
        if decoration:
            painter.setRenderHint(painter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(book, decoration.pixmap(256, 384))
        groove = QLinearGradient(x, y, x + width * 0.13, y)
        for point, tone in (
            (0, "#30000000"),
            (0.2, "#47ffffff"),
            (0.45, "#50000000"),
            (0.60, "#24ffffff"),
            (1, "#00ffffff"),
        ):
            groove.setColorAt(point, QColor(tone))
        painter.fillRect(book, groove)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(book, QColor(110, 90, 195, 32))
        if index.data(PROGRESS_ROLE + 2):
            path = QPainterPath()
            path.moveTo(x + 13, y)
            for dx, dy in ((31, 0), (31, 29), (22, 23), (13, 29)):
                path.lineTo(x + dx, y + dy)
            path.closeSubpath()
            painter.fillPath(path, QColor("#339e83"))
            painter.setPen(QColor("#ffffff"))
            painter.drawLine(x + 17, y + 12, x + 21, y + 16)
            painter.drawLine(x + 21, y + 16, x + 27, y + 8)
        favorite = index.data(PROGRESS_ROLE + 1)
        if hover or favorite:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#df191925"))
            painter.drawEllipse(x + width - 29, y + 5, 24, 24)
            painter.save()
            painter.translate(x + width - 24, y + 10)
            if index.row() == self.parent().pulse_row:
                scale = self.parent().pulse.currentValue()
                painter.translate(7, 7)
                painter.scale(scale, scale)
                painter.translate(-7, -7)
            painter.fillPath(
                star(7, 7, 8.5), QColor("#ffd36b" if favorite else "#ffffff")
            )
            painter.restore()
        painter.setPen(QColor(p["text"]))
        font = QFont("Segoe UI")
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        metrics = painter.fontMetrics()
        first = text
        second = ""
        if metrics.horizontalAdvance(text) > width:
            words = text.split()
            first = ""
            for word in words:
                candidate = (first + " " + word).strip()
                if first and metrics.horizontalAdvance(candidate) > width:
                    break
                first = candidate
            if not first or metrics.horizontalAdvance(first) > width:
                first = metrics.elidedText(text, Qt.TextElideMode.ElideRight, width)
            else:
                second = metrics.elidedText(
                    text[len(first) :].strip(), Qt.TextElideMode.ElideRight, width
                )
        painter.drawText(
            QRect(x, y + height + 5, width, 20),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            first,
        )
        if second:
            painter.drawText(
                QRect(x, y + height + 23, width, 20),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                second,
            )
        offset = 18 if second else 0
        progress = index.data(PROGRESS_ROLE)
        if progress is not None:
            value = round(progress * 100)
            bar_width = max(24, width - 39)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(p["line"]))
            painter.drawRoundedRect(
                QRectF(x, y + height + 35 + offset, bar_width, 5), 2.5, 2.5
            )
            painter.setBrush(QColor(p["accent"]))
            painter.drawRoundedRect(
                QRectF(x, y + height + 35 + offset, bar_width * progress, 5), 2.5, 2.5
            )
            painter.setPen(QColor(p["muted"]))
            font.setPixelSize(11)
            font.setWeight(QFont.Weight.Normal)
            painter.setFont(font)
            painter.drawText(
                QRect(x + bar_width + 5, y + height + 29 + offset, 34, 17),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{value}%",
            )
        painter.restore()
