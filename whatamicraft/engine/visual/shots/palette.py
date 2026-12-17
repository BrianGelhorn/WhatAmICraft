"""Palette shot: sixteen dye variants pop in around the mystery block."""
from math import sin
from whatamicraft.engine.visual.art import View
from whatamicraft.engine.script.timeline import ease
from whatamicraft.engine.visual.music import burst
from .common import stand
from .contract import Shot


def cues(row):
    events = [(.105 * i, 'plink', i % 8) for i in range(14)]
    events.append((1.56, 'ding', 2))
    return events


def palette(c, u, row, mat):
    stand(c, u, mat, k=228, y=940)
    for j in range(16):
        x = 156 + (j // 8) * 766
        y = 703 + (j % 8) * 68
        s = ease((u + .28 - .105 * j) / .18)
        if s > .004:
            View(c, x + 21 * sin(4 * u + j), y, 46 * s, .45 + .19 * sin(3 * u), .26).block('dye' + str(j), 0, 0, 0)
    burst(c, 540, 916, u - 1.56, 339, True)


SPECS = (Shot('palette', palette, cues=cues),)
