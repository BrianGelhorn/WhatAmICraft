"""Wall shot: the mystery block slides down a wall while the duck and dust follow."""
from math import sin
from whatamicraft.engine.visual.art import View, INK, rect, poly
from whatamicraft.engine.script.timeline import sat
from whatamicraft.engine.visual.scene import duck
from .contract import Shot


def cues(row):
    return [(.21 + .42 * i, 'plink', 6 - i) for i in range(6)]


def wall(c, u, row, mat):
    for i in range(3):
        View(c, 431, 718 + i * 201, 207, .31, .24).block(mat, 0, 0, 0)
    p = sat((u - .1) / 2.52)
    y = 798 + 394 * p
    for i in range(10):
        q = (i * .23 + u * 1.2) % 1
        rect(c, 556 + 23 * sin(i), y - 27 - 121 * q, 10, 20, 'ffdc82', 1 - q)
    duck(c, 619, y, 144, -.5, u, 0)
    for i in range(3):
        k = 13
        x = 820
        z = 834 + 58 * i + 30 * sin(3 * u)
        poly(c, [(x - 31, z), (x, z + 22), (x + 31, z), (x + 31, z + k), (x, z + 22 + k), (x - 31, z + k)], 'ffe484', INK, 6)


SPECS = (Shot('wall', wall, cues=cues),)
