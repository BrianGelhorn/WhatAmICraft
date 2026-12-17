"""Deterministic Cairo renderer for high-CTR, viral WhatAmICraft thumbnails.

Supports 4 reusable styles (`split_peek`, `macro_zoom`, `versus_bait`, `danger_clue`),
9:16 vertical covers (1080x1920, safe-zoned for 4:5/1:1 profile grids) and 16:9
landscape covers (1280x720), plus a side-by-side 4-variant contact sheet CLI.
"""
import argparse
from math import atan2, cos, pi, sin
from pathlib import Path
from random import Random
import cairo as ca

from whatamicraft.engine.visual.animation_life import acting
from whatamicraft.engine.visual.art import INK, WHITE, View, glow, grad, poly, rect, rgb, source, sparkle
from whatamicraft.engine.visual.epilogues import platform
from whatamicraft.engine.visual.scene import duck
from whatamicraft.engine.script.thumbnail_specs import (
    THUMBNAIL_STYLES,
    ThumbnailPlan,
    build_thumbnail_plan,
)

# --- Low-level Cairo graphic primitives ---

def _rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, pi / 2)
    c.arc(x + r, y + h - r, r, pi / 2, pi)
    c.arc(x + r, y + r, r, pi, 3 * pi / 2)
    c.close_path()


def _impact_text(c, text, x, y, size, top_col, bot_col, *, limit=920, outline=24, shadow=12, angle=0.0):
    """Bold Lato Black viral headline with 3D drop shadow, thick INK outline & vertical gradient."""
    if not text:
        return
    c.save()
    c.translate(x, y)
    if angle:
        c.rotate(angle)
    c.select_font_face('Lato Black')
    c.set_font_size(size)
    u, v, w, h, *_ = c.text_extents(text)
    sx = min(1.0, limit / max(w, 1.0))
    c.scale(sx, 1.0)
    ox, oy = -u - w / 2, -v - h / 2
    c.set_line_join(ca.LINE_JOIN_ROUND)
    c.set_line_cap(ca.LINE_CAP_ROUND)

    # 1. Deep 3D extruded shadow
    c.save()
    c.translate(shadow * 0.45, shadow)
    c.move_to(ox, oy)
    c.text_path(text)
    source(c, INK, 0.96)
    c.set_line_width(outline + 4)
    c.stroke_preserve()
    c.fill()
    c.restore()

    # 2. Thick dark outer stroke
    c.move_to(ox, oy)
    c.text_path(text)
    source(c, INK, 1.0)
    c.set_line_width(outline)
    c.stroke_preserve()

    # 3. Vivid gradient fill
    g = grad(oy + v, oy + v + h, top_col, bot_col)
    c.set_source(g)
    c.fill_preserve()

    # 4. Crisp subtle top highlight rim
    c.save()
    c.clip()
    rect(c, ox + u - 20, oy + v - 6, w + 40, h * 0.24, WHITE, 0.24)
    c.restore()
    c.new_path()
    c.restore()


def _sticker_pill(c, text, x, y, bg, fg, *, font_size=40, pad_x=34, pad_y=16, angle=-0.045, glow_col=None):
    """Skewed high-contrast viral badge pill (e.g. 'ONLY 1% KNOW', '3 -> 2 -> 1 PTS')."""
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.select_font_face('Lato Black')
    c.set_font_size(font_size)
    u, v, w, h, *_ = c.text_extents(text)
    bw, bh = w + pad_x * 2, h + pad_y * 2
    if glow_col:
        glow(c, 0, 0, max(bw, bh) * 0.82, glow_col, 0.42, 0.52)

    # Drop shadow
    _rrect(c, -bw / 2 + 5, -bh / 2 + 9, bw, bh, bh * 0.38)
    source(c, INK, 0.92)
    c.fill()

    # Pill body + thick dark outline
    _rrect(c, -bw / 2, -bh / 2, bw, bh, bh * 0.38)
    source(c, bg, 1.0)
    c.fill_preserve()
    source(c, INK, 1.0)
    c.set_line_width(9)
    c.stroke()

    # Gloss highlight strip
    c.save()
    _rrect(c, -bw / 2 + 6, -bh / 2 + 5, bw - 12, bh * 0.34, bh * 0.22)
    source(c, WHITE, 0.26)
    c.fill()
    c.restore()

    # Crisp label inside pill
    c.move_to(-u - w / 2, -v - h / 2)
    c.text_path(text)
    source(c, fg, 1.0)
    c.fill()
    c.restore()


def _sunburst(c, cx, cy, radius, col, *, rays=18, alpha=0.14, phase=0.0):
    c.save()
    c.translate(cx, cy)
    step = 2 * pi / rays
    for i in range(rays):
        a0 = i * step + phase
        a1 = a0 + step * 0.44
        g = ca.RadialGradient(0, 0, radius * 0.08, 0, 0, radius)
        g.add_color_stop_rgba(0, *rgb(col), alpha * 1.45)
        g.add_color_stop_rgba(0.55, *rgb(col), alpha * 0.65)
        g.add_color_stop_rgba(1, *rgb(col), 0.0)
        c.move_to(0, 0)
        c.line_to(cos(a0) * radius, sin(a0) * radius)
        c.line_to(cos(a1) * radius, sin(a1) * radius)
        c.close_path()
        c.set_source(g)
        c.fill()
    c.restore()


def _backdrop(c, plan: ThumbnailPlan, w: int, h: int, cx: float, cy: float):
    th = plan.theme
    g = ca.LinearGradient(0, 0, 0, h)
    g.add_color_stop_rgb(0.0, *rgb(th.bg_top))
    g.add_color_stop_rgb(0.52, *rgb(th.bg_mid))
    g.add_color_stop_rgb(1.0, *rgb(th.bg_bot))
    c.set_source(g)
    c.paint()

    # Kinetic comic sunburst behind subject
    _sunburst(c, cx, cy, max(w, h) * 0.85, th.ray, rays=20, alpha=0.15, phase=(plan.seed % 17) * 0.08)

    # Dual-tone hero halo
    glow(c, cx, cy, min(w, h) * 0.66, th.accent, 0.52)
    glow(c, cx + 110, cy - 130, min(w, h) * 0.44, th.accent_alt, 0.25)

    # Subtle voxel skyline near bottom for WhatAmICraft world cohesion
    rng = Random(plan.seed ^ 0x5A17)
    base_y = int(h * 0.68)
    col_w = max(56, w // 12)
    for layer, (alpha, y_off) in enumerate(((0.55, 0), (0.82, int(h * 0.07)))):
        for j in range(-1, w // col_w + 2):
            bx = j * col_w
            by = base_y + y_off + rng.randint(-65, 85)
            rect(c, bx, by, col_w + 2, h - by, th.bg_bot, alpha)
            rect(c, bx, by, col_w + 2, 7, th.accent, 0.24 - layer * 0.08)

    # Top and bottom contrast vignettes so text & badges always pop cleanly
    top_v = ca.LinearGradient(0, 0, 0, h * 0.34)
    top_v.add_color_stop_rgba(0, *rgb('060512'), 0.88)
    top_v.add_color_stop_rgba(1, *rgb('060512'), 0.0)
    rect(c, 0, 0, w, h * 0.34, top_v)

    bot_v = ca.LinearGradient(0, h * 0.72, 0, h)
    bot_v.add_color_stop_rgba(0, *rgb('060512'), 0.0)
    bot_v.add_color_stop_rgba(1, *rgb('060512'), 0.90)
    rect(c, 0, h * 0.72, w, h * 0.28, bot_v)


def _particles(c, plan: ThumbnailPlan, cx: float, cy: float, spread_x: float, spread_y: float):
    """Family-matched atmospheric particles concentrated around the hero subject."""
    rng = Random(plan.seed ^ 0xC0FFEE)
    th = plan.theme
    kind = th.particle
    for i in range(26):
        ang = rng.uniform(0, 2 * pi)
        dist = rng.uniform(0.46, 1.08)
        px = cx + cos(ang) * spread_x * dist
        py = cy + sin(ang) * spread_y * dist
        s = rng.uniform(7, 22)
        a = rng.uniform(0.55, 0.95)
        if kind in ('embers', 'soul'):
            col = th.accent_alt if i % 3 == 0 else th.accent
            glow(c, px, py, s * 2.2, col, a * 0.45)
            rect(c, px - s / 2, py - s / 2, s, s * 1.35, col, a)
            rect(c, px - s / 4, py - s / 4, s * 0.5, s * 0.5, WHITE, a * 0.8)
        elif kind == 'bubbles':
            c.save()
            c.set_source_rgba(*rgb(th.accent), a * 0.28)
            c.arc(px, py, s, 0, 2 * pi)
            c.fill_preserve()
            c.set_source_rgba(*rgb(WHITE), a * 0.85)
            c.set_line_width(3)
            c.stroke()
            c.set_source_rgba(*rgb(WHITE), a * 0.9)
            c.arc(px - s * 0.32, py - s * 0.32, s * 0.24, 0, 2 * pi)
            c.fill()
            c.restore()
        elif kind == 'frost':
            sparkle(c, px, py, s * 1.1, 'd8ffff' if i % 2 else th.accent, a)
        elif kind == 'notes':
            col = th.accent_alt if i % 2 else th.accent
            rect(c, px, py, s * 0.85, s * 0.65, col, a)
            rect(c, px + s * 0.65, py - s * 1.3, s * 0.24, s * 1.6, col, a)
            rect(c, px + s * 0.65, py - s * 1.3, s * 0.8, s * 0.32, WHITE, a * 0.85)
        elif kind == 'runes':
            col = th.accent if i % 2 else th.accent_alt
            glow(c, px, py, s * 1.8, col, a * 0.4)
            poly(c, [(px, py - s), (px + s * 0.7, py), (px, py + s), (px - s * 0.7, py)], col, WHITE, 2)
        else:
            col = th.accent_alt if i % 2 else WHITE
            sparkle(c, px, py, s * 1.05, col, a)


def _curved_arrow(c, x0, y0, cx, cy, x1, y1, *, fill='ff2e3b', highlight='ffde4a'):
    """Chunky hand-drawn-style curved viral arrow with thick dark outline & specular shine."""
    c.save()
    c.set_line_cap(ca.LINE_CAP_ROUND)
    c.set_line_join(ca.LINE_JOIN_ROUND)

    # Tangent direction at tip for clean arrowhead orientation
    ang = atan2(y1 - cy, x1 - cx)
    head = 62
    left = (x1 - head * cos(ang - 0.58), y1 - head * sin(ang - 0.58))
    right = (x1 - head * cos(ang + 0.58), y1 - head * sin(ang + 0.58))

    # Glow behind arrow
    glow(c, (x0 + x1) / 2, (y0 + y1) / 2, 165, fill, 0.34)

    def _draw_stroke(col, width, dx=0, dy=0):
        c.save()
        c.translate(dx, dy)
        c.move_to(x0, y0)
        c.curve_to(cx, cy, cx, cy, x1 - cos(ang) * 26, y1 - sin(ang) * 26)
        source(c, col)
        c.set_line_width(width)
        c.stroke()
        poly(c, [(x1 + cos(ang) * 10, y1 + sin(ang) * 10), left, right], col, col, width * 0.28)
        c.restore()

    # Drop shadow -> thick INK outline -> vivid red/orange body -> bright yellow inner highlight
    _draw_stroke(INK, 44, 6, 10)
    _draw_stroke(INK, 42, 0, 0)
    _draw_stroke(fill, 26, 0, 0)

    c.move_to(x0, y0)
    c.curve_to(cx, cy, cx, cy, x1 - cos(ang) * 32, y1 - sin(ang) * 32)
    source(c, highlight, 0.85)
    c.set_line_width(9)
    c.stroke()
    c.restore()


def _pixel_reaction(c, x, y, text='?!', col='ffde4a', size=78, angle=0.14):
    """Bold comic reaction pop ('?!', '?', '!') floating near the duck."""
    _impact_text(c, text, x, y, size, WHITE, col, limit=240, outline=18, shadow=8, angle=angle)


def _viral_duck(c, x, y, scale, pose: str, seed: int, *, ledge_w: float = 132):
    """Expressive oversized WhatAmICraft duck grounded on a visible physical ledge."""
    if ledge_w > 0:
        platform(c, x, y + 12, ledge_w)
        glow(c, x, y + 6, ledge_w * 0.65, INK, 0.72, 0.16)

    face = acting(f'thumb:{seed}:{pose}', 1.35, 0.55, 0.72)
    if pose == 'shocked':
        duck(c, x, y, scale, -0.44, 0.75, 0.12, face=face, roll=-0.10, reach=0.85)
        # Sweat/shock sparks around duck head
        for dy, dx in ((-scale * 1.10, -scale * 0.44), (-scale * 0.90, -scale * 0.54)):
            poly(c, [(x + dx, y + dy - 12), (x + dx + 10, y + dy + 8), (x + dx - 10, y + dy + 8)], '6ef5ff', INK, 4)
        _pixel_reaction(c, x - scale * 0.10, y - scale * 1.32, '?!', 'ffde4a', size=int(scale * 0.48), angle=-0.14)
    elif pose == 'detective':
        duck(c, x, y, scale, -0.56, 0.35, 0.08, face=face, roll=0.09, reach=0.65)
        _pixel_reaction(c, x - scale * 0.34, y - scale * 1.24, '?', '67ffe3', size=int(scale * 0.50), angle=-0.15)
    elif pose == 'pointing':
        duck(c, x, y, scale, -0.52, 0.55, 0.10, face=face, roll=-0.06, reach=0.95)
        _pixel_reaction(c, x - scale * 0.38, y - scale * 1.22, '?!', 'ff5e4d', size=int(scale * 0.46), angle=-0.12)
    else:  # 'peek'
        duck(c, x, y, scale, -0.35, 0.48, 0.06, face=face, roll=0.12, reach=0.55)
        _pixel_reaction(c, x - scale * 0.52, y - scale * 1.04, '!', 'ffde4a', size=int(scale * 0.50), angle=-0.16)


# --- Spoiler-free mystery icons & censored mosaic helpers (NEVER reads plan.material) ---

def _clue_emblem(c, kind: str, cx: float, cy: float, r: float, accent: str, accent_alt: str):
    """Crisp pixel-art thematic emblem (flame, frost, drop, bolt, note, star) — zero block spoiler."""
    c.save()
    c.translate(cx, cy)
    u = r / 5.5
    if kind in ('embers', 'soul'):
        # Pixel flame silhouette
        rows = (
            '0001000',
            '0011000',
            '0112100',
            '1122110',
            '1123211',
            '1233321',
            '0123210',
            '0012100',
        )
        pal = {'1': accent, '2': accent_alt, '3': WHITE}
    elif kind == 'frost':
        rows = (
            '0001000',
            '1001001',
            '0102010',
            '1123211',
            '0102010',
            '1001001',
            '0001000',
        )
        pal = {'1': accent, '2': 'd4ffff', '3': WHITE}
    elif kind == 'bubbles':
        rows = (
            '0001000',
            '0011100',
            '0112110',
            '1123111',
            '1121111',
            '0111110',
            '0011100',
        )
        pal = {'1': accent, '2': 'b8ffff', '3': WHITE}
    elif kind == 'notes':
        rows = (
            '0001111',
            '0001001',
            '0001001',
            '0001001',
            '0111011',
            '1221122',
            '0110011',
        )
        pal = {'1': accent, '2': accent_alt}
    elif kind == 'petals':
        rows = (
            '0011100',
            '0122210',
            '1223221',
            '0122210',
            '0011100',
            '0001000',
            '0011000',
        )
        pal = {'1': accent, '2': accent_alt, '3': WHITE}
    else:
        # High-energy lightning / mystery spark
        rows = (
            '0001110',
            '0012200',
            '0123100',
            '1233210',
            '0012200',
            '0121000',
            '1210000',
        )
        pal = {'1': accent, '2': accent_alt, '3': WHITE}

    h_rows = len(rows)
    w_cols = len(rows[0])
    ox = -w_cols * u / 2
    oy = -h_rows * u / 2
    glow(c, 0, 0, r * 1.45, accent, 0.65)
    # Dark outline pass then bright fill pass
    for outline_pass in (True, False):
        pad = u * 0.28 if outline_pass else 0
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch != '0':
                    col = INK if outline_pass else pal[ch]
                    rect(c, ox + i * u - pad, oy + j * u - pad, u + 2 * pad + 0.5, u + 2 * pad + 0.5, col)
    c.restore()


def _mystery_silhouette_cube(c, cx: float, cy: float, size: float, yaw: float, pitch: float, rim_col: str):
    """Dark locked silhouette cube with neon rim glow and giant '?' (never reveals real block)."""
    v = View(c, cx, cy, size, yaw, pitch)
    glow(c, cx, cy, size * 0.78, rim_col, 0.52)

    def _face(pts, fill_col):
        poly(c, pts, fill_col, INK, size * 0.032)
        c.save()
        c.move_to(*pts[0])
        for px, py in pts[1:]:
            c.line_to(px, py)
        c.close_path()
        source(c, rim_col, 0.82)
        c.set_line_width(size * 0.015)
        c.stroke()
        c.restore()

    u = 0.5
    co = 1 if v.co >= 0 else -1
    si = 1 if v.si >= 0 else -1
    if abs(v.co) > 0.003:
        _face([v.p(-co * u, u, co * u), v.p(co * u, u, co * u),
               v.p(co * u, -u, co * u), v.p(-co * u, -u, co * u)], '171229')
    if abs(v.si) > 0.003:
        _face([v.p(si * u, u, si * u), v.p(si * u, u, -si * u),
               v.p(si * u, -u, -si * u), v.p(si * u, -u, si * u)], '0e0b1c')
    _face([v.p(-u, u, -u), v.p(u, u, -u), v.p(u, u, u), v.p(-u, u, u)], '241c3d')
    _impact_text(c, '?', cx, cy + size * 0.08, int(size * 0.56), WHITE, rim_col, limit=size * 0.6, outline=16, shadow=7)


# --- 4 Viral Hero Compositions (100% Spoiler-Free: NEVER draws plan.material) ---

def _hero_split_peek(c, plan: ThumbnailPlan, cx: float, cy: float, size: float):
    """Giant 3D mystery cube cracking open with blazing family energy & '???' core (zero spoiler)."""
    th = plan.theme
    yaw, pitch = 0.56, 0.34
    v = View(c, cx, cy, size, yaw, pitch)

    # Ground shadow + intense rim glow
    glow(c, cx, cy + size * 0.72, size * 0.68, INK, 0.82, 0.22)
    glow(c, cx, cy, size * 0.98, th.accent, 0.58)

    # Full mystery cube base
    v.block('mystery', 0, 0, 0)

    # Jagged diagonal energy fissure revealing glowing cosmic mystery core (NO real block texture!)
    crack = [
        v.p(-0.18, 0.52, -0.52),
        v.p(0.52, 0.52, -0.52),
        v.p(0.52, 0.52, 0.52),
        v.p(0.52, -0.22, 0.52),
        v.p(0.24, -0.04, 0.52),
        v.p(0.32, 0.16, 0.52),
        v.p(0.05, 0.24, 0.52),
        v.p(0.14, 0.42, 0.52),
    ]
    c.save()
    c.move_to(*crack[0])
    for px, py in crack[1:]:
        c.line_to(px, py)
    c.close_path()
    c.clip()

    # Deep dark energy core + radiating sunburst + abstract blurred mosaic squares + glowing '?'
    rect(c, cx - size, cy - size, size * 2, size * 2, th.bg_bot)
    core_x, core_y = v.p(0.26, 0.22, 0.30)
    _sunburst(c, core_x, core_y, size * 0.9, th.accent, rays=14, alpha=0.45)
    glow(c, core_x, core_y, size * 0.52, th.accent, 0.92)
    glow(c, core_x, core_y, size * 0.28, th.accent_alt, 0.88)
    rng = Random(plan.seed ^ 0xBEEF)
    cell = size * 0.085
    for gx in range(-4, 5):
        for gy in range(-4, 5):
            col = rng.choice((th.bg_top, th.accent, th.accent_alt, th.bg_mid))
            rect(c, core_x + gx * cell, core_y + gy * cell, cell + 1, cell + 1, col, rng.uniform(0.18, 0.42))
    _clue_emblem(c, th.particle, core_x + size * 0.04, core_y - size * 0.05, size * 0.17, th.accent, th.accent_alt)
    c.restore()

    # Glowing fracture seam across BOTH top face and front face (dark bevel + accent neon + white hot core)
    seam = [crack[0], crack[7], crack[6], crack[5], crack[4], crack[3]]
    c.save()
    c.set_line_join(ca.LINE_JOIN_ROUND)
    c.set_line_cap(ca.LINE_CAP_ROUND)
    for col, lw, a in ((INK, 22, 0.95), (th.accent, 13, 0.95), (WHITE, 5, 0.98)):
        c.move_to(*seam[0])
        for px, py in seam[1:]:
            c.line_to(px, py)
        source(c, col, a)
        c.set_line_width(lw)
        c.stroke()
    c.restore()

    # Flying purple mystery shards bursting away from the crack
    rng = Random(plan.seed ^ 0x991)
    for px, py in seam[1:-1]:
        glow(c, px, py, 74, th.accent_alt, 0.48)
        for _ in range(2):
            sx = px + rng.uniform(35, 115)
            sy = py + rng.uniform(-75, 55)
            sh = rng.uniform(14, 28)
            poly(c, [(sx, sy), (sx + sh, sy - sh * 0.4), (sx + sh * 0.7, sy + sh * 0.8)], '8a42ff', INK, 4)
            sparkle(c, sx + sh * 0.4, sy - sh * 0.2, sh * 0.55, th.accent_alt, 0.92)


def _hero_macro_zoom(c, plan: ThumbnailPlan, cx: float, cy: float, size: float):
    """Giant high-gloss magnifying glass showing a censored 5x5 mosaic + glowing '???' scanner (zero spoiler)."""
    th = plan.theme

    # Shadowed mystery cube subtly offset behind the lens
    glow(c, cx - 25, cy + size * 0.62, size * 0.65, INK, 0.78, 0.22)
    View(c, cx - 34, cy + 28, size * 0.88, 0.48, 0.34).block('mystery', 0, 0, 0)
    glow(c, cx - 34, cy + 28, size * 0.72, INK, 0.40)

    lx, ly = cx + 24, cy - 18
    r = size * 0.54

    # Handle extending down-right
    c.save()
    c.translate(lx, ly)
    c.rotate(0.76)
    glow(c, r * 1.45, 0, 95, INK, 0.65)
    _rrect(c, r * 0.92, -30, r * 0.92, 60, 26)
    source(c, INK, 1.0)
    c.set_line_width(22)
    c.stroke_preserve()
    source(c, grad(-30, 30, 'ffe480', 'c9731c', '5e2b12'))
    c.fill()
    _rrect(c, r * 0.96, -16, r * 0.82, 13, 6)
    source(c, WHITE, 0.42)
    c.fill()
    c.restore()

    # Lens aura + circular clip with censored pixel mosaic (NO real block texture!)
    glow(c, lx, ly, r * 1.66, th.accent, 0.62)
    c.save()
    c.arc(lx, ly, r, 0, 2 * pi)
    c.clip()
    rect(c, lx - r, ly - r, r * 2, r * 2, th.bg_bot)

    # Stylized 6x6 censored mosaic grid derived purely from generic family colors
    rng = Random(plan.seed ^ 0x4A11)
    cells = 6
    step = (r * 2) / cells
    palette = (th.bg_top, th.bg_mid, th.accent, th.accent_alt, th.ray)
    for gy in range(cells):
        for gx in range(cells):
            dist = ((gx + 0.5 - cells / 2) ** 2 + (gy + 0.5 - cells / 2) ** 2) ** 0.5
            col = rng.choice(palette[2:] if dist < 1.9 else palette[:3])
            rect(c, lx - r + gx * step, ly - r + gy * step, step + 1, step + 1, col, 0.78 if dist < 2.2 else 0.52)

    # Dark vignette ring + centered glowing mystery '???' + scan lines
    glow(c, lx, ly, r * 0.82, INK, 0.52)
    for sy in range(int(ly - r), int(ly + r), 18):
        rect(c, lx - r, sy, r * 2, 4, INK, 0.16)
    _impact_text(c, '???', lx, ly + 4, int(r * 0.78), WHITE, th.accent_alt, limit=r * 1.55, outline=20, shadow=9, angle=-0.05)

    # Curved glass specular reflection
    c.save()
    c.translate(lx - r * 0.32, ly - r * 0.36)
    c.rotate(-0.55)
    c.scale(1.0, 0.42)
    c.arc(0, 0, r * 0.56, 0, 2 * pi)
    source(c, WHITE, 0.24)
    c.fill()
    c.restore()

    # Sniper/scanner reticle ticks
    c.set_source_rgba(*rgb(WHITE), 0.80)
    c.set_line_width(6)
    for d in (-1, 1):
        c.move_to(lx + d * (r * 0.62), ly)
        c.line_to(lx + d * (r * 0.84), ly)
        c.move_to(lx, ly + d * (r * 0.62))
        c.line_to(lx, ly + d * (r * 0.84))
    c.stroke()
    c.restore()

    # Chunky outer chrome/gold lens bezel
    c.save()
    c.arc(lx, ly, r + 4, 0, 2 * pi)
    source(c, INK, 1.0)
    c.set_line_width(36)
    c.stroke()
    c.arc(lx, ly, r + 2, 0, 2 * pi)
    source(c, grad(ly - r, ly + r, WHITE, th.accent_alt, th.accent))
    c.set_line_width(20)
    c.stroke()
    c.arc(lx, ly, r - 8, 0, 2 * pi)
    source(c, INK, 0.85)
    c.set_line_width(5)
    c.stroke()
    c.restore()

    sparkle(c, lx - r * 0.68, ly - r * 0.68, 30, WHITE, 0.96)
    sparkle(c, lx + r * 0.74, ly - r * 0.52, 22, th.accent_alt, 0.92)


def _hero_versus_bait(c, plan: ThumbnailPlan, cx: float, cy: float, size: float, w: int, h: int):
    """High-CTR comparison: Glowing Mystery Cube VS Shadowed Trap Silhouette (zero block spoiler)."""
    th = plan.theme

    # Soft glowing dual-color battle aura (keeps top headline and bottom HUD clean!)
    glow(c, cx - size * 0.55, cy, size * 1.05, th.accent, 0.38)
    glow(c, cx + size * 0.62, cy + size * 0.08, size * 1.08, 'ff2442', 0.44)

    # Jagged electric lightning divider framed cleanly within the hero stage
    bolt = [
        (cx + 68, cy - size * 0.68),
        (cx + 8, cy - size * 0.24),
        (cx + 46, cy - size * 0.17),
        (cx - 22, cy + size * 0.22),
        (cx + 18, cy + size * 0.30),
        (cx - 56, cy + size * 0.72),
    ]
    c.save()
    c.set_line_join(ca.LINE_JOIN_ROUND)
    for col, lw in ((INK, 26), (th.accent_alt, 14), (WHITE, 5)):
        c.move_to(*bolt[0])
        for px, py in bolt[1:]:
            c.line_to(px, py)
        source(c, col)
        c.set_line_width(lw)
        c.stroke()
    c.restore()

    # Left hero: Pure glowing '?' Mystery Cube (ZERO texture peek!)
    lx, ly = cx - size * 0.56, cy - size * 0.14
    glow(c, lx, ly, size * 0.76, th.accent, 0.68)
    View(c, lx, ly, size * 0.78, 0.52, 0.34).block('mystery', 0, 0, 0)
    sparkle(c, lx + size * 0.26, ly - size * 0.36, 26, th.accent_alt, 0.95)

    # Right rival: Dark locked mystery silhouette cube + bold red X + 'TRAP?' stamp
    rx, ry = cx + size * 0.56, cy + size * 0.18
    _mystery_silhouette_cube(c, rx, ry, size * 0.68, -0.46, 0.34, 'ff3855')

    # Big, chunky red X with bold pure-black outer border & drop shadow
    xr = size * 0.31
    c.save()
    c.set_line_cap(ca.LINE_CAP_ROUND)
    c.set_line_join(ca.LINE_JOIN_ROUND)
    glow(c, rx, ry, size * 0.44, 'ff1e38', 0.45)

    def _x_paths(dx=0.0, dy=0.0):
        c.move_to(rx - xr + dx, ry - xr + dy)
        c.line_to(rx + xr + dx, ry + xr + dy)
        c.move_to(rx + xr + dx, ry - xr + dy)
        c.line_to(rx - xr + dx, ry + xr + dy)

    # Drop shadow
    _x_paths(5, 9)
    source(c, '000000', 0.85)
    c.set_line_width(58)
    c.stroke()

    # Thick pure-black outer border -> vivid crimson fill -> glossy highlight
    for col, lw in (('000000', 54), ('ff1c36', 32), ('ff8fa0', 8)):
        _x_paths()
        source(c, col)
        c.set_line_width(lw)
        c.stroke()
    c.restore()
    _sticker_pill(c, 'NOT THIS?', rx, ry + size * 0.47, 'ff2442', WHITE, font_size=34, pad_x=22, pad_y=11, angle=0.07)

    # Center VS emblem
    c.save()
    glow(c, cx, cy, 108, th.accent_alt, 0.55)
    c.arc(cx, cy, 62, 0, 2 * pi)
    source(c, INK)
    c.set_line_width(16)
    c.stroke_preserve()
    source(c, grad(cy - 60, cy + 60, 'fff59e', 'ff8c1a'))
    c.fill()
    c.restore()
    _impact_text(c, 'VS', cx, cy + 2, 58, WHITE, 'fff2b2', limit=110, outline=13, shadow=5, angle=-0.08)

    # Curved viral arrow pointing toward the glowing mystery cube
    _curved_arrow(c, rx - 20, ry - size * 0.54, cx + 25, cy - size * 0.72, lx + size * 0.24, ly - size * 0.16)


def _hero_danger_clue(c, plan: ThumbnailPlan, cx: float, cy: float, size: float):
    """High-voltage target vortex + mystery breach with thematic clue emblem + giant viral arrow (zero spoiler)."""
    th = plan.theme

    # Concentric glowing radar rings behind cube
    for rad, lw, a in ((size * 0.92, 6, 0.26), (size * 0.74, 9, 0.42), (size * 0.58, 5, 0.55)):
        c.save()
        c.arc(cx, cy, rad, 0, 2 * pi)
        source(c, th.accent, a)
        c.set_line_width(lw)
        c.stroke()
        c.restore()

    glow(c, cx, cy + size * 0.68, size * 0.66, INK, 0.80, 0.22)
    glow(c, cx, cy, size * 0.94, th.accent, 0.58)

    # Hero cube slightly rotated for urgency
    v = View(c, cx, cy + 16, size * 0.96, 0.64, 0.36)
    v.block('mystery', 0, 0, 0)

    # Blown-out glowing energy cavity on front-left face (NO real block texture!)
    hole = [
        v.p(-0.44, 0.46, 0.5),
        v.p(0.28, 0.46, 0.5),
        v.p(0.14, 0.10, 0.5),
        v.p(0.30, -0.18, 0.5),
        v.p(-0.18, -0.34, 0.5),
        v.p(-0.44, -0.05, 0.5),
    ]
    c.save()
    c.move_to(*hole[0])
    for px, py in hole[1:]:
        c.line_to(px, py)
    c.close_path()
    c.clip()
    hx, hy = v.p(-0.10, 0.08, 0.5)
    rect(c, hx - size * 0.6, hy - size * 0.6, size * 1.2, size * 1.2, th.bg_bot)
    _sunburst(c, hx, hy, size * 0.55, th.accent, rays=12, alpha=0.45)
    _clue_emblem(c, th.particle, hx, hy, size * 0.21, th.accent, th.accent_alt)
    c.restore()

    # Neon cracked border around breach
    c.save()
    c.set_line_join(ca.LINE_JOIN_ROUND)
    for col, lw in ((INK, 18), (th.accent_alt, 9), (WHITE, 3.5)):
        c.move_to(*hole[0])
        for px, py in hole[1:]:
            c.line_to(px, py)
        c.close_path()
        source(c, col)
        c.set_line_width(lw)
        c.stroke()
    c.restore()

    # Giant curved viral arrow sweeping cleanly from right-side into the mystery breach!
    tip_x, tip_y = v.p(0.06, 0.08, 0.5)
    _curved_arrow(
        c,
        cx + size * 0.94, cy - size * 0.10,
        cx + size * 0.76, cy - size * 0.54,
        tip_x + 42, tip_y - 12,
    )

    # Duck perched cleanly on the upper-left top face of the cube, clear of both headline and arrow!
    dx, dy = v.p(-0.08, 0.5, -0.05)
    _viral_duck(c, dx, dy + 6, size * 0.36, 'peek', plan.seed, ledge_w=0)


# --- Bottom Points HUD (safe-zone anchored) ---

def _points_bar(c, cx: float, y: float, accent: str, accent_alt: str, *, scale: float = 1.0):
    """Compact glowing '3 PTS • 2 PTS • 1 PT' strip that screams quiz format instantly."""
    c.save()
    c.translate(cx, y)
    c.scale(scale, scale)
    labels = (('3 PTS', accent_alt), ('2 PTS', accent), ('1 PT', 'ff5978'))
    gap = 205
    for idx, (txt, col) in enumerate(labels):
        px = (idx - 1) * gap
        _rrect(c, px - 86, -32, 172, 64, 22)
        source(c, INK, 0.92)
        c.fill_preserve()
        source(c, col, 0.96)
        c.set_line_width(6)
        c.stroke()
        _impact_text(c, txt, px, 2, 38, WHITE, col, limit=148, outline=10, shadow=3)
    c.restore()


# --- Main Vertical (9:16) and Landscape (16:9) Compositors ---

def _concept_cover(c, plan, cx, cy, scale=1.):
    """Editorial layouts, drawn without reading the answer or its material."""
    c.save();c.translate(cx,cy);c.scale(scale,scale)
    th = plan.theme
    if plan.style == 'close_up':
        _sunburst(c,-70,-40,810,th.accent_alt,rays=13,alpha=.26)
        glow(c,-100,0,508,th.accent,.63)
        duck(c,-90,356,568,-.29,.97,.05,face=acting('close',1.35,.55,.72),roll=-.12,reach=.86)
        _mystery_silhouette_cube(c,282,92,222,.41,.32,th.accent_alt)
        _pixel_reaction(c,270,-192,'?!',th.accent_alt,154,.14)
    else:
        c.rotate(-.085)
        for offset,color in ((28,INK),(13,'bd8f51'),(0,'ffecbd')):
            _rrect(c,-387,-319+offset,774,635,28);source(c,color);c.fill()
        rect(c,-356,-263,712,460,'191531');_sunburst(c,0,-36,350,th.accent,rays=14,alpha=.22)
        _mystery_silhouette_cube(c,-34,-38,292,.47,.32,th.accent)
        for y,w in ((228,278),(260,216)):rect(c,-344,y,w,16,'402c37')
        for j in range(35):rect(c,-322+7*j,-303,(j*13)%5+1,29,INK)
        c.save();c.translate(183,201);c.rotate(-.16)
        _rrect(c,-180,-57,360,114,10);source(c,'cf2540');c.set_line_width(11);c.stroke()
        _impact_text(c,'TOP SECRET',0,0,49,'cc1e36','cc1e36',limit=331,outline=0,shadow=0)
        c.restore()
        for x in (-235,174):
            c.save();c.translate(x,-322);c.rotate(.25 if x<0 else -.17);rect(c,-95,-35,190,70,'fff3c0',.8);c.restore()
    c.restore()


def _compose_vertical(c, plan: ThumbnailPlan):
    """Compose on canonical 1080x1920 vertical canvas with 4:5/1:1 grid safe zone."""
    w, h = 1080, 1920
    th = plan.theme
    cx, cy = 540, 1005

    _backdrop(c, plan, w, h, cx, cy)
    _particles(c, plan, cx, cy, 440, 460)

    # 1. Hero centerpiece by viral style
    if plan.style == 'split_peek':
        _hero_split_peek(c, plan, 570, 1020, 445)
        _viral_duck(c, 212, 1280, 215, 'shocked', plan.seed, ledge_w=138)
    elif plan.style == 'macro_zoom':
        _hero_macro_zoom(c, plan, 565, 1010, 440)
        _viral_duck(c, 210, 1285, 215, 'detective', plan.seed, ledge_w=138)
    elif plan.style == 'versus_bait':
        _hero_versus_bait(c, plan, 540, 1015, 410, w, h)
        _viral_duck(c, 214, 1308, 196, 'pointing', plan.seed, ledge_w=128)
    elif plan.style in ('close_up', 'case_file'):
        _concept_cover(c, plan, 540, 1052, .92)
    else:  # danger_clue
        _hero_danger_clue(c, plan, 515, 1072, 418)

    # 2. Top viral sticker badge (inside 4:5 grid safe zone!)
    _sticker_pill(
        c, plan.badge, 540, 386, th.badge_bg, th.badge_fg,
        font_size=40, pad_x=36, pad_y=15, angle=-0.032, glow_col=th.accent,
    )

    # 3. Giant 2-line viral English headline (unmissable at 120px phone grid width!)
    _impact_text(c, plan.headline_top, 540, 502, 122, WHITE, 'dff4ff', limit=935, outline=26, shadow=12, angle=-0.025)
    _impact_text(c, plan.headline_bottom, 540, 624, 134, 'fff9c4', th.accent_alt, limit=945, outline=28, shadow=14, angle=-0.025)

    # 4. Bottom safe-zone points bar + subtle WhatAmICraft stamp
    _points_bar(c, 540, 1472, th.accent, th.accent_alt, scale=1.0)
    _impact_text(c, 'WHATAMICRAFT', 540, 1566, 34, WHITE, th.accent, limit=420, outline=10, shadow=4)


def _compose_landscape(c, plan: ThumbnailPlan):
    """Compose on canonical 1280x720 16:9 YouTube landscape canvas."""
    w, h = 1280, 720
    th = plan.theme
    hero_x, hero_y = 935, 375

    _backdrop(c, plan, w, h, hero_x, hero_y)
    _particles(c, plan, hero_x, hero_y, 350, 290)

    if plan.style == 'split_peek':
        _hero_split_peek(c, plan, hero_x, hero_y, 285)
        _viral_duck(c, 650, 595, 152, 'shocked', plan.seed, ledge_w=96)
    elif plan.style == 'macro_zoom':
        _hero_macro_zoom(c, plan, hero_x, hero_y, 285)
        _viral_duck(c, 645, 595, 152, 'detective', plan.seed, ledge_w=96)
    elif plan.style == 'versus_bait':
        _hero_versus_bait(c, plan, 905, 365, 245, w, h)
        _viral_duck(c, 620, 608, 136, 'pointing', plan.seed, ledge_w=88)
    elif plan.style in ('close_up', 'case_file'):
        _concept_cover(c, plan, hero_x, hero_y, .65)
    else:
        _hero_danger_clue(c, plan, hero_x - 30, hero_y + 22, 268)

    _sticker_pill(
        c, plan.badge, 300, 132, th.badge_bg, th.badge_fg,
        font_size=34, pad_x=28, pad_y=12, angle=-0.035, glow_col=th.accent,
    )
    _impact_text(c, plan.headline_top, 305, 260, 96, WHITE, 'dff4ff', limit=540, outline=22, shadow=10, angle=-0.022)
    _impact_text(c, plan.headline_bottom, 305, 370, 108, 'fff9c4', th.accent_alt, limit=550, outline=24, shadow=12, angle=-0.022)
    _points_bar(c, 295, 512, th.accent, th.accent_alt, scale=0.78)
    _impact_text(c, 'WHATAMICRAFT', 295, 610, 30, WHITE, th.accent, limit=340, outline=9, shadow=3)


def render_thumbnail(
    card: dict,
    *,
    style: str | None = None,
    width: int = 1080,
    aspect: str = '9:16',
    difficulty: str | None = None,
    seed_key: str | None = None,
    headline: tuple[str, str] | None = None,
    badge: str | None = None,
) -> ca.ImageSurface:
    """Render a deterministic viral thumbnail as a Cairo ImageSurface."""
    plan = build_thumbnail_plan(
        card,
        style=style,
        difficulty=difficulty,
        seed_key=seed_key,
        headline=headline,
        badge=badge,
        aspect=aspect,
    )
    if aspect == '16:9':
        base_w, base_h = 1280, 720
        height = round(width * 9 / 16)
    else:
        base_w, base_h = 1080, 1920
        height = width * 16 // 9

    surf = ca.ImageSurface(ca.FORMAT_RGB24, width, height)
    c = ca.Context(surf)
    c.scale(width / base_w, height / base_h)
    if aspect == '16:9':
        _compose_landscape(c, plan)
    else:
        _compose_vertical(c, plan)
    return surf


def save_thumbnail(card: dict, output: Path, **kwargs) -> tuple[Path, ThumbnailPlan]:
    """Render and atomically save a viral thumbnail PNG, returning (path, plan)."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    plan = build_thumbnail_plan(
        card,
        style=kwargs.get('style'),
        difficulty=kwargs.get('difficulty'),
        seed_key=kwargs.get('seed_key'),
        headline=kwargs.get('headline'),
        badge=kwargs.get('badge'),
        aspect=kwargs.get('aspect', '9:16'),
    )
    surf = render_thumbnail(card, **kwargs)
    tmp = output.with_suffix(output.suffix + '.tmp')
    surf.write_to_png(str(tmp))
    tmp.replace(output)
    return output, plan


def render_variants_sheet(
    card: dict,
    output: Path,
    *,
    styles: tuple[str, ...] = THUMBNAIL_STYLES,
    tile_width: int = 360,
    aspect: str = '9:16',
    difficulty: str | None = None,
) -> Path:
    """Render all viral styles side-by-side in a labeled contact sheet for rapid visual review."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tile_h = round(tile_width * 9 / 16) if aspect == '16:9' else tile_width * 16 // 9
    pad = 28
    header = 82
    label_h = 46
    total_w = pad + len(styles) * (tile_width + pad)
    total_h = header + tile_h + label_h + pad

    sheet = ca.ImageSurface(ca.FORMAT_RGB24, total_w, total_h)
    c = ca.Context(sheet)
    rect(c, 0, 0, total_w, total_h, '0c0d18')
    _impact_text(
        c,
        f'VIRAL THUMBNAIL VARIANTS · {card["id"].upper()}',
        total_w / 2, header / 2 + 4, 30, WHITE, 'ffde52',
        limit=total_w - 60, outline=8, shadow=3,
    )
    for idx, st in enumerate(styles):
        tile = render_thumbnail(card, style=st, width=tile_width, aspect=aspect, difficulty=difficulty)
        x = pad + idx * (tile_width + pad)
        y = header
        c.set_source_surface(tile, x, y)
        c.paint()
        c.rectangle(x, y, tile_width, tile_h)
        source(c, '384266')
        c.set_line_width(3)
        c.stroke()
        _impact_text(c, st.upper(), x + tile_width / 2, y + tile_h + label_h / 2 + 2, 22, WHITE, '71ffe0', limit=tile_width - 12, outline=6, shadow=2)

    tmp = output.with_suffix(output.suffix + '.tmp')
    sheet.write_to_png(str(tmp))
    tmp.replace(output)
    return output


def main():
    parser = argparse.ArgumentParser(description='WhatAmICraft · Generador determinista de miniaturas virales')
    parser.add_argument('--block', nargs='+', required=True, metavar='ID', help='Uno o más IDs del catálogo (ej. magma_block blue_ice)')
    parser.add_argument('--style', choices=('auto', *THUMBNAIL_STYLES), default='auto', help='Plantilla viral o auto por firma')
    parser.add_argument('--all-styles', action='store_true', help='Generar las 4 variantes por bloque + hoja de contacto')
    parser.add_argument('--aspect', choices=('9:16', '16:9'), default='9:16', help='Formato vertical (Reels/Shorts/TikTok) o horizontal (16:9)')
    parser.add_argument('--width', type=int, default=None, help='Ancho en píxeles (1080 en 9:16, 1280 en 16:9 por defecto)')
    parser.add_argument('--difficulty', choices=('easy', 'medium', 'hard'), default=None, help='Forzar etiqueta de dificultad')
    parser.add_argument('--out', type=Path, default=Path('thumbnails'), help='Carpeta de salida')
    args = parser.parse_args()

    from whatamicraft.engine.data.block_catalog import ROOT, catalog
    from whatamicraft.engine.planning.composer import automatic, check_manual, compose
    from whatamicraft.engine.data.minecraft_data import DB, read

    data = read(DB)
    cards = {}
    cards.update(check_manual(data, catalog(ROOT / 'catalog.json')))
    cards.update(compose(data, 0))
    cards.update(automatic(data))
    width = args.width or (1280 if args.aspect == '16:9' else 1080)
    args.out.mkdir(parents=True, exist_ok=True)

    for key in args.block:
        if key not in cards:
            parser.error(f'Bloque desconocido: {key}')
        card = cards[key]
        slug = key.replace('_', '-')
        if args.all_styles:
            for st in THUMBNAIL_STYLES:
                dst = args.out / f'WhatAmICraft-{slug}-{st}.png'
                save_thumbnail(card, dst, style=st, width=width, aspect=args.aspect, difficulty=args.difficulty)
                print(dst.resolve())
            sheet = args.out / f'WhatAmICraft-{slug}-sheet.png'
            render_variants_sheet(card, sheet, aspect=args.aspect, difficulty=args.difficulty)
            print(sheet.resolve())
        else:
            dst = args.out / f'WhatAmICraft-{slug}-thumb.png'
            _, plan = save_thumbnail(card, dst, style=args.style, width=width, aspect=args.aspect, difficulty=args.difficulty)
            print(f'{dst.resolve()}  [{plan.style} | {plan.family} | "{plan.headline_top} {plan.headline_bottom}"]')


if __name__ == '__main__':
    main()
