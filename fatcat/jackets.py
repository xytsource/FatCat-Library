from functools import lru_cache

from .mascot import (
    CREAM,
    FUR,
    GOLD,
    INK,
    LIGHT,
    PINK,
    SHADE,
    WHITE,
    Pixels,
    arm,
    book,
    face,
    hind_paw,
    library_stack,
    scene,
)

POSE_SLOTS = (
    "reader",
    "tuna",
    "box",
    "mask",
    "reader",
    "shuffle",
    "boss",
    "sleep",
    "buried",
    "scratch",
    "opera",
    "fire",
)
FRAMES = {"tuna": 20, "mask": 22, "shuffle": 22, "sleep": 28, "scratch": 23, "fire": 23}


def paw(g, x, y):
    g.oval(x - 9, y - 6, 18, 14, INK)
    g.oval(x - 8, y - 5, 16, 12, CREAM)
    g.oval(x - 7, y - 5, 14, 9, WHITE)
    for d in (-3, 3):
        g.box(x + d, y + 2, 1, 4, SHADE)


def seated(g, pose):
    g.oval(12, 82, 105, 18, "#50101025")
    g.oval(3, 61, 44, 33, INK)
    g.oval(5, 63, 39, 29, FUR)
    g.oval(6, 64, 32, 21, LIGHT)
    for x in (10, 19):
        g.poly([(x, 65), (x + 6, 64), (x + 6, 77)], SHADE)
    g.oval(20, 28, 88, 69, INK)
    g.oval(22, 29, 84, 65, FUR)
    g.oval(24, 30, 80, 60, LIGHT)
    g.oval(29, 40, 70, 55, CREAM)
    g.oval(31, 41, 66, 47, WHITE)
    for d in (-1, 1):
        hind_paw(g, 64 + d * 31, 84, d * 26)
    g.p.save()
    g.p.translate(64, 34)
    g.p.rotate({"boss": -9, "reader": 8, "box": -14, "opera": 12}.get(pose, 0))
    g.p.scale(1.54, 1.54)
    face(g, 19, "yawn" if pose == "opera" else "right" if pose == "box" else "left")
    if pose == "boss":
        for x in (-15, 2):
            g.box(x, -3, 13, 7, INK)
            g.box(x + 2, -2, 2, 4, "#988cca")
        g.box(-3, -2, 6, 2, INK)
    g.p.restore()
    if pose == "reader":
        g.p.save()
        g.p.translate(64, -12)
        g.p.scale(1.54, 1.54)
        book(g, None)
        g.p.restore()
        paw(g, 33, 72)
        paw(g, 95, 72)
    elif pose == "box":
        g.box(16, 48, 96, 53, INK)
        g.box(18, 50, 92, 49, "#b77849")
        g.box(18, 55, 92, 41, "#e9ad67")
        g.box(57, 50, 14, 49, "#ffdb9d")
        for x in (33, 91):
            paw(g, x, 51)
        g.oval(76, 76, 20, 10, INK)
        g.poly([(78, 81), (70, 74), (70, 88)], INK)
        g.box(90, 79, 2, 2, WHITE)
    elif pose == "buried":
        for x, y, n in ((0, 8, 2), (30, 6, 0), (60, 8, 1), (88, 6, 3)):
            g.p.save()
            g.p.translate(x, y)
            library_stack(g, n)
            g.p.restore()
        paw(g, 47, 66)
        paw(g, 76, 55)
    elif pose == "opera":
        arm(g, 24, 47, 116)
        arm(g, 104, 47, 64)
        for x, y in ((7, 15), (110, 25)):
            g.oval(x, y, 9, 7, GOLD)
            g.box(x + 7, y - 11, 3, 15, GOLD)
            g.box(x + 8, y - 11, 6, 3, GOLD)
    else:
        g.poly([(52, 57), (64, 62), (76, 57), (75, 71), (64, 66), (53, 71)], INK)
        g.poly([(54, 60), (64, 64), (74, 60), (73, 68), (64, 65), (55, 68)], PINK)
        paw(g, 56, 80)
        paw(g, 72, 80)


@lru_cache(maxsize=len(POSE_SLOTS))
def illustration(pose):
    if pose in FRAMES:
        return scene(FRAMES[pose], pose, "#ffdf93")
    g = Pixels(128, 108)
    seated(g, pose)
    return g.finish()
