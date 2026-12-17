"""Craft shot: ingredients pop into the grid and the result lands with a bounce."""
from math import sin, exp
from whatamicraft.engine.visual.art import View, INK, rect, label, glow
from whatamicraft.engine.script.timeline import ease
from whatamicraft.engine.visual.music import burst
from .common import bottle
from .contract import Shot


def cues(row):
    events = [(.15 * i, 'plink', i) for i in range(4 if row['target'] == 'bottle' else 9)]
    events.append((1.29, 'ding', 2))
    return events


def craft(c, u, row, mat):
    bottles = row['target'] == 'bottle'
    width = 2 if bottles else 3
    cell = 178 if bottles else 138
    for j in range(width ** 2):
        x = 306 + cell * ((j % width) - (width - 1) / 2)
        y = 935 + cell * (j // width - (width - 1) / 2)
        half = cell / 2 - 4
        rect(c, x - half, y - half, 2 * half, 2 * half, INK)
        rect(c, x - half + 6, y - half + 6, 2 * half - 12, 2 * half - 12, '4e4580')
        s = ease((u + .15 - .15 * j) / .20)
        if s > .004:
            if bottles:
                c.save()
                c.translate(x, y)
                c.scale(s, s)
                bottle(c, 0, 0)
                c.restore()
            else:
                View(c, x, y, 86 * s, .44, .31).block('ice' if row['fact'] == 'compress' else mat, 0, 0, 0)
    z = 574 + 10 * sin(8 * u)
    for i in (-1, 0, 1):
        rect(c, z - 19 * abs(i), 930 + i * 20, 22, 22, 'ffee9a')
    start = 1.29
    k = 179 + 27 * exp(-7 * max(0, u - start)) * sin(14 * max(0, u - start))
    glow(c, 781, 937, 245, row['color'], .6)
    View(c, 786, 935, k, .47 + .15 * sin(3 * u), .32).block(
        'packed' if row['fact'] == 'pack' and u >= start else ('mystery' if row['fact'] == 'pack' else mat), 0, 0, 0)
    if row['fact'] == 'pack' and u >= start:
        label(c, 'PACKED ICE', 786, 1152, 47, 'dcffff', 306, 9)
    burst(c, 784, 927, u - start, 546, True)


SPECS = (Shot('craft', craft, cues=cues),)
