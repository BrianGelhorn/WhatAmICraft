"""Kinetic episode. Orthographic stage in a 1080 by 1920 coordinate system."""
from math import sin, cos, pi, exp
import cairo as ca
from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import INK, WHITE, View, landscape, title, label, rect, glow, sparkle, poly, grad
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.script.timeline import BOUNDS, HEIGHT, LIFTS, ease, sat


def duck(c, x, y, k, yaw, flight, land, *, face=None, roll=0., reach=0.):
    # Feet are at the origin. Draw in depth order from tail to beak.
    c.save()
    c.translate(x, y)
    if face is not None:
        land += face.breath
        c.rotate(roll)
    c.scale(1 + 0.18 * land, 1 - 0.24 * land)
    v = View(c, 0, 0, k, yaw, 0.17)
    v.block('tuft', 0, 0.44, -0.325, 0.26, 0.19)
    for d in (-1, 1):
        v.block('foot', d * 0.166, 0.047, 0.12, 0.164, 0.095)
    v.block('breast', 0, 0.34, 0, 0.56, 0.49)
    for d in (-1, 1):
        off = face.wings if face is not None else flight * (0.5 + 0.5 * sin(19 * flight))
        extend = max(0., d * reach)  # signed: only the wing facing the partner
        off = off * (1 - extend) + extend
        v.block('wing', d * (0.31 + 0.064 * off + .065 * extend),
                0.34 + 0.151 * off, -0.04, 0.195 + .075 * extend, 0.27)
    v.block('fluff', 0, 0.79, 0.063, 0.7, 0.59)
    v.block('tuft', -0.06, 1.118, 0.022, 0.107, 0.13)
    v.block('tuft', 0.029, 1.093, 0.008, 0.083, 0.082)
    for d in (-1, 1):
        blink = face.blink if face else 0.
        v.block('eye', d * 0.198, 0.833, 0.417, 0.076, 0.107 - .088*blink)
        if blink < .65:
            v.block('shine', d * 0.198 - 0.015, 0.856-.025*blink, 0.457, 0.031, 0.031)
    v.block('beak', 0, 0.692, 0.449, 0.251, 0.106)
    c.restore()


def jump_state(u):
    # Ballistic arcs under fixed acceleration with energy lost after contact.
    if u < BOUNDS[0]:
        return (HEIGHT * (1 - (u / BOUNDS[0]) ** 2), 0)
    for j, (start, end) in enumerate(zip(BOUNDS, BOUNDS[1:])):
        if start <= u < end:
            dt = u - start
            h = HEIGHT * 4 * (u - start) * (end - u)
            return (h, exp(-dt * 17) * 0.76 ** j)
    return (0, 0)


def jump(c, u, material, accent, reveal=False):
    h, land = jump_state(u)
    yaw = 0.44 + 0.19 * sin(2.6 * u)
    k = 262 + 10 * sin(u * 2 * pi / 3)
    by = 1110 + 5 * land
    glow(c, 540, by - 105, 538, accent, 0.46 + 0.31 * land)
    v = View(c, 540, by, k, yaw, 0.27)
    v.block('plinth', 0, -0.61, 0, 1.58, 0.22)
    # Elastic recoil returns to full height, leaving the base anchored.
    v.block(material, 0, -0.048 * land, 0, 1 + 0.055 * land, 1 - 0.096 * land, 0.33 * land)
    floor = by - k * v.v * (0.5 - 0.096 * land)
    glow(c, 540, floor, 106 - 0.12 * h, '1a0d37', 0.7 - 0.0017 * h, 0.25)
    y = floor - h
    if u < 0.5 or h > 54:
        for d in (-1, 1):
            for r in range(3):
                xx = 540 + d * (79 + r * 21)
                yy = y - 75 + 43 * sin(16 * u + r) + 18 * r
                rect(c, xx, yy, 5, 31 + r * 7, 'fffde3', 0.28 + 0.15 * r)
    for j, b in enumerate(BOUNDS[:4]):
        age = u - b
        if 0 <= age < 0.42:
            burst(c, 540, floor, age, 631 + j, True)
            for d in (-1, 1):
                for n in range(3):
                    size = (15 - 8 * n / 2) * (1 - age / 0.42)
                    sparkle(c, 540 + d * (89 + age * (205 + 142 * n)), floor - 270 * age + 251 * age * age + 25 * n, size, WHITE)
    duck(c, 540, y, 148, -0.28 + 0.57 * sin(3.6 * u), u, land)


def raise_blocks(c, u, clue, material):
    # Sticky elevator. Adjacent honey and slime separate, ordinary cargo moves.
    lift = sum((ease((u - a) / 0.3) - ease((u - b) / 0.28) for a, b in LIFTS))
    pulse = sum((exp(-15 * (u - a)) for pair in LIFTS for a in pair if u >= a))
    k = 196 + 6 * sin(pi * u / 1.5)
    y = 978
    angle = 0.34 + 0.13 * sin((u + 0.1) * 2 * pi / 3)
    cam = View(c, 540, y, k, angle, 0.286)
    glow(c, 540, 937, 570, clue['color'], 0.29 + 0.27 * pulse)
    cam.block('plinth', 0, -1.496, 0, 1.48, 0.21)
    cam.block('base', 0, -1.007, 0, 1, 0.77)
    cam.block('rod', 0, -0.6 + lift * 0.5, 0, 0.338, lift + 0.1)
    cam.block('head', 0, -0.509 + lift, 0, 1, 0.22)
    heights = []
    for x, kind in [(-1, clue['left']), (0, 'mystery'), (1, clue['right'])]:
        attached = {kind, material} != {'honey', 'jelly'}
        h = 0.1 + lift * attached
        heights.append(h)
        cam.block(kind, x, h, 0, 1, 1, 0.13 * pulse * attached)
        if x and lift > 0.03:
            xx, yy = cam.p(x * 2.0, h, 0)
            if attached:
                b = yy - 15 + 10 * sin(13 * u)
                for j in (0, 1):
                    c.save()
                    c.translate(xx, b + 32 * j)
                    c.scale(lift, lift)
                    poly(c, [(-28, 1), (0, -27), (28, 1), (28, 19), (0, -8), (-28, 19)], '95ffb6', INK, 5)
                    c.restore()
            else:
                c.save()
                c.translate(xx, yy)
                c.scale(lift, lift)
                poly(c, [(-30, -17), (-17, -30), (0, -13), (17, -30), (30, -17), (13, 0), (30, 17), (17, 30), (0, 13), (-17, 30), (-30, 17), (-13, 0)], 'ff795e', INK, 6)
                c.restore()
    for n in range(5):
        x, y = cam.p(0, -0.96, 0.51)
        rect(c, x - 32 + n * 15, y - 9, 10, 15, '70ffd2' if lift * 5 >= n + 0.1 else '774a79')
    if u < 2.8 and lift > 0.96:
        x, y = cam.p(1.32, heights[-1] + 0.38, 0)
        sparkle(c, x, y, 19 + 10 * sin(10 * u), 'fffdd5', lift)
