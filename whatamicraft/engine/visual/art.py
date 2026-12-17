"""Hand-built pixel lettering, layered scenery and projected, textured geometry."""
import cairo as ca
from math import sin, cos, pi
from random import Random
from functools import lru_cache
from whatamicraft.engine.script.timeline import sat
INK = '100e2b'
WHITE = 'fffdec'
# 5 x 7 display alphabet, with cut corners
ABC = {
    "A": "0e11111f111111",
    "B": "1e11111e11111e",
    "C": "0f10101010100f",
    "D": "1e11111111111e",
    "E": "1f10101e10101f",
    "F": "1f10101e101010",
    "G": "0f10101711110f",
    "H": "1111111f111111",
    "I": "1f04040404041f",
    "J": "0702020212120c",
    "K": "11121418141211",
    "L": "1010101010101f",
    "M": "111b1515111111",
    "N": "11191515131111",
    "O": "0e11111111110e",
    "P": "1e11111e101010",
    "Q": "0e11111115120d",
    "R": "1e11111e141211",
    "S": "0f10100e01011e",
    "T": "1f040404040404",
    "U": "1111111111110e",
    "V": "11111111110a04",
    "W": "11111115151b11",
    "X": "11110a040a1111",
    "Y": "11110a04040404",
    "Z": "1f01020408101f",
    "?": "0e110102040004",
    "0": "0e11131519110e",
    "1": "040c040404040e",
    "2": "0e11010204081f",
    "3": "1e01010e01011e",
    "4": "02060a121f0202",
    "5": "1f10101e01011e",
    "6": "0e10101e11110e",
    "7": "1f010204080808",
    "8": "0e11110e11110e",
    "9": "0e11110f01010e",
}


@lru_cache(None)
def rgb(h):
    return tuple((int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def source(c, col, a=1):
    if isinstance(col, str):
        c.set_source_rgba(*rgb(col), sat(a))
    else:
        c.set_source(col)


def rect(c, x, y, w, h, color, a=1):
    source(c, color, a)
    c.rectangle(x, y, w, h)
    c.fill()


def grad(y, Y, *colors):
    g = ca.LinearGradient(0, y, 0, Y)
    for i, h in enumerate(colors):
        g.add_color_stop_rgb(i / (len(colors) - 1), *rgb(h))
    return g


def glow(c, x, y, r, col, a, ratio=1):
    c.save()
    c.translate(x, y)
    c.scale(r, r * ratio)
    g = ca.RadialGradient(0, 0, 0, 0, 0, 1)
    for k, v in [(0, 1), (0.32, 0.62), (0.68, 0.17), (1, 0)]:
        g.add_color_stop_rgba(k, *rgb(col), a * v)
    rect(c, -1, -1, 2, 2, g)
    c.restore()


def poly(c, points, col, line=None, lw=1):
    c.move_to(*points[0])
    for p in points[1:]:
        c.line_to(*p)
    c.close_path()
    source(c, col)
    c.fill_preserve()
    if line:
        source(c, line)
        c.set_line_width(lw)
        c.stroke()
    c.new_path()


def glyph(c, s):
    for i, L in enumerate(s):
        if L == ' ':
            continue
        bits = bytes.fromhex(ABC[L])
        for y, b in enumerate(bits):
            for x in range(5):
                if b & 16 >> x:
                    c.rectangle(i * 6 + x, y, 1.014, 1.014)


def title(c, s, x, y, size, top=WHITE, btm='c8ebff', side='5f74ac', z=1):
    c.save()
    c.translate(x, y)
    c.scale(size * z, size * z)
    c.translate(-(len(s) * 6 - 1) / 2, -3.5)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    for dy, cl, lw in [(0.88, INK, 0.89), (0, INK, 0.89), (0.74, side, 0.15), (0.41, side, 0.15), (0, grad(0, 7, top, btm), 0.04)]:
        c.save()
        c.translate(0, dy)
        glyph(c, s)
        source(c, cl)
        c.set_line_width(lw)
        c.stroke_preserve()
        c.fill()
        c.restore()
    c.restore()


def label(c, s, x, y, size, col=WHITE, limit=860, outline=10):
    c.save()
    c.select_font_face('Lato Black')
    c.set_font_size(size)
    u, v, w, h, *_ = c.text_extents(s)
    c.translate(x, y)
    c.scale(min(1, limit / w), 1)
    c.move_to(-u - w / 2, -v - h / 2)
    c.text_path(s)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    if outline:
        source(c, INK)
        c.set_line_width(outline)
        c.stroke_preserve()
    source(c, col)
    c.fill()
    c.restore()


def sparkle(c, x, y, r, col, a=1):
    rect(c, x - r, y - r * 0.18, 2 * r, r * 0.36, col, a)
    rect(c, x - r * 0.18, y - r, r * 0.36, r * 2, col, a)
    rect(c, x - r * 0.46, y - r * 0.46, r * 0.92, 0.92 * r, col, a)


def pine(c, x, y, s, col, edge):
    rect(c, x - s, y - 18 * s, s * 2, s * 18, col)
    for j in range(4):
        for k in range(4):
            w = (j + k + 1) * s
            h = y + s * (-21 + j * 4 + k)
            rect(c, x - w, h, w * 2, s + 1, col)
            rect(c, x - w, h, s * 1.5, s + 1, edge)

@lru_cache(None)
def backdrop(layer):
    r = Random(layer + 234)
    surf = ca.ImageSurface(ca.FORMAT_ARGB32, 1320, 2120)
    c = ca.Context(surf)
    if not layer:
        rect(c, 0, 0, 1320, 2120, grad(0, 1450, '0a0a27', '211650', '3150a0', 'd58ba7', 'ffcd9f'))
        glow(c, 635, 930, 810, '20ebf8', 0.37)
        for i in range(104):
            x = i * 14
            y = 645 + 100 * sin(i * 0.08) + 47 * sin(i * 0.14)
            g = ca.LinearGradient(0, y - 420, 0, y + 100)
            for p, a in [(0, 0), (0.75, 0.07), (0.83, 0.22), (1, 0)]:
                g.add_color_stop_rgba(p, 0.18, 0.94, 0.99, a * (0.7 + r.random() * 0.6))
            rect(c, x, y - 420, 14, 520, g)
        for i in range(240):
            x, y = (r.randrange(1320), r.randrange(1050))
            rect(c, x, y, r.choice([2, 4, 5]), 4, WHITE, r.uniform(0.2, 0.8))
        for i in range(34):
            x, y = (r.randint(0, 1320), r.randint(540, 1010))
            for k in range(3):
                rect(c, x - 26 * k, y + 12 * k, 80 + r.randrange(125), 12, 'ffd7ef', 0.07)
        for j, col in enumerate(['6c66ac', '484d97', '2d3378']):
            for i in range(88):
                x = i * 16
                y = 760 + 97 * j + 190 * (1 - abs(660 - x) / 660) + 81 * sin(i * 0.14 + j) + 21 * sin(i * 0.43 + j) + r.uniform(-23, 23)
                y = 16 * round(y / 16)
                rect(c, x, y, 16, 1150, col)
                rect(c, x, y, 16, 21, 'ffcbd1', 0.15)
            for i in range(42):
                x = r.randint(0, 1320)
                pine(c, x, 1030 + j * 100 + r.randrange(100), r.randint(3, 8), col, col)
    else:
        # Nearer rock spurs, pines, blue cascades and an open valley
        for edge in [0, 1]:
            c.save()
            if edge:
                c.translate(1320, 0)
                c.scale(-1, 1)
            for x in range(0, 520, 40):
                y = 870 + int((x / 520) ** 1.8 * 500) + 40 * edge
                y = y // 40 * 40
                pine(c, x, y + 20, r.randint(7, 14), '181e50', '243773')
                rect(c, x, y, 41, 1210, '17163e')
                for j in range(18):
                    rect(c, x, y + 40 * j, 40, 40, r.choice(['29285b', '2c3061', '191c47', '272455']))
                rect(c, x, y, 40, 17, '59cfbb')
                rect(c, x, y + 17, 40, 22, '227c83')
                if x in (240, 280):
                    rect(c, x, y, 40, 1050, '24bde1' if x == 240 else '387edf')
                    rect(c, x, y, 12, 1040, '7be2ef', 0.66)
                    rect(c, x, y, 40, 12, 'cbffff')
            for x in range(0, 620, 49):
                y = 1360 + r.randrange(120)
                pine(c, x, y + 100, r.randint(9, 21), '11122e', '1a2355')
                rect(c, x, y, 50, 800, '10102c')
            pine(c, 105, 1320, 31, '0d112e', '16234b')
            c.restore()
        rect(c, 0, 1530, 1320, 620, '0b0a26')
        g = ca.LinearGradient(0, 1130, 0, 1670)
        g.add_color_stop_rgba(0, 0.045, 0.04, 0.15, 0)
        g.add_color_stop_rgba(1, 0.045, 0.04, 0.15, 0.97)
        rect(c, 0, 1130, 1320, 1000, g)
    return surf


def landscape(c, t):
    for j in range(2):
        d = 2 * pi * t / 14
        c.set_source_surface(backdrop(j), -120 + (j + 1) * 30 * sin(d), -100 + 22 * cos(d * 2) * j)
        c.paint()
    for j in range(53):
        x = 540 + 523 * sin(426 * j + sin(d) * 0.14)
        y = 840 + 690 * sin(23 * j + sin(2 * d) * 0.13)
        s = 4 + 8 * (0.5 + 0.5 * cos(d * 5 + j))
        sparkle(c, x, y, s, 'ffdf78' if j % 3 else 'adfcff', 0.8)
    for j in [0, 1]:
        x = 120 + 838 * j + 60 * sin(d)
        for k in range(12):
            y = 1050 + (k * 91 + t * 360) % 560
            rect(c, x + 31 * sin(k * 4), y, 7, 34, 'b1fbff', 0.31 * sat((y - 1060) / 100) * sat((1390 - y) / 90))

@lru_cache(None)
def texture(name, face):
    """Load authentic Minecraft/pack face texture when available locally, else procedural art."""
    from whatamicraft.engine.visual.mc_textures import load_face
    loaded = load_face(name, face)
    if loaded is not None:
        return loaded
    surf = ca.ImageSurface(ca.FORMAT_RGB24, 384, 384)
    a = ca.Context(surf)
    a.scale(12, 12)
    rng = Random(83 + face)

    def R(x, y, w, h, color, alpha=1):
        rect(a, x, y, w, h, color, alpha)

    def rim(x, light, dark, w=1):
        n = 32 - 2 * x
        R(x, x, n, w, light)
        R(x, x, w, n, light)
        R(x, 32 - x - w, n, w, dark)
        R(32 - x - w, x, w, n, dark)

    def fleck(step, amount):
        for y in range(0, 32, step):
            for x in range(0, 32, step):
                R(x, y, step, step, rng.choice([INK, WHITE]), amount * rng.random())
    if name == 'mystery':
        R(0, 0, 32, 32, grad(0, 32, '9147ff', '4428b7', '251358'))
        fleck(2, 0.105)
        rim(0, 'e3b9ff', '271446')
        rim(1, 'af69ff', '512092')
        rim(2, '422685', '9b4df1', 0.5)
        for x in [3, 27]:
            for y in [3, 27]:
                R(x, y, 2, 2, '311651')
                R(x, y, 1.7, 1.5, 'ffad35')
                R(x, y, 1.7, 0.6, 'fffad7')
        glow(a, 16, 15, 16, 'ff5ac1', 0.45)
        a.save()
        a.translate(9.5, 6)
        a.scale(2.6, 2.6)
        for dy, cl, lw in [(0.8, '200e46', 0.85), (0, '200e46', 0.85), (0.65, 'cf5828', 0.19), (0, grad(0, 7, 'fffeed', 'ffea67', 'ffb321'), 0.16)]:
            a.save()
            a.translate(0, dy)
            glyph(a, '?')
            source(a, cl)
            a.set_line_width(lw)
            a.stroke_preserve()
            a.fill()
            a.restore()
        a.restore()
    elif name == 'STONE':
        shades = ('808080', '757575', '8a8a8a', '6d6d6d', '929292')
        for y in range(16):
            for x in range(16):
                R(x * 2, y * 2, 2.03, 2.03, shades[(x // 3 + y + rng.randrange(2)) % len(shades)])
    elif name == 'WOOL':
        shades = ('e87ea3', 'df6e96', 'f08fb0', 'd45e88')
        for y in range(16):
            for x in range(16):
                R(x * 2, y * 2, 2.03, 2.03, shades[(x + y * 2 + rng.randrange(2)) % len(shades)])
    elif name == 'GOLD':
        for y in range(16):
            for x in range(16):
                d = min(x, y, 15 - x, 15 - y)
                col = 'fff275' if (x == 0 or y == 0) else 'c98212' if (x == 15 or y == 15) else 'f7cf39' if d == 1 else 'f5bd27'
                R(x * 2, y * 2, 2.03, 2.03, col)
        for sx, sy in ((2, 4), (3, 3), (4, 2), (10, 12), (11, 11), (12, 10)):
            R(sx * 2, sy * 2, 2.03, 2.03, 'fff8b3')
    elif name == 'speaker':
        # Faithful 16x16 Minecraft Note Block: warm mahogany wood with bordered inner grille panel.
        wood = ('694127', '5c3821', '784b2e', '4f2f1b')
        for y in range(16):
            for x in range(16):
                d = min(x, y, 15 - x, 15 - y)
                if d == 0:
                    col = '8a5938' if (x == 0 or y == 0) else '3d2314'
                elif d == 1:
                    col = '59361f'
                elif d == 2:
                    col = '361e11'
                else:
                    col = wood[(x // 2 + y * 3 + rng.randrange(2)) % len(wood)]
                R(x * 2, y * 2, 2.03, 2.03, col)
        if face == 2:
            # Iconic central top slot
            for y in range(6, 10):
                for x in range(6, 10):
                    R(x * 2, y * 2, 2.03, 2.03, '29160c' if 7 <= x <= 8 and 7 <= y <= 8 else '472816')
        else:
            for y in (5, 7, 9, 11):
                for x in range(4, 12):
                    if (x + y) % 2 == 0:
                        R(x * 2, y * 2, 2.03, 2.03, '2b170d')
    elif name in ('jelly', 'honey'):
        # Faithful 16x16 translucent Slime & Honey Blocks with distinct inner core & drips.
        if name == 'jelly':
            outer, border_hi, border_lo = ('7ec862', '89d46c', '73bd57'), 'a6eb8a', '5aa642'
            core = ('55a33b', '4b9433', '62b346')
        else:
            outer, border_hi, border_lo = ('f7b831', 'ffc645', 'e8a422'), 'ffe073', 'cf7c13'
            core = ('d97a12', 'c7680a', 'e88c1a')
        for y in range(16):
            for x in range(16):
                if 3 <= x <= 12 and 3 <= y <= 12:
                    col = core[(x + y * 2 + rng.randrange(2)) % len(core)]
                    if x in (3, 12) or y in (3, 12):
                        col = core[1] if (x == 12 or y == 12) else core[2]
                else:
                    col = outer[(x + y + rng.randrange(2)) % len(outer)]
                R(x * 2, y * 2, 2.03, 2.03, col)
        for i in range(16):
            R(i * 2, 0, 2.03, 2.03, border_hi); R(0, i * 2, 2.03, 2.03, border_hi)
            R(i * 2, 30, 2.03, 2.03, border_lo); R(30, i * 2, 2.03, 2.03, border_lo)
        if name == 'honey' and face != 2:
            # Iconic thick honey drips along top edge
            for x, length in ((1, 4), (2, 6), (3, 5), (6, 4), (7, 7), (8, 5), (11, 4), (12, 6), (13, 4)):
                for dy in range(1, length):
                    R(x * 2, dy * 2, 2.03, 2.03, 'ffcf47' if dy < length - 1 else 'e08914')
        # Crisp glossy corner highlight pixels
        for sx, sy in ((2, 2), (3, 2), (2, 3), (4, 4), (5, 4)):
            R(sx * 2, sy * 2, 2.03, 2.03, 'fffde6' if name == 'honey' else 'e6ffd9')
    elif name in ('base','rod','head'):
        if name=='base':
            R(0,0,32,32,grad(0,32,'76809a','424760','27223d'))
            for i in range(0,32,8):
                R(i,0,4,32,'9392a5',.25)
                R(i,0,1,32,INK,.4)
                R(i,22,2,2,'9eb5c2')
            for j in [2,6,10]:
                R(4,j,24,2,INK)
            rim(0,'abb1bc','181226',.75)
            if face==2:
                R(5,5,22,22,'241832')
                rim(3,'bd8b5d','916338',1)
        else:
            R(0,0,32,32,grad(0,32,'ffc76a','bd6833','854424'))
            for i in range(16):
                R(rng.randrange(26),rng.randrange(32),rng.randrange(3,14),1,'723716',.42)
            if name=='head':
                for x in (3,23):
                    R(x,0,6,32,grad(0,32,'fdf4d7','8291a1','505379'))
                    R(x+2,13,2,6,INK)
                R(0,0,32,6,'8df265')
            rim(0,'ffdc91','5e3326',.8)
    elif name in ('fluff','breast','wing','beak','foot','tuft','eye','shine'):
        colors = {
            'fluff': ('fff38b','ffbf24'), 'breast': ('fffcb2','ffdc62'),
            'wing': ('ffe75b','f69b13'), 'beak': ('ff9e28','ef4c14'),
            'foot': ('ff9e28','e85b16'), 'tuft': ('ffdb46','ff9225'),
            'eye': ('302031','140c24'), 'shine': ('ffffff','fff6e8')
        }
        hi,lo=colors[name]
        R(0,0,32,32,grad(0,32,hi,lo) if face!=2 else hi)
        if name in ('fluff','wing','breast'):
            fleck(4,.035)
            rim(0,hi,lo,1)
    elif name in ('solar','lunar'):
        # Original brass lattice with small glass tiles.
        night = name=='lunar'
        if face == 2:
            R(0,0,32,32,'60331b')
            for y in (1,11,21):
                for x in (1,11,21):
                    R(x,y,10,10,'ab6531')
                    R(x,y,9,9,'ffdb73')
                    R(x+.6,y+.6,8,8,'24305e')
                    R(x+1,y+1,7,7,grad(y,y+8,*(['b2ffff','27caff','294bcb'] if night else ['fffcea','ffdf54','fc9544'])))
                    for i in range(5): R(x+1+i,y+5-i,2,1,WHITE,.7)
            rim(0,'fff1ae','ae5628',1)
        else:
            R(0,0,32,32,grad(0,32,'633114','e28436','74351e'))
            for i in range(26):R(rng.randrange(30),rng.randrange(32),rng.randrange(3,16),1,INK,.22)
            for x in [1,27]:
                R(x,1,4,30,'6b392c')
                R(x+1,2,2,27,'ffbc52')
            for y in (5,19):
                R(0,y,32,2,'6a3b30')
                R(0,y-2,32,2,'ffbe54')
            rim(0,'ffe6a4','492439',1)
    elif name=='handle':
        R(0,0,32,32,grad(0,32,'ed9540','723839','3e2442'))
        for i in range(0,32,6):R(i,0,2,32,'2c172d',.26)
        for y in [1,5,26]:R(0,y,32,2,'ffce75')
        rim(0,'ffcc64','481b1f')
    elif name == 'plinth':
        R(0, 0, 32, 32, grad(0, 32, '514081', '1d1949', '0b0b25'))
        fleck(2, 0.1)
        if face == 2:
            rim(0, '807aba', '524684')
            rim(2, '332655', 'a486de', 0.32)
            rim(3, '6affec', '46b9fe', 0.32)
        else:
            for x in range(0, 32, 4):
                R(x, 0, 0.21, 32, INK, 0.65)
            R(0, 4, 32, 3, '171337')
            R(0, 5, 32, 1.2, '83f9ff')
            R(0, 26, 32, 3, '090922')
            R(0, 1, 32, 1, 'b689ff')
    else:
        from whatamicraft.engine.visual.surfaces import paint
        paint(name,face,rng,R,rim,fleck)
    return surf


class View:
    """Orthographic projection. All faces of a shot share a camera."""

    def __init__(self, c, x, y, scale, yaw, pitch):
        self.c = c
        self.x = x
        self.y = y
        self.k = scale
        self.co = cos(yaw)
        self.si = sin(yaw)
        self.h = sin(pitch)
        self.v = cos(pitch)

    def p(self, x, y, z):
        return (self.x + self.k * (x * self.co - z * self.si), self.y + self.k * ((x * self.si + z * self.co) * self.h - y * self.v))

    def block(self, name, x, y, z, w=1, h=1, flash=0):
        # A subpixel object at the beginning of a tween may have a singular transform.
        if self.k * min(w,h) < 1.5:
            return
        c = self.c
        u = w / 2
        v = h / 2

        def p(i, j, k):
            return self.p(x + i * u, y + j * v, z + k * u)

        def plane(face, a, b, d, shade):
            pts = [a, b, (b[0] + d[0] - a[0], b[1] + d[1] - a[1]), d]
            poly(c, pts, INK, INK, self.k * min(0.022,w*0.065))
            c.save()
            c.transform(ca.Matrix((b[0] - a[0]) / 384, (b[1] - a[1]) / 384, (d[0] - a[0]) / 384, (d[1] - a[1]) / 384, *a))
            c.set_source_surface(texture(name, face))
            c.get_source().set_extend(ca.EXTEND_PAD)
            c.rectangle(0, 0, 384, 384)
            c.clip()
            c.paint()
            rect(c, 0, 0, 384, 384, '10092f', shade)
            rect(c, 0, 0, 384, 384, 'fff1cd', flash)
            c.restore()
        # All four sides are intentionally related, including during the spin.
        co = 1 if self.co >= 0 else -1
        si = 1 if self.si >= 0 else -1
        if abs(self.co) > 0.003:
            plane(0, p(-co, 1, co), p(co, 1, co), p(-co, -1, co), 0.35 * abs(self.si) ** 2)
        if abs(self.si) > 0.003:
            plane(1, p(si, 1, si), p(si, 1, -si), p(si, -1, si), 0.35 * abs(self.co) ** 2)
        plane(2, p(-1, 1, -1), p(1, 1, -1), p(-1, 1, 1), 0)
