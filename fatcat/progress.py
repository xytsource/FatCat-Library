import sqlite3
from functools import lru_cache
from itertools import groupby

from PySide6.QtCore import QEvent, QRect, Qt, QTimer
from PySide6.QtGui import QFont, QImage, QPainter

GRAY = QImage.Format.Format_Grayscale8


def spans(flags):
    start = 0
    for flag, items in groupby(flags):
        end = start + sum(1 for _ in items)
        if flag:
            yield start, end
        start = end


def rows(img):
    return [bytes(img.constScanLine(i)[: img.width()]) for i in range(img.height())]


def glyph(img):
    data = rows(img)
    bounds = list(spans(max(line) > 122 for line in data))
    if len(bounds) != 1:
        return None
    y, end = bounds[0]
    norm = img.copy(0, y, img.width(), end - y).scaled(
        8,
        12,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return bytes(norm.constBits())


@lru_cache(maxsize=6)
def alphabet(px):
    out = set()
    for family in ("Arial", "Roboto", "Segoe UI", "DejaVu Sans"):
        font = QFont(family)
        font.setPixelSize(px)
        for digit in "0123456789":
            im = QImage(px * 2, px * 2, GRAY)
            im.fill(32)
            p = QPainter(im)
            p.setFont(font)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(im.rect(), Qt.AlignmentFlag.AlignCenter, digit)
            p.end()
            for a, b in spans(max(col) > 122 for col in zip(*rows(im))):
                sample = glyph(im.copy(a, 0, b - a, im.height()))
                if sample:
                    out.add((digit, sample))
    return tuple(out)


@lru_cache(maxsize=256)
def classify(sample, px):
    scores = {}
    for digit, ref in alphabet(px - 1) + alphabet(px) + alphabet(px + 1):
        dist = sum(abs(x - y) for x, y in zip(sample, ref)) / 96
        scores[digit] = min(dist, scores.get(digit, 256))
    order = sorted(scores, key=scores.get)
    if (
        len(order) != 10
        or scores[order[0]] > 54
        or scores[order[1]] - scores[order[0]] < 4
    ):
        return ""
    return order[0]


def page_index(bar, total, scale):
    img = bar.convertToFormat(GRAY)
    d = scale
    if not 0.75 <= d <= 5 or img.height() < round(19 * d) or total < 2:
        return None
    lines = rows(img)
    for x, right in spans(v < 48 for v in lines[round(2 * d)]):
        if x < 2 or not 21 * d <= right - x <= 88 * d or right + 10 * d >= img.width():
            continue
        if not all(53 <= lines[round(2 * d)][pos] <= 70 for pos in (x - 2, right + 2)):
            continue
        slash = [line[right + round(3 * d) : right + round(11 * d)] for line in lines]
        if not 6 * d <= sum(max(line) > 122 for line in slash) <= 13 * d:
            continue
        digits = []
        for a, b in spans(
            max(col) > 122 for col in zip(*(line[x:right] for line in lines))
        ):
            if not 2 * d <= b - a <= 8 * d:
                return None
            sample = glyph(img.copy(x + a, 0, b - a, img.height()))
            digit = classify(sample, round(13 * d)) if sample else ""
            if not digit:
                return None
            digits.append(digit)
        if digits and digits[0] != "0" and len(digits) <= len(str(total)):
            n = int("".join(digits))
            if 1 <= n <= total:
                return n - 1
    return None


def toolbar_rect(width):
    return QRect(max(0, width // 2 - 245), 18, min(width, 290), 20)


class ReadingProgress:
    def setup_progress(self):
        self.observed = self.book["page"]
        self.sample = None
        self.attempts = 0
        self.poll = QTimer(self)
        self.poll.setSingleShot(True)
        self.poll.timeout.connect(self.check_position)
        self.view.installEventFilter(self)
        self.view.loadStarted.connect(self.poll.stop)

    def watch_reader(self):
        proxy = self.view.focusProxy()
        if proxy is not None:
            proxy.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in (
            QEvent.Type.Wheel,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.KeyRelease,
            QEvent.Type.TouchEnd,
            QEvent.Type.Scroll,
        ):
            self.schedule_position()
        return super().eventFilter(watched, event)

    def schedule_position(self):
        if self.book["pages"] > 1 and self.isVisible():
            self.sample = None
            self.attempts = 5
            self.poll.start(245)

    def visible_page(self):
        if not self.view.isVisible() or self.isMinimized() or self.page.isLoading():
            return None
        crop = self.view.grab(toolbar_rect(self.view.width()))
        return page_index(crop.toImage(), self.book["pages"], crop.devicePixelRatio())

    def check_position(self):
        index = self.visible_page()
        self.attempts -= 1
        if index is not None and index == self.sample and index != self.observed:
            self.save_position(index)
        elif self.attempts > 0:
            self.sample = index
            self.poll.start(195)

    def save_position(self, index):
        if index is None or index == self.observed:
            return
        try:
            current = self.lib.book(self.bid)
            if current["page"] != index:
                state = (
                    "finished"
                    if index + 1 == self.book["pages"] or current["state"] == "finished"
                    else "reading"
                )
                self.lib.update(self.bid, page=index, state=state)
            self.observed = index
        except sqlite3.Error:
            self.info.setText(self.t("failed"))
            return
        if not self.search.text():
            self.saved_label()
