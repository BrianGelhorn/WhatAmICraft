"""A6c Snappy 4-stage Cairo frame compositor (generalized for any Minecraft block).

Each frame is built across 4 explicit, inspectable visual layers:
1) backdrop  - A6 sky gradient, theme-aware glow, parallax voxel skyline & cavern rim
2) subject   - mystery cube, macro lens, 1-to-1 animated clue scene, or revealed specimen (ARGB32)
3) fx        - back rays/aura + front ASMR bubbles/embers, focus ring, charging arc & snap brackets
4) overlay   - spring-glided headlines, tactile 3-slot HUD (3/2/1 PTS) with glowing bead & reveal CTA
"""
import base64
import io
from math import cos, exp, pi, sin
from pathlib import Path
import subprocess
import time
import cairo as ca

from whatamicraft.engine.visual.block_appearance import appearance_key
from whatamicraft.engine.visual.art import WHITE, View, glow, label, poly, rect, title
from whatamicraft.engine.visual.music import burst
from whatamicraft.engine.visual.animation import swim, cube_pose
from whatamicraft.engine.script.epilogue_specs import DEFAULT_EPILOGUE, has_water_before
from whatamicraft.engine.visual.short_scene import CENTER, GOLD, MINT, draw_shot
from whatamicraft.engine.script.timeline import ease

STAGE_IDS = ('backdrop', 'subject', 'fx', 'overlay')
STAGES = (
    ('backdrop', 'Fondo base'),
    ('subject', 'Bloque y escena'),
    ('fx', 'Efectos y ASMR'),
    ('overlay', 'Textos y HUD'),
)
STAGE_VIDEO_FILES = (
    'backdrop.mp4',
    'subject.mp4', 'subject_raw.mp4',
    'fx.mp4', 'fx_raw.mp4',
    'overlay.mp4', 'overlay_raw.mp4',
)


def _clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def _ease_out_cubic(u):
    u = _clamp(u)
    return 1.0 - (1.0 - u) ** 3


def _quintic(u):
    """Smooth minimum-jerk curve 6u^5 - 15u^4 + 10u^3 (starts and ends at rest; no text bounce)."""
    u = _clamp(u)
    return u * u * u * (10.0 - 15.0 * u + 6.0 * u * u)


def _ease_out_back(u, s=1.45):
    u = _clamp(u)
    t = u - 1.0
    return 1.0 + (s + 1.0) * (t ** 3) + s * (t ** 2)


def _hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _shot_supports_natural(action):
    from whatamicraft.engine.visual.shots import SHOT_SPECS
    spec = SHOT_SPECS.get(action)
    return bool(spec and spec.natural)


def _cube(c, mat, x, y, size, angle):
    View(c, x, y, size, angle, .36).block(mat, 0, 0, 0)


def _stroke_ring(c, x, y, r, col, alpha, width=5):
    if alpha <= 0.005:
        return
    c.save()
    c.set_source_rgba(*_hex_rgb(col), alpha)
    c.set_line_width(width)
    c.arc(x, y, r, 0, 2 * pi)
    c.stroke()
    c.restore()


def _draw_brackets(c, cx, cy, half_w, half_h, arm, col, alpha, width=10):
    if alpha <= 0.005:
        return
    c.save()
    c.set_source_rgba(*_hex_rgb(col), alpha)
    c.set_line_width(width)
    c.set_line_cap(ca.LINE_CAP_ROUND)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0 = cx + sx * half_w
            y0 = cy + sy * half_h
            c.move_to(x0 - sx * arm, y0)
            c.line_to(x0, y0)
            c.line_to(x0, y0 - sy * arm)
            c.stroke()
    c.restore()


def _glide_label(c, text, x, y, size, col, width, stroke, dt, dy=22):
    """Quintic minimum-jerk glide with zero bounce on text (Guia-visual.md)."""
    if not text:
        return
    q = _quintic(dt / 0.34)
    a = _quintic(dt / 0.18)
    if a <= 0.01:
        return
    c.save()
    c.translate(x, y + dy * (1.0 - q))
    if a < 0.999:
        c.push_group()
        label(c, text, 0, 0, size, col, width, stroke)
        c.pop_group_to_source()
        c.paint_with_alpha(a)
    else:
        label(c, text, 0, 0, size, col, width, stroke)
    c.restore()


def _segment_info(t, cues):
    """Classify timestamp `t` into intro / clue(0,1,2) / lock / reveal with exact theme."""
    c1, c1e = cues['clue1'], cues['clue1_end']
    c2b, c2e = cues['clue2_bridge'], cues['clue2_end']
    c3b, c3e = cues['clue3_bridge'], cues['clue3_end']
    lk, rev = cues['lock'], cues['reveal']
    clues = cues['clues']
    if t < c1:
        return {'phase': 'intro', 'theme': 'neutral', 'dt': t, 'u': _clamp(t / max(c1, 0.1))}
    if t < c2b:
        dt = t - c1
        return {'phase': 'clue', 'idx': 0, 'clue': clues[0], 'theme': clues[0].get('theme', 'neutral'),
                'dt': dt, 'u': _clamp(dt / max(c2b - c1, 0.1)), 'thinking': t >= c1e,
                'think_u': _clamp((t - c1e) / max(c2b - c1e, 0.1))}
    if t < c3b:
        dt = t - c2b
        return {'phase': 'clue', 'idx': 1, 'clue': clues[1], 'theme': clues[1].get('theme', 'neutral'),
                'dt': dt, 'u': _clamp(dt / max(c3b - c2b, 0.1)), 'thinking': t >= c2e,
                'think_u': _clamp((t - c2e) / max(c3b - c2e, 0.1))}
    if t < lk:
        dt = t - c3b
        return {'phase': 'clue', 'idx': 2, 'clue': clues[2], 'theme': clues[2].get('theme', 'neutral'),
                'dt': dt, 'u': _clamp(dt / max(lk - c3b, 0.1)), 'thinking': t >= c3e,
                'think_u': _clamp((t - c3e) / max(lk - c3e, 0.1))}
    if t < rev:
        dt = t - lk
        return {'phase': 'lock', 'theme': 'neutral', 'dt': dt, 'u': _clamp(dt / max(rev - lk, 0.1))}
    return {'phase': 'reveal', 'theme': 'neutral', 'dt': t - rev, 'u': _clamp((t - rev) / max(cues['total'] - rev, 0.1))}


# --- Stage 1: Base Backdrop (sky gradient, theme glow, parallax voxel skyline, cavern overhang) ---
def stage_backdrop(c, t, card, cues):
    seg = _segment_info(t, cues)
    theme = seg['theme']
    water = theme == 'water'
    fire = theme == 'fire'
    energy = theme == 'energy'

    g = ca.LinearGradient(0, 0, 0, 1920)
    if water:
        g.add_color_stop_rgb(0, .025, .31, .46)
    elif energy:
        g.add_color_stop_rgb(0, .09, .14, .28)
    else:
        g.add_color_stop_rgb(0, .13, .045, .19)
    g.add_color_stop_rgb(.72, .018, .032, .10)
    g.add_color_stop_rgb(1, .035, .02, .09)
    c.set_source(g)
    c.paint()

    base_tint = '36ecff' if water else ('a4ff76' if energy else 'ff7358')
    glow(c, 520, 870, 830, base_tint, .22)
    for j in range(8):
        x = j * 217 - 360 + 58 * sin(t + j)
        c.set_source_rgba(.52, .95, 1, .042 if water else .016)
        c.move_to(x, 0); c.line_to(x + 70, 0); c.line_to(x + 480, 1760); c.line_to(x + 80, 1760); c.fill()

    tint = '64f5fa' if water else ('ff6d38' if fire else ('79f2c0' if energy else 'ff9452'))
    glow(c, 500, 1070, 670 if fire else 655, tint, .36 if fire else .30)
    speed = 0.85 if fire else (0.70 if water else 0.55)
    for layer in range(3):
        for j in range(16):
            w = 110
            x = (j - 2) * w + 24 * sin(speed * t + layer)
            y = 1190 + layer * 155 + int(2.6 * sin(2.7 * j + layer * 13) + 1.2 * cos(j)) * 52
            col = ['222245', '171934', '0e1125'][layer]
            rect(c, x, y, w + 1, 1900 - y, col)
            rect(c, x, y, w + 1, 9, tint, .19 if fire else .16)
            for k in range(4):
                rect(c, x + ((j * 11 + k * 17) % 4) * 25, y + 26 + 43 * k, 24, 23, '090b18', .27)
    for j in range(14):
        x = j * 91 - 55
        h = 70 + 42 * ((j * 17) % 4)
        rect(c, x, 0, 92, h, '090d20', .72)
    glow(c, 512, 332, 639, '070a1b', .91)


def _intro_cube_with_peek(c, mat, cx, cy, size, yaw, open_u=1.0):
    """Floating mystery cube with a small 3D corner peek-window revealing real block texture."""
    v = View(c, cx, cy, size, yaw, .36)
    v.block('mystery', 0, 0, 0)
    # Recessed peek-window on the front visible face (upper-right corner, ~5% of face area)
    if v.co > 0.12 and open_u > 0.02:
        co = 1
        q = _quintic(open_u)
        w0 = 0.46 - 0.22 * q
        bottom = 0.46 - 0.23 * q
        pts = [
            v.p(w0, 0.46, 0.5 * co),
            v.p(0.46, 0.46, 0.5 * co),
            v.p(0.46, bottom, 0.5 * co),
            v.p(w0, bottom, 0.5 * co),
        ]
        c.save()
        c.move_to(*pts[0])
        for px, py in pts[1:]:
            c.line_to(px, py)
        c.close_path()
        c.clip()
        v.block(mat, 0, 0, 0)
        c.restore()
        # Crisp dark inset bezel + warm gold corner highlight
        c.save()
        c.move_to(*pts[0])
        for px, py in pts[1:]:
            c.line_to(px, py)
        c.close_path()
        c.set_source_rgba(0.06, 0.04, 0.12, 0.90)
        c.set_line_width(4)
        c.stroke_preserve()
        c.set_source_rgba(*_hex_rgb('ffd480'), 0.33 * q)
        c.set_line_width(2.5)
        c.stroke()
        c.restore()


# --- Stage 2: Main Subject / Animated Scene (transparent ARGB32 layer, zero text/FX) ---
def stage_subject(c, t, card, cues):
    seg = _segment_info(t, cues)
    phase = seg['phase']
    mat = appearance_key(card)

    if 'epilogue' in cues and t >= cues['epilogue']:
        from whatamicraft.engine.visual.epilogues import render_epilogue
        render_epilogue(
            cues.get('epilogue_id', DEFAULT_EPILOGUE),
            c, t - cues['epilogue'], cues['total'] - cues['epilogue'],
            mat, pulse=cues.get('pulse', False),
            key=cues.get('animation_key', card['id']), card=card,
        )
        return
    if phase == 'intro' and cues.get('natural'):
        y, angle = cube_pose(cues.get('animation_key', card['id']), t * (1.09 if cues.get('pulse') else 1.))
        _intro_cube_with_peek(c, mat, 516, y, 370, angle, open_u=_clamp((t-.55)/.90))
        if cues.get('pulse'):
            from whatamicraft.engine.visual.epilogues import curious_duck
            curious_duck(c, View(c, 516, y, 370, angle, .36), t, cues['clue1'],
                         key=cues.get('animation_key', card['id']))
        return
    if phase == 'intro':
        z = exp(-5 * t)
        cx, cy = 518, 903 + 18 * sin(t * 3.0)
        sz = 346 + 68 * z + 16 * sin(t * 4.2)
        yaw = .52 - .38 * z + .24 * sin(t * 2.0)
        _intro_cube_with_peek(c, mat, cx, cy, sz, yaw, open_u=_clamp((t - 0.05) / 0.45))
    elif phase == 'clue':
        dt = seg['dt']
        u = seg['u']
        idx = seg['idx']
        clue = seg['clue']
        sc = 1.0 if cues.get('natural') else 0.95 + 0.05 * _quintic(dt / 0.34)
        c.save()
        c.translate(540, 920); c.scale(sc, sc); c.translate(-540, -920)
        if clue['visual'] == 'macro':
            x, y = 518, 928
            lt = (.18 + .94*u) if cues.get('natural') else u * 1.98
            r = 379 + 10 * sin(3.5 * lt)
            c.save()
            c.arc(x, y, r, 0, 2 * pi)
            c.clip()
            _cube(c, mat, x + 95 * sin(lt * 2.4), y + 115, 2050 - 780 * _quintic(lt / 2), .34 + .32 * lt)
            c.restore()
        else:
            row_opt = dict(clue['row'], fade_arrows=True)
            duration = (cues['clue3_bridge'] if idx == 1 else cues['lock']) - (t - dt)
            anim_key = cues.get('animation_key', cues['block_id'])
            if cues.get('pulse') and has_water_before(cues.get('clues', []), idx):
                from whatamicraft.engine.visual.epilogues import dry_off
                end_key = f'clue{idx + 1}_end'
                dry_off(c, t - cues.get(end_key, t - dt + duration), key=anim_key)
            if clue['action'] == 'bubbles':
                from whatamicraft.engine.visual.mix_art import bubbles
                row_opt['swim_pose'] = swim(anim_key + ':water', dt, duration,
                                            row_opt['target'] == 'up', pulse=cues.get('pulse', False))
                bubbles(c, (3.4 if cues.get('pulse') else 3.1)*u, row_opt, 'mystery')
            elif cues.get('natural') and clue['action'] == 'fire':
                from whatamicraft.engine.visual.mix_art import fire
                fire(c, dt*(.59 if cues.get('pulse') else .53), row_opt, 'mystery')
            elif cues.get('natural') and _shot_supports_natural(clue['action']):
                from whatamicraft.engine.visual.shots import ACTIONS
                row_opt.update(dt=dt, duration=duration, natural=True,
                               pulse=cues.get('pulse', False), animation_key=anim_key)
                ACTIONS[clue['action']](c, 3.0 * u, row_opt, 'mystery')
            else:
                draw_shot(c, (idx - 1) * 2 + 1.98 * u, idx - 1, card, row_opt)
        c.restore()
    elif phase == 'lock':
        # Smooth quintic deceleration into EXACT reveal position, scale & yaw (0.47 rad)!
        prog = seg['u']
        q = _quintic(prog)
        cx = 518 + (CENTER - 518) * q
        cy = 940 + (920 - 940) * q
        sz = 344 + (377 - 344) * q
        yaw = 0.47 - (1.0 - q) * (.34 if cues.get('natural') else 1.65)
        _cube(c, 'mystery', cx, cy, sz, yaw)
    else:
        # Clean reveal specimen on pedestal starting at exact locked-in angle 0.47 rad
        dt = seg['dt']
        pop = sin(dt * 17) * exp(-6 * dt)
        real = 'solar' if mat == 'solar' else mat
        height = .45 if mat == 'solar' else 1
        if cues.get('natural'):
            angle = .47 + (.218 if cues.get('pulse') else .20)*dt + .032*sin(dt*2.2)
            v = View(c, CENTER, 920 + 6*sin(2.6*dt), 377, angle, .36)
            pop = 0.
        else:
            v = View(c, CENTER, 920 + 10 * sin(4 * dt), 377 + 32 * pop, .47 + 1.43 * ease(dt / 2.2), .36)
        v.block('plinth', 0, -height / 2 - .09, 0, 1.4, .18)
        v.block(real, 0, 0, 0, 1, height, .24 * max(0, pop))


# --- Stage 3: Visual FX (back aura/rays behind subject + front ASMR particles, brackets, charge arc) ---
def stage_fx_back(c, t, card, cues):
    if cues.get('natural'):
        if t < cues.get('epilogue', cues['total']):
            phase = _segment_info(t, cues)['phase']
            if phase in ('lock', 'intro', 'reveal'):
                tint = 'ffbb49' if phase == 'reveal' else '9553ff'
                glow(c, 516, 930, 565, tint, .48+.05*sin(2.3*t))
            elif phase == 'clue':
                seg = _segment_info(t, cues)
                if seg['theme'] == 'fire':
                    # Soft reflected light follows the flames, not the camera.
                    heat = .31+.105*sin(4.6*t)+.052*sin(7.8*t+.4)
                    glow(c, 525, 865, 640, 'ff9c31', heat)
                elif seg['theme'] == 'water':
                    glow(c, 518, 849+78*sin(t*2.2), 590, '39cbff', .23+.06*sin(3.4*t))
        return
    seg = _segment_info(t, cues)
    phase = seg['phase']
    if phase == 'intro':
        glow(c, 520, 920, 540, '9060ff', .82)
    elif phase == 'clue' and seg['clue']['visual'] == 'macro':
        glow(c, 518, 928, 555, 'ff985a', .41)
    elif phase == 'lock':
        prog = seg['u']
        glow(c, 520, 920, 480 + 200 * _ease_out_cubic(prog), 'ffbd59', .38 + .48 * (prog ** 1.2))
    elif phase == 'reveal':
        dt = seg['dt']
        rtint = cues['clues'][1]['row'].get('color', GOLD)
        for n in range(16):
            c.save()
            c.translate(CENTER, 932)
            c.rotate(n * pi / 8 + dt * .28)
            g = ca.LinearGradient(0, 0, 686, 0)
            g.add_color_stop_rgba(0, 1, 1, .79, .36)
            g.add_color_stop_rgba(1, 1, 1, .79, 0)
            poly(c, [(0, 0), (695, -53), (695, 52)], g)
            c.restore()
        glow(c, CENTER, 930, 491, rtint, .48)


def stage_fx(c, t, card, cues):
    if cues.get('natural'):
        seg = _segment_info(t, cues)
        if seg['phase'] == 'clue' and seg['idx'] == 0:
            _stroke_ring(c, 518, 928, 379+10*sin(3.5*(.18+.94*seg['u'])), 'ffd78b', .58, 5)
        return
    seg = _segment_info(t, cues)
    phase = seg['phase']
    theme = seg['theme']

    # Soft ambient ASMR particles matching active element
    if theme == 'water':
        for j in range(16):
            bx = 120 + (j * 73) % 840 + 18 * sin(t * 1.8 + j)
            by = 1480 - ((t * (135 + (j % 4) * 32) + j * 117) % 980)
            br = 8 + (j % 4) * 5
            _stroke_ring(c, bx, by, br, '9bfaff', 0.30, 3)
            c.save(); c.set_source_rgba(1, 1, 1, 0.25)
            c.arc(bx - br * 0.3, by - br * 0.3, max(1.5, br * 0.25), 0, 2 * pi); c.fill(); c.restore()
    elif theme == 'fire':
        for j in range(18):
            ex = 140 + (j * 67) % 800 + 22 * sin(t * 2.2 + j * 1.3)
            ey = 1460 - ((t * (120 + (j % 5) * 26) + j * 95) % 920)
            sz = 6 + (j % 3) * 4
            rect(c, ex, ey, sz, sz, 'ffb85c' if j % 2 == 0 else 'ff7033', 0.36)
    else:
        for j in range(14):
            mx = 110 + (j * 79) % 860 + 16 * sin(t * 1.4 + j)
            my = 1480 - ((t * (80 + (j % 4) * 20) + j * 113) % 1050)
            sz = 5 + (j % 3) * 2
            rect(c, mx, my, sz, sz, 'ffe699' if j % 2 == 0 else '8ef5ff', 0.24)

    if phase == 'intro':
        bu = _ease_out_back(t / 0.45, s=1.1)
        _draw_brackets(c, 518, 908, 290 - 40 * bu, 290 - 40 * bu, 44, 'c6a8ff', 0.45 * _clamp(t / 0.3), 7)
        for j in range(12):
            a = j * 2 * pi / 12 + .13 * t
            d = 325 + 95 * _ease_out_cubic(t / .50) + 10 * sin(t * 4.5 + j)
            rect(c, 514 + cos(a) * d, 902 + sin(a) * d * .77, 12, 12, GOLD, .65)
    elif phase == 'clue':
        dt = seg['dt']
        if seg['clue']['visual'] == 'macro':
            lt = seg['u'] * 1.98
            x, y = 518, 928
            r = 379 + 10 * sin(3.5 * lt)
            # Subtle outer dial ticks so the glowing texture inside remains the visual hero
            for i in range(48):
                a = 2 * pi * i / 48 + lt * .24
                c.set_line_width(4 if i % 4 == 0 else 2)
                c.set_source_rgba(1, .85, .54, .46)
                for d in (r + 14, r + 22 + (i % 4 == 0) * 14):
                    c.line_to(x + d * cos(a), y + d * sin(a))
                c.stroke()
            ring_r = 414 - 14 * _quintic(dt / 0.38)
            _stroke_ring(c, x, y, ring_r, GOLD, 0.36 if seg['thinking'] else 0.24, 4)
            if seg['thinking']:
                tu = seg['think_u']
                _stroke_ring(c, x, y, 400 + 32 * _quintic(tu), 'ffe8a3', 0.30 * (1.0 - tu), 3.5)
        elif seg['thinking']:
            tu = seg['think_u']
            col_t = '8cf8ff' if theme == 'water' else ('ffb36b' if theme == 'fire' else 'c6a8ff')
            _draw_brackets(c, 540, 945, 295 - 18 * _ease_out_cubic(tu), 345 - 18 * _ease_out_cubic(tu),
                           38, col_t, 0.44 * (0.4 + 0.6 * sin(tu * pi)), 6)
    elif phase == 'lock':
        prog = seg['u']
        q = _quintic(prog)
        cx = 518 + (CENTER - 518) * q
        cy = 940 + (920 - 940) * q
        c.save()
        c.set_source_rgba(*_hex_rgb('ffe8a3'), 0.25 + 0.55 * prog)
        c.set_line_width(7)
        c.set_line_cap(ca.LINE_CAP_ROUND)
        c.arc(cx, cy, 292, -pi / 2, -pi / 2 + 2 * pi * _quintic(prog / 0.88))
        c.stroke()
        c.restore()
        # Firm magnetic bracket lock-in at 78% with brief settle (Guia-visual.md)
        lock_u = _ease_out_back(prog / 0.78, s=1.22)
        hw = 400 - 162 * lock_u
        _draw_brackets(c, cx, cy, hw, hw, 56, GOLD, 0.94, 11)
        if prog > 0.75:
            ru = _clamp((prog - 0.75) / 0.24)
            _stroke_ring(c, cx, cy, 265 + 115 * _ease_out_cubic(ru), 'fff2ba', 0.72 * (1.0 - ru), 6)
    else:
        dt = seg['dt']
        if dt < 0.55:
            ru = dt / 0.55
            _stroke_ring(c, CENTER, 920, 220 + 340 * _ease_out_cubic(ru), 'ffe9a3', 0.55 * (1.0 - ru), 7)
            _stroke_ring(c, CENTER, 920, 160 + 240 * _ease_out_cubic(ru), MINT, 0.38 * (1.0 - ru), 4)
        burst(c, CENTER, 930, dt, 361)


# --- Stage 4: Typography & Tactile 3-Slot HUD Overlay ---
def _hud_a6(c, active_i, u, dt_seg, *, thinking=False, t=0.0, kicker='GUESS THE BLOCK'):
    k_col = GOLD if thinking else MINT
    label(c, kicker, 514, 198, 46, k_col, 820, 8)
    settle = _quintic(dt_seg / 0.34)
    breath = 0.5 + 0.5 * sin(t * (14 if thinking else 8))
    for j in range(3):
        x = 121 + 265 * j
        fill = 1.0 if j < active_i else _clamp(u) if j == active_i else 0.0
        lift = (-7 * settle) if j == active_i else 0.0
        if j == active_i - 1 and 0.0 <= dt_seg < 0.32:
            ru = dt_seg / 0.32
            pad = 4 + 16 * _ease_out_cubic(ru)
            rect(c, x - pad, 1392 - pad * 0.5, 247 + 2 * pad, 96 + pad, MINT, 0.38 * (1.0 - ru))
        if j == active_i:
            glow_a = (0.38 + 0.32 * breath) if thinking else (0.26 + 0.14 * breath)
            rect(c, x - 5, 1387 + lift, 257, 106, GOLD, glow_a)
        rect(c, x, 1392 + lift, 247, 96, '060b1d', .95)
        rect(c, x, 1470 + lift, 247, 18, '333d5c')
        bar_w = 247 * fill
        rect(c, x, 1470 + lift, bar_w, 18, GOLD if j == active_i else MINT)
        if j == active_i and 0.02 < fill < 0.995:
            c.save()
            c.set_source_rgba(*_hex_rgb('fff6d1'), 0.92)
            c.arc(x + bar_w, 1479 + lift, 10, 0, 2 * pi); c.fill()
            c.restore()
        if j < active_i:
            c.save()
            c.set_source_rgba(*_hex_rgb(MINT), 0.90)
            c.arc(x + 220, 1418, 7, 0, 2 * pi); c.fill()
            c.restore()
        label(c, ['3 PTS', '2 PTS', '1 PT'][j], x + 123, 1433 + lift, 54,
              GOLD if j == active_i else ('b8f7e4' if j < active_i else '7d8ca3'), 217, 4)


def natural_overlay(c, t, card, cues):
    if t >= cues.get('epilogue', cues['total']):
        return
    seg = _segment_info(t, cues)
    phase = seg['phase']

    def line(text, y, size, col=WHITE):
        label(c, text, 516, y, size, col, 846, round(size*.13))

    if phase == 'intro':
        line('GUESS THE', 313, 94)
        line('MINECRAFT BLOCK', 445, 116, GOLD)
        line('3 CLUES', 1390, 74, MINT)
    elif phase == 'clue':
        line(('3 POINTS', '2 POINTS', '1 POINT')[seg['idx']], 232, 61, MINT)
        h, k = seg['clue']['lines']
        if h == 'Clue one:':
            line(k[:1].upper()+k[1:], 398, 106, GOLD)
        else:
            line(h, 357, 86)
            line(k, 475, 103, GOLD)
    elif phase == 'lock':
        line('GOT IT?', 384, 139, GOLD)
        rect(c, 294, 1382, 444, 12, '473860')
        rect(c, 294, 1382, 444*seg['u'], 12, 'f9dd76')
    else:
        words = card['answer']
        for j, word in enumerate(words):
            size = min(20, 805/max(1, len(word)*6-1))
            title(c, word, CENTER, 363 if len(words)==1 else 303+163*j,
                  size, WHITE, MINT if not j else GOLD, '216c80' if not j else 'ae4a20')
        if t >= cues['cta']-.08:
            c.push_group()
            line('Drop your score!', 1412, 89)
            line('3   /   2   /   1', 1530, 75, GOLD)
            c.pop_group_to_source()
            c.paint_with_alpha(_quintic((t-cues['cta']+.08)/.23))


def stage_overlay(c, t, card, cues):
    if cues.get('natural'):
        return natural_overlay(c, t, card, cues)
    seg = _segment_info(t, cues)
    phase = seg['phase']
    if phase == 'intro':
        label(c, 'GUESS THE', 515, 295, 94, WHITE, 808, 14)
        label(c, 'MINECRAFT BLOCK', 515, 432, 117, GOLD, 872, 16)
        _glide_label(c, '3 CLUES  •  3 PTS', 515, 1369, 92, GOLD, 830, 14, t)
        label(c, 'GET READY', 515, 1488, 56, MINT, 740, 9)
    elif phase == 'clue':
        clue = seg['clue']
        h, k = clue['lines']
        dt = seg['dt']
        _glide_label(c, h, 515, 326, 90, WHITE, 817, 14, dt)
        _glide_label(c, k, 515, 440, 109, GOLD, 845, 15, max(0.0, dt - 0.04))
        _hud_a6(c, seg['idx'], seg['u'], dt, thinking=seg['thinking'], t=t, kicker=clue['kicker'])
    elif phase == 'lock':
        dt = seg['dt']
        _glide_label(c, 'GOT IT?', 515, 390, 142, GOLD, 838, 17, dt)
        _hud_a6(c, 2, 1.0, dt, thinking=True, t=t, kicker='LOCK IN YOUR GUESS!')
    else:
        dt = seg['dt']
        pop = sin(dt * 17) * exp(-6 * dt)
        words = card['answer']
        for j, word in enumerate(words):
            size = min(20, 805 / max(1, len(word) * 6 - 1))
            y = 363 if len(words) == 1 else 289 + 163 * j
            title(c, word, CENTER, y, size, WHITE, MINT if not j else GOLD, '216c80' if not j else 'ae4a20', 1 + .047 * pop)
        cta = cues['cta']
        if t >= cta - 0.05:
            cdt = max(0.0, t - cta)
            _glide_label(c, 'Drop your score!', 515, 1430, 88, WHITE, 830, 12, cdt)
            _glide_label(c, '3    /    2    /    1', 515, 1545, 86, GOLD, 720, 11, max(0.0, cdt - 0.04))
        else:
            # Show decisive clue payoff instead of duplicating the block name top & bottom
            note_txt = cues.get('reveal_note') or '3 clues  •  solved!'
            _glide_label(c, note_txt, 515, 1475, 68, MINT, 840, 10, dt)


def _png_b64(surface):
    buf = io.BytesIO()
    surface.write_to_png(buf)
    return base64.b64encode(buf.getvalue()).decode('ascii')


def _checkerboard(w, h, sq=15):
    surf = ca.ImageSurface(ca.FORMAT_RGB24, w, h)
    c = ca.Context(surf)
    c.set_source_rgb(0.09, 0.11, 0.14); c.paint()
    c.set_source_rgb(0.14, 0.17, 0.21)
    for y in range(0, h, sq):
        for x in range((y // sq) % 2 * sq, w, sq * 2):
            c.rectangle(x, y, sq, sq)
    c.fill()
    return surf


def _render_four_layers(ts, w, h, *, card, cues):
    scale = w / 1080
    timings = {}

    bg_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    bg = ca.Context(bg_surf); bg.scale(scale, scale); bg.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_backdrop(bg, ts, card, cues)
    timings['backdrop'] = round((time.monotonic() - t0) * 1000)

    subj_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    sc = ca.Context(subj_surf); sc.scale(scale, scale); sc.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_subject(sc, ts, card, cues)
    s2 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c2 = ca.Context(s2)
    c2.set_source_surface(bg_surf, 0, 0); c2.paint()
    c2.set_source_surface(subj_surf, 0, 0); c2.paint()
    timings['subject'] = round((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    fx_back_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    fbc = ca.Context(fx_back_surf); fbc.scale(scale, scale); fbc.set_line_join(ca.LINE_JOIN_ROUND)
    stage_fx_back(fbc, ts, card, cues)

    fx_front_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    ffc = ca.Context(fx_front_surf); ffc.scale(scale, scale); ffc.set_line_join(ca.LINE_JOIN_ROUND)
    stage_fx(ffc, ts, card, cues)

    fx_raw = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    frc = ca.Context(fx_raw)
    frc.set_source_surface(fx_back_surf, 0, 0); frc.paint()
    frc.set_source_surface(fx_front_surf, 0, 0); frc.paint()

    s3 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c3 = ca.Context(s3)
    c3.set_source_surface(bg_surf, 0, 0); c3.paint()
    c3.set_source_surface(fx_back_surf, 0, 0); c3.paint()
    c3.set_source_surface(subj_surf, 0, 0); c3.paint()
    c3.set_source_surface(fx_front_surf, 0, 0); c3.paint()
    timings['fx'] = round((time.monotonic() - t0) * 1000)

    ov_surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    oc = ca.Context(ov_surf); oc.scale(scale, scale); oc.set_line_join(ca.LINE_JOIN_ROUND)
    t0 = time.monotonic()
    stage_overlay(oc, ts, card, cues)
    s4 = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
    c4 = ca.Context(s4)
    c4.set_source_surface(s3, 0, 0); c4.paint()
    c4.set_source_surface(ov_surf, 0, 0); c4.paint()
    timings['overlay'] = round((time.monotonic() - t0) * 1000)

    comp = {'backdrop': bg_surf, 'subject': s2, 'fx': s3, 'overlay': s4}
    raw = {'backdrop': bg_surf, 'subject': subj_surf, 'fx': fx_raw, 'overlay': ov_surf}
    return comp, raw, timings


def compose_frame(t, w=1080, *, card, cues, until=None):
    """Render a full or partial A6c Snappy frame at timestamp `t`."""
    h = w * 16 // 9
    total = float(cues['total'])
    last_frame = (int(total * 30) - 1) / 30.0
    if t >= last_frame - 1e-4:
        t = 0.0
    comp, _, _ = _render_four_layers(t, w, h, card=card, cues=cues)
    target = comp[until or 'overlay']
    if cues.get('natural') and until is None:
        cuts = [(cues[k], .18) for k in ('clue1','clue2_bridge','clue3_bridge','lock')]
        if 'epilogue' in cues:
            cuts.append((cues['epilogue'], .26))
        cuts.append((last_frame, .36))
        for cut, fade in cuts:
            if cut == cues['clue2_bridge'] and cues['clues'][1]['action'] == 'bubbles':
                # Let the incoming pose advance during the dissolve, too.
                if cut <= t < cut + fade:
                    prev, _, _ = _render_four_layers(cut-.001, w, h, card=card, cues=cues)
                    ctx = ca.Context(target)
                    ctx.set_source_surface(prev['overlay'], 0, 0)
                    ctx.paint_with_alpha(1.-_quintic((t-cut)/fade))
                    break
                continue
            if cut - fade < t < cut:
                after = 0. if cut == last_frame else cut
                incoming, _, _ = _render_four_layers(after, w, h, card=card, cues=cues)
                ctx = ca.Context(target)
                ctx.set_source_surface(incoming['overlay'], 0, 0)
                ctx.paint_with_alpha(_quintic((t-cut+fade)/fade))
                break
        return target
    if until is None and t > total - 0.30:
        comp0, _, _ = _render_four_layers(0.0, w, h, card=card, cues=cues)
        c = ca.Context(target)
        c.scale(w / 1080, w / 1080)
        c.arc(515, 940, 1280 * _ease_out_cubic((t - (total - 0.30)) / 0.28), 0, 2 * pi)
        c.clip()
        c.identity_matrix()
        c.set_source_surface(comp0['overlay'], 0, 0)
        c.paint()
    return target


def sample_timestamps(cues):
    """Key moments showing the upgraded arc (Intro peek-window, Escena, GOT IT? aligned, Revelación)."""
    lk, rev = cues['lock'], cues['reveal']
    return [
        ('Intro · 0.7s', 0.70),
        (f"Pista 2 · {cues['clue2_bridge'] + 1.15:.1f}s", round(cues['clue2_bridge'] + 1.15, 2)),
        (f"GOT IT? · {lk + (rev - lk) * 0.82:.1f}s", round(lk + (rev - lk) * 0.82, 2)),
        (f"Revelación · {rev + 0.35:.1f}s", round(rev + 0.35, 2)),
    ]


def inspect_layers(times=None, w=180, *, card, cues):
    """Render progressive AND isolated-raw PNG snapshots for all 4 A6c stages."""
    times = times or sample_timestamps(cues)
    h = w * 16 // 9
    result = {sid: {'id': sid, 'title': title_str, 'ms': 0, 'frames': [], 'raw_frames': []} for sid, title_str in STAGES}
    for label_text, ts in times:
        comp, raw, timings = _render_four_layers(ts, w, h, card=card, cues=cues)
        for sid in STAGE_IDS:
            result[sid]['ms'] += timings[sid]
            result[sid]['frames'].append({'label': label_text, 't': ts, 'png': _png_b64(comp[sid])})
            result[sid]['raw_frames'].append({'label': label_text, 't': ts, 'png': _png_b64(raw[sid])})
    return result


def render_stage_videos(out_dir, *, card, cues, wav_path=None, w=270, fps=15):
    """Render progressive & isolated-raw MP4 preview videos for all 4 A6c stages in one Cairo pass."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    h = w * 16 // 9
    chk = _checkerboard(w, h)
    total = int(cues['total'])
    nframes = int(fps * total)
    streams = ('backdrop', 'subject', 'subject_raw', 'fx', 'fx_raw', 'overlay', 'overlay_raw')
    procs = {}
    t0 = time.monotonic()

    def over_chk(layer_surf):
        surf = ca.ImageSurface(ca.FORMAT_ARGB32, w, h)
        ctx = ca.Context(surf)
        ctx.set_source_surface(chk, 0, 0); ctx.paint()
        ctx.set_source_surface(layer_surf, 0, 0); ctx.paint()
        return surf

    try:
        for name in streams:
            procs[name] = subprocess.Popen(
                ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra',
                 '-s', f'{w}x{h}', '-r', str(fps), '-i', 'pipe:0',
                 '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26',
                 '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out_dir / f'{name}.mp4')],
                stdin=subprocess.PIPE,
            )
        for idx in range(nframes):
            ts = 0.0 if idx >= nframes - 1 else idx / fps
            comp, raw, _ = _render_four_layers(ts, w, h, card=card, cues=cues)
            procs['backdrop'].stdin.write(comp['backdrop'].get_data())
            procs['subject'].stdin.write(comp['subject'].get_data())
            procs['subject_raw'].stdin.write(over_chk(raw['subject']).get_data())
            procs['fx'].stdin.write(comp['fx'].get_data())
            procs['fx_raw'].stdin.write(over_chk(raw['fx']).get_data())
            procs['overlay'].stdin.write(comp['overlay'].get_data())
            procs['overlay_raw'].stdin.write(over_chk(raw['overlay']).get_data())
    finally:
        for proc in procs.values():
            if proc.stdin:
                try:
                    proc.stdin.close()
                except OSError:
                    pass
            proc.wait()

    for name, proc in procs.items():
        if proc.returncode != 0:
            raise RuntimeError(f'ffmpeg failed for {name}.mp4 (code {proc.returncode})')

    produced = {f'{name}.mp4': (out_dir / f'{name}.mp4').stat().st_size for name in streams}
    if wav_path is not None:
        final_path = out_dir / 'final.mp4'
        subprocess.run(
            ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out_dir / 'overlay.mp4'), '-i', str(wav_path),
             '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(final_path)],
            check=True,
        )
        produced['final.mp4'] = final_path.stat().st_size
    return {'ms': round((time.monotonic() - t0) * 1000), 'w': w, 'h': h, 'fps': fps, 'frames': nframes, 'duration_sec': total, 'files': produced}
