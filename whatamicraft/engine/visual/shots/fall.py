"""Fall shot: the floor opens, the block drops and lands with a shockwave."""
from math import sin, exp
from whatamicraft.engine.visual.art import View, rect
from whatamicraft.engine.script.timeline import sat, ease
from .common import LAND, spray
from .contract import Shot


def cues(row):
    return [(.27, 'swish', 0), (LAND, 'impact', 0)]


def fall(c, u, row, mat):
    # Floor opens before the gravity-driven drop. Shock travels through the base.
    p = ease((u - .27) / .36)
    h = 295 * sat((u - .59) / (LAND - .59)) ** 2
    shock = exp(-11 * max(0, u - LAND)) * sin(33 * max(0, u - LAND))
    v = View(c, 540, 753 + 9 * shock, 224, .45 + .045 * sin(u * 5), .28)
    v.block('plinth', 0, -1.97, 0, 1.74, .2)
    if p < 1:
        for side in [-1, 1]:
            v.block('STONE', side * (.31 + p * 3), -.82, -side * .31, .63, .63)
    v.block(mat, 0, -h / 215, 0, 1, 1, .28 * abs(shock))
    if .59 < u < LAND:
        for i in range(10):
            rect(c, 392 + i * 33, 600 + h - 68 - 21 * sin(8 * i), 5, 62, 'fef3bc', .75)
    spray(c, 540, 1128, u - LAND, row['color'])


SPECS = (Shot('fall', fall, cues=cues),)
