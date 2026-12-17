"""One directed episode. Display coordinates are in a 1080 x 1920 artboard."""
from math import sin, cos, pi, exp
from random import Random
import cairo as ca
from whatamicraft.engine.visual.art import INK, WHITE, View, landscape, source, title, label, rect, glow, sparkle, poly
from whatamicraft.engine.script.timeline import ACCENTS, BASES, SOUNDS, REVEAL, HITS, ago, sat, ease, hit


def header(c, t, answer):
    c.save()
    if answer:
        age = t - REVEAL
        scale = 1 + 0.108 * exp(-6 * age) * sin(17 * age)
        title(c, 'NOTE', 540, 295, 19, WHITE, 'c2f4ff', '5385c0', scale)
        title(c, 'BLOCK', 540, 474, 23, 'fffac2', 'ffce26', 'b75118', scale)
    else:
        label(c, 'M I N E C R A F T', 540, 204, 36, '77ffed', 720, 8)
        title(c, 'GUESS THE', 540, 306, 13.2)
        title(c, 'BLOCK', 540, 458, 22, 'fffac2', 'ffce26', 'b75118', 1 + 0.036 * hit(t, min(2, int(t / 3))))
    c.restore()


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


def stage(c, x, y, k, yaw, pitch, idx, t, show, offset=0):
    camera = View(c, x, y, k, yaw, pitch)
    camera.block('plinth', 0, -1.21, 0, 1.54, 0.27)
    a = ago(t, idx)
    # The old support slides out and the next one locks in on the downbeat.
    if offset:
        old = View(c, x - 985 * offset, y, k, yaw, pitch)
        old.block(BASES[idx], 0, -0.55, 0, 1.03, 1)
        new = View(c, x + 985 * (1 - offset), y, k, yaw, pitch)
        new.block(BASES[(idx + 1) % 3], 0, -0.55, 0, 1.03, 1)
    else:
        camera.block(BASES[idx], 0, -0.55, 0, 1.03, 1, 0.18 * hit(t, idx))
    bounce = 0.165 * max(0, sin(a * 13.5)) * exp(-5 * a)
    bounce += 0.17 * sin(pi * offset)
    if not show and 9 <= t < REVEAL:
        bounce += 0.23 * ease((t - 9) / 1.45)
    camera.block('speaker' if show else 'mystery', 0, 0.46 + bounce, 0, 1, 1, 0.18 * hit(t, idx))
    if a < 0.69:
        sign = (-1) ** HITS[idx].index(round(t - a, 2))
        u = a / 0.69
        xx = x + sign * k * (0.59 + 0.27 * sin(pi * u))
        yy = y - k * (0.56 + 0.69 * u)
        sc = sat(a * 26) * sat((0.69 - a) * 9)
        if sc > 0:
            glow(c, xx, yy, 0.25 * k, ACCENTS[idx], 0.52 * sc)
            note(c, xx, yy, k * 0.028 * sc, ACCENTS[idx])
    if not show and a < 0.4:
        burst(c, x, y, a, 135 + idx, True)


def footer(c, t, i):
    start = t - i * 3
    caa = ACCENTS[i]
    color = WHITE if i == 0 else caa
    # A single horizontal clue. It remains legible on mute.
    label(c, BASES[i], 305, 1404, 67, color, 256)
    label(c, SOUNDS[i], 715, 1404, 67, caa, 350)
    for a, b in [(0, 0), (0, 1), (0, -1), (1, 0), (-1, 2), (-1, -2), (-1, 0), (-2, 0), (-3, 0)]:
        rect(c, 488 + a * 11 + 5 * sin(8 * t), 1399 + b * 11, 11.2, 11.2, caa)
    for j in range(3):
        x = 210 + 224 * j
        rect(c, x - 4, 1480, 204, 23, INK)
        rect(c, x, 1484, 196, 15, '484467')
        rect(c, x, 1484, 196 * sat((t - j * 3) / 3), 15, ACCENTS[j])
    label(c, 'SOUND  ' + str(i + 1) + '  /  3', 540, 1557, 36, WHITE, 540, 7)


def frame(t, w=1080, *, captions=None):
    surf = ca.ImageSurface(ca.FORMAT_RGB24, w, w * 16 // 9)
    c = ca.Context(surf)
    c.scale(w / 1080, w / 1080)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    landscape(c, t)
    show = REVEAL <= t < 13.67
    i = min(2, int(t // 3)) if t < 13.67 else 0
    if not show:
        swap = ease((t - 3 * i - 2.6) / 0.4) if i < 2 and t < 6 else 0
        if t > 13:
            swap = 0
        anticipation = ease((t - 9) / 1.5)
        k = (256 + 9 * sin(t * pi * 2 / 3) + 9 * hit(t, i)) * (1 - 0.29 * anticipation)
        if t > 13:
            k = 256 + 9 * sin((t - 14) * pi * 2 / 3)
        yaw = 0.5 + 0.225 * sin(t * 2 * pi / 3) + 0.087 * sin(t * 2 * pi / 9)
        if t > 13:
            yaw = 0.5 + 0.225 * sin((t - 14) * 2 * pi / 3)
        yaw += anticipation * pi * 1.5 if t < REVEAL else 0
        y = 946 + 8 * sin(t * 4 * pi / 3) + 18 * sin(swap * pi) - 35 * ease((t - 8.7) / 0.32)
        if t > 13:
            y = 946 + 8 * sin((t - 14) * 4 * pi / 3)
        glow(c, 540, y, 610, ACCENTS[i], 0.38 + 0.28 * hit(t, i))
        if t < 9 or t >= 13.67:
            meter(c, 540, y - 40, t, i, ACCENTS[i])
        stage(c, 540, y, k, yaw, 0.284 + 0.035 * sin(t * pi * 2), i, t, False, swap)
        if t < 9 or t > 13:
            footer(c, t if t < 9 else 0, i)
            if captions:
                label(c, captions[i], 531, 1300, 49, WHITE, 785, 9)
        else:
            j = int((t - 9) * 2)
            z = (t - 9) * 2 - j
            glow(c, 540, 1330, 202, ACCENTS[2 - j], 0.45)
            title(c, str(3 - j), 540, 1385, 18, WHITE, ACCENTS[2 - j], '5b408b', 1 + 0.11 * exp(-7 * z))
            label(c, 'LOCK IN YOUR GUESS', 540, 1530, 49, WHITE)
    else:
        a = t - REVEAL
        glow(c, 540, 988, 800, 'ffbe4a', 0.54)
        for j in range(20):
            angle = j * pi / 10 + a * 0.22
            c.save()
            c.translate(540, 928)
            c.rotate(angle)
            g = ca.LinearGradient(0, 0, 730, 0)
            g.add_color_stop_rgba(0, 1, 0.96, 0.68, 0.38)
            g.add_color_stop_rgba(1, 1, 0.88, 0.37, 0)
            poly(c, [(0, 0), (730, 0), (722, 74)], g)
            c.restore()
        burst(c, 540, 949, a, 375)
        pull = ease((a - 0.43) / 0.58)
        yaw = 0.56 + 0.17 * sin(a * 3.1)
        for j, d in [(0, -1), (2, 1), (1, 0)]:
            x = 540 + (855 - 528 * pull) * d
            k = 268 - 102 * pull if d == 0 else 149
            y = 965 + (71 if not d else -70) * pull
            glow(c, x, y, 299, ACCENTS[j], 0.65 * hit(t, j))
            stage(c, x, y, k, yaw, 0.3, j, t, True)
        if a > 0.72:
            label(c, 'Which sound gave it away?', 540, 1396, 63, WHITE, 785, 12)
            for j, s in enumerate(['1', '2', '3']):
                title(c, s, 339 + j * 201, 1512, 11, WHITE, ACCENTS[j], '443468', 1 + 0.14 * hit(t, j))
        else:
            glow(c, 540, 1320, 360, 'ffcd40', 0.2, 0.25)
    header(c, t, show)
    if 10.5 <= t < 10.7:
        rect(c, 0, 0, 1080, 1920, 'fff8ca', 0.82 * (1 - ease((t - 10.5) / 0.2)))
    if 13.34 < t < 14:
        # Diagonal pixel wipe conceals the reset to the first pose.
        for j in range(25):
            u = (t - 13.34) / 0.66
            x = (u - 0.5) * 4800 + 540 + 17 * (j - 12)
            rect(c, x - 855, j * 80, 110, 80, 'ffbe37')
            rect(c, x - 760, j * 80, 1510, 80, '6321c1')
            rect(c, x - 660, j * 80, 1190, 80, '231752')
            rect(c, x + 750, j * 80, 74, 80, '73ffed')
    return surf
