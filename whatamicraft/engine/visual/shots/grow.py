"""Grow shot: a cactus sprouts from the mystery block in two bursts."""
from whatamicraft.engine.script.timeline import ease
from whatamicraft.engine.visual.music import burst
from .common import stand
from .contract import Shot


def cues(row):
    return [(.54, 'jump', 0), (1.45, 'jump', 1)]


def grow(c, u, row, mat):
    v = stand(c, u, mat, y=1120, k=184)
    for i in range(2):
        progress = ease((u - .28 - .91 * i) / .29)
        if progress > .004:
            v.block('cactus', 0, .5 + i + progress / 2, 0, .9, progress)
            burst(c, 540, 944 - 176 * i, u - .54 - .91 * i, 819 + i, True)


SPECS = (Shot('grow', grow, cues=cues),)
