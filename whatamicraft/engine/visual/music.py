"""One directed episode. Display coordinates are in a 1080 x 1920 artboard."""
from math import sin, cos, pi, exp
from random import Random
import cairo as ca
from whatamicraft.engine.visual.art import INK, WHITE, View, landscape, source, title, label, rect, glow, sparkle, poly
from whatamicraft.engine.script.timeline import ACCENTS, BASES, HITS, ago, sat, ease, hit


def note(c, x, y, s, color):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    for dy, col in [(1, INK), (0, color)]:
        for a, b, w, h in [(-1, -5, 2, 9), (1, -5, 2, 2), (3, -4, 1, 3), (-4, 2, 4, 3), (-3, 1, 3, 1)]:
            rect(c, a, b + dy, w, h, col)
    c.restore()


def burst(c, x, y, age, seed, small=False):
    if age < 0 or age > 1.45:
        return
    rng = Random(seed)
    for k in range(12 if small else 84):
        th = rng.random() * 2 * pi
        L = rng.uniform(0.18, 0.48) if small else rng.uniform(0.35, 1.25)
        p = age / L
        if p > 1:
            continue
        d = (130 + 135 * p if small else 125 + 680 * (1 - (1 - p) ** 2)) * rng.uniform(0.85, 1.24)
        xx = x + d * cos(th)
        yy = y + d * sin(th) * 0.68 + (0.4 if small else 1) * 500 * age ** 2
        s = (9 if small else 19) * rng.uniform(0.55, 1.35) * (1 - p * p)
        col = rng.choice([WHITE, 'fff45f', '56ffdb', 'ff83bc', 'ffae34'])
        if k % 4 == 0:
            sparkle(c, xx, yy, s * 1.65, col)
        else:
            c.save()
            c.translate(xx, yy)
            c.rotate(18 * age + th)
            rect(c, -s / 2, -s / 2, s, 1.6 * s, col)
            c.restore()


def meter(c, x, y, t, i, col, n=12, spacing=19):
    level = hit(t, i) ** 0.6
    for side in [-1, 1]:
        for k in range(n):
            a = sin(k * 2.41 + 11 * t + i) ** 2
            h = 9 + (24 + 145 * level) * (0.16 + 0.84 * a) * sin(pi * (k + 0.8) / (n + 0.6))
            xx = x + side * (245 + k * spacing)
            rect(c, xx - 6, y - h / 2, 12, h, col, 0.94)
            rect(c, xx - 6, y - h / 2, 12, 5, WHITE, 0.85)


def stage(c, x, y, k, yaw, pitch, idx, t):
    camera = View(c, x, y, k, yaw, pitch)
    camera.block('plinth', 0, -1.21, 0, 1.54, 0.27)
    a = ago(t, idx)
    camera.block(BASES[idx], 0, -0.55, 0, 1.03, 1, 0.18 * hit(t, idx))
    bounce = 0.165 * max(0, sin(a * 13.5)) * exp(-5 * a)
    camera.block('mystery', 0, 0.46 + bounce, 0, 1, 1, 0.18 * hit(t, idx))
    if a < 0.69:
        sign = (-1) ** HITS[idx].index(round(t - a, 2))
        u = a / 0.69
        xx = x + sign * k * (0.59 + 0.27 * sin(pi * u))
        yy = y - k * (0.56 + 0.69 * u)
        sc = sat(a * 26) * sat((0.69 - a) * 9)
        if sc > 0:
            glow(c, xx, yy, 0.25 * k, ACCENTS[idx], 0.52 * sc)
            note(c, xx, yy, k * 0.028 * sc, ACCENTS[idx])
    if a < 0.4:
        burst(c, x, y, a, 135 + idx, True)
