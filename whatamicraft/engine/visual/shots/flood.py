"""Flood shot: water pours in, the block hardens and splashes on contact."""
from math import exp
from whatamicraft.engine.visual.art import label
from whatamicraft.engine.script.timeline import sat
from .common import SPLASH, spray, stand
from .contract import Shot


def cues(row):
    return [(.3, 'swish', 0), (SPLASH, 'splash', 0), (SPLASH + .15, 'impact', 1)]


def flood(c, u, row, mat):
    v = stand(c, u, mat if u < SPLASH else 'solid', x=613, k=254, light=.4 * exp(-10 * abs(u - SPLASH)))
    p = sat(u / SPLASH)
    v.block('water', -1 - 1.13 * (1 - p) ** 2, -.07, 0, 1, .86)
    spray(c, 478, 996, u - SPLASH, '38dfff')
    if u > SPLASH:
        label(c, 'HARDENED', 610, 682, 43, '8dffdf')


SPECS = (Shot('flood', flood, cues=cues, theme='water'),)
