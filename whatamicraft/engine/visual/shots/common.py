"""Shared drawing helpers and timing constants for reusable three-second shots."""
from math import exp, sin
from whatamicraft.engine.visual.animation_life import acting
from whatamicraft.engine.visual.art import View, WHITE, INK, rect, poly, grad
from whatamicraft.engine.script.timeline import ease

LAND = 1.12
HEAT = 1.45
SPLASH = 1.38


def stand(c, u, material='mystery', x=540, y=953, k=277, yaw=None, light=0):
    v = View(c, x, y, k, .49 + .17 * sin(2.15 * u) if yaw is None else yaw, .306)
    v.block('plinth', 0, -.59, 0, 1.48, .18)
    v.block(material, 0, 0, 0, 1, 1, light)
    return v


def spray(c, x, y, age, color):
    if not 0 <= age < .85:
        return
    for i in range(20):
        b = age / (.46 + .037 * (i % 9))
        if b >= 1:
            continue
        dx = (1 if i % 2 else -1) * (38 + 18 * (i % 11)) * b
        dy = (136 + 17 * (i % 6)) * 4 * b * (b - 1)
        s = 18 * (1 - b * b)
        rect(c, x + dx, y + dy, s, s, color)
        rect(c, x + dx, y + dy, s, s * .33, WHITE, .8)


def skiff(c, x, y, u, *, ice=False):
    c.save()
    c.translate(x, y)
    c.rotate(.021 * sin(12 * u))
    # The deck, oar, passenger, hull and front rim occlude each other in depth.
    poly(c, [(-183, -68), (-124, -122), (170, -122), (201, -68)], 'a4552c', INK, 8)
    poly(c, [(-152, -74), (-116, -109), (150, -109), (172, -74)], '502640', INK, 6)
    from whatamicraft.engine.visual.scene import duck
    if ice:
        # Acceleration pushes the passenger back; lean into the glide after recovery.
        kick = exp(-((u - .34) / .24) ** 2)
        glide = ease((u - .45) / .64)
        glance = exp(-((u - 1.67) / .37) ** 2)
        face = acting('ice:skiff', u, u / 3, .76 * kick + .31 * glide)
        duck(c, 8, -63, 143, -.84 + .37 * glance + face.lean, 0,
             .18 * kick + .055 * sin(6 * u),
             face=face, roll=-.16 * kick + .088 * glide + .038 * sin(6 * u - .75))
    else:
        duck(c, 8, -63, 143, -.88, u, 0)
    poly(c, [(-186, -74), (202, -74), (153, -4), (-149, -4)], grad(-78, 0, 'f5ac4e', '9f432a'), INK, 9)
    for i in range(3):
        rect(c, -145, -62 + i * 18, 288, 4, '783328', .77)
        rect(c, -104 + 41 * i, -59 + i * 18, 91, 3, 'ffc56b')
    poly(c, [(-189, -86), (203, -86), (195, -65), (-181, -65)], 'ffce77', INK, 6)
    for x0 in [-127, 126]:
        rect(c, x0, -60, 14, 52, '603242')
        rect(c, x0 + 3, -56, 6, 8, 'd1d6ff')
    c.translate(-39, -47)
    c.rotate(.09 + .18 * sin(u * 6))
    for w, h, col in [(18, 23, INK), (14, 13, 'ffc15c')]:
        rect(c, -184, -h / 2, 220, h, col)
    rect(c, -212, -22, 84, 44, INK)
    rect(c, -206, -17, 72, 32, 'eb8639')
    rect(c, -206, -17, 72, 6, 'ffcb65')
    c.restore()


def bottle(c, x, y):
    c.save()
    c.translate(x, y)
    for w, h, dy, col in [(60, 80, -55, INK), (48, 80, -55, 'c0ffff'), (112, 101, -25, INK),
                          (98, 86, -17, 'a8e8ff'), (87, 72, -10, 'ee691a'), (87, 40, 1, 'ffac19'),
                          (75, 24, -66, INK), (62, 14, -60, 'f2a047'), (13, 43, -10, WHITE)]:
        rect(c, -w / 2 - (28 if w == 13 else 0), dy, w, h, col)
    rect(c, -43, 7, 85, 9, 'ffe87d')
    c.restore()
