"""A shared 120 bpm timeline. Times are seconds, including the return to frame 0."""
from math import sin, pi, exp
FPS = 30
LENGTH = 14
REVEAL = 10.5
ACCENTS = ('69faff', 'ff88bd', 'ffd651')
BASES = ('STONE', 'WOOL', 'GOLD')
SOUNDS = ('BASS DRUM', 'GUITAR', 'BELL')
# A short question-and-answer rhythm. Same tuning per block.
SOLOS = ((0, 0.75, 1, 1.5, 2, 2.25), (0, 0.25, 0.75, 1.5, 1.75, 2.25), (0, 0.75, 1.25, 1.5, 2.25))
HITS = [[i * 3 + t for t in row] for i, row in enumerate(SOLOS)]
HITS[0] += [10.5, 11.25, 11.5, 12, 12.5, 13, 13.25]
HITS[1] += [10.5, 10.75, 11.5, 11.75, 12.25, 12.75, 13.25]
HITS[2] += [10.5, 11, 11.75, 12.5, 13]


def sat(t):
    return max(0, min(1, t))


def ease(t):
    x = sat(t)
    return x * x * (3 - 2 * x)


def ago(t, i):
    return min([t - b for b in HITS[i] if b <= t] + [20])


def hit(t, i):
    return exp(-9 * ago(t, i))
