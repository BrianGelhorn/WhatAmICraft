"""Piston and elastic shots: sticky-vs-plain piston comparison and bounce physics."""
from math import sin, cos, pi, exp
from whatamicraft.engine.visual.art import View, INK, rect, glow, poly
from whatamicraft.engine.script.timeline import BOUNDS, LIFTS, ease
from whatamicraft.engine.visual.animation import trajectory
from whatamicraft.engine.visual.animation_life import acting
from whatamicraft.engine.visual.scene import duck, jump, raise_blocks
from .contract import Shot


def _bounce_cues(row):
    return [(b, 'jump', i) for i, b in enumerate(BOUNDS[:4])]


def _lift_cues(row):
    return [(t, effect, 0) for pair in LIFTS for t, effect in ((pair[0], 'up'), (pair[1], 'down'))]


def _sticky_cues(row):
    return [(.59 / 1.5, 'up', 0), (2.14 / 1.5, 'down', 0), (3.35 / 1.5, 'up', 1)]


def sticky_piston(c, u, row, mat):
    """Reusable piston sticky-vs-non-sticky comparison with grounded baby duck passenger."""
    t = float(row.get('dt', u * 1.5))
    dur = float(row.get('duration', 4.59))
    key = str(row.get('animation_key', row.get('fact', 'sticky')))
    left_mat = row.get('target', 'honey')
    if left_mat == 'slime':
        left_mat = 'jelly'
    right_mat = row.get('right', 'STONE')
    # A carry-only clue has no incompatible block on the left.
    compare = left_mat != right_mat and row.get('fact') != 'carry'
    lift_h = ease((t - .59) / .72) - ease((t - 2.14) / .68) + ease((t - 3.35) / .78)
    cam = View(c, 518, 1044 + 5 * sin(3 * t), 205, .33 + .095 * sin(1.76 * t), .285)
    glow(c, 500, 946, 635, row.get('color', '78ffc7'), .35 + .085 * cos(3.6 * t))
    cam.block('plinth', 0, -1.52, 0, 1.60, .24)
    cam.block('base', 0, -1.007, 0, 1, .77)
    cam.block('rod', 0, -.6 + lift_h * .5, 0, .34, lift_h + .1)
    cam.block('head', 0, -.509 + lift_h, 0, 1, .22)
    if compare:
        cam.block(left_mat, -1, .1, 0)
    cam.block(mat, 0, .1 + lift_h, 0)
    cam.block(right_mat, 1, .1 + lift_h, 0)
    x, y = cam.p(1, .60 + lift_h, 0)
    face = acting(f'{key}:passenger', t, min(1., t / max(dur, 0.1)), .48 * lift_h)
    duck(c, x, y, 134, .61 + face.lean, 0, .18 * exp(-((t - 2.82) / .13) ** 2),
         face=face, roll=.095 * sin(2 * pi * lift_h))
    for j in range(5):
        x, y = cam.p(0, -.96, .51)
        rect(c, x - 32 + j * 15, y - 9, 10, 15, '70ffd2' if lift_h * 5 >= j else '774a79')
    if compare and lift_h > .06:
        x, y = cam.p(-1, .73, 0)
        c.save()
        c.translate(x, y - 25)
        c.scale(lift_h, lift_h)
        poly(c, [(-32, -16), (-16, -32), (0, -16), (16, -32), (32, -16), (16, 0),
                 (32, 16), (16, 32), (0, 16), (-16, 32), (-32, 16), (-16, 0)], 'ff776d', INK, 6)
        c.restore()
    if lift_h > .06:
        x, y = cam.p(1.82, .1 + lift_h, 0)
        c.save()
        c.translate(x, y)
        c.scale(lift_h, lift_h)
        poly(c, [(-31, 2), (0, -29), (31, 2), (31, 22), (0, -6), (-31, 22)], '89ffbb', INK, 6)
        c.restore()


def lift(c, u, row, mat):
    if row.get('natural') or row.get('pulse'):
        sticky_piston(c, u, row, mat)
        return
    raise_blocks(c, u, dict(left=row['target'], right='STONE', color=row['color']), row['appearance'])


def bounce(c, u, row, mat):
    if row.get('natural') or row.get('pulse'):
        t = float(row.get('dt', u * 1.5))
        dur = float(row.get('duration', 4.25))
        key = str(row.get('animation_key', row.get('fact', 'bounce')))
        hits = [.66, 2.05, 3.03, 3.69]
        h = trajectory(t, hits, [298, 143, 64], 274)
        k, center, dk, floor = 272, 516, 160, 1052
        angle = .4 + .14 * sin(t * 1.8)
        squash = sum((.20 if n < 3 else .115) * exp(-((t - at) / .076) ** 2) for n, at in enumerate(hits))
        glow(c, center, floor, 630, row.get('color', 'a577ff'), .33 + .36 * squash + .085 * sin(3.35 * t))
        cam = View(c, center, floor + .5 * k * cos(.28), k, angle, .28)
        cam.block('plinth', 0, -.59, 0, 1.36, .18)
        cam.block(mat, 0, -squash / 2, 0, 1 + .36 * squash, 1 - squash, .36 * squash)
        x, y = cam.p(0, .5 - squash, 0)
        glow(c, x, y, 85 - .075 * h, '170c39', .65 - .00115 * h, .14)
        px = x + 14 * sin(t * 3.18) * h / 275
        py = y - h
        face = acting(f'{key}:baby', t, min(1., t / max(dur, 0.1)), min(1., h / 178))
        duck(c, px, py, dk, -.38 + .24 * sin(3.57 * t) + face.lean, 0, squash * 1.42,
             face=face, roll=.19 * sin(t * 4.1) * min(1., h / 239))
        return
    jump(c, u, mat, row['color'])


SPECS = (
    Shot('sticky_piston', sticky_piston, cues=_sticky_cues, natural=True),
    Shot('lift', lift, cues=_lift_cues, natural=True),
    Shot('bounce', bounce, cues=_bounce_cues, natural=True),
)
