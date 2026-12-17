"""Shared clocks, animation curves, and scene/voice timing constants. Pure math leaf module."""
from math import exp

FPS = 30

LIFTS = ((0.1, 0.82), (1.54, 2.36))
BOUNDS = (0.5, 1.46, 2.24, 2.86, 3.36, 3.76, 4.08)
HEIGHT = 195
ACCENTS = ('69faff', 'ff88bd', 'ffd651')
BASES = ('STONE', 'WOOL', 'GOLD')
SOLOS = ((0, 0.75, 1, 1.5, 2, 2.25), (0, 0.25, 0.75, 1.5, 1.75, 2.25), (0, 0.75, 1.25, 1.5, 2.25))
HITS = [[i * 3 + t for t in row] for i, row in enumerate(SOLOS)]


def sat(t):
    return max(0, min(1, t))


def ease(t):
    x = sat(t)
    return x * x * (3 - 2 * x)


def ago(t, i):
    return min([t - b for b in HITS[i] if b <= t] + [20])


def hit(t, i):
    return exp(-9 * ago(t, i))
