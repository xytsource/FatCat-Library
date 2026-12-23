from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def star(x, y, r):
    path = QPainterPath()
    for i in range(10):
        radius = r if i % 2 == 0 else r * 0.49
        point = QPointF(x + radius * sin(i * pi / 5), y - radius * cos(i * pi / 5))
        if i:
            path.lineTo(point)
        else:
            path.moveTo(point)
    path.closeSubpath()
    return path


def icon(name, color):
    pix = QPixmap(48, 48)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2, 2)
    c = QColor(color)
    p.setPen(
        QPen(
            c,
            1.65,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
    if name == "all":
        for x in (4, 9):
            p.drawRoundedRect(QRectF(x, 5, 4, 15), 1, 1)
        p.save()
        p.translate(14, 5)
        p.rotate(-13)
        p.drawRoundedRect(QRectF(0, 0, 4, 15), 1, 1)
        p.restore()
    elif name == "trash":
        p.drawLine(4, 6, 20, 6)
        p.drawLine(9, 3, 15, 3)
        p.drawRoundedRect(QRectF(6, 6, 12, 15), 2, 2)
        for x in (10, 14):
            p.drawLine(x, 10, x, 17)
    elif name == "favorites":
        p.drawPath(star(12, 12, 10))
    elif name == "reading":
        path = QPainterPath(QPointF(12, 6))
        path.cubicTo(9, 4, 6, 4, 3, 5)
        path.lineTo(3, 18)
        path.cubicTo(6, 17, 9, 17, 12, 20)
        path.cubicTo(15, 17, 18, 17, 21, 18)
        path.lineTo(21, 5)
        path.cubicTo(18, 4, 15, 4, 12, 6)
        p.drawPath(path)
        p.drawLine(12, 6, 12, 20)
    elif name in ("finished", "pending"):
        p.drawEllipse(QRectF(3.5, 3.5, 17, 17))
        if name == "finished":
            p.drawLine(7, 12, 10.5, 15.5)
            p.drawLine(10.5, 15.5, 17, 8)
    elif name == "grid":
        p.setBrush(c)
        p.setPen(Qt.PenStyle.NoPen)
        for x in (4, 13):
            for y in (4, 13):
                p.drawRoundedRect(QRectF(x, y, 7, 7), 1.5, 1.5)
    elif name == "list":
        for y in (6, 12, 18):
            p.drawLine(5, y, 19, y)
    elif name == "search":
        p.drawEllipse(QRectF(3, 3, 13, 13))
        p.drawLine(14, 14, 20, 20)
    elif name == "dot":
        p.setBrush(c)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(5, 5, 14, 14))
    elif name == "theme":
        p.drawEllipse(QRectF(8, 8, 8, 8))
        for a in range(0, 360, 45):
            p.save()
            p.translate(12, 12)
            p.rotate(a)
            p.drawLine(0, 7, 0, 10)
            p.restore()
    elif name == "min":
        p.drawLine(6, 12, 18, 12)
    elif name == "max":
        p.drawRect(QRectF(6, 6, 12, 12))
    elif name == "restore":
        p.drawRect(QRectF(5, 8, 11, 11))
        p.drawLine(8, 5, 19, 5)
        p.drawLine(19, 5, 19, 16)
    elif name == "close":
        p.drawLine(6, 6, 18, 18)
        p.drawLine(18, 6, 6, 18)
    p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)
