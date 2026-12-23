from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtPdf import QPdfDocument


def open_pdf(path, parent=None):
    doc = QPdfDocument(parent)
    doc.load(str(path))
    if doc.status() != QPdfDocument.Status.Ready or doc.pageCount() < 1:
        doc.close()
        return None
    return doc


def white_paper(image):
    if image.isNull() or not image.hasAlphaChannel():
        return image
    paper = QImage(image.size(), QImage.Format.Format_RGB32)
    paper.fill(Qt.GlobalColor.white)
    painter = QPainter(paper)
    painter.drawImage(0, 0, image)
    painter.end()
    return paper


def render(doc, page, width=700):
    size = doc.pagePointSize(page)
    if size.width() <= 0 or size.height() <= 0:
        return QImage()
    width = max(1, min(int(width), 2400))
    height = max(1, round(width * size.height() / size.width()))
    if height > 3600:
        width = max(1, round(width * 3600 / height))
        height = 3600
    image = doc.render(page, QSize(width, height))
    return white_paper(image)


def first_cover(path):
    doc = open_pdf(path)
    if doc is None:
        return QImage()
    try:
        return render(doc, 0, 720)
    finally:
        doc.close()
