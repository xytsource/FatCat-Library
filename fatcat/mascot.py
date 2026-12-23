from functools import lru_cache
from math import cos, pi, sin
from time import monotonic

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap, QPolygon, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from .banter import ACTIONS, JOKES

INK = "#18172c"
FUR = "#8d8298"
SHADE = "#57485f"
LIGHT = "#c4b9c5"
WHITE = "#fff9ef"
PINK = "#e89289"
CREAM = "#f4d9bd"
GOLD = "#ffd36b"
LILAC = "#bea6ff"
PURPLE = "#7054bb"


class Pixels:
    def __init__(self, w, h):
        self.image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        self.image.fill(Qt.GlobalColor.transparent)
        self.p = QPainter(self.image)
        self.p.setPen(Qt.PenStyle.NoPen)

    def box(self, x, y, w, h, c):
        self.p.fillRect(x, y, w, h, QColor(c))

    def poly(self, points, c):
        self.p.setBrush(QColor(c))
        self.p.drawPolygon(QPolygon([QPoint(round(x), round(y)) for x, y in points]))

    def oval(self, x, y, w, h, c):
        self.p.setBrush(QColor(c))
        self.p.drawEllipse(x, y, w, h)

    def star(self, x, y, c, r=3):
        self.box(x - r, y, 2 * r + 1, 1, c)
        self.box(x, y - r, 1, 2 * r + 1, c)
        if r >= 3:
            self.box(x - 1, y - 1, 3, 3, c)
            self.box(x, y, 1, 1, WHITE)

    def finish(self):
        self.p.end()
        return self.image


def face(g, f, action):
    for d in (-1, 1):
        g.p.save()
        g.p.scale(d, 1)
        tip = 15 + (3 if d == 1 and f % 96 in (22, 23, 24, 25) else 0)
        g.poly([(4, -9), (tip - 1, -19), (tip + 1, -18), (18, -1)], INK)
        g.poly([(6, -9), (tip, -17), (16, -3)], FUR)
        g.poly([(9, -8), (tip, -14), (15, -5)], PINK)
        g.p.restore()
    g.oval(-20, -12, 40, 29, INK)
    g.oval(-19, -11, 38, 27, FUR)
    g.oval(-18, -10, 35, 23, LIGHT)
    g.oval(-19, 0, 38, 16, CREAM)
    g.oval(-16, -1, 33, 14, WHITE)
    for x in (-6, -1, 4):
        g.poly([(x, -10), (x + 4, -10), (x + 2, -5 if x != -1 else -4)], SHADE)
    closed = (
        action == "sleep"
        or f % 96 in (40, 41, 42)
        or (action in ("yawn", "stretch", "laugh") and 5 < f < 37)
    )
    for d in (-1, 1):
        g.p.save()
        g.p.scale(d, 1)
        for y in (-4, -1):
            g.poly([(18, y), (13, y + 1), (19, y + 2)], SHADE)
        if closed:
            g.box(4, 1, 9, 1, INK)
            g.box(6, 2, 5, 1, INK)
        else:
            g.oval(3, -5, 11, 10, INK)
            g.oval(4, -4, 9, 8, GOLD)
            gaze = (
                2
                if action in ("fire", "escape", "flutter", "tuna", "right")
                else -2
                if action == "left"
                else round(1.5 * sin(f * 0.16))
            )
            g.box(8 + d * gaze, -2, 2, 5, INK)
            g.box(3, -6, 11, 5, LIGHT)
            g.box(2, -2, 12, 2, INK)
            g.box(3, -1, 4, 2, INK)
            g.box(13, -3, 2, 2, INK)
            if d == 1:
                g.box(6, -6, 6, 1, INK)
                g.box(11, -5, 2, 1, INK)
        for y in (4, 7):
            g.poly(
                [(13, y), (25, y + (y - 5)), (25, y + (y - 5) + 1), (13, y + 1)], INK
            )
        g.p.restore()
    g.poly([(-3, 2), (3, 2), (0, 6)], INK)
    g.box(-1, 2, 3, 2, "#c07376")
    if (action == "laugh" and f < 37) or action == "yawn" and 4 < f < 36:
        h = (
            round(5 + 3 * sin(f * 0.8))
            if action == "laugh"
            else round(9 * sin(pi * (f - 4) / 32))
        )
        g.oval(-5, 5, 11, 3 + h, INK)
        g.oval(-3, 6 + h // 2, 7, 2 + h // 2, PINK)
    else:
        g.box(-1, 5, 2, 2, INK)
        g.box(-3, 7, 3, 1, INK)
        g.box(-7, 8, 5, 1, INK)
        g.box(-8, 6, 2, 2, INK)
        g.box(1, 6, 7, 2, INK)
        g.box(7, 5, 3, 1, INK)
        g.box(9, 3, 1, 3, INK)


def portrait():
    g = Pixels(52, 52)
    g.p.translate(26, 25)
    g.p.rotate(-10)
    g.p.scale(1.10, 1.10)
    face(g, 0, "read")
    return g.finish()


def cat_icon():
    icon = QIcon()
    image = portrait()
    for size in (16, 20, 24, 26, 32, 40, 48, 64, 128, 256):
        mode = (
            Qt.TransformationMode.SmoothTransformation
            if size < 52
            else Qt.TransformationMode.FastTransformation
        )
        icon.addPixmap(
            QPixmap.fromImage(
                image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, mode)
            )
        )
    return icon


def book(g, turn):
    for d in (-1, 1):
        g.p.save()
        g.p.scale(d, 1)
        g.poly([(0, 47), (20, 43), (25, 65), (0, 70)], INK)
        g.poly([(0, 48), (19, 45), (23, 64), (0, 68)], PURPLE)
        g.poly([(0, 48), (18, 45), (22, 63), (0, 67)], LILAC)
        g.poly([(0, 48), (17, 45), (20, 62), (0, 66)], "#bcb2c9")
        g.poly([(0, 48), (17, 45), (20, 60), (0, 64)], WHITE)
        for i in range(4):
            y = 51 + 3 * i
            g.poly(
                [(3, y), (14 + i % 2, y - 2), (14 + i % 2, y - 1), (3, y + 1)],
                "#c5bed1",
            )
        g.p.restore()
    g.box(-1, 48, 2, 17, "#c2acc9")
    g.poly([(-13, 61), (-10, 61), (-11, 68), (-12, 66), (-14, 69)], PINK)
    if turn is None or turn in (0, 1):
        return
    g.p.save()
    g.p.setClipRegion(
        QRegion(
            QPolygon(
                [
                    QPoint(x, y)
                    for x, y in [
                        (-19, 59),
                        (-17, 45),
                        (0, 48),
                        (17, 45),
                        (19, 59),
                        (0, 63),
                    ]
                ]
            )
        )
    )
    lift = sin(pi * turn)
    g.p.setOpacity(min(1.0, lift * 3))
    width = cos(pi * turn)

    def edge(u):
        bend = lift * u * (1 - u) * 19
        return (17 * width * u + bend, 48 - 3 * u - 4 * lift * u), (
            19 * width * u + bend,
            64 - 4 * u - 4 * lift * u,
        )

    def leaf(start, stop, color, offset=0):
        steps = [edge(start + (stop - start) * i / 12) for i in range(13)]
        points = [a for a, b in steps] + [b for a, b in reversed(steps)]
        g.poly([(x + offset, y) for x, y in points], color)

    leaf(0, 1, "#a499bc", -2)
    leaf(0, 1, "#e0d7fa")
    leaf(0.21, 1, "#fff2c9")
    leaf(0.77, 1, "#fffbee")
    leaf(0.93, 1, "#d7bc95")
    g.p.restore()


def scene(frame, action, accent):
    if action == "read":
        frame %= 96
    elif action == "sleep":
        frame %= 48
    return QImage(_render(frame, action, accent))


def getaway(f):
    if f < 9:
        return -round(4 * sin(pi * f / 9))
    if f < 30:
        return round(66 * ((f - 9) / 21) ** 2)
    if f < 47:
        return 66 + round(2 * sin(f * 0.6))
    if f < 62:
        return round(66 * cos(pi * (f - 47) / 30))
    return -round(6 * sin(pi * (f - 62) / 12)) if f < 74 else 0


def mischief(g, f, action):
    if action == "escape":
        if 12 < f < 39:
            for i in range(3):
                g.box(2 + i * 4, 39 + 6 * i, 6 + (f + i) % 5, 1, WHITE)
        if 30 <= f < 47:
            g.box(70, 9, 10, 9, INK)
            g.box(72, 8, 6, 2, LIGHT)
            for x in (70, 78):
                g.box(x, 10, 2, 7, LIGHT)
            g.box(66, 14, 18, 14, INK)
            g.box(68, 16, 14, 10, GOLD)
            g.oval(72, 17, 6, 5, INK)
            g.box(74, 21, 2, 4, INK)
            g.box(63, 11, 3, 7, GOLD)
            g.box(63, 20, 3, 2, GOLD)
        if 59 < f < 72:
            for d in (-1, 1):
                g.star(43 + d * 32, 17 + round(6 * sin(0.62 * f)), GOLD)
    elif action == "shuffle":
        for i in range(6):
            t = (f - 4 * i) / 36
            if not 0 < t < 1:
                continue
            x = round(41 + (1 if i % 2 else -1) * 35 * sin(2 * pi * t))
            y = round(51 - (38 + (i % 3) * 4) * sin(pi * t))
            g.p.save()
            g.p.translate(x, y)
            g.p.rotate(round(t * 12) * 30)
            g.box(-5, -7, 11, 14, INK)
            g.box(-4, -6, 9, 12, WHITE)
            g.box(-4, -6, 9, 3, "#e05f50")
            for h in (-1, 1, 3):
                g.box(-3, h, 6, 1, LIGHT)
            g.p.restore()
    elif action == "fire":
        g.p.translate(-7, -31)
        if 5 <= f < 60:
            g.box(73, 37, 2, 13, "#deb383")
            g.box(72, 35, 4, 4, "#bc514b")
        if 13 <= f < 43:
            for k in range(6):
                h = round((7 + 4 * sin(f * 0.7 + k)) * min(1, (f - 12) / 5))
                g.box(71 + k, 37 - h, 1, h, "#ff773c")
            g.oval(72, 31, 4, 6, GOLD)
            g.box(73, 34, 2, 3, WHITE)
        if 43 <= f < 65:
            for i in range(3):
                t = f - 43 - i * 4
                if 0 <= t < 14:
                    g.oval(
                        71 + round(3 * sin(0.6 * t)),
                        32 - 2 * t,
                        4 + t // 4,
                        4 + t // 4,
                        LIGHT,
                    )


def library_stack(g, extra):
    for i in range(3 + extra):
        g.p.save()
        g.p.translate(3 + i % 2 * 2, 80 - i * 11)
        g.box(0, 0, 31, 13, INK)
        g.box(1, 1, 29, 11, PURPLE)
        g.box(1, 1, 29, 2, LILAC)
        g.box(2, 10, 27, 2, "#432d62")
        g.box(16, 3, 14, 7, CREAM)
        g.box(18, 7, 12, 1, "#b88869")
        g.box(4, 1, 2, 10, GOLD)
        g.box(12, 1, 1, 10, GOLD)
        g.p.restore()


def hind_paw(g, x, y, angle):
    g.p.save()
    g.p.translate(x, y)
    g.p.rotate(angle)
    g.oval(-11, -13, 22, 25, INK)
    g.oval(-10, -12, 20, 23, CREAM)
    g.oval(-9, -12, 18, 19, WHITE)
    for dx, dy in ((-6, -6), (0, -9), (6, -6)):
        g.oval(dx - 2, dy - 2, 4, 5, PINK)
    g.oval(-5, -3, 11, 11, "#b3676c")
    g.oval(-4, -3, 9, 10, PINK)
    g.p.restore()


def arm(g, x, y, stretch):
    g.p.save()
    g.p.translate(x, y)
    g.p.rotate(-stretch)
    g.oval(-23, -7, 34, 17, INK)
    g.oval(-23, -6, 33, 15, FUR)
    g.oval(-22, -6, 30, 12, LIGHT)
    for i in range(3):
        x = -12 + 5 * i
        g.poly([(x, -6), (x + 3, -6), (x - 1, 4), (x - 3, 6)], SHADE)
    g.oval(1, -4, 16, 13, INK)
    g.oval(2, -3, 14, 11, CREAM)
    g.oval(2, -3, 13, 8, WHITE)
    for i in (7, 11):
        g.box(i, 5, 1, 3, SHADE)
    g.p.restore()


def resting_book(g):
    g.poly(
        [
            (-22, 2),
            (-18, -6),
            (-2, -12),
            (18, -9),
            (23, 3),
            (21, 6),
            (3, 5),
            (-14, 12),
            (-19, 10),
        ],
        INK,
    )
    g.poly(
        [(-20, 2), (-17, -4), (-2, -9), (17, -7), (21, 4), (3, 3), (-14, 10), (-18, 9)],
        CREAM,
    )
    g.poly([(-19, -4), (-2, -12), (17, -9), (22, 2), (4, 1), (-15, 9)], INK)
    g.poly([(-18, -4), (-2, -11), (16, -8), (20, 1), (4, 0), (-15, 7)], LILAC)
    g.poly([(-17, -3), (-3, -10), (3, 0), (-14, 6)], PURPLE)
    g.poly([(0, -10), (16, -7), (19, 0), (5, -1)], "#83579f")
    for d in (-1, 1):
        x = -2 + d * 3
        g.poly([(x, -10), (x + 1, -10), (x + 7, 0), (x + 6, 0)], GOLD)
    g.poly([(-2, -10), (0, -9), (5, 0), (4, 1)], "#502e6d")


@lru_cache(maxsize=192)
def _render(frame, action, accent):
    g = Pixels(128, 108)
    f = frame
    sleepy = action == "sleep"
    run = action == "escape"
    laugh = action == "laugh" and f < 37
    cycle = 2 * pi * f / (48 if sleepy else 96)
    breath = round(2 * sin(cycle * 2 if not sleepy else cycle))
    if laugh:
        breath = round(3 * sin(f * 0.82))
    lift = sin(pi * min(f, 44) / 44) ** 2 if action in ("stretch", "wake") else 0
    kick = round(6 * sin(f * 0.62)) if run and 8 < f < 65 else round(2 * sin(cycle * 2))
    g.oval(6, 88, 114, 13, "#7a100f23")
    library_stack(g, 0)
    g.p.save()
    if run:
        g.p.translate(round(1.47 * getaway(f)), -abs(kick))
    hind_paw(g, 114, 80 + kick, 36)
    g.oval(16, 20 - breath, 107, 79 + breath, INK)
    g.oval(18, 21 - breath, 103, 76 + breath, SHADE)
    g.oval(19, 22 - breath, 101, 72 + breath, FUR)
    g.oval(21, 22 - breath, 98, 66 + breath, LIGHT)
    g.oval(32, 24 - breath, 88, 72 + breath, "#c49e96")
    g.oval(33, 24 - breath, 86, 68 + breath, CREAM)
    g.oval(34, 25 - breath, 82, 61 + breath, WHITE)
    g.oval(47, 32 - breath, 64, 45 + breath, "#fff4dd")
    g.poly([(63, 77), (68, 70), (75, 68), (83, 72), (75, 71), (69, 73)], "#dbbdb0")
    g.poly([(100, 65), (104, 67), (107, 74), (106, 68)], "#dcbcaf")
    for i in range(3):
        x = 18 + i * 2
        y = 54 + i * 6
        g.poly([(x, y), (x + 16, y - 8), (x + 12, y - 3), (x + 1, y + 4)], SHADE)
    g.oval(19, 66 + kick // 2, 43, 30, INK)
    g.oval(21, 67 + kick // 2, 40, 28, FUR)
    g.oval(21, 67 + kick // 2, 39, 23, LIGHT)
    for i in range(3):
        x = 25 + i * 6
        y = 72 + kick // 2 - i * 2
        g.poly(
            [(x, y), (x + 4, y - 2), (x + 10, y + 4), (x + 12, y + 12), (x + 7, y + 5)],
            SHADE,
        )
    hind_paw(g, 56, 89 + kick, -24 + kick)
    g.oval(5, 30, 31, 30, INK)
    g.oval(7, 31, 28, 27, FUR)
    g.oval(7, 31, 28, 21, LIGHT)
    for i in range(3):
        g.poly(
            [
                (9 + 3 * i, 37 - i * 3),
                (12 + 3 * i, 35 - i * 3),
                (20 + 3 * i, 39 - i * 3),
                (22 + 3 * i, 43 - i * 3),
            ],
            SHADE,
        )
    g.p.save()
    g.p.translate(
        38,
        25
        + round(sin(cycle * 2))
        + 3 * sleepy
        - round(4 * lift)
        - (breath if laugh else 0),
    )
    g.p.rotate(-13 + round(3 * sin(cycle)) + (5 if action == "fire" else 0))
    face(g, f, action)
    g.p.restore()
    g.p.save()
    mask = min(1, sin(pi * f / 45) ** 2 * 2) if action == "mask" else 0
    g.p.translate(78 - round(40 * mask), 43 - breath - round(18 * mask))
    g.p.rotate(round(16 * mask))
    g.p.rotate(-7)
    reading = action == "read" and 43 <= f <= 95
    flip = 1.0
    if reading:
        flip = (
            cos(pi * min(1, (f - 43) / 10))
            if f <= 53
            else cos(pi * min(1, (95 - f) / 10))
        )
        g.p.scale(1, max(0.13, abs(flip)))
    if flip < 0:
        g.p.scale(0.83, 0.83)
        g.p.translate(0, -56)
        book(g, (1 - cos(pi * max(0, min(1, (f - 54) / 31)))) / 2)
    else:
        resting_book(g)
    g.p.restore()
    if action == "fire" and 5 <= f < 60:
        arm(g, 83, 23 - breath, 6)
    elif action == "tuna":
        reach = sin(pi * f / 45) ** 2
        x = round(132 - 26 * min(1, reach * 4))
        g.box(x, 16, 20, 15, INK)
        g.box(x + 1, 17, 18, 13, "#4791a0")
        g.box(x + 1, 28, 18, 2, GOLD)
        g.oval(x, 13, 20, 7, INK)
        g.oval(x + 1, 14, 18, 5, GOLD)
        g.oval(x + 7, 15, 6, 3, INK)
        g.oval(x + 7, 21, 9, 5, WHITE)
        g.poly([(x + 4, 21), (x + 9, 24), (x + 4, 26)], WHITE)
        g.box(x + 13, 22, 1, 1, INK)
        arm(
            g,
            78 + round((8 + 3 * sin(f * 0.72)) * reach),
            24 - breath,
            round(12 * reach),
        )
    elif action == "scratch":
        a = sin(pi * f / 45) ** 2
        arm(
            g,
            78 - round(10 * a),
            24 - breath + round(a * (27 + 5 * sin(f * 1.15))),
            -round(64 * a),
        )
    elif mask:
        arm(g, 78 - round(19 * mask), 24 - breath + round(6 * mask), -round(170 * mask))
    else:
        wave = round(15 * sin(f * 0.45)) if action in ("shuffle", "win") else 0
        reach = sin(pi * (f - 43) / 52) ** 2 if reading else 0
        arm(
            g,
            78 - round(12 * reach),
            24 - breath - round(8 * lift) + round(6 * reach),
            round(48 * lift - 28 * reach) + wave,
        )
    g.p.restore()
    g.p.scale(128 / 86, 108 / 72)
    mischief(g, f, action)
    if sleepy:
        for i in range(1 + f // 12 % 3):
            x, y = 46 + 6 * i, 12 - 4 * i
            g.box(x, y, 5, 1, accent)
            g.box(x, y + 4, 5, 1, accent)
            for j in range(4):
                g.box(x + 4 - j, y + j, 1, 1, accent)
    elif action == "flutter":
        t = min(1, f / 57)
        x = round(70 - 50 * sin(pi * t))
        y = round(12 + 6 * sin(t * pi * 3))
        wing = 2 + round(1.3 * sin(f * 1.4))
        for side in (-1, 1):
            g.oval(x + side * wing - wing, y - 3, wing * 2, 5, "#79e6dc")
            g.oval(x + side * wing - 1, y, 3, 3, accent)
        g.box(x, y - 2, 1, 5, INK)
    elif action == "pile":
        for i in range(min(7, 1 + f // 4)):
            x = 69 + i % 2
            y = 62 - i * 5
            g.box(x, y, 16, 6, INK)
            g.box(x + 1, y + 1, 14, 4, (LILAC, PINK, "#83dad1")[i % 3])
            g.box(x + 4, y + 2, 11, 2, WHITE)
    elif action in ("win", "wake", "laugh"):
        for i in range(4):
            g.star(48 + 10 * i, 4 + (f + i * 5) % 14, GOLD if i % 2 else accent, 2)
    return g.finish()


class Librarian(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.idle_beats = 0
        self.trick = 0
        self.last_click = -10
        self.burst = 0
        self.protest_until = 0
        self.setMouseTracking(True)
        self.phase = 15
        self.action = "read"
        self.last_input = monotonic()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("FatCat")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.joke = ""
        self.dismiss = QTimer(self)
        self.dismiss.setSingleShot(True)
        self.dismiss.timeout.connect(self.clear_joke)
        self.setToolTip(owner.t("jump"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sync_timer(self):
        if (
            self.isVisible()
            and self.owner.animated
            and not self.owner.isMinimized()
            and not self.owner.reader_open
        ):
            interval = 165 if self.action == "sleep" else 50
            if not self.timer.isActive() or self.timer.interval() != interval:
                self.timer.start(interval)
        else:
            self.timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_timer()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def activity(self):
        self.last_input = monotonic()
        if self.action in ("sleep", "yawn"):
            self.react("wake")

    def tick(self):
        if (
            not self.isVisible()
            or self.owner.isMinimized()
            or not self.owner.animated
            or QApplication.activeModalWidget()
        ):
            return
        self.phase += 1
        idle = monotonic() - self.last_input
        if self.action == "read":
            self.idle_beats += 1
            if idle >= 35:
                self.react("sleep")
            elif idle >= 32.9 and self.phase % 96 not in range(59, 90):
                self.react("yawn")
            elif self.idle_beats >= 155 and self.phase % 96 < 36:
                self.react(("scratch", "tuna", "mask")[self.trick])
                self.trick = (self.trick + 1) % 3
                self.idle_beats = 0
        elif self.action == "yawn" and self.phase >= 41:
            self.react("sleep" if idle >= 34.8 else "read")
        elif self.action == "wake" and self.phase >= 26:
            self.react("stretch")
        elif self.action not in ("sleep", "yawn") and self.phase >= (
            {"flutter": 58, "escape": 78, "shuffle": 62, "fire": 66}.get(
                self.action, 46
            )
        ):
            self.react("read")
        self.update()

    def clear_joke(self):
        self.joke = ""
        self.dismiss.stop()
        self.update()

    def say(self, text):
        self.joke = text
        self.dismiss.start(5200)
        self.update()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.interact()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.interact()

    def mouseMoveEvent(self, event):
        self.activity()
        if self.action in ("left", "right") or (
            self.action == "read" and self.phase % 96 < 43
        ):
            side = "left" if event.position().x() < self.width() / 2 else "right"
            if self.action != side:
                self.react(side)

    def interact(self):
        self.last_input = monotonic()
        self.burst = self.burst + 1 if self.last_input - self.last_click < 0.45 else 1
        self.last_click = self.last_input
        if self.burst >= 4:
            self.protest_until = self.last_input + 1.6
        if self.action in ("sleep", "yawn"):
            self.react("wake")
        else:
            lines = JOKES[self.owner.lang]
            i = self.owner.joke_index
            self.say(lines[i])
            self.react(ACTIONS[i])
            self.owner.joke_index = (i + 1) % len(lines)

    def react(self, action):
        self.phase = 0
        self.action = action
        self.sync_timer()
        self.setToolTip(self.owner.t("sleep" if action == "sleep" else "jump"))
        self.update()

    def sprite_area(self):
        return self.rect().adjusted(0, 48, 0, 0)

    def paintEvent(self, event):
        painter = QPainter(self)
        image = (
            scene(self.phase, self.action, self.owner.accent)
            if self.owner.animated
            else scene(15, "read", self.owner.accent)
        )
        area = self.sprite_area()
        if self.joke:
            font = painter.font()
            font.setBold(True)
            for px in range(13, 8, -1):
                font.setPixelSize(px)
                painter.setFont(font)
                metrics = painter.fontMetrics()
                if (
                    max(
                        metrics.horizontalAdvance(line)
                        for line in self.joke.splitlines()
                    )
                    <= self.width() - 16
                    and metrics.height() <= 18
                ):
                    break
            height = 41
            bubble = self.rect().adjusted(2, 0, -2, 0)
            bubble.setHeight(height)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#e5ddff" if not self.owner.light else "#d6caf8"))
            painter.drawRoundedRect(bubble, 8, 8)
            center = self.width() // 2
            painter.drawPolygon(
                QPolygon(
                    [
                        QPoint(center - 6, height - 1),
                        QPoint(center, height + 5),
                        QPoint(center + 6, height - 1),
                    ]
                )
            )
            painter.setPen(QColor(INK))
            painter.drawText(bubble, Qt.AlignmentFlag.AlignCenter, self.joke)
        size = image.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = self.rect()
        target.setSize(size)
        target.moveCenter(area.center())
        painter.drawImage(target, image)
        if self.owner.animated and monotonic() < self.protest_until:
            painter.translate(
                target.left() + target.width() // 2, target.top() + 6 + self.phase % 4
            )
            for d in (-1, 1):
                for v in (-1, 1):
                    painter.fillRect(4 * d - 1, 5 * v - 3, 3, 6, QColor("#ff675c"))
                    painter.fillRect(7 * d - 3, 3 * v - 1, 6, 3, QColor("#ff675c"))
        painter.end()
