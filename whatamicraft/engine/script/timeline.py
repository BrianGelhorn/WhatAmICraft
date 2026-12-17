"""Shared clocks, animation curves, and scene/voice timing constants. Pure math leaf module."""
from math import exp

FPS = 30

# Short-format (9 s) timeline
SHORT_LENGTH = 9
CUTS = (0., 2., 4., 6.4)
SHORT_REVEAL = 6.8
REPRISE = ('timbre', 'boat', 'bounce', 'wall', 'bubbles', 'fire', 'buoy', 'pyramid')
STARTS = (.045, 2.065, 4.075, SHORT_REVEAL + .09)
WINDOWS = (1.84, 1.84, 2.09, 1.78)

# Classic 14 s timeline & mechanical/musical scene cues
LENGTH = 14
REVEAL = 10.5
LIFTS = ((0.1, 0.82), (1.54, 2.36))
BOUNDS = (0.5, 1.46, 2.24, 2.86, 3.36, 3.76, 4.08)
HEIGHT = 195
ACCENTS = ('69faff', 'ff88bd', 'ffd651')
BASES = ('STONE', 'WOOL', 'GOLD')
SOUNDS = ('BASS DRUM', 'GUITAR', 'BELL')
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


def cues(data):
    for i, clue in enumerate(data['clues']):
        if clue['action'] == 'lift':
            for a, b in LIFTS:
                yield (3 * i + a, 'up')
                yield (3 * i + b, 'down')
        else:
            for j, b in enumerate(BOUNDS[:4]):
                yield (3 * i + b, 'jump', j)
    for j, b in enumerate(BOUNDS[:4]):
        yield (10.5 + b, 'jump', j)
