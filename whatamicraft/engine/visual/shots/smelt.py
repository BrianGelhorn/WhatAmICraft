"""Smelt shot: the block drops into a kiln and comes out as glass."""
from math import sin, cos, pi
from whatamicraft.engine.visual.art import View, rect, glow, label
from whatamicraft.engine.script.timeline import ease
from whatamicraft.engine.visual.music import burst
from .contract import Shot


def cues(row):
    events = [(.6, 'swish', 0)]
    events.extend((.83 + .21 * i, 'ember', i) for i in range(4))
    events.append((1.86, 'ding', 3))
    return events


def smelt(c, u, row, mat):
    v = View(c, 538, 964, 251, .26, .27)
    v.block('plinth', 0, -.61, 0, 1.5, .22)
    v.block('kiln', 0, 0, 0, 1, 1)
    p = ease((u - .35) / .72)
    if p < 1:
        View(c, 220 + 289 * p, 923 - 185 * sin(p * pi), 155 * (1 - .96 * p), .45 + 1.5 * p, .32).block(mat, 0, 0, 0)
    glow(c, 498, 1021, 237, 'ff6d0f', .45 + .33 * sin(u * 16))
    for i in range(16):
        q = (u * 1.35 + .31 * i) % 1
        rect(c, 499 + 84 * cos(61 * i) + 27 * sin(6 * q), 997 - 301 * q, 10, 12, 'ffec74', 1 - q)
    k = ease((u - 1.46) / .45)
    if k > .004:
        View(c, 548 + 266 * k, 947 - 173 * sin(k * pi), 165 * k, .59 + .19 * sin(u * 5), .28).block('glass', 0, 0, 0)
        burst(c, 811, 942, u - 1.86, 246, True)
        label(c, 'GLASS', 810, 1144, 45, 'bcffff')


SPECS = (Shot('smelt', smelt, cues=cues),)
