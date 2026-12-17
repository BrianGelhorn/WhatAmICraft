"""Boat shot: the mystery block rides a skiff across a moving block track."""
from math import sin, exp, pi
from whatamicraft.engine.visual.art import View, rect, glow, sparkle
from whatamicraft.engine.script.timeline import ease
from .common import skiff
from .contract import Shot


def cues(row):
    return [(.08 + .54 * i, 'swish', i) for i in range(5)]


def boat(c, u, row, mat):
    # Tracking camera follows the boat. The track slides past faster as the boat accelerates.
    acc = 1 - exp(-2 * u)
    dist = 1.74 * (u - .5 * acc) + .48 * u
    x = 392 + 278 * ease(u / 2.75)
    y = 955 + 6 * sin(5 * u)
    glow(c, x, y, 413, '6ffffa', .5)
    for j in range(-3, 5):
        z = j - dist % 1
        cam = View(c, 540 + 235 * z, y + 100 + 7.5 * z, 234, .12, .265)
        cam.block(mat, 0, 0, 0, 1.024, .91, .08)
        cam.block('plinth', 0, -.53, 0, 1.026, .13)
    for i in range(24):
        x0 = 1090 - (i * 113 + dist * 435) % 1330
        y0 = 686 + (i * 53) % 249
        rect(c, x0, y0, 23 + 135 * acc * (.5 + .5 * sin(i)), 4 + i % 4, 'd7ffff', .28 * acc)
    for j in range(12):
        d = (u * 2.5 + j / 12) % 1
        sparkle(c, x - 129 - 245 * d, y - 25 - 65 * sin(d * pi) + 15 * sin(j * 4), 14 * (1 - d), 'b7ffff')
    ice = (row.get('animation_key') or row.get('appearance')) == 'ice'
    skiff(c, x, y - 6 + .032 * (x - 540), u, ice=ice)


SPECS = (Shot('boat', boat, cues=cues, theme='water'),)
