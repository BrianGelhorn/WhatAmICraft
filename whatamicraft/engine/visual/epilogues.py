"""Plug-in library of grounded, wordless closing scenes (epilogues) and reusable gestures.

Every epilogue renders the actual revealed `material` of ANY compatible Minecraft block,
keeps both ducks grounded on visible physical support, and derives subtle acting
variations deterministically from `key` via `animation_life.acting()`.
"""
from math import cos, exp, pi, sin
from whatamicraft.engine.visual.animation import handoff, trajectory
from whatamicraft.engine.visual.animation_life import acting, ease, signature
from whatamicraft.engine.visual.art import INK, View, glow, poly, rect, sparkle
from whatamicraft.engine.script.epilogue_specs import DEFAULT_EPILOGUE, EPILOGUE_SPECS, uses_soul_flame
from whatamicraft.engine.visual.scene import duck


def blend(a, b, q):
    return ''.join(('%02x' % round(int(a[i:i + 2], 16) * (1 - q) + int(b[i:i + 2], 16) * q) for i in (0, 2, 4)))


def mallow(c, x, y, a, q, s=1):
    c.save()
    c.translate(x, y)
    c.rotate(a)
    c.scale(s, s)

    def pl(p, h):
        poly(c, p, h, INK, 4)
    pl([(-36, -29), (-18, -42), (36, -42), (36, 22), (19, 36), (-36, 36)], blend('dfb9d4', 'a3461d', q))
    pl([(-36, -29), (-18, -42), (36, -42), (19, -29)], blend('ffffff', 'ffebad', q))
    pl([(-36, -29), (19, -29), (19, 36), (-36, 36)], blend('fff5ef', 'ffb548', q))
    rect(c, -32, -25, 47, 8, blend('ffffff', 'ffe18a', q))
    rect(c, -32, -18, 8, 24, blend('ffffff', 'ffe18a', q))
    rect(c, -32, 23, 47, 9, blend('ffdfdf', 'dd6223', q))
    for xx, yy, ss in [(-17, 9, 8), (-9, 1, 6), (5, 14, 9), (2, -10, 5), (-24, 17, 6)]:
        rect(c, xx, yy, ss, ss, 'a74120', 0.88 * q)
    c.restore()


def stick(c, x, y, X, Y):
    for h, w in [('23142a', 17), ('b87039', 10), ('ffcf83', 4)]:
        c.set_source_rgb(*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        c.set_line_width(w)
        c.move_to(x, y)
        c.line_to(X, Y)
        c.stroke()


def heart(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    glow(c, 0, 0, 74, 'ff537e', 0.4)
    rows = ['0110110', '1111111', '1111111', '0111110', '0011100', '0001000']
    for b in [1, 0]:
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == '1':
                    rect(c, 10 * i - 35 - 4 * b, 10 * j - 30 - 4 * b, 10 + 8 * b, 10 + 8 * b,
                         INK if b else 'fff4ec' if i == 1 and j == 1 else 'ff4a78' if j < 3 else 'df245d')
    c.restore()


def crown(c, x, y, size, angle=0):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(size, size)
    glow(c, 0, 0, 141, 'ffdb38', 0.52)
    poly(c, [(-68, -39), (-33, -9), (0, -56), (33, -9), (68, -39), (57, 36), (-57, 36)], 'ffb71a', INK, 8)
    poly(c, [(-56, -15), (-30, 5), (1, -35), (27, 6), (56, -15), (47, 16), (-47, 16)], 'ffec65')
    rect(c, -53, 19, 106, 11, 'fffbbb')
    poly(c, [(0, -13), (14, 1), (0, 15), (-14, 1)], 'ff4274', 'a52354', 4)
    c.restore()


def platform(c, x, y, w):
    poly(c, [(x - w, y), (x - w + 29, y - 21), (x + w + 22, y - 21), (x + w, y)], '594d91', INK, 5)
    poly(c, [(x - w, y), (x + w, y), (x + w, y + 34), (x - w, y + 34)], '2c2457', INK, 5)
    poly(c, [(x + w, y), (x + w + 22, y - 21), (x + w + 22, y + 13), (x + w, y + 34)], '19173b', INK, 4)
    rect(c, x - w + 2, y + 1, 2 * w - 4, 6, 'ac8de1')
    rect(c, x - w + 9, y + 9, 34, 6, '645697')
    rect(c, x + w - 41, y + 20, 20, 5, '483574')


# --- Reusable Gestures (work for ANY block via `key`) ---

def curious_duck(c, cube, t, duration, *, key='curious'):
    """Baby duck seated on top of the spinning `?` cube, peeking at the texture corner."""
    x, y = cube.p(.234, .5, .276)
    lean = ease((t - 1.62) / .44) - ease((t - 2.51) / .36)
    face = acting(f'{key}:curious', t, t / max(duration, 0.1), .23 * lean)
    duck(c, x, y, 122, -.47 + face.lean - .16 * lean, 0, .33 * lean,
         face=face, roll=.18 * lean)


def dry_off(c, since_voice, *, key='dry'):
    """After a water clue, a duck walks onto a quiet ledge and shakes droplets off."""
    platform(c, 124, 1197, 241)
    enter = ease((since_voice + .55) / .62)
    if not enter:
        return
    x = -100 + 316 * enter
    shake = ease((since_voice - .02) / .14) - ease((since_voice - .48) / .21)
    roll = .14 * sin(24 * since_voice) * shake
    step = 18 * sin(2 * pi * enter) ** 2
    glow(c, x, 1184, 91, '140e29', .78, .12)
    face = acting(f'{key}:dry', since_voice, enter * .45, shake)
    duck(c, x, 1183 - step, 189, -.62 + .13 * shake * sin(24 * since_voice), 0,
         .08 * shake, face=face, roll=roll)
    for i, direction in enumerate((-1, 1, -1, 1)):
        p = (since_voice - .12 - .082 * i) / .44
        if 0 < p < 1:
            dx = x + direction * (65 + 80 * p)
            dy = 1028 - (53 + 6 * i) * sin(pi * p) + 91 * p
            rect(c, dx, dy, 14, 19, '60d4ff', 1 - p * p)
            rect(c, dx, dy, 7, 7, 'e7ffff', 1 - p * p)


# --- Reusable Plug-in Epilogues ---

def mallow_share(c, seconds, duration, material, *, pulse=False, key='heat', card=None):
    """Heat/Fire family: toast and share a marshmallow over the revealed block."""
    p = max(0., min(1., seconds / max(duration, 0.1)))
    t = EPILOGUE_SPECS['mallow_share'].duration * p
    soul = uses_soul_flame(card) if card else ('soul' in str(key))
    aura = '46d4ff' if soul else 'ffb563'
    flame_glow = '38c6ff' if soul else 'ffad32'
    palette = ['2098ff', '62e8ff', 'd8ffff'] if soul else ['ff7625', 'ffce48', 'fff7a3']

    glow(c, 507, 942, 620, aura, .46 + .045 * sin(t * 4))
    platform(c, 510, 1190, 414)
    for x in (116, 828):
        rect(c, x, 1224, 77, 70, '262244')
        rect(c, x + 6, 1226, 58, 10, '443863')
    for x, width in [(268, 127), (525, 106), (784, 89)]:
        glow(c, x, 1175, width, '10091f', .82, .115)
    View(c, 513, 1084, 147, .35, .36).block(material, 0, 0, 0)
    glow(c, 515, 957, 254, flame_glow, .63)
    for layer, col in enumerate(palette):
        for j in range(-4 + layer, 5 - layer):
            h = 123 - 17 * abs(j) - layer * 23 + 10 * sin(j * 4 + 7 * t) + 9 * sin(6 * t + j * 2)
            rect(c, 507 + j * 15, 1011 - h, 16, h, col)
    give, joy, x, y = handoff(t, pulse=pulse)
    hop = min(1., max(0., (t - 2.69) / .40)) if pulse else 0.
    lift = 4 * hop * (1 - hop)
    squash = .28 * sin(pi * ease((t - 2.51) / .18)) + .25 * sin(pi * ease((t - 3.09) / .22)) if pulse else 0.
    big = acting(f'{key}:parent', seconds, p, .19 * sin(pi * give))
    baby = acting(f'{key}:baby', seconds, p, max(lift, sin(pi * joy)))
    duck(c, 269, 1167, 266, -.58 + .14 * give + big.lean, 0, .05 * sin(pi * give),
         face=big, roll=.057 * sin(pi * ease((t - 1.25) / 1.58)))
    duck(c, 788, 1169 - 51 * lift, 183, .57 + baby.lean, 0, squash if pulse else .16 * sin(pi * joy),
         face=baby, roll=-.078 * ease((t - 2.2) / .63))
    nibble = ease((t - 2.52) / .16) if pulse else 0.
    if pulse:
        x += 11 * give + 16 * nibble
        y += 29 * give - 22 * lift
    stick(c, 350 + 12 * sin(pi * give), 1062, x, y)
    mallow(c, x, y, .43 - .59 * give, ease((t - .38) / 1.19), 1.38 - .5 * nibble)
    if joy > .001:
        heart(c, 757, 884 - 59 * joy - 33 * lift, 1.53 * joy)


def crown_bounce(c, seconds, duration, material, *, pulse=False, key='bounce', card=None):
    """Bounce/Sticky family: baby duck bounces on the revealed block to catch a crown."""
    p = max(0., min(1., seconds / max(duration, 0.1)))
    t = EPILOGUE_SPECS['crown_bounce'].duration * p
    hits = [.61, 1.50, 3.03, 3.68]
    h = trajectory(t, hits, [148, 462, 76], 222)
    k, center, dk, floor = 271, 615, 187, 1159
    angle = .35 + .14 * sin(t * 1.82)
    squash = sum((.20 if n < 3 else .115) * exp(-((t - at) / .076) ** 2) for n, at in enumerate(hits))
    glow(c, center, floor, 630, '4fff98', .33 + .36 * squash + .085 * sin(3.35 * t))

    platform(c, 483, 1350, 401)
    glow(c, 227, 1329, 121, '10091f', .88, .13)
    proud = ease((t - 2.16) / .6)
    big = acting(f'{key}:parent', seconds, p, .86 * proud)
    duck(c, 223, 1333, 230, -.59 + big.lean, 0, .095 * sin(3.9 * t),
         face=big, roll=.05 + .074 * h / 462)
    if t > 3.10:
        heart(c, 235, 968 - 38 * ease((t - 3.1) / .43), max(.001, 1.48 * ease((t - 3.10) / .34)))

    cam = View(c, center, 1164, k, angle, .28)
    cam.block('plinth', 0, -.59, 0, 1.36, .18)
    cam.block(material, 0, -squash / 2, 0, 1 + .36 * squash, 1 - squash, .36 * squash)
    x, y = cam.p(0, .5 - squash, 0)
    glow(c, x, y, 85 - .075 * h, '170c39', .65 - .00115 * h, .14)
    px = x + 14 * sin(t * 3.18) * h / 275
    py = y - h
    baby = acting(f'{key}:baby', seconds, p, min(1., h / 178))
    duck(c, px, py, dk, -.38 + .24 * sin(3.57 * t) + baby.lean, 0, squash * 1.42,
         face=baby, roll=.19 * sin(t * 4.1) * min(1., h / 239))

    caught = ease((t - 2.11) / .17)
    xx = 608 * (1 - caught) + px * caught
    yy = (352 + 10 * sin(4 * t)) * (1 - caught) + (py - dk * 1.21 * (1 - .33 * squash) - 17) * caught
    crown(c, xx, yy, 1.07 - .27 * caught, .13 * sin(3 * t))
    if t < 2.16:
        sparkle(c, xx + 83, yy - 42, 16 + 7 * sin(t * 7), 'fffde6', .95)
    burst_p = (t - 2.16) / .7
    if 0 < burst_p < 1:
        for i in range(14):
            a = 2 * pi * i / 14
            dist = 81 + 293 * ease(burst_p)
            sparkle(c, xx + dist * cos(a), 359 + .8 * dist * sin(a) + 209 * burst_p,
                    22 * (1 - burst_p) + 3, ['ffdf54', '9cffe3', 'ff7a9b'][i % 3], 1 - burst_p)


def high_wing(c, seconds, duration, material, *, pulse=False, key='general', card=None):
    """Universal grounded fallback: both ducks celebrate around the revealed block with a wing-five."""
    p = max(0., min(1., seconds / max(duration, 0.1)))
    t = EPILOGUE_SPECS['high_wing'].duration * p
    s0, s1, _, _ = signature(str(key))

    glow(c, 520, 960, 620, '8cecff', .34 + .08 * sin(t * 3.2))
    platform(c, 512, 1210, 412)
    for x in (118, 830):
        rect(c, x, 1244, 77, 70, '262244')
        rect(c, x + 6, 1246, 58, 10, '443863')
    for x, width in [(274, 126), (518, 108), (760, 92)]:
        glow(c, x, 1195, width, '10091f', .82, .115)

    # Center revealed block rotating softly on a plinth
    real = 'solar' if material == 'solar' else material
    bh = .45 if material == 'solar' else 1.0
    pop = .26 * exp(-((t - 1.88) / .18) ** 2)
    cam = View(c, 518, 1088, 162, .38 + .42 * sin(t * (.75 + .25 * s0)), .34)
    cam.block('plinth', 0, -bh / 2 - .10, 0, 1.38, .18)
    cam.block(real, 0, 0, 0, 1, bh, pop)

    # Feet never slide: close the gap only during flight. The inner wings
    # meet above the cube at the apex, on the timeline's snap event.
    contact = 1.88
    hop = max(0., 1 - ((t - contact) / .53) ** 2)
    reach = ease((hop - .55) / .42)
    joy = ease((t - contact) / .52)
    cheer = ease((t - 2.65) / .45)
    big = acting(f'{key}:parent', seconds, p, .9 * hop)
    baby = acting(f'{key}:baby', seconds, p, hop + .25 * cheer)
    parent_x = 266 + 111 * hop
    baby_x = 772 - 154 * hop
    parent_y = 1188 - 254 * hop
    baby_y = 1190 - 292 * hop
    crouch = exp(-((t - 1.31) / .10) ** 2) + exp(-((t - 2.43) / .10) ** 2)
    duck(c, parent_x, parent_y, 256, -.54 + .26 * hop + big.lean, 0,
         .16 * crouch + .06 * cheer, face=big, roll=.04 * hop, reach=reach)
    duck(c, baby_x, baby_y, 184, .54 - .26 * hop + baby.lean, 0,
         .22 * crouch + .10 * cheer, face=baby, roll=-.04 * hop, reach=-reach)

    # Sparkle burst above the block at the clap moment
    bp = (t - contact) / .75
    if 0 < bp < 1:
        for i in range(10):
            a = 2 * pi * i / 10 + s1
            dist = 48 + 210 * ease(bp)
            sparkle(c, 518 + dist * cos(a), 808 + .72 * dist * sin(a) + 85 * bp,
                    18 * (1 - bp) + 3, ['ffdf54', '8effe1', 'ff85b3'][i % 3], 1 - bp)

    if joy > .001:
        heart(c, 518, 792 - 68 * joy, 1.42 * joy)


EPILOGUES = {
    'mallow_share': mallow_share,
    'crown_bounce': crown_bounce,
    'high_wing': high_wing,
}


def render_epilogue(epilogue_id, c, seconds, duration, material, *, pulse=False, key='block', card=None):
    fn = EPILOGUES.get(epilogue_id) or EPILOGUES[DEFAULT_EPILOGUE]
    fn(c, seconds, duration, material, pulse=pulse, key=key, card=card)
