"""Torch shot: melt a block with a torch, or prove it stays solid."""
from math import sin
from whatamicraft.engine.visual.art import View, WHITE, label, glow, sparkle
from whatamicraft.engine.script.timeline import ease
from whatamicraft.engine.visual.solar import flame
from whatamicraft.engine.visual.music import burst
from .common import HEAT, spray
from .contract import Shot


def cues(row):
    events = [(.17 + i * .19, 'ember', i) for i in range(6)]
    if row['target'] == 'water':
        events.append((HEAT, 'splash', 1))
    else:
        events.append((1.18, 'ding', 1))
    return events


def torch(c, u, row, mat):
    near = ease(u / .85)
    wet = ease((u - HEAT) / .38) if row['target'] == 'water' else 0
    x = 603
    v = View(c, x, 958, 284, .5 + .14 * sin(u * 2), .315)
    v.block('plinth', 0, -.59, 0, 1.55, .18)
    if wet < 1:
        v.block(mat, 0, -wet * .49, 0, 1, 1 - .98 * wet, .18 * near)
    if wet > .004:
        v.block('water', 0, -.5 + .115 * wet, 0, 1 + .38 * wet, .23 * wet)
        spray(c, x, 1058, u - HEAT, '64eeff')
        for i in range(4):
            sparkle(c, 411 + i * 95, 1080 + 27 * sin(i * 5 + u * 4), 9 + 6 * sin(9 * u + i), WHITE, wet)
    glow(c, 425, 947, 366, 'ff953d', .41 * near)
    flame(c, u, near)
    if u > 1.18 and row['target'] == 'stable':
        burst(c, x, 921, u - 1.18, 253, True)
        label(c, 'STILL SOLID', x, 650, 47, '94ffff')


SPECS = (Shot('torch', torch, cues=cues, theme='fire'),)
